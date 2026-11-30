import json
import re
from urllib.parse import quote

import pytest

from jobmarket import dashboard_memory as memory

KNOWN = frozenset({"Python", "Django", "Docker", "C++", "C#", "CI/CD"})


def _cookie(body: object) -> str:
    return quote(json.dumps(body), safe="")


def test_a_remembered_resume_survives_a_round_trip() -> None:
    kept = memory.Remembered(
        skills=("Python", "C++", "C#", "CI/CD"), levels=("middle", "senior"),
        directions=("Python", "C++ / C"), remote=True, unnamed=False, ident="0123456789abcdef",
    )  # fmt: skip

    assert memory.decode(memory.encode(kept), KNOWN) == kept


def test_an_empty_list_of_skills_is_still_a_resume() -> None:
    assert memory.decode(memory.encode(memory.Remembered(skills=())), KNOWN) is not None


def test_the_value_holds_only_characters_a_cookie_allows() -> None:
    value = memory.encode(memory.Remembered(skills=("C#", "C++"), directions=("Дизайн; a=b, c",)))

    assert re.fullmatch(r"[A-Za-z0-9_.~%-]+", value)


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "",
        "not json",
        "%FF%FE",
        _cookie([1, 2]),
        _cookie("Python"),
        _cookie({"v": 99, "s": ["Python"]}),
        _cookie({"v": 1}),
        _cookie({"v": 1, "s": "Python"}),
        "%5B" * 1200,
        "a" * (memory.MAX_VALUE + 1),
    ],
)
def test_a_damaged_or_foreign_value_is_ignored(raw: str | None) -> None:
    assert memory.decode(raw, KNOWN) is None


def test_unknown_skills_and_levels_are_dropped() -> None:
    raw = _cookie(
        {
            "v": 1,
            "s": ["Python", "<script>", 7, "Python", "Docker"],
            "l": ["senior", "god", None, "", "senior"],
            "d": ["QA", 3, "QA", "x" * 200],
            "r": "yes",
            "u": 0,
        }
    )

    assert memory.decode(raw, KNOWN) == memory.Remembered(
        skills=("Python", "Docker"), levels=("senior",), directions=("QA",),
        remote=False, unnamed=True,
    )  # fmt: skip


def test_the_number_of_choices_is_capped() -> None:
    raw = _cookie({"v": 1, "s": ["Python"], "d": [f"d{n}" for n in range(200)]})

    kept = memory.decode(raw, KNOWN)

    assert kept is not None and len(kept.directions) == memory.MAX_CHOICES


def test_a_long_list_loses_its_tail_to_fit_in_a_cookie() -> None:
    names = tuple(f"Дуже довга назва навички {n}" for n in range(memory.MAX_SKILLS + 20))

    value = memory.encode(memory.Remembered(skills=names))
    kept = memory.decode(value, frozenset(names))

    assert len(value) <= memory.MAX_VALUE
    assert kept is not None and 0 < len(kept.skills) < memory.MAX_SKILLS
    assert kept.skills == names[: len(kept.skills)]  # the most mentioned ones come first


def test_text_that_cannot_be_written_back_is_dropped() -> None:
    raw = _cookie({"v": 1, "s": ["Python"], "d": ["\ud800", "Дизайн", "a\x00b"]})

    kept = memory.decode(raw, KNOWN)

    assert kept is not None and kept.directions == ("Дизайн",)
    assert memory.decode(memory.encode(kept), KNOWN) == kept


@pytest.mark.parametrize("mark", [None, 7, "", "xyz", "0123456789abcdeF", '"; alert(1); "'])
def test_a_foreign_mark_is_dropped(mark: object) -> None:
    kept = memory.decode(_cookie({"v": 1, "s": ["Python"], "i": mark}), KNOWN)

    assert kept is not None and kept.ident == ""


def test_every_new_mark_differs_and_survives_decoding() -> None:
    first, second = memory.new_ident(), memory.new_ident()

    kept = memory.decode(memory.encode(memory.Remembered(skills=(), ident=first)), KNOWN)

    assert first != second and kept is not None and kept.ident == first


def test_the_script_keeps_the_value_for_a_month_on_this_site_only() -> None:
    script = memory.keep_script("abc%22", "0123456789abcdef")

    assert "dw_resume=abc%22; Max-Age=2592000; Path=/; SameSite=Lax" in script
    assert "Secure" in script and "https:" in script


def test_the_script_writes_nothing_for_a_resume_that_was_removed() -> None:
    script = memory.keep_script("abc", "0123456789abcdef")

    assert 'const mine = "0123456789abcdef"' in script
    assert script.index("if (off.includes(mine)) return;") < script.index("dw_resume=abc")


def test_the_script_that_forgets_erases_the_cookie_and_marks_the_resume() -> None:
    script = memory.forget_script("0123456789abcdef")

    assert "dw_resume=; Max-Age=0; Path=/; SameSite=Lax" in script
    assert 'const mine = "0123456789abcdef"' in script
    assert "dw_resume_off=" in script and "Max-Age=2592000" in script


@pytest.mark.parametrize(
    "script",
    [
        memory.keep_script("</script><b>", "</script>"),
        memory.forget_script("</script><b>"),
    ],
)
def test_the_script_cannot_be_closed_from_inside(script: str) -> None:
    assert script.count("</script>") == 1
