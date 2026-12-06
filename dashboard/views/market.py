import streamlit as st

from jobmarket import dashboard_charts as charts
from jobmarket import dashboard_data as dd
from jobmarket import dashboard_theme as theme
from jobmarket import dashboard_ui as ui

ui.header(
    "Аналітика · ринок праці",
    "Скільки вакансій відкрито, скільки з'являється і зникає, в яких напрямках і для якого рівня.",
    domain="market",
)

market = ui.table("fct_market_daily")

DEFAULTS: dict[str, list[str]] = {
    "mk_sources": [], "mk_levels": [], "mk_cats": [], "mk_groups": [],
}  # fmt: skip
for key, value in DEFAULTS.items():
    st.session_state.setdefault(key, list(value))


def reset_filters() -> None:
    for name, default in DEFAULTS.items():
        st.session_state[name] = list(default)


ui.section("Фільтри")
chosen = ui.market_filters(
    market, ("mk_sources", "mk_levels", "mk_cats"), st.columns([2, 5, 3]), group_key="mk_groups"
)
(_, sources), (_, levels), (_, groups), (_, categories) = chosen
active = ui.filter_tags(chosen)
ui.html(theme.active_filters(active))
if active:
    st.button("Скинути фільтри", on_click=reset_filters)

selected = dd.filter_market(
    market, sources=sources, categories=categories, seniorities=levels, groups=groups
)
if selected.empty:
    st.info("За вибраними фільтрами вакансій немає.")
    st.stop()

totals = dd.market_totals(selected)
last = totals.iloc[-1]
before = totals.iloc[-2] if len(totals) > 1 else None


def change(column: str) -> str | None:
    return None if before is None else f"{int(last[column] - before[column]):+d}"


ui.section("Показники за останній день")
one, two, three = st.columns(3)
with one:
    ui.kpi(
        1, "Відкриті вакансії", int(last["open_vacancies"]), delta=change("open_vacancies"),
        history=totals["open_vacancies"].astype(float).tolist(),
    )  # fmt: skip
with two:
    ui.kpi(
        2, "Нові за день", int(last["new_vacancies"]), delta=change("new_vacancies"),
        history=totals["new_vacancies"].astype(float).tolist(),
    )  # fmt: skip
with three:
    ui.kpi(
        3, "Закриті за день", int(last["closed_vacancies"]), delta=change("closed_vacancies"),
        history=totals["closed_vacancies"].astype(float).tolist(), direction="neutral",
    )  # fmt: skip
if selected["date"].max() == market["date"].min():
    ui.explain(
        "Це перший день спостереження: усі вакансії позначено «новими», бо раніше ми їх не бачили. "
        "Реальні нові й закриті з'являться з другого дня."
    )

st.write("")
dynamics, vacancies_tab, categories_tab, levels_tab, table_tab = st.tabs(
    ["Динаміка", "Вакансії", "Напрямки", "Рівні", "Таблиця"], on_change="rerun", key="market_tab"
)
# only the open tab is built, so the charts of the closed ones cost nothing; Streamlit forgets a
# widget it did not draw, so the selectors of a closed tab are kept by hand
ui.keep("mk_metric", "mk_split", "mk_period", "mk_view")

with dynamics:
    if dynamics.open:

        @st.fragment
        def breakdown_panel() -> None:
            """Only this panel reruns when a selector changes."""
            with ui.card("Вакансії по днях", ui.DAILY_NOTE_LINES, boxed=False):
                metric, split, days, view, _ = ui.daily_controls("mk", market)
                ui.draw_daily(view, selected, metric, split, dd.last_days(market, days))

        breakdown_panel()
        # the start of collection: every vacancy is "new" while the base fills (not news)
        lead = 0
        while lead < len(totals) - 1 and (
            totals["new_vacancies"].iloc[lead] >= 0.5 * totals["open_vacancies"].iloc[lead]
        ):
            lead += 1
        started = lead > 0 and selected["date"].min() == market["date"].min()
        shown_days = totals.iloc[lead:] if started else totals
        flow_note = "Скільки вакансій з'явилося (праворуч) і скільки зникло з сайтів (ліворуч)."
        if started:
            flow_note += (
                " Початок збору не показано: база була порожня, і всі вакансії були «новими»."
            )
        with ui.card("Нові й закриті за днями", flow_note, boxed=False):
            ui.chart(
                charts.daily_flow(
                    shown_days.rename(
                        columns={"new_vacancies": "new", "closed_vacancies": "closed"}
                    )[["date", "new", "closed"]]
                )
            )

with vacancies_tab:
    if vacancies_tab.open:
        vacancies = ui.catalog()
        if vacancies is None:
            ui.no_catalog("Список вакансій береться з каталогу.")
        else:
            demand, skill_table = ui.table("fct_skill_demand_monthly"), ui.table("dim_skill")
            ui.explain(
                "Вакансії за фільтрами ринку. Перша вже відкрита праворуч, клік по рядку "
                "відкриває іншу: оголошення, порівняння з ринком."
            )
            ui.listing_note()
            ui.vacancy_list(
                dd.filter_catalog(
                    vacancies, categories=categories, levels=levels, sources=sources,
                    groups=groups, only_open=True,
                ),
                key="mkt", profile=ui.owner_profile(), catalog=vacancies,
                shares=dd.skill_shares(demand, skill_table, month=dd.latest_month(demand)),
            )  # fmt: skip

with categories_tab:
    if categories_tab.open:
        if dd.has_groups(selected):
            by_group = dd.open_by_category(selected, top=25, by=dd.GROUP)
            with ui.card(
                "Напрямки", "відкриті вакансії на останній день, найбільші зверху.", boxed=False
            ):
                ui.chart(
                    charts.ranked_bars(
                        by_group.rename(columns={"category": "label", "open_vacancies": "value"}),
                        unit="Відкритих вакансій",
                    )
                )
        by_category = dd.open_by_category(selected, top=15)
        title = "Піднапрямки" if dd.has_groups(selected) else "Напрямки"
        with ui.card(title, "відкриті вакансії на останній день, найбільші зверху.", boxed=False):
            ui.chart(
                charts.ranked_bars(
                    by_category.rename(columns={"category": "label", "open_vacancies": "value"}),
                    unit="Відкритих вакансій",
                )
            )

with levels_tab:
    if levels_tab.open:
        by_level = dd.open_by_seniority(selected)
        with ui.card("Рівні", "відкриті вакансії на останній день.", boxed=False):
            ui.chart(
                charts.ranked_bars(
                    by_level.rename(columns={"seniority": "label", "open_vacancies": "value"}),
                    unit="Відкритих вакансій",
                )
            )

with table_tab:
    if table_tab.open:
        shown = selected.sort_values(
            ["date", "open_vacancies"], ascending=[False, False]
        ).rename(
            columns={
                "date": "Дата", "source": "Джерело", "category": "Напрямок",
                "seniority": "Рівень", "open_vacancies": "Відкриті", "new_vacancies": "Нові",
                "closed_vacancies": "Закриті",
            }
        )  # fmt: skip
        ui.explain(
            f"{len(shown):,} рядків за вибраними фільтрами; клік по заголовку сортує колонку."
        )
        st.dataframe(shown, hide_index=True, height=420)
        st.download_button(
            "Завантажити CSV",
            shown.to_csv(index=False).encode("utf-8"),
            file_name="dataward_market.csv",
            mime="text/csv",
        )
