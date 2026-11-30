"""The catalog search: what a visitor types against titles, skills, companies and places.

Every word of the query must be found somewhere in a vacancy. A word is matched from the start of
a word ("pyth" finds "Python", "script" does not find "JavaScript"), short ones and "c++"/"c#"
only whole. Ukrainian and Russian spellings stand for the English ones ("тестувальник" finds QA),
``-word`` leaves vacancies out, and a word found nowhere is corrected (a typo, or the wrong
keyboard layout). No Streamlit here: the module is plain pandas and is tested as such.
"""

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from typing import Final

import pandas as pd
from rapidfuzz import process
from rapidfuzz.distance import DamerauLevenshtein

# the searched columns and how much a word found in each is worth
FIELDS: Final = {"find_title": 10.0, "find_skills": 5.0, "find_company": 4.0, "find_other": 2.0}
PARTIAL: Final = 0.6  # the start of a longer word is worth less than the whole word
PHRASE_BONUS: Final = 10.0  # the words stand in the title in the order typed
# every word is looked for in every row, and the site is public: a query is cut to these
MAX_QUERY: Final = 100  # characters
MAX_WORDS: Final = 10

# a leading dot (".net"), inner dots and apostrophes ("node.js"), trailing "+" and "#"
_TOKEN = re.compile(r"(?:(?<!\w)\.)?\w+(?:[.']\w+)*[+#]*")
_APOSTROPHES = str.maketrans({"’": "'", "ʼ": "'", "`": "'"})
# written as one word, with a hyphen or apart: read as one word, in a vacancy and in a query
_COMPOUND = re.compile(
    r"\b(?:front[\s-]+end|back[\s-]+end|full[\s-]+stack|dev[\s-]+ops|e[\s-]+commerce)",
    re.IGNORECASE,
)
# in a query only: a vacancy keeps both words, so each of them can still be searched
_MACHINE_LEARNING = re.compile(r"\bmachine[\s-]+learning\b", re.IGNORECASE)
_STOP_WORDS: Final = frozenset({"в", "у", "на", "з", "із", "та", "і", "и", "the", "and", "in"})

_SAME: Final[tuple[tuple[str, ...], ...]] = (
    ("javascript", "js"),
    ("typescript", "ts"),
    ("go", "golang"),
    ("kubernetes", "k8s"),
    ("postgresql", "postgres"),
    (".net", "dotnet"),
    ("machine learning", "ml"),
    ("node.js", "nodejs"),
    ("react", "reactjs", "react.js"),
    ("1c", "1с"),
)
# what is typed in Ukrainian or Russian, and what the vacancies call it
_MEANS: Final[dict[str, tuple[str, ...]]] = {
    "пайтон": ("python",), "питон": ("python",), "пітон": ("python",),
    "джава": ("java",), "жава": ("java",),
    "джаваскрипт": ("javascript", "js"), "реакт": ("react",), "ангуляр": ("angular",),
    "андроїд": ("android",), "андроид": ("android",), "девопс": ("devops",),
    "дата": ("data",), "net": (".net",), "с#": ("c#",), "с++": ("c++",),
    "тестувальник": ("qa", "tester"), "тестировщик": ("qa", "tester"), "тестер": ("qa", "tester"),
    "розробник": ("developer",), "разработчик": ("developer",),
    "програміст": ("developer", "programmer"), "программист": ("developer", "programmer"),
    "інженер": ("engineer",), "инженер": ("engineer",),
    "аналітик": ("analyst",), "аналитик": ("analyst",),
    "менеджер": ("manager",), "дизайнер": ("designer",), "рекрутер": ("recruiter",),
    "маркетолог": ("marketing", "marketer"), "бухгалтер": ("accountant",),
    "адміністратор": ("administrator", "admin"), "администратор": ("administrator", "admin"),
    "підтримка": ("support",), "поддержка": ("support",), "продажі": ("sales",),
    "архітектор": ("architect",), "архитектор": ("architect",),
    "фронтенд": ("frontend",), "бекенд": ("backend",), "бэкенд": ("backend",),
    "фулстек": ("fullstack",), "проджект": ("project",), "проєкт": ("project",),
    "проект": ("project",), "продакт": ("product",),
    "стажер": ("intern", "trainee"), "стажування": ("intern", "trainee"),
    "джун": ("junior",), "джуніор": ("junior",), "джуниор": ("junior",),
    "мідл": ("middle",), "мидл": ("middle",),
    "сеньйор": ("senior",), "сіньйор": ("senior",), "сеньор": ("senior",), "синьор": ("senior",),
    "лід": ("lead",), "тімлід": ("team lead", "lead"), "тимлид": ("team lead", "lead"),
    "віддалено": ("remote",), "віддалена": ("remote",), "віддалений": ("remote",),
    "дистанційно": ("remote",), "удаленно": ("remote",), "удаленка": ("remote",),
    "kyiv": ("київ",), "kiev": ("київ",), "киев": ("київ",), "києві": ("київ",),
    "lviv": ("львів",), "львов": ("львів",), "львові": ("львів",),
    "kharkiv": ("харків",), "харьков": ("харків",), "харкові": ("харків",),
    "odesa": ("одеса",), "odessa": ("одеса",), "одесса": ("одеса",), "одесі": ("одеса",),
    "dnipro": ("дніпро",), "днепр": ("дніпро",), "дніпрі": ("дніпро",),
    "vinnytsia": ("вінниця",), "poland": ("польща",), "cyprus": ("кіпр",),
}  # fmt: skip

_LATIN_KEYS: Final = "qwertyuiop[]asdfghjkl;'zxcvbnm,."
_UKRAINIAN_KEYS: Final = "йцукенгшщзхїфівапролджєячсмитьбю"
_TO_LATIN: Final = str.maketrans(_UKRAINIAN_KEYS + "ыэъ", _LATIN_KEYS + "s']")


@dataclass(frozen=True)
class Result:
    """Which rows of the catalog pass, and how well each of them answers the query."""

    keep: "pd.Series[bool]"
    score: "pd.Series[float]"


def clean_text(text: object) -> str:
    """The text as people read it: "𝗦𝗲𝗻𝗶𝗼𝗿" becomes "Senior" and runs of spaces become one."""
    return " ".join(unicodedata.normalize("NFKC", str(text)).split())


def _join_compounds(text: str) -> str:
    return _COMPOUND.sub(lambda found: re.sub(r"[\s-]+", "", found[0]), text)


def tokens(text: object) -> list[str]:
    """The words of a text, folded to one case; "asp.net" is also found as ".net"."""
    folded = unicodedata.normalize("NFKC", str(text)).casefold().translate(_APOSTROPHES)
    found: list[str] = []
    for token in _TOKEN.findall(_join_compounds(folded)):
        found.append(token)
        dot = token.rfind(".")
        if dot > 0 and token[dot:] == ".net":
            found.append(".net")
    return found


def _haystack(parts: list[object]) -> str:
    return f" {' '.join(word for part in parts for word in tokens(part))} "


def index(catalog: pd.DataFrame) -> pd.DataFrame:
    """The catalog with the searched columns added: words between single spaces."""
    other = [
        [category, "" if level == "unknown" else level, places, source, "remote" if far else ""]
        for category, level, places, source, far in zip(
            catalog["category"],
            catalog["seniority"],
            catalog["locations"],
            catalog["source"],
            catalog["remote"].fillna(False),
            strict=True,
        )
    ]
    columns = {
        "find_title": [_haystack([title]) for title in catalog["title"]],
        "find_skills": [_haystack(list(skills)) for skills in catalog["skills"]],
        "find_company": [_haystack([company]) for company in catalog["company"]],
        "find_other": [_haystack(parts) for parts in other],
    }
    # text columns even without a single row, where pandas would otherwise guess numbers
    return catalog.assign(
        **{
            name: pd.Series(texts, index=catalog.index, dtype=object)
            for name, texts in columns.items()
        }
    )


def alternatives(word: str) -> tuple[str, ...]:
    """The word and every other spelling that means the same."""
    found = [word, *_MEANS.get(word, ())]
    for group in _SAME:
        if any(item in group for item in found):
            found.extend(group)
    return tuple(dict.fromkeys(found))


def _whole(term: str) -> str:
    return f" {re.escape(term)} "


def _from_start(term: str) -> str:
    if len(term) <= 2 or term[-1] in "+#":  # "go" is not "google", "c" is not "c++"
        return _whole(term)
    if term == "java":
        return " java(?!script)"
    return f" {re.escape(term)}"


def _any(column: "pd.Series[str]", patterns: list[str]) -> "pd.Series[bool]":
    return column.str.contains("|".join(patterns), regex=True)


def _chunks(query: str) -> list[str]:
    """The typed words that are read: the first few of the start of the query."""
    read = _join_compounds(query[:MAX_QUERY])
    return _MACHINE_LEARNING.sub("ml", read).split()[:MAX_WORDS]


def _split(query: str) -> tuple[list[str], list[str]]:
    """(words that must be found, words that must not be)."""
    wanted: list[str] = []
    unwanted: list[str] = []
    for chunk in _chunks(query):
        target = unwanted if chunk.startswith("-") and len(chunk) > 1 else wanted
        target.extend(tokens(chunk.removeprefix("-") if target is unwanted else chunk))
    meaningful = [word for word in wanted if word not in _STOP_WORDS]
    return meaningful or wanted, unwanted


def search(catalog: pd.DataFrame, query: str) -> Result:
    """Search an indexed catalog (see ``index``); an empty query lets every row through."""
    wanted, unwanted = _split(query)
    keep = pd.Series(True, index=catalog.index)
    score = pd.Series(0.0, index=catalog.index)
    for word in wanted:
        spellings = alternatives(word)
        best = pd.Series(0.0, index=catalog.index)
        total = pd.Series(0.0, index=catalog.index)
        for column, weight in FIELDS.items():
            starts = _any(catalog[column], [_from_start(s) for s in spellings])
            whole = _any(catalog[column], [_whole(s) for s in spellings])
            value = (starts * PARTIAL + whole * (1 - PARTIAL)) * weight
            best = best.where(best >= value, value)
            total += value
        keep &= best > 0
        score += best + total / 10  # the best place decides; more places break the tie
    for word in unwanted:
        patterns = [_from_start(s) for s in alternatives(word)]
        for column in FIELDS:
            keep &= ~_any(catalog[column], patterns)
    if len(wanted) > 1:
        spelled = (
            "|".join(re.escape(spelling) for spelling in alternatives(word)) for word in wanted
        )
        phrase = "".join(f" (?:{choices})" for choices in spelled)
        score += _any(catalog["find_title"], [phrase]) * PHRASE_BONUS
    return Result(keep, score)


def _found(catalog: pd.DataFrame, word: str) -> bool:
    patterns = [_from_start(s) for s in alternatives(word)]
    return any(bool(_any(catalog[column], patterns).any()) for column in FIELDS)


def _vocabulary(catalog: pd.DataFrame) -> Counter[str]:
    words: Counter[str] = Counter()
    for column in FIELDS:
        for text in catalog[column]:
            words.update(text.split())
    return words


def _closest(word: str, vocabulary: Counter[str]) -> str | None:
    """The most common of the nearest words: one typo in a short word, two in a long one."""
    if len(word) < 4:
        return None
    near = process.extract(
        word,
        list(vocabulary),
        scorer=DamerauLevenshtein.distance,
        score_cutoff=1 if len(word) < 7 else 2,
        limit=None,
    )
    if not near:
        return None
    return min(near, key=lambda hit: (hit[1], -vocabulary[hit[0]], hit[0]))[0]


def correct(catalog: pd.DataFrame, query: str) -> tuple[str, list[tuple[str, str]]]:
    """The query with the words found nowhere replaced, and the (typed, used) pairs."""
    chunks = _chunks(query)
    changes: list[tuple[str, str]] = []
    vocabulary: Counter[str] | None = None
    for number, chunk in enumerate(chunks):
        words = tokens(chunk)
        if chunk.startswith("-") or len(words) != 1 or _found(catalog, words[0]):
            continue
        switched = chunk.casefold().translate(_TO_LATIN)
        layout = tokens(switched)
        if switched != chunk.casefold() and len(layout) == 1 and _found(catalog, layout[0]):
            better: str | None = layout[0]
        else:
            vocabulary = vocabulary or _vocabulary(catalog)
            better = _closest(words[0], vocabulary)
        if better:
            changes.append((chunk, better))
            chunks[number] = better
    return (" ".join(chunks) if changes else query), changes
