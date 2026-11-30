"""What the resume page keeps in the visitor's browser, so a reload does not lose it.

A first-party cookie holds the skill names and the choices made on the page, never the file or its
text. It is the visitor's own and can be edited by them, so nothing in it is trusted: ``decode``
takes only what has the expected shape and only skills the dictionary knows.

Several tabs share the cookie. Each remembered resume carries a random mark, and removing one writes
its mark to a second cookie, so a tab that still holds it cannot bring it back.
"""

import json
import re
import secrets
from collections.abc import Collection
from dataclasses import dataclass
from typing import Final
from urllib.parse import quote, unquote

from jobmarket import dashboard_profile as pr

COOKIE: Final = "dw_resume"
FORGOTTEN: Final = "dw_resume_off"  # the marks of removed resumes, newest first
DAYS: Final = 30
MARK: Final = re.compile(r"[0-9a-f]{16}")
MAX_FORGOTTEN: Final = 10
VERSION: Final = 1
MAX_VALUE: Final = 3800  # a browser drops a cookie over about 4 KB
MAX_SKILLS: Final = 150
MAX_CHOICES: Final = 40  # directions
MAX_NAME: Final = 60


@dataclass(frozen=True)
class Remembered:
    skills: tuple[str, ...]
    levels: tuple[str, ...] = ()
    directions: tuple[str, ...] = ()
    remote: bool = False
    unnamed: bool = True  # with levels chosen, vacancies that name none are shown too
    ident: str = ""  # the mark; empty when unknown


def new_ident() -> str:
    return secrets.token_hex(8)


def _pack(memory: Remembered, skills: list[str]) -> str:
    body = {
        "v": VERSION, "s": skills, "l": list(memory.levels),
        "d": list(memory.directions[:MAX_CHOICES]), "r": memory.remote, "u": memory.unnamed,
        "i": memory.ident,
    }  # fmt: skip
    return quote(json.dumps(body, ensure_ascii=False, separators=(",", ":")), safe="")


def encode(memory: Remembered) -> str:
    """The cookie value; the last skills (the least mentioned ones) go when it would not fit."""
    skills = list(memory.skills[:MAX_SKILLS])
    value = _pack(memory, skills)
    while skills and len(value) > MAX_VALUE:
        skills.pop()
        value = _pack(memory, skills)
    return value


def _names(value: object, limit: int) -> tuple[str, ...]:
    """The short printable strings of a list, each once; nothing when it is not a list."""
    if not isinstance(value, list):
        return ()
    names = (
        item
        for item in value
        # a lone surrogate is not printable, and writing it back would raise on every page
        if isinstance(item, str) and len(item) <= MAX_NAME and item.isprintable()
    )
    return tuple(dict.fromkeys(names))[:limit]


def decode(raw: str | None, known: Collection[str]) -> Remembered | None:
    """What a cookie value says, or None when it is missing, damaged or of another version."""
    if not raw or len(raw) > MAX_VALUE:
        return None
    try:
        body = json.loads(unquote(raw, errors="strict"))
    except (ValueError, RecursionError):  # bad escapes and bad JSON; brackets nested too deep
        return None
    if not isinstance(body, dict) or body.get("v") != VERSION:
        return None
    if not isinstance(body.get("s"), list):
        return None
    levels = _names(body.get("l"), len(pr.LEVELS))
    mark = body.get("i")
    return Remembered(
        skills=tuple(name for name in _names(body["s"], MAX_SKILLS) if name in known),
        levels=tuple(name for name in levels if name and name in pr.LEVELS),
        directions=_names(body.get("d"), MAX_CHOICES),
        remote=body.get("r") is True,
        unnamed=body.get("u") is not False,
        ident=mark if isinstance(mark, str) and MARK.fullmatch(mark) else "",
    )


def _literal(text: str) -> str:
    """A JavaScript string; "</" would end the element early, so it is escaped."""
    return json.dumps(text).replace("</", "<\\/")


def _script(mark: str, body: str) -> str:
    """``body`` with ``mine`` (the resume's mark), ``off`` (the removed ones) and ``secure``."""
    return (
        "<script>(() => {\n"
        f"const mine = {_literal(mark)};\n"
        f"const found = document.cookie.match(/(?:^|; ){FORGOTTEN}=([0-9a-f.]*)/);\n"
        'const off = found ? found[1].split(".") : [];\n'
        'const secure = location.protocol === "https:" ? "; Secure" : "";\n'
        f"{body}\n"
        "})();</script>"
    )


def _set(name: str, value: str, age: int) -> str:
    cookie = f"{name}={value}; Max-Age={age}; Path=/; SameSite=Lax"
    return f"document.cookie = {_literal(cookie)} + secure;"


def keep_script(value: str, ident: str) -> str:
    """A script that writes the cookie, unless this resume was removed in another tab."""
    write = _set(COOKIE, value, DAYS * 24 * 60 * 60)
    return _script(ident, f"if (off.includes(mine)) return;\n{write}")


def forget_script(ident: str) -> str:
    """A script that erases the cookie and records that this resume was removed."""
    attributes = f"; Max-Age={DAYS * 24 * 60 * 60}; Path=/; SameSite=Lax"
    mark = (
        "const list = [mine, ...off].filter((x, n, all) => x && all.indexOf(x) === n);\n"
        f'document.cookie = "{FORGOTTEN}=" + list.slice(0, {MAX_FORGOTTEN}).join(".")'
        f" + {_literal(attributes)} + secure;"
    )
    return _script(ident, f"{mark}\n{_set(COOKIE, '', 0)}")
