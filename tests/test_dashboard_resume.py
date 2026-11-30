import io
import time
import zipfile
from collections.abc import Generator

import pandas as pd
import pytest
from pypdf import PdfWriter
from pypdf.generic import (
    ArrayObject,
    DecodedStreamObject,
    DictionaryObject,
    FloatObject,
    NameObject,
)

from jobmarket import dashboard_profile as pr
from jobmarket import dashboard_resume as resume


@pytest.fixture(autouse=True)
def _quiet_queue() -> Generator[None]:
    resume._recent.clear()
    yield
    resume._recent.clear()


def _fonts(writer: PdfWriter) -> DictionaryObject:
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    return DictionaryObject({NameObject("/F1"): writer._add_object(font)})


def _pdf(text: str = "", *, pages: int = 1, password: str | None = None) -> bytes:
    writer = PdfWriter()
    for _ in range(pages):
        page = writer.add_blank_page(width=300, height=300)
        if text:
            page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): _fonts(writer)})
            content = DecodedStreamObject()
            content.set_data(f"BT /F1 12 Tf 10 100 Td ({text}) Tj ET".encode("latin-1"))
            page[NameObject("/Contents")] = writer._add_object(content)
    if password is not None:
        writer.encrypt(password, algorithm="RC4-128")
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def _repeating_pdf(*, pages: int, draws: int, moves: int) -> bytes:
    """A small file whose every page draws one form, full of text operators, over and over."""
    writer = PdfWriter()
    form = DecodedStreamObject()
    form.set_data(b"BT " + b"1 0 0 1 1 1 Tm " * moves + b"ET")
    form[NameObject("/Type")] = NameObject("/XObject")
    form[NameObject("/Subtype")] = NameObject("/Form")
    form[NameObject("/BBox")] = ArrayObject([FloatObject(side) for side in (0, 0, 300, 300)])
    form[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): _fonts(writer)})
    forms = DictionaryObject({NameObject("/X0"): writer._add_object(form.flate_encode())})
    for _ in range(pages):
        page = writer.add_blank_page(width=300, height=300)
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/XObject"): forms})
        content = DecodedStreamObject()
        content.set_data(b"/X0 Do " * draws)
        page[NameObject("/Contents")] = writer._add_object(content)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def _docx(body: str, *, part: str = "word/document.xml") -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(part, body)
    return out.getvalue()


def _paragraphs(*lines: str) -> str:
    return "".join(f"<w:p><w:r><w:t>{line}</w:t></w:r></w:p>" for line in lines)


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("cv.txt", b"Python and Docker"),
        ("cv.txt", "Python and Docker".encode("utf-16")),  # Windows Notepad
        ("cv.txt", b"\xfe\xff" + "Python and Docker".encode("utf-16-be")),
        ("CV.TXT", "Python and Docker".encode("utf-8-sig")),
        ("cv.docx", _docx(_paragraphs("Python", "and Docker"))),
        ("cv.pdf", _pdf("Python and Docker")),
        ("cv.pdf", _pdf("Python and Docker", password="")),
    ],
)
def test_the_text_of_each_type_is_read(name: str, data: bytes) -> None:
    assert resume.read_text(name, data).split() == ["Python", "and", "Docker"]


def test_a_cp1251_text_file_is_read() -> None:
    assert resume.read_text("cv.txt", "Досвід роботи".encode("cp1251")) == "Досвід роботи"


def test_xml_escapes_in_a_docx_become_characters() -> None:
    text = resume.read_text("cv.docx", _docx(_paragraphs("R&amp;D &lt;lead&gt;")))

    assert text == "R&D <lead>"


@pytest.mark.parametrize(
    ("name", "data", "message"),
    [
        ("cv.exe", b"MZ", resume.WRONG_TYPE),
        ("cv", b"text", resume.WRONG_TYPE),
        ("cv.txt", b"a" * (resume.MAX_BYTES + 1), resume.TOO_BIG),
        ("cv.pdf", b"just text", resume.NOT_THAT_TYPE.format(kind="PDF")),
        ("cv.docx", b"just text", resume.NOT_THAT_TYPE.format(kind="DOCX")),
        (
            "cv.docx",
            _docx("<x/>", part="other.xml"),
            resume.NOT_THAT_TYPE.format(kind="DOCX"),
        ),
        ("cv.txt", b"a\x00b", resume.NOT_THAT_TYPE.format(kind="текстовий файл")),
        ("cv.txt", b"  \n ", resume.NO_TEXT),
        ("cv.pdf", _pdf(), resume.NO_TEXT),
        ("cv.pdf", _pdf("x", pages=resume.MAX_PAGES + 1), resume.TOO_LONG),
        ("cv.pdf", _pdf("x", password="secret"), resume.LOCKED),
        ("cv.pdf", b"%PDF-1.7 broken", resume.UNREADABLE),
        ("cv.docx", b"PK\x03\x04 broken", resume.UNREADABLE),
    ],
    ids=[
        "type", "no-suffix", "size", "not-pdf", "not-docx", "other-zip", "binary", "blank",
        "scan", "pages", "password", "broken-pdf", "broken-docx",
    ],
)  # fmt: skip
def test_a_file_that_cannot_be_analysed_says_why(name: str, data: bytes, message: str) -> None:
    with pytest.raises(resume.ResumeError) as caught:
        resume.read_text(name, data)

    assert str(caught.value) == message


def test_a_docx_that_unpacks_into_too_much_is_refused() -> None:
    bomb = _docx(" " * (resume.MAX_UNPACKED + 1))

    with pytest.raises(resume.ResumeError, match="Не вдалося прочитати"):
        resume.read_text("cv.docx", bomb)


def test_a_long_text_is_cut() -> None:
    assert len(resume.read_text("cv.txt", b"a" * (resume.MAX_CHARS + 100))) == resume.MAX_CHARS


@pytest.mark.parametrize("opening", ["<", "<w:tab "], ids=["bare", "tab"])
def test_a_docx_full_of_unclosed_tags_is_read_at_once(opening: str) -> None:
    hostile = _docx(opening * 100_000)
    started = time.monotonic()

    resume.read_text("cv.docx", hostile)

    assert time.monotonic() - started < 1.0


def test_a_pdf_that_takes_too_long_is_given_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(resume, "PDF_SECONDS", 0.5)
    hostile = _repeating_pdf(pages=resume.MAX_PAGES, draws=200, moves=15_000)
    started = time.monotonic()

    with pytest.raises(resume.ResumeError) as caught:
        resume.read_text("cv.pdf", hostile)

    assert str(caught.value) == resume.TOO_COMPLEX
    assert time.monotonic() - started < 5.0


def test_time_running_out_inside_a_form_is_not_overlooked() -> None:
    # pypdf swallows what is raised inside a form, and here nothing follows the form
    readings = iter([0.0, 0.0])

    with pytest.raises(resume.ResumeError) as caught:
        resume._pdf_text(
            _repeating_pdf(pages=1, draws=1, moves=3),
            now=lambda: next(readings, resume.PDF_SECONDS + 1),
        )

    assert str(caught.value) == resume.TOO_COMPLEX


def test_one_visitor_reads_only_so_many_files_a_minute() -> None:
    for _ in range(resume.PER_VISITOR):
        resume.read_text("cv.txt", b"Python", "first")

    with pytest.raises(resume.ResumeError) as caught:
        resume.read_text("cv.txt", b"Python", "first")

    assert str(caught.value) == resume.TOO_OFTEN
    assert resume.read_text("cv.txt", b"Python", "second") == "Python"


def test_the_site_reads_only_so_many_files_a_minute() -> None:
    for number in range(resume.PER_MINUTE):
        resume.read_text("cv.txt", b"Python", str(number))

    with pytest.raises(resume.ResumeError) as caught:
        resume.read_text("cv.txt", b"Python", "one more")

    assert str(caught.value) == resume.BUSY


def test_a_minute_later_the_site_reads_again() -> None:
    for _ in range(resume.PER_VISITOR):
        with resume._turn("first", now=lambda: 100.0):
            pass

    with resume._turn("first", now=lambda: 160.0):
        pass


def test_a_file_that_found_no_place_is_not_counted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(resume, "WAIT_SECONDS", 0.0)
    with (
        resume._turn("first"),
        resume._turn("second"),
        pytest.raises(resume.ResumeError, match="Зараз читається"),
    ):
        resume.read_text("cv.txt", b"Python", "third")

    assert [visitor for _, visitor in resume._recent] == ["first", "second"]


def test_a_failure_gives_the_place_in_the_queue_back() -> None:
    for _ in range(resume.PARALLEL + 1):
        with pytest.raises(resume.ResumeError, match="Не вдалося"):
            resume.read_text("cv.pdf", b"%PDF-1.7 broken")


def test_the_skills_come_out_most_mentioned_first() -> None:
    found = resume.skills_in("Docker. Python, Python and PostgreSQL.")

    assert found == ["Python", "Docker", "PostgreSQL"]


def test_a_heading_that_vacancies_skip_hides_nothing_in_a_resume() -> None:
    assert "Python" in resume.skills_in("Working conditions\nPython")


def test_a_text_without_skills_gives_none() -> None:
    assert resume.skills_in("I like long walks.") == []


def _vacancies() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "vacancy_id": ["one", "most", "none"],
            "skills": [["Python"], ["Python", "SQL", "Docker", "AWS", "Git", "Go"], []],
            "skills_required": [["Python"], ["Python"], []],
        }
    )


def test_a_match_on_many_skills_sorts_above_a_match_on_one() -> None:
    mine = {"Python", "SQL", "Docker", "AWS", "Git"}

    scored = pr.with_match(_vacancies(), mine).set_index("vacancy_id")

    assert scored.loc["one", "match"] > scored.loc["most", "match"]
    assert scored.loc["most", "fit_score"] > scored.loc["one", "fit_score"]


def test_two_skills_out_of_four_sort_above_one_out_of_one() -> None:
    frame = pd.DataFrame(
        {
            "vacancy_id": ["one", "half"],
            "skills": [["Git"], ["Python", "SQL", "Java", "Go"]],
            "skills_required": [["Git"], []],
        }
    )

    scored = pr.with_match(frame, {"Git", "Python", "SQL"}).set_index("vacancy_id")

    assert scored.loc["half", "fit_score"] > scored.loc["one", "fit_score"]


def test_a_vacancy_without_skills_has_no_match() -> None:
    scored = pr.with_match(_vacancies(), {"Python"}).set_index("vacancy_id")

    assert pd.isna(scored.loc["none", "match"])
    assert pd.isna(scored.loc["none", "fit_score"])


@pytest.mark.parametrize(
    ("score", "matched", "words"),
    [
        (1.0, 1, "підходить слабко"),
        (0.6, 2, "підходить"),
        (0.59, 2, "підходить частково"),
        (0.35, 2, "підходить частково"),
        (0.34, 3, "підходить слабко"),
    ],
)
def test_the_match_is_put_in_words(score: float, matched: int, words: str) -> None:
    assert pr.verdict(score, matched) == words


# ---- the level a resume names ------------------------------------------------------------------
@pytest.mark.parametrize(
    ("text", "level"),
    [
        ("Іван Приклад\nMiddle Python Developer\nPython, Django", "middle"),
        ("Senior QA Engineer", "senior"),
        ("\n\n  Junior/Middle розробник  \n", "junior"),
        ("Іван Приклад\nPython, Django", None),
        ("Іван Приклад\nОсвіта: середня спеціальна\nPython", None),
        ("Education: junior college", None),
        ("a\nb\nc\nd\ne\nSenior colleagues praised me", None),  # far from the headline
        ("I helped our team " + "to ship " * 60 + "and mentored a senior", None),  # a long text
    ],
)
def test_the_level_is_taken_from_the_headline_only(text: str, level: str | None) -> None:
    assert resume.level_in(text) == level


def test_the_known_skills_are_the_names_of_the_dictionary() -> None:
    names = resume.known_skills()

    assert {"Python", "Django", "Docker"} <= names
    assert set(resume.skills_in("Python and Django")) <= names
