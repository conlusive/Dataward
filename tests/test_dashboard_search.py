import pandas as pd
import pytest

from jobmarket import dashboard_search as search


def _catalog() -> pd.DataFrame:
    rows = [
        ("java", "Senior Java Developer", "Acme", ["Java", "Spring"], "Java", "Київ", False),
        ("js", "JavaScript Developer", "Beta", ["JavaScript", "React"], "Front", "Львів", True),
        ("qa", "QA Engineer", "Gamma", ["Selenium"], "QA", "", False),
        ("cpp", "C++ Engineer", "Delta", ["C++"], "C++", "", False),
        ("net", "ASP.NET Developer", "Epsilon", [".NET", "C#"], ".NET", "", False),
        ("go", "Go Developer", "Google", ["Go"], "Golang", "", False),
        ("py", "Data Engineer", "Zeta", ["Python"], "Data", "", False),
        ("title", "Python Developer", "Zeta", [], "Python", "Одеса", False),
    ]
    frame = pd.DataFrame(
        rows,
        columns=["vacancy_id", "title", "company", "skills", "category", "locations", "remote"],
    )
    return search.index(frame.assign(seniority="unknown", source="dou"))


def _found(query: str) -> list[str]:
    catalog = _catalog()
    return list(catalog[search.search(catalog, query).keep]["vacancy_id"])


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("", ["java", "js", "qa", "cpp", "net", "go", "py", "title"]),
        ("java", ["java"]),  # not JavaScript
        ("javascr", ["js"]),  # the start of a word is enough
        ("script", []),  # the middle of a word is not
        ("c++", ["cpp"]),
        (".net", ["net"]),
        ("c#", ["net"]),
        ("go", ["go"]),  # a short word is matched whole: not "Gamma"
        ("golang", ["go"]),
        ("selenium", ["qa"]),  # a skill
        ("тестувальник", ["qa"]),
        ("пайтон", ["py", "title"]),
        ("js react", ["js"]),  # every word
        ("київ", ["java"]),
        ("lviv", ["js"]),
        ("віддалено", ["js"]),
        ("developer -java", ["js", "net", "go", "title"]),
        ("developer в києві", ["java"]),
    ],
)
def test_what_a_query_finds(query: str, expected: list[str]) -> None:
    assert _found(query) == expected


def test_words_past_the_tenth_are_ignored() -> None:
    assert "java" in _found("developer " * search.MAX_WORDS + "-java")


def test_only_the_start_of_a_very_long_query_is_read() -> None:
    assert "java" in _found("developer".ljust(search.MAX_QUERY) + " -java")


def test_a_correction_reads_no_more_of_a_query_than_a_search() -> None:
    long = "pyhton " + "x" * search.MAX_QUERY + " jvaa"

    _, changes = search.correct(_catalog(), long)

    assert changes == [("pyhton", "python")]


def test_an_excluded_word_takes_its_longer_forms_too() -> None:
    assert "js" not in _found("developer -jav")


def test_a_word_in_the_title_scores_above_the_same_word_in_the_skills() -> None:
    catalog = _catalog()

    score = search.search(catalog, "python").score

    assert (
        score[catalog["vacancy_id"] == "title"].item() > score[catalog["vacancy_id"] == "py"].item()
    )


@pytest.mark.parametrize(
    ("typed", "used"),
    [
        ("pyhton", "python"),  # two letters swapped
        ("develper", "developer"),  # one lost
        ("зн", None),  # too short to guess
        ("qwertyuiop", None),  # nothing close
        ("python", None),  # found as it is
    ],
)
def test_a_typo_is_corrected_only_when_something_is_close(typed: str, used: str | None) -> None:
    query, changes = search.correct(_catalog(), typed)

    assert (query, changes) == ((used, [(typed, used)]) if used else (typed, []))


def test_the_wrong_keyboard_layout_is_read_back() -> None:
    assert search.correct(_catalog(), "знерщт")[0] == "python"


def test_clean_text_makes_decorated_letters_plain() -> None:
    assert search.clean_text("𝗦𝗲𝗻𝗶𝗼𝗿   Dev ") == "Senior Dev"


def test_an_empty_catalog_can_be_searched() -> None:
    empty = _catalog().head(0)

    assert not search.search(empty, "python").keep.any()
    assert search.correct(empty, "python") == ("python", [])


def _titled(*titles: str) -> pd.DataFrame:
    frame = pd.DataFrame({"title": list(titles), "skills": [[] for _ in titles]})
    return search.index(
        frame.assign(
            company="", category="", locations="", remote=False, seniority="unknown", source="dou"
        )
    )


def _titles_found(catalog: pd.DataFrame, query: str) -> list[str]:
    return list(catalog[search.search(catalog, query).keep]["title"])


@pytest.mark.parametrize(
    ("titles", "queries"),
    [
        (
            ["Front-end Developer", "Frontend Developer", "Front End Developer"],
            ["frontend", "front-end developer", "front end", "фронтенд"],
        ),
        (
            ["Back-end Developer", "Backend Developer", "Back End Developer"],
            ["backend", "back-end developer", "back end", "бекенд"],
        ),
        (
            ["Full-stack Developer", "Fullstack Developer", "Full Stack Developer"],
            ["fullstack", "full-stack developer", "full stack", "фулстек"],
        ),
        (["DevOps Lead", "Dev Ops Lead", "Dev-Ops Lead"], ["devops", "dev-ops", "dev ops"]),
        (
            ["E-commerce Manager", "Ecommerce Manager", "E commerce Manager"],
            ["ecommerce", "e-commerce", "e commerce"],
        ),
        (
            ["ML Engineer", "Machine Learning Engineer", "Machine-Learning Engineer"],
            ["ml", "machine learning", "machine-learning engineer"],
        ),
        (["Node.js Developer", "NodeJS Developer"], ["nodejs", "node.js"]),
        (
            ["React Developer", "ReactJS Developer", "React.js Developer"],
            ["react", "reactjs", "react.js", "реакт"],
        ),
        (["Project Manager"], ["проджект", "проєкт менеджер", "проект"]),
        (["Product Manager"], ["продакт менеджер"]),
    ],
    ids=[
        "frontend", "backend", "fullstack", "devops", "ecommerce", "ml", "node", "react",
        "project", "product",
    ],
)  # fmt: skip
def test_every_spelling_of_a_term_finds_every_spelling(
    titles: list[str], queries: list[str]
) -> None:
    catalog = _titled(*titles)

    for query in queries:
        assert _titles_found(catalog, query) == titles, query


@pytest.mark.parametrize("query", ["-front-end", "-front end", "-frontend"])
def test_every_spelling_of_a_term_can_be_left_out(query: str) -> None:
    catalog = _titled("Front-end Developer", "Front End Developer", "Backend Developer")

    assert _titles_found(catalog, query) == ["Backend Developer"]


def test_the_phrase_bonus_counts_any_spelling_of_the_words() -> None:
    catalog = _titled("Engineer of ML", "Machine Learning Engineer")

    score = search.search(catalog, "ml engineer").score

    assert score.iloc[1] > score.iloc[0]


def test_a_catalog_without_rows_can_be_indexed_and_searched() -> None:
    columns = ["title", "skills", "company", "category", "locations", "remote"]
    empty = search.index(pd.DataFrame(columns=[*columns, "seniority", "source"]))

    assert not search.search(empty, "python -java").keep.any()
    assert search.correct(empty, "python") == ("python", [])
