from collections import Counter

import pandas as pd
import streamlit as st

from jobmarket import dashboard_data as dd
from jobmarket import dashboard_profile as pr
from jobmarket import dashboard_resume as dr
from jobmarket import dashboard_theme as theme
from jobmarket import dashboard_ui as ui

SHOW = {
    "усі зі збігом": (pr.FITS, pr.FITS_PARTLY, pr.FITS_WEAKLY),
    "підходять і частково": (pr.FITS, pr.FITS_PARTLY),
    "лише ті, що підходять": (pr.FITS,),
}
EVERY = next(iter(SHOW))
NEAREST = 50  # the vacancies whose missing skills are counted
LACKING = 8  # missing skills named
PRIVACY = (
    "Файл читається на сервері сайту, і з нього лишаються тільки назви навичок: поки відкрита "
    "ця вкладка. Сам файл одразу прибирається з памʼяті, не зберігається, не потрапляє в логи й "
    "нікуди далі не передається. Зовнішні ШІ-сервіси не використовуються: навички шукаються тим "
    "самим словником, що й у вакансіях."
)


def analyse() -> None:
    """The uploader's callback: keep the skills the file names, then drop the file itself."""
    turn = st.session_state.get("res_round", 0)
    file = st.session_state.get(f"res_file_{turn}")
    if file is None:
        return
    try:
        skills = dr.skills_in(dr.read_text(file.name, file.getvalue(), ui.visitor()))
    except dr.ResumeError as error:
        st.session_state["res_error"] = str(error)
    else:
        st.session_state[ui.RESUME_SKILLS] = skills
        st.session_state.pop("res_error", None)
    ui.forget_upload(file)
    st.session_state["res_round"] = turn + 1  # a fresh, empty uploader


def keep_picked() -> None:
    """The skills were corrected by hand."""
    st.session_state[ui.RESUME_SKILLS] = list(st.session_state["res_pick"])


def remove() -> None:
    st.session_state.pop(ui.RESUME_SKILLS, None)
    st.session_state.pop("res_error", None)


def clear_filters() -> None:
    st.session_state.update(res_dirs=[], res_levels=[], res_remote=False, res_show=EVERY)


catalog = ui.catalog()
ui.header(
    "Підбір за резюме",
    "Завантажте резюме, і відкриті вакансії стануть у порядку того, наскільки вони вам підходять.",
    eyebrow="вакансії / резюме",
    domain="jobs",
)
if catalog is None:
    ui.no_catalog("Тут був би підбір вакансій за резюме.")
    st.stop()

loaded = ui.RESUME_SKILLS in st.session_state
with ui.card("Інше резюме" if loaded else "Ваше резюме"):
    st.file_uploader(
        f"PDF, DOCX або TXT, до {dr.MAX_MB} МБ", type=list(dr.TYPES),
        max_upload_size=dr.MAX_MB, key=f"res_file_{st.session_state.get('res_round', 0)}",
        on_change=analyse,
    )  # fmt: skip
    error = st.session_state.pop("res_error", None)  # said once, not on every later visit
    if error:
        st.error(error)
    st.caption(PRIVACY)
if not loaded:
    st.stop()

mine: list[str] = list(st.session_state[ui.RESUME_SKILLS])
known = dd.skill_options(catalog)
st.session_state["res_pick"] = mine
with ui.card(
    f"Ваші навички · {len(mine)}",
    "знайдені в резюме; приберіть зайві чи додайте ті, яких бракує.",
):
    st.multiselect(
        "Ваші навички", list(dict.fromkeys([*known, *mine])), key="res_pick",
        on_change=keep_picked, placeholder="Додайте навичку", label_visibility="collapsed",
    )  # fmt: skip
    st.button("Прибрати резюме", on_click=remove, icon=":material/delete:", key="res_remove")
if not mine:
    st.info(
        "Список навичок порожній: додайте їх у полі вище. У резюме розпізнаються лише навички "
        "зі словника, названі словами (наприклад, Python чи SQL)."
    )
    st.stop()

# the data is refreshed under an open tab: drop what the new catalog no longer offers
directions = dd.catalog_options(catalog, "category")
levels = dd.catalog_options(catalog, "seniority")
st.session_state["res_dirs"] = [x for x in st.session_state.get("res_dirs", []) if x in directions]
st.session_state["res_levels"] = [x for x in st.session_state.get("res_levels", []) if x in levels]
st.session_state.setdefault("res_remote", False)
st.session_state.setdefault("res_show", EVERY)

with st.container(key="res_filters", border=True):
    where, level, remote = st.columns([4, 5, 3], vertical_alignment="bottom")
    where.multiselect("Напрямок", directions, key="res_dirs", placeholder="Усі напрямки")
    level.pills(
        "Рівень", levels, selection_mode="multi", key="res_levels",
        format_func=lambda name: "не вказано" if name == dd.NO_LEVEL else name,
    )  # fmt: skip
    remote.toggle("Лише віддалені", key="res_remote")
    st.segmented_control("Показати", list(SHOW), key="res_show")

selected = dd.filter_catalog(
    catalog,
    categories=st.session_state["res_dirs"],
    levels=st.session_state["res_levels"],
    remote_only=st.session_state["res_remote"],
    only_open=True,
)
ranked = pr.with_match(selected, set(mine))
ranked = ranked[ranked["match"].fillna(0) > 0]
words = pd.Series(
    [
        pr.verdict(score, len(have))
        for score, have in zip(ranked["match"], ranked["have"], strict=True)
    ],
    index=ranked.index,
    dtype=object,
)

if ranked.empty:
    st.info("Серед відкритих вакансій за цими фільтрами немає жодної з вашими навичками.")
    st.button("Скинути фільтри", on_click=clear_filters, key="res_clear")
    st.stop()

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

nearest = ranked.sort_values("fit_score", ascending=False).head(NEAREST)
lacking = Counter(name for missing in nearest["missing"] for name in missing)
if lacking:
    with ui.card(
        "Чого найчастіше бракує",
        f"у скількох із {len(nearest)} найближчих до вас вакансій названо навичку.",
    ):
        ui.html(theme.chips([f"{name} · {count}" for name, count in lacking.most_common(LACKING)]))

shown = ranked[words.isin(SHOW[st.session_state["res_show"] or EVERY])]
if shown.empty:
    st.info("Із такою відповідністю вакансій немає: оберіть «усі зі збігом» чи інші фільтри.")
    st.stop()

demand, skill_table = ui.table("fct_skill_demand_monthly"), ui.table("dim_skill")
ui.vacancy_list(
    shown.reset_index(drop=True), key="res", profile=ui.owner_profile(), catalog=catalog,
    shares=dd.skill_shares(demand, skill_table, month=dd.latest_month(demand)), order=dd.BY_MATCH,
)  # fmt: skip
