"""Reading an uploaded resume: PDF, DOCX or plain text in, the skills it names out.

The public site accepts files from anyone, so every step is bounded: the size of the file, the
pages, the unpacked bytes, the characters read, how many files are read at once and per minute.
The file and its text are never written anywhere and never logged; only the list of skill names
leaves this module. Skills are found with the same dictionary as in the vacancies, with no outside
service. No Streamlit here, so everything is tested directly.
"""

import codecs
import html
import io
import logging
import re
import threading
import time
import zipfile
from collections import deque
from collections.abc import Callable, Generator
from contextlib import contextmanager
from functools import lru_cache
from pathlib import PurePath
from typing import Final

from jobmarket.silver.text_signals import parse_seniority
from jobmarket.skills.dictionary import DictionaryExtractor
from jobmarket.skills.taxonomy import Taxonomy, load_taxonomy

log = logging.getLogger(__name__)

TYPES: Final = ("pdf", "docx", "txt")
HEADLINE_LINES: Final = 5  # the lines of a resume where its owner's level is looked for
HEADLINE_CHARS: Final = 300
_SCHOOLING: Final = re.compile(r"освіт|education", re.IGNORECASE)
MAX_MB: Final = 5  # the same number as server.maxUploadSize in .streamlit/config.toml
MAX_BYTES: Final = MAX_MB * 1024 * 1024
MAX_PAGES: Final = 15
MAX_CHARS: Final = 60_000
MAX_UNPACKED: Final = 8_000_000  # bytes one compressed part of a PDF or DOCX may grow to
PDF_SECONDS: Final = 6.0  # time one PDF may take to read
PARALLEL: Final = 2  # files read at the same time, for the whole site
PER_VISITOR: Final = 5  # files read per minute for one tab
PER_MINUTE: Final = 60  # files read per minute, for the whole site
WAIT_SECONDS: Final = 10.0

TOO_BIG: Final = f"Файл більший за {MAX_MB} МБ."
WRONG_TYPE: Final = "Підходять лише файли PDF, DOCX або TXT."
NOT_THAT_TYPE: Final = "Вміст файлу не схожий на {kind}. Збережіть резюме ще раз і спробуйте."
UNREADABLE: Final = "Не вдалося прочитати файл. Спробуйте зберегти його як PDF або TXT."
LOCKED: Final = "PDF захищений паролем. Збережіть копію без пароля."
TOO_LONG: Final = f"У файлі понад {MAX_PAGES} сторінок. Для аналізу потрібне саме резюме."
NO_TEXT: Final = (
    "У файлі немає тексту, схоже, це скан або зображення. Потрібен файл із текстом, "
    "який можна виділити."
)
BUSY: Final = "Зараз читається забагато файлів. Спробуйте за хвилину."
TOO_OFTEN: Final = "Забагато файлів поспіль. Спробуйте за хвилину."
TOO_COMPLEX: Final = "Цей PDF читається занадто довго. Збережіть резюме як DOCX або TXT."

_slots = threading.BoundedSemaphore(PARALLEL)
_recent: deque[tuple[float, str]] = deque()  # (when, whose tab)
_recent_lock = threading.Lock()


class ResumeError(Exception):
    """The file cannot be analysed; the message is meant for the visitor."""


def _count(visitor: str, moment: float) -> None:
    """Note a file for the minute's limits, or ``ResumeError`` when one of them is reached."""
    with _recent_lock:
        while _recent and moment - _recent[0][0] >= 60:
            _recent.popleft()
        if sum(who == visitor for _, who in _recent) >= PER_VISITOR:
            raise ResumeError(TOO_OFTEN)
        if len(_recent) >= PER_MINUTE:
            raise ResumeError(BUSY)
        _recent.append((moment, visitor))


@contextmanager
def _turn(visitor: str, now: Callable[[], float] = time.monotonic) -> Generator[None]:
    """One of the few places in the queue, or ``ResumeError`` when it may not be had."""
    if not _slots.acquire(timeout=WAIT_SECONDS):
        raise ResumeError(BUSY)
    try:
        _count(visitor, now())  # only a file that is about to be read is counted
        yield
    finally:
        _slots.release()


def _pdf_text(data: bytes, now: Callable[[], float] = time.monotonic) -> str:
    # imported here: only this page needs it, and it ships with the dashboard dependencies only
    from pypdf import PasswordType, PdfReader, apply_configuration

    if b"%PDF-" not in data[:1024]:
        raise ResumeError(NOT_THAT_TYPE.format(kind="PDF"))
    deadline = now() + PDF_SECONDS

    def in_time(*_: object) -> None:
        if now() >= deadline:
            raise ResumeError(TOO_COMPLEX)

    with apply_configuration(
        maximum_declared_stream_length=MAX_UNPACKED,
        array_based_stream_maximum_output_length=MAX_UNPACKED,
        zlib_maximum_output_length=MAX_UNPACKED,
        lzw_maximum_output_length=MAX_UNPACKED,
        run_length_maximum_output_length=MAX_UNPACKED,
        brotli_maximum_output_length=MAX_UNPACKED,
        stream_decoding_work_maximum_length=4 * MAX_UNPACKED,
        stream_parsing_work_maximum_count=300_000,
        page_tree_maximum_entries=1_000,
        xform_maximum_invocations_per_extraction=100,
    ):
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and reader.decrypt("") == PasswordType.NOT_DECRYPTED:
            raise ResumeError(LOCKED)
        if len(reader.pages) > MAX_PAGES:
            raise ResumeError(TOO_LONG)
        parts: list[str] = []
        length = 0
        for page in reader.pages:
            # a few kilobytes can ask for minutes of work, so every operator checks the clock
            parts.append(page.extract_text(visitor_operand_before=in_time))
            in_time()  # pypdf swallows what is raised inside a form XObject
            length += len(parts[-1])
            if length >= MAX_CHARS:
                break
    return "\n".join(parts)


def _docx_text(data: bytes) -> str:
    wrong = NOT_THAT_TYPE.format(kind="DOCX")
    if not data.startswith(b"PK\x03\x04"):
        raise ResumeError(wrong)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if "word/document.xml" not in archive.namelist():
            raise ResumeError(wrong)
        with archive.open("word/document.xml") as part:
            raw = part.read(MAX_UNPACKED + 1)  # the declared size of a part may lie
    if len(raw) > MAX_UNPACKED:
        raise ResumeError(UNREADABLE)
    # The text is taken with patterns rather than an XML parser: no entities to expand.
    markup = raw.decode("utf-8", errors="replace")
    # "[^<>]", not "[^>]": a run of unclosed "<" must not be scanned over again from each of them.
    markup = re.sub(r"<w:(?:tab|br)\b[^<>]*>|</w:p>", "\n", markup)
    return html.unescape(re.sub(r"<[^<>]*>", "", markup))


def _plain_text(data: bytes) -> str:
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):  # Notepad's "Unicode"
        return data.decode("utf-16", errors="replace")
    if b"\x00" in data:
        raise ResumeError(NOT_THAT_TYPE.format(kind="текстовий файл"))
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1251", errors="replace")


_READERS: Final[dict[str, Callable[[bytes], str]]] = {
    "pdf": _pdf_text,
    "docx": _docx_text,
    "txt": _plain_text,
}


def read_text(name: str, data: bytes, visitor: str = "") -> str:
    """The text of a resume file, at most ``MAX_CHARS`` long; ``ResumeError`` when it can't be."""
    kind = PurePath(name).suffix.lower().lstrip(".")
    if kind not in _READERS:
        raise ResumeError(WRONG_TYPE)
    if len(data) > MAX_BYTES:
        raise ResumeError(TOO_BIG)
    with _turn(visitor):
        try:
            text = _READERS[kind](data)
        except ResumeError:
            raise
        # A hostile or damaged file can make the parsers raise almost anything; the visitor gets
        # one clear message and the log only the type, never a piece of the resume.
        except Exception as error:
            log.warning("a resume of type %s could not be read: %s", kind, type(error).__name__)
            raise ResumeError(UNREADABLE) from None
    text = text[:MAX_CHARS].strip()
    if not text:
        raise ResumeError(NO_TEXT)
    return text


@lru_cache(maxsize=1)
def _dictionary() -> tuple[Taxonomy, DictionaryExtractor]:
    taxonomy = load_taxonomy()
    return taxonomy, DictionaryExtractor(taxonomy)


def skills_in(text: str) -> list[str]:
    """The names of the skills a resume mentions, the most mentioned first."""
    taxonomy, extractor = _dictionary()
    # One line: a resume has no "we offer" sections, and a PDF breaks lines in odd places.
    counts = extractor.mentions(" ".join(text.split()))
    found = [(taxonomy.skills[skill_id].name, count) for skill_id, count in counts.items()]
    return [name for name, _ in sorted(found, key=lambda item: (-item[1], item[0].casefold()))]


def known_skills() -> frozenset[str]:
    """Every skill name the dictionary knows."""
    taxonomy, _ = _dictionary()
    return frozenset(skill.name for skill in taxonomy.skills.values())


def level_in(text: str) -> str | None:
    """The level the headline of a resume names ("Middle Python Developer"), or None.

    Only the first lines are read: further down "senior" and "junior" speak of other people and
    other times, and a line about schooling is skipped ("середня освіта" is not a middle level).
    """
    lines = [line.strip() for line in text.splitlines() if line.strip()][:HEADLINE_LINES]
    headline = " ".join(line for line in lines if not _SCHOOLING.search(line))
    return parse_seniority(headline[:HEADLINE_CHARS])
