from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pandas as pd
import streamlit as st

from jobmarket import dashboard_charts as charts
from jobmarket import dashboard_data as dd
from jobmarket import dashboard_profile as pr
from jobmarket import dashboard_search as search
from jobmarket import dashboard_theme as theme
from jobmarket import dashboard_ui as ui

catalog = ui.catalog()
if catalog is None:
    ui.header(
        "Вакансії · каталог",
        "Список вакансій з фільтрами за напрямком, рівнем, навичками й зарплатою.",
    )
    ui.no_catalog("Тут був би список вакансій з фільтрами.")
    st.stop()

SINCE = {"будь-коли": 0, "за 1 день": 1, "за 3 дні": 3, "за 7 днів": 7, "за 30 днів": 30}
EXPERIENCE = {"будь-який": None, "до 1 року": 1, "до 2 років": 2, "до 3 років": 3,
              "до 5 років": 5}  # fmt: skip
RESUME_MODES = {
    ui.CAT_OFF: ":material/visibility_off:",
    ui.CAT_SHOW: ":material/percent:",
    ui.CAT_ONLY: ":material/verified:",
}
DEFAULTS = ui.CATALOG_FILTERS
SUGGESTIONS = 4  # filters offered for removal when nothing is found
SEARCH_HELP = (
    "Кожне слово має бути в назві, навичках, компанії, напрямку чи місті. Достатньо початку "
    "слова; «пайтон», «тестувальник», «js» теж зрозумілі. «-слово» прибирає вакансії з ним."
)


def unset(name: str) -> Any:
    value = DEFAULTS[name]
    return list(value) if isinstance(value, list) else value


ui.restore_catalog_from_url()  # a reload or a shared link opens the same search
for key in DEFAULTS:
    st.session_state.setdefault(key, unset(key))
for key, allowed in (
    ("cat_since", SINCE), ("cat_experience", EXPERIENCE), ("cat_skill_mode", ("усі", "будь-яка")),
):  # fmt: skip
    if st.session_state[key] not in allowed:  # an address edited by hand
        st.session_state[key] = unset(key)


def clear(*names: str) -> None:
    """A button callback: put these filters back to their unset values."""
    for name in names:
        st.session_state[name] = unset(name)
    ui.renew_popovers()


def switch_off_open() -> None:
    st.session_state["cat_open"] = False  # unset for this one means "closed ones too"
    ui.renew_popovers()


def remember(name: str, key: str) -> None:
    st.session_state[name] = st.session_state[key]


def in_popover(name: str) -> dict[str, Any]:
    """The arguments of a popover widget whose value is kept under ``name``."""
    key = ui.popover_key(name)
    st.session_state[key] = st.session_state[name]
    return {"key": key, "on_change": remember, "args": (name, key)}


grouped = dd.has_groups(catalog)  # an export from before the groups has one filter for directions
options = {
    "cat_groups": dd.group_options(catalog) if grouped else [],
    "cat_dirs": dd.catalog_options(catalog, "category"),
    "cat_levels": dd.catalog_options(catalog, "seniority"),
    "cat_sources": dd.catalog_options(catalog, "source"),
    "cat_skills": dd.skill_options(catalog),
    "cat_cities": dd.city_options(catalog),
}
resume: list[str] = st.session_state.get(ui.RESUME_SKILLS) or []
if st.session_state["cat_resume"] not in RESUME_MODES:  # a click on the chosen one unsets it
    st.session_state["cat_resume"] = unset("cat_resume")
top_salary = int(catalog["salary_top"].max()) if catalog["salary_top"].notna().any() else 0
# the data is refreshed under an open tab: drop what the new catalog no longer offers
for key, offered in options.items():
    st.session_state[key] = [value for value in st.session_state[key] if value in offered]
if grouped:  # the sub-directions offered are those of the chosen groups
    options["cat_dirs"] = dd.sub_options(catalog, st.session_state["cat_groups"])
    st.session_state["cat_dirs"] = [
        value for value in st.session_state["cat_dirs"] if value in options["cat_dirs"]
    ]
st.session_state["cat_min_salary"] = min(st.session_state["cat_min_salary"], top_salary)

category_counts = catalog["category"].value_counts()
group_counts = catalog[dd.GROUP].value_counts() if grouped else category_counts
city_counts = dd.city_counts(catalog)
level_names = {dd.NO_LEVEL: "не вказано"}

head = st.container()  # the header goes here once the number of results is known

ADVANCED = ("cat_skill_mode", "cat_open", "cat_salary_only", "cat_min_salary", "cat_remote",
            "cat_since", "cat_cities", "cat_experience")  # fmt: skip
changed = sum(st.session_state[k] != DEFAULTS[k] for k in ADVANCED)


def label(text: str) -> None:
    ui.html(f'<div class="dw-fl">{text}</div>')  # one height for every label: the rows line up


with st.container(key="cat_filters"):
    if grouped:
        first, second, subs_col, third, more_col = st.columns([3, 3, 3, 3, 3])
    else:
        first, second, third, more_col = st.columns([4, 3, 3, 2])
        subs_col = second
    with first:
        label(f"Пошук{theme.tip(SEARCH_HELP)}")
        st.text_input(
            "Пошук", key="cat_q", placeholder="Посада, компанія",
            max_chars=search.MAX_QUERY,
            label_visibility="collapsed", icon=":material/search:",
        )  # fmt: skip
    if grouped:
        with second:
            label("Напрямок")
            st.multiselect(
                "Напрямок", options["cat_groups"], key="cat_groups",
                placeholder="Усі напрямки", label_visibility="collapsed", select_all=False,
                format_func=lambda name: f"{name} ({group_counts.get(name, 0)})",
            )  # fmt: skip
    with subs_col:
        label("Піднапрямок" if grouped else "Напрямок")
        st.multiselect(
            "Піднапрямок" if grouped else "Напрямок", options["cat_dirs"], key="cat_dirs",
            placeholder="Усі піднапрямки" if grouped else "Усі напрямки",
            label_visibility="collapsed", select_all=False,
            format_func=lambda name: f"{name} ({category_counts.get(name, 0)})",
        )  # fmt: skip
    with third:
        label("Навички")
        st.multiselect(
            "Навички", options["cat_skills"], key="cat_skills", placeholder="Будь-які навички",
            label_visibility="collapsed", select_all=False,
        )  # fmt: skip
    with more_col:
        label("Додатково")
        popover = st.popover(
            f"Ще фільтри{f' · {changed}' if changed else ''}",
            icon=":material/tune:",
            width="stretch",
        )
    levels_col, sources_col, reset_col = st.columns([7, 3, 2])
    with levels_col:
        label("Рівень")
        st.pills(
            "Рівень", options["cat_levels"], selection_mode="multi",
            key="cat_levels", label_visibility="collapsed",
            format_func=lambda name: level_names.get(name, name),
        )  # fmt: skip
    with sources_col:
        label("Джерело")
        st.pills(
            "Джерело", options["cat_sources"], selection_mode="multi",
            key="cat_sources", label_visibility="collapsed",
        )  # fmt: skip
    with reset_col:
        label("&nbsp;")
        st.button(
            "Скинути", on_click=clear, args=tuple(DEFAULTS), icon=":material/restart_alt:",
            width="stretch",
        )  # fmt: skip
    if resume:
        label("Моє резюме")
        st.segmented_control(
            "Моє резюме", list(RESUME_MODES), key="cat_resume", label_visibility="collapsed",
            format_func=lambda mode: f"{RESUME_MODES[mode]} {mode}",
        )  # fmt: skip
    with popover:
        ui.panel_done()
        st.multiselect(
            "Місто", options["cat_cities"], placeholder="Будь-яке", select_all=False,
            **in_popover("cat_cities"),
            format_func=lambda name: f"{name} ({city_counts.get(name, 0)})",
        )  # fmt: skip
        st.selectbox(
            "Досвід, якого просять", list(EXPERIENCE), **in_popover("cat_experience"),
            help="Коли обрано межу, вакансії без названого досвіду не показуються.",
        )  # fmt: skip
        st.radio(
            "Потрібні навички", ["усі", "будь-яка"], horizontal=True,
            **in_popover("cat_skill_mode"),
        )  # fmt: skip
        st.toggle("Лише відкриті", **in_popover("cat_open"))
        st.toggle("Лише з вилкою", **in_popover("cat_salary_only"))
        st.toggle("Лише віддалено", **in_popover("cat_remote"))
        if top_salary > 0:
            st.slider(
                "Зарплата від, USD/міс", 0, top_salary, step=100,
                **in_popover("cat_min_salary"),
            )  # fmt: skip
        st.selectbox("З'явилась", list(SINCE), **in_popover("cat_since"))

latest = catalog["first_listed_on"].max()


def select(values: dict[str, Any]) -> pd.DataFrame:
    """The vacancies that pass the filters as ``values`` (the keys of ``DEFAULTS``) set them."""
    days = SINCE[values["cat_since"]]
    found = dd.filter_catalog(
        catalog,
        query=values["cat_q"],
        categories=values["cat_dirs"],
        groups=values["cat_groups"],
        levels=values["cat_levels"],
        sources=values["cat_sources"],
        skills=values["cat_skills"],
        all_skills=values["cat_skill_mode"] == "усі",
        only_open=values["cat_open"],
        with_salary=values["cat_salary_only"],
        min_salary=values["cat_min_salary"],
        remote_only=values["cat_remote"],
        listed_since=latest - timedelta(days=days - 1) if days else None,
        cities=values["cat_cities"],
        max_experience=EXPERIENCE[values["cat_experience"]],
    )
    if resume and values["cat_resume"] == ui.CAT_ONLY:
        return pr.fitting(pr.with_match(found, set(resume)))
    return found


now: dict[str, Any] = {name: st.session_state[name] for name in DEFAULTS}
query = now["cat_q"].strip()
result = select(now)
corrections: list[tuple[str, str]] = []
better = query
if result.empty and query:  # nothing as typed: a typo or the wrong keyboard layout?
    better, corrections = search.correct(catalog, query)
    if corrections:
        now["cat_q"] = better
        result = select(now)
        if result.empty:
            corrections = []
            now["cat_q"] = query

levels, skills = now["cat_levels"], now["cat_skills"]
# (what is filtered, how it is set, the callback that removes it and its arguments)
chosen: list[tuple[bool, str, str, Callable[..., None], tuple[str, ...]]] = [
    (bool(query), "Пошук", query, clear, ("cat_q",)),
    (bool(now["cat_groups"]), "Напрямок", dd.short_list(now["cat_groups"]), clear,
     ("cat_groups", "cat_dirs")),
    (bool(now["cat_dirs"]), "Піднапрямок" if grouped else "Напрямок",
     dd.short_list(now["cat_dirs"]), clear, ("cat_dirs",)),
    (bool(levels), "Рівень", dd.short_list([level_names.get(x, x) for x in levels]), clear,
     ("cat_levels",)),
    (bool(skills), "Навички", f"{dd.short_list(skills, 3)} ({now['cat_skill_mode']})", clear,
     ("cat_skills", "cat_skill_mode")),
    (bool(now["cat_cities"]), "Місто", dd.short_list(now["cat_cities"], 3), clear,
     ("cat_cities",)),
    (EXPERIENCE[now["cat_experience"]] is not None, "Досвід", now["cat_experience"], clear,
     ("cat_experience",)),
    (now["cat_open"], "Статус", "відкриті", switch_off_open, ()),
    (bool(now["cat_min_salary"]), "Зарплата", f"від {now['cat_min_salary']} $", clear,
     ("cat_min_salary",)),
    (now["cat_salary_only"] and not now["cat_min_salary"], "Зарплата", "є вилка", clear,
     ("cat_salary_only",)),
    (now["cat_remote"], "Формат", "віддалено", clear, ("cat_remote",)),
    (bool(SINCE[now["cat_since"]]), "З'явилась", now["cat_since"], clear, ("cat_since",)),
    (bool(now["cat_sources"]), "Джерело", dd.short_list(now["cat_sources"]), clear,
     ("cat_sources",)),
    (bool(resume) and now["cat_resume"] == ui.CAT_ONLY, "Резюме", ui.CAT_ONLY, clear,
     ("cat_resume",)),
]  # fmt: skip
active = [item[1:] for item in chosen if item[0]]
ui.catalog_to_url()  # before a stop below: an empty result is a state worth keeping too

with head:
    ui.header(
        "Вакансії · каталог",
        "Шукайте за посадою, навичкою, компанією чи містом і уточнюйте фільтрами. Клік по рядку "
        "відкриває вакансію.",
        domain="jobs",
    )
    ui.listing_note()

if active:
    with st.container(horizontal=True, key="cat_active"):
        for name, value, remove, args in active:
            st.button(
                f"{name}: {ui.plain(value)} ✕", key=f"cat_chip_{args[0] if args else 'cat_open'}",
                on_click=remove, args=args, help="Прибрати цей фільтр",
            )  # fmt: skip
else:
    ui.html(theme.active_filters([]))

if corrections:
    typed = ", ".join(f"«{old}»" for old, _ in corrections)
    used = ", ".join(f"«{new}»" for _, new in corrections)
    st.info(f"За {ui.plain(typed)} нічого немає, тому показано {ui.plain(used)}.")

if result.empty:
    st.info("За цими фільтрами вакансій немає: послабте умови або натисніть «Скинути».")
    looser = []
    for name, value, remove, args in active:
        without = dict(now)
        if remove is switch_off_open:
            without["cat_open"] = False
        else:
            without.update({key: unset(key) for key in args})
        if without["cat_q"]:  # a typo must not hide what a looser filter would show
            without["cat_q"] = better
        found = len(select(without))
        if found:
            looser.append((found, name, value, remove, args))
    for found, name, value, remove, args in sorted(looser, key=lambda x: -x[0])[:SUGGESTIONS]:
        st.button(
            f"Прибрати «{name}: {ui.plain(value)}» і побачити {dd.fmt_int(found)}",
            key=f"cat_loosen_{args[0] if args else 'cat_open'}", on_click=remove, args=args,
        )  # fmt: skip
    st.stop()

paid = int(result["salary_top"].notna().sum())
median = dd.median_salary(result)
ui.section("Вибірка")
one, two, three, four = st.columns(4)
with one:
    ui.kpi(
        1, "Знайдено", dd.fmt_int(len(result)), delta=f"з {dd.fmt_int(len(catalog))}",
        direction="neutral",
    )  # fmt: skip
with two:
    ui.kpi(
        2, "З вилкою", dd.fmt_int(paid), delta=f"{paid / len(result):.0%} вибірки",
        direction="neutral",
    )  # fmt: skip
with three:
    ui.kpi(
        3, "Медіана вилки", dd.fmt_int(median) if median else "—",
        delta="USD на місяць" if median else "зарплат у вибірці немає",
        direction="neutral",
    )  # fmt: skip
with four:
    ui.kpi(
        4, "Нові за 7 днів", dd.fmt_int(dd.listed_within(result, 7)),
        delta=f"{dd.listed_within(result, 7) / len(result):.0%} вибірки", direction="neutral",
    )  # fmt: skip

st.write("")
list_tab, skills_tab, companies_tab = st.tabs(["Вакансії", "Що вимагають", "Компанії"])

with list_tab:
    mode = now["cat_resume"]
    if not resume:
        st.page_link(
            "views/resume.py", label="Додайте резюме, щоб побачити збіг із кожною вакансією →",
            icon=":material/upload_file:",
        )  # fmt: skip
    elif mode != ui.CAT_OFF:
        st.caption("Збіг у списку порахований із вашим резюме.")
    demand, skill_table = ui.table("fct_skill_demand_monthly"), ui.table("dim_skill")
    shares = dd.skill_shares(demand, skill_table, month=dd.latest_month(demand))
    ui.vacancy_list(
        result, key="cat", profile=ui.owner_profile(), catalog=catalog, shares=shares,
        use_resume=mode != ui.CAT_OFF,
        order=dd.BY_MATCH if resume and mode == ui.CAT_ONLY else dd.NEWEST, in_url=True,
    )  # fmt: skip

with skills_tab:
    counts = dd.skill_counts(result, top=15)
    with ui.card("Що вимагають у цій вибірці", f"частка серед {len(result)} вакансій вибірки."):
        if counts.empty:
            st.caption("У вакансіях цієї вибірки не знайдено навичок.")
        else:
            ui.chart(
                charts.ranked_bars(
                    counts.rename(columns={"skill": "label", "share": "value"})[["label", "value"]],
                    fmt=".0%",
                    unit="Частка вакансій вибірки",
                )  # fmt: skip
            )

with companies_tab:
    companies = dd.company_counts(result, top=15)
    with ui.card("Компанії з найбільшою кількістю вакансій у вибірці"):
        if companies.empty:
            st.caption("У вакансіях цієї вибірки немає назв компаній.")
        else:
            ui.chart(
                charts.ranked_bars(
                    companies.rename(columns={"company": "label", "vacancies": "value"}),
                    unit="Вакансій",
                )
            )
