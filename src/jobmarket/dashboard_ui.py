"""Streamlit helpers shared by the dashboard pages: cached loading and error handling."""

import copy
import os
import re
import time
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from html import escape
from pathlib import Path
from typing import Any, Literal

import pandas as pd
import streamlit as st
from streamlit.runtime.memory_uploaded_file_manager import MemoryUploadedFileManager
from streamlit.runtime.scriptrunner_utils.script_run_context import get_script_run_ctx
from streamlit.runtime.uploaded_file_manager import UploadedFile

from jobmarket import dashboard_charts as charts
from jobmarket import dashboard_data as dd
from jobmarket import dashboard_dots as dots
from jobmarket import dashboard_icon as dic
from jobmarket import dashboard_interview as iv
from jobmarket import dashboard_keys as dk
from jobmarket import dashboard_mascot as mascot
from jobmarket import dashboard_memory as memory
from jobmarket import dashboard_mobile as dmo
from jobmarket import dashboard_motion as dm
from jobmarket import dashboard_panels as dpn
from jobmarket import dashboard_profile as pr
from jobmarket import dashboard_progress as pg
from jobmarket import dashboard_resources as rs
from jobmarket import dashboard_resume as dr
from jobmarket import dashboard_sync as sync
from jobmarket import dashboard_theme as theme


# The data is read once per version of its file, not once per few minutes: on a small host reading
# the catalog (about half a second of work on a fast machine) cost the first visitor after every
# pause many seconds. The cache key carries the modification time of the file, so a new export is
# picked up at once; ``cache_resource`` hands out the one frame without copying it for each visit,
# and a shallow copy keeps a page that adds a column from changing it for everybody.
def _stamp(path: Path) -> int:
    try:
        return path.stat().st_mtime_ns
    except OSError:
        return 0  # missing: the loader below says so


@st.cache_resource(show_spinner=False)
def _table(directory: str, name: str, stamp: int) -> pd.DataFrame:
    return dd.read_table(Path(directory), name)


@st.cache_resource(show_spinner=False)
def _json(directory: str, name: str, stamp: int) -> dict[str, Any]:
    return dd.read_json(Path(directory), name)


def table(name: str) -> pd.DataFrame:
    """A gold table; a missing file or column is shown as a message and stops the page."""
    directory = dd.data_dir()
    try:
        stamp = _stamp(directory / f"{name}.parquet")
        return _table(str(directory), name, stamp).copy(deep=False)
    except dd.DataError as error:
        st.error(f"Немає даних: {error}")
        st.stop()


@st.cache_resource(show_spinner=False)
def _catalog(directory: str, stamp: int) -> pd.DataFrame | None:
    return dd.read_catalog(Path(directory))


def catalog() -> pd.DataFrame | None:
    """The vacancy catalog, or None when this export has none (one from before it was built)."""
    directory = dd.data_dir()
    try:
        found = _catalog(str(directory), _stamp(directory / dd.CATALOG_FILE))
    except dd.DataError as error:
        st.error(f"Немає даних: {error}")
        st.stop()
    return None if found is None else found.copy(deep=False)


def optional_document(name: str) -> dict[str, Any] | None:
    """A JSON file the page can do without (None when it is missing)."""
    directory = dd.data_dir()
    try:
        return _json(str(directory), name, _stamp(directory / name))
    except dd.DataError:
        return None


def document(name: str) -> dict[str, Any]:
    directory = dd.data_dir()
    try:
        return _json(str(directory), name, _stamp(directory / name))
    except dd.DataError as error:
        st.error(f"Немає даних: {error}")
        st.stop()


# ---- look -------------------------------------------------------------------------------------
def setup() -> None:
    """The stylesheet, once per rerun (called by the entry point, not by the pages)."""
    st.markdown(theme.css(), unsafe_allow_html=True)


def header(
    title: str,
    subtitle: str = "",
    *,
    pills: list[str] | None = None,
    display: bool = False,
    typed: bool = False,
    domain: str | None = None,
) -> None:
    """The page's <h1> with a line under it and status chips on the right."""
    st.markdown(
        theme.hero(title, subtitle, pills, display=display, typed_subtitle=typed, domain=domain),
        unsafe_allow_html=True,
    )


def html(markup: str) -> None:
    """Already-built markup from ``dashboard_theme`` (every piece of text in it is escaped)."""
    st.markdown(markup, unsafe_allow_html=True)


def open_with(page: str, key: str, value: object) -> None:
    """A button callback: set a filter of another page, then go there."""
    st.session_state[key] = value
    st.switch_page(page)


def section(label: str, number: int | None = None, domain: str | None = None) -> None:
    st.markdown(theme.section(label, number, domain), unsafe_allow_html=True)


def kpi(
    number: int,
    label: str,
    value: str | int,
    *,
    delta: str | float | None = None,
    help: str | None = None,
    history: list[float] | None = None,
    direction: str = "up_good",
) -> None:
    """A numbered tile: label, big value, an optional change, a sparkline of ``history``.

    ``direction`` says how to colour the change: "up_good", "down_good" or "neutral" (no colour,
    no arrow: the delta is a remark, not a change).
    """
    colors: dict[str, Literal["normal", "inverse", "off"]] = {
        "up_good": "normal", "down_good": "inverse", "neutral": "off",
    }  # fmt: skip
    st.metric(
        f"{number:02d} · {label}",
        value,
        delta=delta,
        delta_color=colors.get(direction, "off"),
        delta_arrow="off" if direction == "neutral" else "auto",
        help=help,
        border=True,
        chart_data=history if history and len(history) > 1 else None,
        chart_type="line",
    )


# the catalog's filters and their unset values; the app keeps them while another page is open
CATALOG_FILTERS: dict[str, Any] = {
    "cat_q": "", "cat_groups": [], "cat_dirs": [], "cat_levels": [], "cat_sources": [],
    "cat_skills": [],
    "cat_skill_mode": "усі", "cat_salary_only": False, "cat_min_salary": 0, "cat_remote": False,
    "cat_open": True, "cat_since": "будь-коли", "cat_cities": [], "cat_experience": "будь-який",
    "cat_resume": "показувати збіг",
}  # fmt: skip
# The catalog keeps its state in the address (``?q=python&l=senior&v=djinni:123``): a reload, a
# dropped connection (a new session on the host) or a shared link opens the same search, page and
# vacancy. The names are short because they are read in the address bar.
CATALOG_URL: dict[str, str] = {
    "cat_q": "q", "cat_groups": "g", "cat_dirs": "d", "cat_levels": "l", "cat_sources": "s",
    "cat_skills": "k", "cat_skill_mode": "km", "cat_salary_only": "pay", "cat_min_salary": "min",
    "cat_remote": "remote", "cat_open": "open", "cat_since": "since", "cat_cities": "c",
    "cat_experience": "exp", "cat_resume": "cv",
}  # fmt: skip
LIST_URL = {"sort": "sort", "page": "p", "shown": "v"}  # the list: its order, page, open vacancy
URL_TEXT_MAX = 200  # a value longer than this in the address is not ours


def _from_url(raw: list[str], default: Any) -> Any:
    """An address value in the type of the filter's unset value; None when it does not fit."""
    if isinstance(default, list):
        return [value[:URL_TEXT_MAX] for value in raw if value]
    value = raw[-1] if raw else ""
    if isinstance(default, bool):
        return {"1": True, "0": False}.get(value)
    if isinstance(default, int):
        return int(value) if value.isdigit() else None
    return value[:URL_TEXT_MAX]


def restore_catalog_from_url(key: str = "cat") -> None:
    """Once a visit: put the catalog's filters, order, page and open vacancy back from the address.

    Values are checked against what the page offers later on (an unknown direction or skill is
    dropped there), so a hand-edited address can only narrow or widen the search.
    """
    if st.session_state.get("_url_restored"):
        return
    st.session_state["_url_restored"] = True
    params = st.query_params
    for name, short in CATALOG_URL.items():
        if short in params:
            value = _from_url(params.get_all(short), CATALOG_FILTERS[name])
            if value is not None:
                st.session_state[name] = value
    pending: dict[str, Any] = {}
    if LIST_URL["sort"] in params:
        st.session_state[f"_{key}_order"] = params[LIST_URL["sort"]][:URL_TEXT_MAX]
    if params.get(LIST_URL["page"], "").isdigit():
        pending["page"] = int(params[LIST_URL["page"]])
    if LIST_URL["shown"] in params:
        pending["shown"] = params[LIST_URL["shown"]][:URL_TEXT_MAX]
    if pending:
        st.session_state[f"_{key}_pending"] = pending


def catalog_to_url(key: str = "cat") -> None:
    """Write the catalog's state into the address: only what differs from the unset values."""
    wanted: dict[str, str | list[str]] = {}
    for name, short in CATALOG_URL.items():
        value = st.session_state.get(name, CATALOG_FILTERS[name])
        if value == CATALOG_FILTERS[name]:
            continue
        if isinstance(value, list):
            wanted[short] = [str(item) for item in value]
        elif isinstance(value, bool):
            wanted[short] = "1" if value else "0"
        else:
            wanted[short] = str(value)
    order = st.session_state.get(f"_{key}_order")
    if order:
        wanted[LIST_URL["sort"]] = str(order)
    page = st.session_state.get(f"{key}_page", 0)
    if page:
        wanted[LIST_URL["page"]] = str(page)
    shown = st.session_state.get(f"{key}_shown")
    if shown:
        wanted[LIST_URL["shown"]] = str(shown)
    current = {name: st.query_params.get_all(name) for name in st.query_params}
    as_lists = {
        name: value if isinstance(value, list) else [value] for name, value in wanted.items()
    }
    if current != as_lists:  # the address changes only when the state did (no needless history)
        st.query_params.from_dict(wanted)


# what the catalog does with an uploaded resume
CAT_OFF, CAT_SHOW, CAT_ONLY = (
    "не враховувати",
    CATALOG_FILTERS["cat_resume"],
    "лише ті, що підходять",
)


# the filters of the resume page, kept the same way
RESUME_FILTERS = (
    "res_dirs", "res_levels", "res_remote", "res_show", "res_unknown", "res_q", "res_keep",
)  # fmt: skip


def keep(*keys: str) -> None:
    """Keep the values of widgets that are not drawn on this run (the ones in a closed tab)."""
    for key in keys:
        if key in st.session_state:
            st.session_state[key] = st.session_state[key]


_POPOVERS = "popover_generation"


def popover_key(name: str) -> str:
    """The widget key of a filter in a popover: another one after every ``renew_popovers``."""
    return f"{name}~{st.session_state.get(_POPOVERS, 0)}"


def panel_done() -> None:
    """The "Готово" button at the top of a popover: it closes the panel."""
    html(dpn.done_button())


def renew_popovers() -> None:
    """Call it whenever code clears a filter that lives in a popover (a reset, a removed chip).

    The browser does not mount a widget of a closed popover, so a value set by the script never
    reaches it and the old one comes back with the next click. Only a new widget starts clean.
    """
    st.session_state[_POPOVERS] = st.session_state.get(_POPOVERS, 0) + 1


def chart(figure: Any) -> None:
    """An Altair chart in the dashboard's look (the chart carries its own colours)."""
    st.altair_chart(figure, theme=None, width="stretch")


def card(title: str, note: str = "", *, boxed: bool = True) -> Any:
    """A block with a small heading, framed unless ``boxed`` is off (a figure that stands on the
    page by itself); use it as a context manager."""
    box = st.container(border=boxed)
    box.markdown(theme.card_title(title, note), unsafe_allow_html=True)
    return box


REPO_URL = "https://github.com/conlusive/Dataward"
FRESH_MINUTES = 36 * 60  # the SLO "data at most 36 h old": a dot that turns amber after it


def sidebar_footer() -> None:
    """How long ago the data was refreshed, at the foot of the menu on every page."""
    try:
        directory = dd.data_dir()
        exported = _json(
            str(directory), "last_update.json", _stamp(directory / "last_update.json")
        )["exported_at"]
    except (dd.DataError, KeyError):
        return  # the pages say "no data" themselves; the menu stays quiet
    minutes = dd.age_minutes(exported)
    st.sidebar.markdown(
        theme.sidefoot(dd.age_text(minutes), minutes < FRESH_MINUTES),
        unsafe_allow_html=True,
    )


def sidebar_label(text: str) -> None:
    """A small heading in the sidebar, above a group of filters."""
    st.sidebar.markdown(theme.side_label(text), unsafe_allow_html=True)


@st.cache_resource(show_spinner=False)
def question_bank() -> list[iv.Question]:
    """The interview questions (a file that does not change while the app runs)."""
    return iv.load_bank()


@st.cache_resource(show_spinner=False)
def resource_bank() -> dict[str, list[rs.Resource]]:
    """The curated learning resources."""
    return rs.load()


def pet_state(profile: pr.Profile, today: date | None = None) -> dict[str, Any]:
    """What the frog shows: stage, level, mood, experience, streak and the questions due."""
    today = today or date.today()
    counts = iv.counts(question_bank(), profile.practice, today)
    parts = pg.xp_breakdown(profile, counts)
    info = pg.level_info(sum(parts.values()))
    return {
        "counts": counts, "parts": parts, "level": info, "stage": pg.stage(info.level),
        "mood": pg.mood(profile, today), "streak": pg.streak(profile.activity, today),
        "today": pg.answers_on(profile, today),
    }  # fmt: skip


def avatar_card() -> None:
    """You, at the foot of the sidebar: the frog in a frame, a name, a level, what waits."""
    profile = _load()
    state = pet_state(profile)
    info, stage = state["level"], state["stage"]
    notes = [f"серія {state['streak']} дн."] if state["streak"] else []
    notes.append(f"сьогодні {state['today']}/{profile.goal}")
    due = state["counts"]["due"]
    with st.sidebar.container(key="dw_avatar"):
        st.markdown(
            theme.avatar(
                mascot.frog_svg(stage.key, state["mood"], label=stage.name),
                profile.name or "Гість",
                info.level,
                stage.name,
                info.ratio,
                notes,
            ),  # fmt: skip
            unsafe_allow_html=True,
        )
        with st.container(key="dw_avatar_open"):
            st.page_link("views/profile.py", label="Мій профіль")
        if due:
            st.page_link("views/practice.py", label=f"Повторити питань: {due} →")


def _resume_cookie() -> str | None:
    """The script that keeps the browser's copy of the resume up to date, or erases it."""
    loaded = RESUME_SKILLS in st.session_state
    if loaded and st.session_state.get("res_keep", True):
        ident = st.session_state.setdefault(RESUME_ID, memory.new_ident())
        kept = memory.Remembered(
            ident=ident,
            skills=tuple(st.session_state[RESUME_SKILLS]),
            levels=tuple(st.session_state.get("res_levels", [])),
            directions=tuple(st.session_state.get("res_dirs", [])),
            remote=bool(st.session_state.get("res_remote", False)),
            unnamed=bool(st.session_state.get("res_unknown", True)),
        )
        return memory.keep_script(memory.encode(kept), ident)
    if loaded or st.session_state.get(RESUME_FORGOTTEN):
        return memory.forget_script(st.session_state.get(RESUME_ID, ""))
    return None  # no resume in this visit: the browser is left alone


def scripts() -> None:
    """Install the shortcuts, page motion, phone drawer, tab icon and resume memory; unseen."""
    with st.container(key="dw_scripts"):
        st.html(dk.script(public=public_demo()), unsafe_allow_javascript=True)
        st.html(dm.script(), unsafe_allow_javascript=True)
        st.html(dmo.script(), unsafe_allow_javascript=True)
        st.html(dic.script(), unsafe_allow_javascript=True)
        st.html(dpn.script(), unsafe_allow_javascript=True)
        cookie = _resume_cookie()
        if cookie is not None:  # last: coming and going, it moves none of the others
            st.html(cookie, unsafe_allow_javascript=True)


def go_practice(skill: str) -> None:
    """A button callback: open the trainer on one skill."""
    st.session_state.update(iv_scope="Одна навичка", iv_skill=skill)
    st.switch_page("views/practice.py")


def session_profiles() -> bool:
    """A public demo (``DASHBOARD_PROFILE=session``): one server, many visitors, no shared file.

    A profile on disk belongs to one person on one machine. On a public host every visitor would
    read and change the same file, so there the profile lives in the visitor's session instead (it
    is gone when the tab is closed).
    """
    return os.environ.get("DASHBOARD_PROFILE") == "session"


def public_demo() -> bool:
    """The hosted public copy: it shows the market, not a person.

    Vacancies belong to other people and a profile belongs to you, so neither is served to a
    visitor: no catalog, no profile, no trainer, no avatar. Whoever runs the dashboard on their own
    machine gets all of it. (It is the same switch as ``session_profiles``.)
    """
    return session_profiles()


def _load() -> pr.Profile:
    """The current profile; always a copy, because the callers change it in place."""
    if session_profiles():
        return copy.deepcopy(st.session_state.get("_profile") or pr.Profile())
    return pr.load()


def _store(profile: pr.Profile) -> None:
    if session_profiles():
        st.session_state["_profile"] = copy.deepcopy(profile)
    else:
        pr.save(profile)


@st.cache_resource(show_spinner=False)
def _fresh(directory: str) -> bool:
    return sync.keep_fresh(Path(directory)) is not None


def keep_data_fresh() -> None:
    """On a host with ``DASHBOARD_DATA_URL``: re-fetch the export in the background (once)."""
    _fresh(str(dd.data_dir()))


def no_catalog(subject: str) -> None:
    """Say, in place of ``subject``, that this export has no vacancy catalog.

    On the public site it only means the nightly export has not carried the catalog yet (a visitor
    can do nothing about it); whoever runs the dashboard locally is told how to build it.
    """
    if public_demo():
        st.info(
            f"{subject} У цьому оновленні даних каталогу ще немає: він з'явиться після наступного "
            "нічного оновлення. Аналітика (ринок, навички, зарплати) працює вже зараз."
        )
    else:
        st.info(
            f"{subject} У цьому експорті каталогу немає. Збудуйте його: "
            "`make pipeline` (або `make dbt-build` і `make export` для вже наявної бази)."
        )


DAILY_NOTE = (  # one explanation for the "vacancies by day" card on the home and the market page
    "Скільки вакансій було кожного дня за обраний період. Кожен промінь — один день, дні йдуть "
    "за годинниковою стрілкою, найновіший — зліва біля верху; чим довший промінь, тим більше. "
    "Наведіть на промінь (на телефоні торкніться), щоб побачити день у центрі. Кольори — з яких "
    "частин складається число: оберіть над кільцем, що рахувати (відкриті, нові чи закриті), "
    "за чим ділити (джерело, рівень чи напрямок) і скільки днів показати. Фільтри джерела, рівня "
    "й напрямку звужують, які вакансії рахувати. Поруч — поділ за останній день."
)
DAILY_NOTE_LINES = (  # the same card on the home page, which draws lines first
    "Скільки вакансій було кожного дня за обраний період. Кожна лінія — одна частина числа "
    "(наприклад, джерело); наведіть на графік (на телефоні торкніться), щоб побачити числа за "
    "день. Над графіком оберіть, що рахувати (відкриті, нові чи закриті), за чим ділити "
    "(джерело, рівень чи напрямок) і скільки днів показати. Фільтри джерела, рівня й напрямку "
    "звужують, які вакансії рахувати. «Кільце» показує те саме променями: один промінь — один день."
)
LEVEL_NAMES = {dd.NO_LEVEL: "не вказано"}  # how the market filters show a level


def market_filters(
    market: pd.DataFrame,
    keys: tuple[str, str, str],
    places: Sequence[Any],
    group_key: str | None = None,
) -> list[tuple[str, list[str]]]:
    """The source, level and direction filters of the market, each drawn in its own place.

    With ``group_key`` and an export that knows the groups, the direction place holds two
    filters: the direction (its group, "DevOps та інфраструктура") and, narrowed by it, the
    sub-direction ("SysAdmin"). Returns (name, chosen values) for the source, the level, the
    direction and the sub-direction; nothing chosen means everything.
    """
    source_key, level_key, category_key = keys
    with places[0]:
        html('<div class="dw-fl">Джерело</div>')
        sources = st.pills(
            "Джерело", dd.alphabetical(market["source"].unique()), selection_mode="multi",
            key=source_key, label_visibility="collapsed",
        )  # fmt: skip
    with places[1]:
        html('<div class="dw-fl">Рівень</div>')
        levels = st.pills(
            "Рівень", dd.ordered(market["seniority"].tolist(), dd.LEVEL_ORDER),
            selection_mode="multi", key=level_key, label_visibility="collapsed",
            format_func=lambda name: LEVEL_NAMES.get(name, name),
        )  # fmt: skip
    with places[2]:
        grouped = group_key is not None and dd.has_groups(market)
        groups: list[str] = []
        if grouped:
            html('<div class="dw-fl">Напрямок</div>')
            groups = st.multiselect(
                "Напрямок", dd.group_options(market), key=group_key,
                placeholder="Усі напрямки", label_visibility="collapsed", select_all=False,
            )  # fmt: skip
        offered = dd.sub_options(market, groups)
        if grouped:  # another group was chosen: a sub-direction of the old one no longer applies
            st.session_state[category_key] = [
                name for name in st.session_state.get(category_key, []) if name in offered
            ]
        name = "Піднапрямок" if grouped else "Напрямок"
        html(f'<div class="dw-fl">{name}</div>')
        categories = st.multiselect(
            name, offered, key=category_key,
            placeholder="Усі піднапрямки" if grouped else "Усі напрямки",
            label_visibility="collapsed", select_all=False,
        )  # fmt: skip
    return [
        ("Джерело", list(sources)), ("Рівень", list(levels)),
        ("Напрямок", groups), (name, categories),
    ]  # fmt: skip


def filter_tags(chosen: list[tuple[str, list[str]]]) -> list[tuple[str, str]]:
    """The filters that are set, as the (name, text) pairs of ``theme.active_filters``."""
    return [
        (name, dd.short_list([LEVEL_NAMES.get(value, value) for value in values]))
        for name, values in chosen
        if values
    ]


def ring_period(key: str) -> int:
    """The choice of how many days the days of the market show; a month until another is chosen."""
    st.session_state.setdefault(key, list(dd.RING_PERIODS)[-1])
    chosen = st.segmented_control("Період", list(dd.RING_PERIODS), key=key, required=True)
    return dd.RING_PERIODS[str(chosen)]


DAILY_VIEWS = ("Лінії", "Кільце")


def daily_view(key: str) -> str:
    """The choice of how the days are drawn: lines (the clearest) or a ring of dots."""
    st.session_state.setdefault(key, DAILY_VIEWS[0])
    return str(st.segmented_control("Вигляд", list(DAILY_VIEWS), key=key, required=True))


def daily_controls(prefix: str, market: pd.DataFrame) -> tuple[str, str, int, str, Any]:
    """The choices over "vacancies by day", in two rows that line up: what to count and how to
    split it; then the period and the way to draw it. The last item is a free cell at the end of
    the second row, for the page's own control (the home page's filters)."""
    first, second, _ = st.columns([3, 3, 2])
    metric = first.selectbox("Що рахувати", list(dd.METRICS), key=f"{prefix}_metric")
    split = second.selectbox("Ділити за", list(dd.breakdowns(market)), key=f"{prefix}_split")
    period, drawn, extra = st.columns([3, 3, 2], vertical_alignment="bottom")
    with period:
        days = ring_period(f"{prefix}_period")
    with drawn:
        view = daily_view(f"{prefix}_view")
    return str(metric), str(split), days, view, extra


def draw_daily(view: str, market: pd.DataFrame, metric: str, split: str, dates: list[Any]) -> None:
    """The days of the market in the way chosen: lines or a ring of dots."""
    (daily_lines if view == DAILY_VIEWS[0] else daily_ring)(market, metric, split, dates)


def _daily_wide(
    market: pd.DataFrame, metric: str, split: str, dates: list[Any]
) -> tuple[pd.DataFrame, list[str]] | None:
    """One metric on each of ``dates``, a column per part of ``split`` (a date with nothing stays
    as a zero), and the parts in the order of their size; None, said aloud, when nothing is left."""
    within = market[market["date"].isin(dates)]
    if within.empty:
        st.info("За вибраними фільтрами вакансій немає.")
        return None
    daily, order = dd.daily_breakdown(
        within, dd.METRICS[metric], dd.breakdowns(within).get(split, "category")
    )
    wide = daily.pivot_table(index="date", columns="series", values="value", fill_value=0)
    return wide.reindex(dates, fill_value=0), order


def daily_lines(market: pd.DataFrame, metric: str, split: str, dates: list[Any]) -> None:
    """One metric of the market on each of ``dates`` as a line per part of ``split``."""
    drawn = _daily_wide(market, metric, split, dates)
    if drawn is None:
        return
    wide, order = drawn
    chart(charts.lines(wide[[name for name in order if name in wide]], height=320))


def daily_ring(market: pd.DataFrame, metric: str, split: str, dates: list[Any]) -> None:
    """One metric of the market on each of ``dates`` as a ring of dots, split by ``split``.

    A date with nothing in ``market`` (the filters left nothing that day) stays as a zero.
    """
    drawn = _daily_wide(market, metric, split, dates)
    if drawn is None:
        return
    wide, order = drawn
    names, colours = charts.series_domain(order, keep_order=True)
    parts = [
        (name, colour, wide[name].tolist() if name in wide else [0.0] * len(dates))
        for name, colour in zip(names, colours, strict=True)
    ]
    # a week or two get thicker spokes and no empty places; a month keeps thin ones
    lanes = 3 if len(dates) <= 7 else 2 if len(dates) <= 14 else 1
    html(
        dots.days_ring(
            [f"{day:%d.%m}" for day in dates],
            parts,
            lanes=lanes,
            slots=min(len(dates), 14),
            caption=metric.lower(),
            unit="вакансій",
        )
    )


def explain(text: str, label: str = "Як читати") -> None:
    """An explanation as a small label with a "?" that shows ``text`` when pointed at."""
    st.markdown(
        f'<div class="dw-tipline">{escape(label)}{theme.tip(text)}</div>', unsafe_allow_html=True
    )


def listing_note() -> None:
    """Where the vacancies come from and whose they are, as a tip under a vacancy list's heading."""
    explain(
        "Оголошення зібрані з відкритих сторінок DOU і Djinni й належать їхнім авторам: тут лише "
        "назва, компанія, рівень, зарплата, навички й дати, а кнопка «Відкрити оголошення» веде "
        "на оригінал.",
        "Джерело оголошень",
    )


def owner_profile() -> pr.Profile | None:
    """Your profile, or None on the public site, which has nobody's profile to match or save to."""
    return None if public_demo() else _load()


def demo_notice() -> None:
    """On a public demo: say where the profile lives, on the pages that keep one."""
    if session_profiles():
        st.caption(
            "Демо-версія: профіль живе лише в цій вкладці й зникне, коли ви її закриєте. "
            "Повну версію з постійним профілем можна запустити в себе (див. README)."
        )


def profile() -> pr.Profile:
    """The saved profile (an empty one on a fresh machine)."""
    return _load()


UNDO_SECONDS = 180  # how long a done action can be taken back
UNDO_LIMIT = 20


def persist(profile: pr.Profile, what: str | None = None) -> bool:
    """Write the profile; a failure is a message on the page, not a stack trace.

    With ``what`` (a short phrase: "Збережено вакансію") the state before the write is kept, so the
    action can be taken back with ``undo``. Routine writes, like a trainer answer, pass nothing.
    """
    before = _load() if what else None  # the stored copy is still as it was before this action
    try:
        _store(profile)
    except OSError as error:
        st.error(f"Не вдалося зберегти профіль у {pr.default_path()}: {error}")
        return False
    if what and before is not None and before != profile:
        stack = st.session_state.setdefault("_undo", [])
        stack.append((what, before, time.time()))
        del stack[:-UNDO_LIMIT]
    return True


def _undoable() -> list[tuple[str, pr.Profile, float]]:
    """The actions that can still be taken back, the newest last; old ones are forgotten."""
    stack: list[tuple[str, pr.Profile, float]] = st.session_state.get("_undo", [])
    stack[:] = [item for item in stack if time.time() - item[2] < UNDO_SECONDS]
    return stack


def undo() -> None:
    """A button callback: put the profile back as it was before the last action."""
    stack = _undoable()
    if not stack:
        return
    what, before, stamp = stack.pop()
    try:
        _store(before)
    except OSError as error:
        stack.append((what, before, stamp))
        st.error(f"Не вдалося скасувати: {error}")
        return
    st.toast(f"Скасовано: {what[:1].lower()}{what[1:]}", icon=":material/undo:")


def undo_bar() -> None:
    """A slim bar above the page while there is something to take back (also `z`)."""
    stack = _undoable()
    if not stack:
        return
    with st.container(key="dw_undo"):
        text, button = st.columns([7, 2], vertical_alignment="center")
        extra = f" (ще {len(stack) - 1} до цього)" if len(stack) > 1 else ""
        text.markdown(
            f'<div class="dw-undo">↶ {escape(stack[-1][0])}{extra}</div>', unsafe_allow_html=True
        )
        button.button(
            "Скасувати", key="dw_undo_btn", on_click=undo, icon=":material/undo:", width="stretch"
        )


def flash(message: str) -> None:
    """A message for the next run of the page (a button reruns it, so say it afterwards)."""
    st.session_state["_flash"] = message


def show_flash() -> None:
    message = st.session_state.pop("_flash", None)
    if message:
        st.success(message)


def _save_vacancy(row: Any) -> None:
    """A button callback: keep the vacancy in the profile."""
    current = _load()
    added = pr.save_vacancy(
        current, str(row["vacancy_id"]), title=str(row["title"]), company=str(row["company"]),
        url=str(row["url"]), today=date.today(),
    )  # fmt: skip
    if added and persist(current, "Збережено вакансію"):
        st.toast("Вакансію збережено в профілі.", icon=":material/bookmark_added:")


def _has(value: Any) -> bool:
    return bool(pd.notna(value))


RESUME_SKILLS = "resume_skills"  # the skill names read from the visitor's resume
RESUME_FORGOTTEN = "_resume_forgotten"  # removed by the visitor: the browser must forget it too
RESUME_ID = "_resume_ident"  # the mark of the remembered resume, shared by the tabs that hold it
OF_RESUME, OF_PROFILE = "резюме", "профілем"  # "збіг із вашим …"
FIT_TONES = {pr.FITS: "ok", pr.FITS_PARTLY: "warn", pr.FITS_WEAKLY: "neutral"}
FIT_ICONS = {
    pr.FITS: ":material/verified:",
    pr.FITS_PARTLY: ":material/contrast:",
    pr.FITS_WEAKLY: ":material/radio_button_unchecked:",
}


def _cookie(name: str) -> str | None:
    """A cookie the browser sent when the tab was opened."""
    value = st.context.cookies.get(name)
    return value if isinstance(value, str) else None


def recall_resume() -> None:
    """Once a visit: put back the resume the browser remembers, so a reload does not lose it."""
    if st.session_state.get("_resume_recalled"):
        return
    st.session_state["_resume_recalled"] = True
    raw = _cookie(memory.COOKIE)
    if raw is None or RESUME_SKILLS in st.session_state:
        return
    kept = memory.decode(raw, dr.known_skills())
    if kept is None:
        return
    st.session_state.update(
        {
            RESUME_SKILLS: list(kept.skills),
            "res_levels": list(kept.levels),
            "res_dirs": list(kept.directions),
            "res_remote": kept.remote,
            "res_unknown": kept.unnamed,
        }
    )
    if kept.ident:
        st.session_state[RESUME_ID] = kept.ident


@dataclass(frozen=True)
class Mine:
    """The skills vacancies are compared with, and where they come from."""

    skills: frozenset[str]
    whose: str


def matching(profile: pr.Profile | None, use_resume: bool = True) -> Mine | None:
    """What to compare vacancies with: an uploaded resume first, else the profile's skills."""
    resume = st.session_state.get(RESUME_SKILLS) if use_resume else None
    if resume:
        return Mine(frozenset(resume), OF_RESUME)
    known = profile.known() if profile is not None else set()
    return Mine(frozenset(known), OF_PROFILE) if known else None


def visitor() -> str:
    """The open tab, to count what it asks of the server; empty outside a running app."""
    context = get_script_run_ctx()
    return context.session_id if context is not None else ""


def forget_upload(file: UploadedFile) -> None:
    """Drop an uploaded file from the server's memory now, not when the tab is closed."""
    context = get_script_run_ctx()
    if context is None:
        return
    manager = context.uploaded_file_mgr
    if isinstance(manager, MemoryUploadedFileManager):  # the one every Streamlit server runs
        manager.remove_file(context.session_id, file.file_id)


def _fit(row: Any, mine: Mine) -> str:
    score, have, missing = pr.match(
        list(row["skills"]), list(row["skills_required"]), set(mine.skills)
    )
    if score is None:
        return (
            '<div class="dw-muted">Навичок в оголошенні не названо, тому збіг не порахувати.</div>'
        )
    words = pr.verdict(score, len(have))
    return theme.fit_card(score, words.capitalize(), mine.whose, FIT_TONES[words], have, missing)


def vacancy_card(
    row: Any,
    *,
    profile: pr.Profile | None = None,
    mine: Mine | None = None,
    use_resume: bool = True,
) -> None:
    """One vacancy in full: title, facts, skills (required ones marked) and the links out.

    It says how well the vacancy fits ``mine`` (by default the uploaded resume, unless
    ``use_resume`` is off, or else the profile's skills); with a ``profile`` it also offers to
    save the vacancy.
    """
    # a missing link arrives as NaN, which is truthy: test it explicitly
    other = str(row["url_other"]) if _has(row["url_other"]) and row["url_other"] else ""
    rows = [
        ("Компанія", row["company"]),
        ("Напрямок", row["category"]),
        ("Рівень", "" if row["seniority"] == dd.NO_LEVEL else row["seniority"]),
        ("Зарплата", dd.salary_label(row["salary_usd_min"], row["salary_usd_max"]) + " / міс"
         if dd.salary_label(row["salary_usd_min"], row["salary_usd_max"]) else ""),
        ("Де", dd.where_label(row["locations"], row["remote"])),
        ("Досвід", f"від {row['experience_years']:g} р." if _has(row["experience_years"]) else ""),
        ("Англійська", str(row["english_level"]) if pd.notna(row["english_level"]) else ""),
        ("З'явилась", f"{row['first_listed_on']:%d.%m.%Y}"),
        ("Остання зустріч", f"{row['last_seen_on']:%d.%m.%Y}" if _has(row["last_seen_on"]) else ""),
        ("Стан", "відкрита" if row["is_open"] else "закрита"),
        ("Джерело", str(row["source"]) + (" + ще одне оголошення" if other else "")),
    ]  # fmt: skip
    st.markdown(f'<div class="dw-lead">{escape(str(row["title"]))}</div>', unsafe_allow_html=True)
    mine = mine or matching(profile, use_resume)
    if mine is not None:
        st.markdown(_fit(row, mine), unsafe_allow_html=True)
    st.markdown(theme.facts(rows), unsafe_allow_html=True)
    if len(row["skills"]):
        st.markdown(
            '<div class="dw-muted">Навички (помаранчеві — названо вимогою)</div>'
            + theme.chips(list(row["skills"]), list(row["skills_required"])),
            unsafe_allow_html=True,
        )
    st.link_button("Відкрити оголошення ↗", row["url"])
    if other:
        st.link_button("Те саме оголошення на іншому сайті ↗", other)
    if profile is None:
        return
    saved = str(row["vacancy_id"]) in profile.saved
    st.button(
        "✓ У профілі" if saved else "★ Зберегти у профіль",
        key=f"save_{row['vacancy_id']}", disabled=saved, on_click=_save_vacancy, args=(row,),
    )  # fmt: skip


# ---- a list of vacancies you can act on ---------------------------------------------------------
def _turn(key: str, step: int) -> None:
    """A pager button: one page forward or back (the page is clamped when it is drawn)."""
    st.session_state[f"{key}_page"] = st.session_state.get(f"{key}_page", 0) + step


def _save_picked(key: str) -> None:
    """A button callback: keep every selected vacancy of the list ``key`` in the profile."""
    rows = st.session_state.get(f"{key}_picked", [])
    current = _load()
    added = pr.save_vacancies(current, rows, date.today())
    if added and persist(current, f"Збережено вакансій: {added}"):
        st.toast(f"Збережено вакансій: {added}", icon=":material/bookmark_added:")
    elif not added:
        st.toast("Усі вибрані вакансії вже в профілі.")


def analysis_block(row: Any, analysis: dict[str, Any], mine: set[str]) -> None:
    """One vacancy next to the market: its skills by how common they are, pay, age, rivals."""
    items = [{**item, "mine": item["skill"] in mine} for item in analysis["skills"]]
    st.markdown(
        theme.card_title("Аналіз проти ринку", "частка вакансій ринку, що просять навичку; "
                         "помаранчевим обов'язкові, ✓ у вас є"),
        unsafe_allow_html=True,
    )  # fmt: skip
    if items:
        st.markdown(theme.skill_rows(items), unsafe_allow_html=True)
    salary = analysis["salary"]
    lines = []
    if salary["mid"] is not None and salary["peer_median"]:
        delta = salary["mid"] / salary["peer_median"] - 1
        lines.append(
            f"Зарплата вакансії {dd.fmt_int(salary['mid'])} $ — {abs(delta):.0%} "
            f"{'вище' if delta >= 0 else 'нижче'} за медіану напрямку "
            f"({dd.fmt_int(salary['peer_median'])} $, вакансій із вилкою: {salary['peers']})."
        )
    elif salary["mid"] is not None:
        lines.append(f"Зарплата вакансії {dd.fmt_int(salary['mid'])} $; порівняти з напрямком "
                     "нічим: замало вакансій із вилкою.")  # fmt: skip
    else:
        lines.append("Зарплату не вказано: порівнювати нічого.")
    if analysis["days_listed"] is not None:
        lines.append(
            f"На сайті {analysis['days_listed']} дн.; схожих відкритих: {analysis['similar']}."
        )
    for line in lines:
        st.caption(line)


def _open(key: str, vacancy_id: str) -> None:
    """A row button: show this vacancy on the right."""
    st.session_state[f"{key}_shown"] = vacancy_id


def _close(key: str) -> None:
    """The "back to the list" button of the card on a phone: forget the tapped vacancy."""
    st.session_state.pop(f"{key}_shown", None)


def plain(text: object) -> str:
    """Text for a button label, which is markdown: a title with `*`, `_` or `$` stays as typed."""
    return re.sub(r"([\\`*_\[\]$~<>])", r"\\\1", str(text))


def _row_label(row: Any, score: float | None) -> str:
    """Up to three short lines on a row: the title, the company and level, then pay and fit.

    Each kind of fact has its own line (and the theme its own colour), so a row reads at a glance
    instead of being one long string that wraps.
    """
    level = "" if row["seniority"] == dd.NO_LEVEL else str(row["seniority"])
    company = str(row["company"]) if _has(row["company"]) else ""
    pay = dd.salary_label(row["salary_usd_min"], row["salary_usd_max"])
    fit = ""
    if score is not None:  # how many of how many: 100% of one skill is not 100% of ten
        fit = f"збіг {score:.0%} ({len(row['have'])} з {len(row['skills'])})"
        fit = f"{FIT_ICONS[pr.verdict(score, len(row['have']))]} *{fit}*"
    who = " · ".join(plain(x) for x in (company, level) if x)
    # the pay sits in a code span: the theme colours it, and nothing in it needs escaping
    numbers = " · ".join(x for x in (f"`{pay}`" if pay else "", fit) if x)
    return "\n".join(x for x in (f"**{plain(row['title'])}**", who, numbers) if x)


def _remember_order(key: str) -> None:
    """The sort was picked by hand: keep it while it makes sense for the selection."""
    st.session_state[f"_{key}_order"] = st.session_state[f"{key}_sort"]


def vacancy_list(
    frame: pd.DataFrame,
    *,
    key: str,
    profile: pr.Profile | None,
    catalog: pd.DataFrame,
    shares: dict[str, float],
    order: str = dd.NEWEST,
    use_resume: bool = True,
    in_url: bool = False,
) -> None:
    """Vacancies as a list with the chosen one already open beside it (no clicking into a table).

    Rows on the left, 15 to a page; the vacancy on the right with its facts, skills, links, the
    comparison with the market and a save button. The first one is open at once; a click on a row
    opens another. It is a fragment, so a click redraws only the list and the card. Until a sort
    is picked by hand, a search is ordered by relevance and any other selection by ``order``.
    """
    if frame.empty:
        st.info("За цими умовами вакансій немає.")
        return
    me = matching(profile, use_resume)
    mine = set(me.skills) if me else set()
    if mine:
        frame = pr.with_match(frame, mine)
    options = dd.sort_options(frame)

    @st.fragment
    def view() -> None:
        with st.container(key=f"{key}_bar"):  # on a phone: the sort on one row, the pager below
            sorting, back, where, forward = st.columns([8, 1, 3, 1], vertical_alignment="bottom")
            picked = st.session_state.get(f"_{key}_order")
            automatic = dd.RELEVANCE if dd.RELEVANCE in options else order
            wanted = picked if picked in options else automatic
            st.session_state[f"{key}_sort"] = wanted if wanted in options else dd.NEWEST
            sort = sorting.selectbox(
                "Сортування", options, key=f"{key}_sort", on_change=_remember_order, args=(key,)
            )
        ordered = dd.sort_catalog(frame, sort).reset_index(drop=True)
        signature = (sort, len(ordered), str(ordered.iloc[0]["vacancy_id"]))
        if st.session_state.get(f"{key}_sig") != signature:  # other filters or order: page one
            st.session_state[f"{key}_sig"] = signature
            st.session_state[f"{key}_page"] = 0
            st.session_state.pop(f"{key}_shown", None)
        pending = st.session_state.pop(f"_{key}_pending", None)
        if pending:  # the page and vacancy of a reloaded address, once the list is built
            st.session_state[f"{key}_page"] = pending.get("page", 0)
            if "shown" in pending:
                st.session_state[f"{key}_shown"] = pending["shown"]
        page, first, last = dd.page_of(
            len(ordered), st.session_state.get(f"{key}_page", 0), dd.PAGE_SIZE
        )
        st.session_state[f"{key}_page"] = page
        pages = max(1, -(-len(ordered) // dd.PAGE_SIZE))
        back.button(
            ":material/chevron_left:", key=f"{key}_back", on_click=_turn, args=(key, -1),
            disabled=page == 0, width="content", help="Попередня сторінка",
        )  # fmt: skip
        where.markdown(
            f'<div class="dw-pager">{first + 1}–{last} з {dd.fmt_int(len(ordered))}</div>',
            unsafe_allow_html=True,
        )
        forward.button(
            ":material/chevron_right:", key=f"{key}_next", on_click=_turn, args=(key, 1),
            disabled=page >= pages - 1, width="content", help="Наступна сторінка",
        )  # fmt: skip
        shown = ordered.iloc[first:last].reset_index(drop=True)
        ids = shown["vacancy_id"].astype(str).tolist()
        opened = st.session_state.get(f"{key}_shown")
        if opened not in ids:  # nothing chosen yet, or it is on another page: open the first
            opened = ids[0]
        listing, detail = st.columns([5, 6], gap="medium")
        with listing, st.container(key=f"{key}_rows"):
            for vacancy_id, (_, row) in zip(ids, shown.iterrows(), strict=True):
                score = row["match"] if mine and _has(row["match"]) else None
                st.button(
                    _row_label(row, score), key=f"{key}_row_{vacancy_id}",
                    type="primary" if vacancy_id == opened else "secondary",
                    on_click=_open, args=(key, vacancy_id), width="stretch",
                )  # fmt: skip
        # a tapped row changes the key of the "back" button, and only of it: on a phone the
        # stylesheet then lays the card over the whole screen (below the list it would be a page
        # away). The card itself keeps its key, so a click does not mount it anew
        tapped = f"{key}_shown" in st.session_state
        with detail, st.container(border=True, key=f"{key}_detail"):
            st.button(
                "← До списку",
                key=f"{key}_close{'_open' if tapped else ''}",
                on_click=_close,
                args=(key,),
                width="stretch",
            )  # fmt: skip  (shown on a phone only)
            row = shown.iloc[ids.index(opened)]
            vacancy_card(row, profile=profile, use_resume=use_resume)
            analysis_block(row, dd.vacancy_analysis(row, catalog, shares), mine)
        if in_url:  # a click in the list reruns only this part: the address follows it here
            catalog_to_url(key)
        st.session_state[f"{key}_picked"] = [
            {
                "id": str(r["vacancy_id"]), "title": str(r["title"]),
                "company": str(r["company"]), "url": str(r["url"]),
            }
            for _, r in shown.iterrows()
        ]  # fmt: skip
        save, csv = st.columns([1, 1])
        if profile is not None:  # the public site has no profile to save into
            save.button(
                f"★ Зберегти всі на сторінці ({len(shown)})", key=f"{key}_save",
                on_click=_save_picked, args=(key,),
            )  # fmt: skip
        csv.download_button(
            "Завантажити CSV (усе)", lambda: dd.catalog_csv(ordered),  # built on click
            file_name=f"dataward_{key}.csv", mime="text/csv", key=f"{key}_csv",
        )  # fmt: skip

    view()
