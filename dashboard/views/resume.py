import streamlit as st

from jobmarket import dashboard_data as dd
from jobmarket import dashboard_profile as pr
from jobmarket import dashboard_resume as dr
from jobmarket import dashboard_search as search
from jobmarket import dashboard_ui as ui

SHOW = {
    "усі зі збігом": (pr.FITS, pr.FITS_PARTLY, pr.FITS_WEAKLY),
    "підходять і частково": (pr.FITS, pr.FITS_PARTLY),
    "лише ті, що підходять": (pr.FITS,),
}
EVERY = next(iter(SHOW))
SHOW_ICONS = dict(
    zip(
        SHOW,
        (":material/all_inclusive:", ":material/thumbs_up_down:", ":material/verified:"),
        strict=True,
    )
)
DEFAULTS: dict[str, object] = {
    "res_q": "", "res_dirs": [], "res_levels": [], "res_unknown": True, "res_remote": False,
    "res_show": EVERY,
}  # fmt: skip
SUGGESTED = 3  # directions offered while none is chosen
NEAREST = 50  # the vacancies whose missing skills are counted
LACKING = 8  # missing skills offered
PRIVACY = (
    "Файл читається на сервері сайту й не зберігається: він одразу прибирається з памʼяті, не "
    "потрапляє в логи й нікуди далі не передається. Із нього лишаються тільки назви навичок і "
    "рівень. Щоб перезавантаження сторінки їх не скинуло, вони разом із вашими виборами тут "
    "лежать у cookie вашого браузера 30 днів (це можна вимкнути). Зовнішні ШІ-сервіси не "
    "використовуються: навички шукаються тим самим словником, що й у вакансіях."
)


def analyse() -> None:
    """The uploader's callback: keep what the file says about skills and level, then drop it."""
    turn = st.session_state.get("res_round", 0)
    file = st.session_state.get(f"res_file_{turn}")
    if file is None:
        return
    try:
        text = dr.read_text(file.name, file.getvalue(), ui.visitor())
        skills = dr.skills_in(text)
    except dr.ResumeError as error:
        st.session_state["res_error"] = str(error)
    else:
        level = dr.level_in(text)
        st.session_state.update(
            {
                ui.RESUME_SKILLS: skills,
                "res_q": "",
                "res_dirs": [],
                "res_levels": [level] if level else [],
                "res_level_found": level,
                "res_add": [],
            }
        )
        for name in ("res_error", ui.RESUME_FORGOTTEN, ui.RESUME_ID):  # another resume
            st.session_state.pop(name, None)
    ui.forget_upload(file)
    st.session_state["res_round"] = turn + 1  # a fresh, empty uploader


def keep_picked() -> None:
    """The skills were corrected by hand."""
    st.session_state[ui.RESUME_SKILLS] = list(st.session_state["res_pick"])


def add_skills() -> None:
    """A missing skill was clicked: the visitor has it after all."""
    have = st.session_state[ui.RESUME_SKILLS]
    st.session_state[ui.RESUME_SKILLS] = list(dict.fromkeys([*have, *st.session_state["res_add"]]))
    st.session_state["res_add"] = []


def pick_direction(name: str) -> None:
    st.session_state["res_dirs"] = [name]


def remove() -> None:
    for name in (ui.RESUME_SKILLS, "res_error", "res_level_found"):
        st.session_state.pop(name, None)
    st.session_state[ui.RESUME_FORGOTTEN] = True


def remember() -> None:
    """The toggle: switched on again, the resume gets a mark that nothing has removed."""
    if st.session_state["res_keep"]:
        st.session_state.pop(ui.RESUME_ID, None)


def clear_filters() -> None:
    st.session_state.update(DEFAULTS)


def uploader() -> None:
    st.file_uploader(
        f"PDF, DOCX або TXT, до {dr.MAX_MB} МБ", type=list(dr.TYPES),
        max_upload_size=dr.MAX_MB, key=f"res_file_{st.session_state.get('res_round', 0)}",
        on_change=analyse,
    )  # fmt: skip


def steps(
    skills: int | None = None, questions: int | None = None, matches: int | None = None
) -> None:
    """Where the visitor is, at the top of the page; called once, when the counts are known."""
    waiting = "чекає на резюме"
    if questions is None:
        asked = waiting
    else:
        asked = f"можна уточнити: {questions}" if questions else "усе зрозуміло"
    shown = (
        (":material/upload_file:", "Резюме",
         "ще не завантажене" if skills is None else f"навичок: {skills}", bool(skills)),
        (":material/tune:", "Уточнення", asked, questions == 0),
        (":material/work:", "Вакансії",
         waiting if matches is None else f"зі збігом: {matches}", bool(matches)),
    )  # fmt: skip
    row = top.container(horizontal=True, key="res_steps")
    for number, (icon, name, detail, done) in enumerate(shown, start=1):
        mark = ":material/check_circle:" if done else icon
        row.markdown(f"{mark} **{number}. {name}**  \n{detail}")


catalog = ui.catalog()
ui.header(
    "Вакансії · підбір за резюме",
    "Завантажте резюме, і відкриті вакансії стануть у порядку того, наскільки вони вам підходять.",
    domain="jobs",
)
if catalog is None:
    ui.no_catalog("Тут був би підбір вакансій за резюме.")
    st.stop()

top = st.empty()  # the steps, filled once the counts below are known
if ui.RESUME_SKILLS not in st.session_state:
    steps()
    with ui.card("Ваше резюме"):
        uploader()
        error = st.session_state.pop("res_error", None)  # said once, not on every later visit
        if error:
            st.error(error)
        st.caption(PRIVACY)
    st.stop()

st.session_state.setdefault("res_keep", True)
with st.container(horizontal=True, key="res_actions", vertical_alignment="center"):
    st.toggle("Памʼятати на цьому пристрої (30 днів)", key="res_keep", on_change=remember)
    st.button("Прибрати резюме", on_click=remove, icon=":material/delete:", key="res_remove")
with st.expander("Інше резюме", icon=":material/upload_file:"):
    uploader()
    st.caption(PRIVACY)
error = st.session_state.pop("res_error", None)
if error:
    st.error(error)

mine: list[str] = list(st.session_state[ui.RESUME_SKILLS])
known = dd.skill_options(catalog)
st.session_state["res_pick"] = mine
with ui.card(
    f"Ваші навички · {len(mine)}",
    "знайдені в резюме; приберіть зайві чи додайте ті, яких бракує.",
):
    st.multiselect(
        "Ваші навички", dd.alphabetical({*known, *mine}), key="res_pick",
        on_change=keep_picked, placeholder="Додайте навичку", label_visibility="collapsed",
        select_all=False,
    )  # fmt: skip
    if 0 < len(mine) < pr.ENOUGH_SKILLS:
        st.warning(
            "Знайдено замало навичок, щоб порівняння було точним: додайте ті, які ще знаєте.",
            icon=":material/help:",
        )
if not mine:
    steps(skills=0, questions=1)
    st.info(
        "Список навичок порожній: додайте їх у полі вище. У резюме розпізнаються лише навички "
        "зі словника, названі словами (наприклад, Python чи SQL)."
    )
    st.stop()

# the data is refreshed under an open tab: drop what the new catalog no longer offers
directions = dd.catalog_options(catalog, "category")
levels = [x for x in dd.catalog_options(catalog, "seniority") if x != dd.NO_LEVEL]
st.session_state["res_dirs"] = [x for x in st.session_state.get("res_dirs", []) if x in directions]
st.session_state["res_levels"] = [x for x in st.session_state.get("res_levels", []) if x in levels]
for name, value in DEFAULTS.items():
    st.session_state.setdefault(name, value)
if st.session_state["res_show"] not in SHOW:  # a click on the chosen one unsets it
    st.session_state["res_show"] = EVERY

chosen: list[str] = st.session_state["res_levels"]
unnamed = chosen and st.session_state["res_unknown"]
selected = dd.filter_catalog(
    catalog,
    levels=[*chosen, dd.NO_LEVEL] if unnamed else chosen,
    remote_only=st.session_state["res_remote"],
    only_open=True,
)
matched = pr.with_match(selected, set(mine))
matched = matched[matched["match"].fillna(0) > 0]
suggested = pr.directions(matched, SUGGESTED)  # counted before a direction narrows the list
picked: list[str] = st.session_state["res_dirs"]
if picked:
    selected = selected[selected["category"].isin(picked)]
    matched = matched[matched["category"].isin(picked)]
lacking = pr.lacking(matched, LACKING, NEAREST)  # before the search narrows it further

query = st.session_state["res_q"].strip()
ranked = matched
corrections: list[tuple[str, str]] = []
if query:
    ranked = dd.filter_catalog(matched, query=query)
    if ranked.empty:  # nothing as typed: a typo or the wrong keyboard layout?
        better, corrections = search.correct(catalog, query)
        if corrections:
            ranked = dd.filter_catalog(matched, query=better)
            if ranked.empty:
                corrections = []

ask_direction = not picked and bool(suggested)
questions = sum((len(mine) < pr.ENOUGH_SKILLS, not chosen, ask_direction))
steps(skills=len(mine), questions=questions, matches=len(ranked))

with st.container(key="res_filters", border=True):
    st.text_input(
        "Пошук серед відповідних вакансій", key="res_q", max_chars=search.MAX_QUERY,
        placeholder="посада, навичка, компанія, місто", icon=":material/search:",
    )  # fmt: skip
    first, second = st.columns(2)
    with first:
        st.pills(
            ":material/signal_cellular_alt: Рівень",
            levels,
            selection_mode="multi",
            key="res_levels",
        )
        if not chosen:
            st.caption(
                ":material/help: Який у вас рівень? Із резюме це не видно: оберіть, і зайві "
                "вакансії зникнуть."
            )
        else:
            if chosen == [st.session_state.get("res_level_found")]:
                st.caption(
                    ":material/auto_awesome: Рівень визначено із заголовка резюме: виправте, "
                    "якщо помилково."
                )
            st.toggle("І вакансії без названого рівня", key="res_unknown")
    with second:
        st.multiselect(
            ":material/category: Напрямок", directions, key="res_dirs",
            placeholder="Усі напрямки", select_all=False,
        )  # fmt: skip
        if ask_direction:
            st.caption(":material/help: Що шукаєте? Найбільше вам підходять:")
            with st.container(horizontal=True):
                for number, (name, count) in enumerate(suggested):
                    st.button(
                        f"{name} · {count}", key=f"res_dir_{number}",
                        on_click=pick_direction, args=(name,),
                    )  # fmt: skip
    st.toggle(":material/home_work: Лише віддалені", key="res_remote")
    st.segmented_control(
        "Показати", list(SHOW), key="res_show",
        format_func=lambda name: f"{SHOW_ICONS[name]} {name}",
    )  # fmt: skip

if corrections:
    typed = ", ".join(f"«{old}»" for old, _ in corrections)
    used = ", ".join(f"«{new}»" for _, new in corrections)
    st.info(f"За {ui.plain(typed)} нічого немає, тому показано {ui.plain(used)}.")

if ranked.empty:
    st.info("Серед відкритих вакансій за цим пошуком і фільтрами немає жодної з вашими навичками.")
    st.button("Скинути пошук і фільтри", on_click=clear_filters, key="res_clear")
    st.stop()

words = pr.verdicts(ranked)
fits, partly, best = st.columns(3)
with fits:
    ui.kpi(
        1, "Підходять", dd.fmt_int(int((words == pr.FITS).sum())),
        delta=f"збіг від {pr.FITS_FROM:.0%}", direction="neutral",
    )  # fmt: skip
with partly:
    ui.kpi(
        2, "Підходять частково", dd.fmt_int(int((words == pr.FITS_PARTLY).sum())),
        delta=f"збіг від {pr.PARTLY_FROM:.0%}", direction="neutral",
    )  # fmt: skip
with best:
    ui.kpi(
        3, "Зі спільними навичками", dd.fmt_int(len(ranked)),
        delta=f"з {dd.fmt_int(len(selected))} відкритих", direction="neutral",
    )  # fmt: skip

with st.expander("Як рахується збіг", icon=":material/info:"):
    st.markdown(
        f"- Порівнюються ваші навички з тими, що названі у вакансії; обовʼязкова важить "
        f"у {pr.REQUIRED_WEIGHT} рази більше.\n"
        f"- :material/verified: **Підходить**: збіг від {pr.FITS_FROM:.0%}.\n"
        f"- :material/contrast: **Частково**: від {pr.PARTLY_FROM:.0%} і щонайменше дві спільні "
        f"навички.\n"
        "- У порядку списку враховано й кількість навичок: 5 із 6 стоять вище, ніж 1 з 1.\n"
        "- Це підказка, а не вирок: досвіду, мови та інших вимог словник не бачить."
    )

if lacking:
    with ui.card(
        "Чого найчастіше бракує",
        f"у скількох із {min(len(matched), NEAREST)} найближчих до вас вакансій названо навичку.",
    ):
        counts = dict(lacking)
        st.pills(
            "Знаєте ще щось із цього? Натисніть, і збіг перерахується.", list(counts),
            selection_mode="multi", key="res_add", on_change=add_skills,
            format_func=lambda name: f"{name} · {counts.get(name, 0)}",
        )  # fmt: skip

shown = ranked[words.isin(SHOW[st.session_state["res_show"]])]
if shown.empty:
    st.info("Із такою відповідністю вакансій немає: оберіть «усі зі збігом» чи інші фільтри.")
    st.stop()

demand, skill_table = ui.table("fct_skill_demand_monthly"), ui.table("dim_skill")
ui.vacancy_list(
    shown.reset_index(drop=True), key="res", profile=ui.owner_profile(), catalog=catalog,
    shares=dd.skill_shares(demand, skill_table, month=dd.latest_month(demand)), order=dd.BY_MATCH,
)  # fmt: skip
