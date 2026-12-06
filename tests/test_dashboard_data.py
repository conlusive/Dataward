from datetime import UTC, date, datetime
from pathlib import Path

import pandas as pd
import pytest

from jobmarket import dashboard_data as dd
from jobmarket.export import SCHEMA_FILE, contracts
from tests.dashboard_fixtures import (
    GRID,
    NOV,
    catalog,
    tables,
    write_catalog,
    write_export,
    write_grid,
)

NBSP = "\u00a0"


@pytest.fixture(scope="module")
def frames() -> dict[str, pd.DataFrame]:
    return tables()


# ---- the files and their columns -------------------------------------------------------------
def test_the_dashboard_only_asks_for_columns_the_dbt_contracts_publish() -> None:
    published = {name: {c for c, _ in cols} for name, cols in contracts(SCHEMA_FILE).items()}
    published["skill_clusters"] = {"skill_id", "cluster_id", "cluster_size", "cluster_label"}

    for table, needed in dd.REQUIRED.items():
        assert table in published, f"{table} is not exported"
        assert needed <= published[table], (table, needed - published[table])


def test_the_fixture_has_every_table_the_dashboard_needs() -> None:
    assert set(tables()) == set(dd.REQUIRED)


def test_a_table_is_read_from_parquet(tmp_path: Path) -> None:
    write_export(tmp_path)

    frame = dd.read_table(tmp_path, "dim_skill")

    assert sorted(frame["skill_id"]) == ["django", "docker", "python", "sql"]


def test_a_missing_file_says_how_to_create_it(tmp_path: Path) -> None:
    with pytest.raises(dd.DataError, match="make pipeline"):
        dd.read_table(tmp_path, "dim_skill")


def test_a_renamed_column_is_reported_by_name(tmp_path: Path) -> None:
    write_export(tmp_path)
    import duckdb

    duckdb.connect().execute(
        f"COPY (SELECT skill_id, canonical AS name FROM '{tmp_path / 'dim_skill.parquet'}') "
        f"TO '{tmp_path / 'dim_skill.parquet'}.new' (FORMAT parquet)"
    )
    (tmp_path / "dim_skill.parquet.new").replace(tmp_path / "dim_skill.parquet")

    with pytest.raises(
        dd.DataError, match=r"lacks the columns \['canonical', 'category', 'parent_id'\]"
    ):
        dd.read_table(tmp_path, "dim_skill")


def test_the_data_directory_comes_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DASHBOARD_DATA_DIR", "/somewhere")
    assert dd.data_dir() == Path("/somewhere")
    monkeypatch.delenv("DASHBOARD_DATA_DIR")
    assert dd.data_dir() == dd.DEFAULT_DIR


# ---- market overview -------------------------------------------------------------------------
def test_open_vacancies_per_day_have_one_column_per_source(frames: dict[str, pd.DataFrame]) -> None:
    series = dd.open_by_day(frames["fct_market_daily"])

    assert (
        series.loc[date(2026, 11, 1), "dou"] == 10 and series.loc[date(2026, 11, 2), "djinni"] == 5
    )


def test_filters_narrow_the_market_and_an_empty_filter_means_everything(
    frames: dict[str, pd.DataFrame],
) -> None:
    market = frames["fct_market_daily"]

    assert len(dd.filter_market(market)) == 4
    assert len(dd.filter_market(market, sources=["dou"])) == 2
    assert len(dd.filter_market(market, sources=["dou"], categories=["QA"])) == 0
    assert len(dd.filter_market(market, seniorities=["middle"])) == 2


def test_categories_are_counted_on_the_latest_day_most_first(
    frames: dict[str, pd.DataFrame],
) -> None:
    by_category = dd.open_by_category(frames["fct_market_daily"])

    assert by_category.to_dict("records") == [
        {"category": "Python", "open_vacancies": 12},
        {"category": "QA", "open_vacancies": 5},
    ]


def test_an_empty_selection_gives_an_empty_breakdown(frames: dict[str, pd.DataFrame]) -> None:
    empty = dd.filter_market(frames["fct_market_daily"], sources=["nothing"])

    assert dd.open_by_category(empty).empty


# ---- skills ----------------------------------------------------------------------------------
def test_top_skills_are_the_latest_months_most_demanded(frames: dict[str, pd.DataFrame]) -> None:
    demand, skills = frames["fct_skill_demand_monthly"], frames["dim_skill"]

    top = dd.top_skills(demand, skills, month=dd.latest_month(demand), n=3)

    assert dd.latest_month(demand) == NOV
    assert list(top["canonical"]) == ["Django", "Docker", "Python"]  # equal shares: by name
    assert dd.top_skills(demand, skills, month=NOV, category="database")["canonical"].tolist() == [
        "SQL"
    ]


def test_a_month_that_has_only_just_begun_is_not_the_latest_month() -> None:
    demand = pd.DataFrame(
        {
            "month": [date(2026, 12, 1), date(2026, 11, 1)],
            "month_vacancies": [3, 4000],
            "skill_id": ["python", "python"],
        }
    )

    assert dd.latest_month(demand) == date(2026, 11, 1)  # December has 3 vacancies so far
    assert dd.latest_month(demand, min_vacancies=2) == date(2026, 12, 1)


def test_in_a_young_dataset_the_newest_month_is_used_as_it_is(
    frames: dict[str, pd.DataFrame],
) -> None:
    assert dd.latest_month(frames["fct_skill_demand_monthly"]) == NOV  # no month reaches 200


def test_a_skills_trend_is_in_time_order(frames: dict[str, pd.DataFrame]) -> None:
    trend = dd.skill_trend(frames["fct_skill_demand_monthly"], "python")

    assert trend["share"].tolist() == [0.5, 0.6667] and trend["month"].is_monotonic_increasing


def test_related_skills_come_from_either_side_of_a_pair_and_skip_unknown_npmi(
    frames: dict[str, pd.DataFrame],
) -> None:
    related = dd.related_skills(frames["fct_skill_pairs"], frames["dim_skill"], "docker")

    assert related["canonical"].tolist() == ["Django", "Python"]  # by NPMI, highest first
    assert dd.related_skills(frames["fct_skill_pairs"], frames["dim_skill"], "sql").empty


def test_skill_salary_is_none_when_too_few_vacancies_state_one(
    frames: dict[str, pd.DataFrame],
) -> None:
    salary = frames["fct_salary_by_skill"]

    assert dd.skill_salary(salary, "python") == {
        "vacancies": 2.0,
        "p25": 2500.0,
        "median": 3000.0,
        "p75": 3500.0,
    }
    assert dd.skill_salary(salary, "sql") is None


def test_a_skills_cluster_lists_its_members(frames: dict[str, pd.DataFrame]) -> None:
    cluster = dd.skill_cluster(frames["skill_clusters"], frames["dim_skill"], "django")

    assert cluster == {
        "cluster_id": 1,
        "size": 3,
        "label": "python",
        "members": ["Django", "Docker", "Python"],
    }
    assert dd.skill_cluster(frames["skill_clusters"], frames["dim_skill"], "sql") is None


# ---- stacks ----------------------------------------------------------------------------------
def test_the_cluster_overview_has_one_row_per_cluster(frames: dict[str, pd.DataFrame]) -> None:
    overview = dd.cluster_overview(frames["skill_clusters"], frames["dim_skill"])

    assert overview.to_dict("records") == [
        {"cluster_id": 1, "size": 3, "label": "python", "members": "Django, Docker, Python"}
    ]


def test_the_stack_graph_has_a_node_per_member_and_an_edge_per_strong_pair(
    frames: dict[str, pd.DataFrame],
) -> None:
    dot = dd.stack_dot(frames["fct_skill_pairs"], frames["skill_clusters"], frames["dim_skill"], 1)

    assert dot.startswith("graph G {") and dot.endswith("}")
    assert (
        dot.count(" -- ") == 2
    )  # django-docker (1.0) and docker-python (0.369); python-sql is not in the cluster
    assert '"Django" -- "Docker"' in dot


def test_a_higher_threshold_drops_the_weaker_edge(frames: dict[str, pd.DataFrame]) -> None:
    dot = dd.stack_dot(
        frames["fct_skill_pairs"], frames["skill_clusters"], frames["dim_skill"], 1, min_npmi=0.5
    )

    assert dot.count(" -- ") == 1


def test_a_skill_name_with_a_quote_cannot_break_the_graph_syntax() -> None:
    skills = pd.DataFrame({"skill_id": ["a", "b"], "canonical": ['we"ird', "plain"]})
    clusters = pd.DataFrame({"skill_id": ["a", "b"], "cluster_id": [1, 1]})
    pairs = pd.DataFrame({"skill_a": ["a"], "skill_b": ["b"], "npmi": [0.9]})

    dot = dd.stack_dot(pairs, clusters, skills, 1)

    assert 'we\\"ird' in dot and 'we"ird' not in dot.replace('we\\"ird', "")


# ---- salary, status --------------------------------------------------------------------------
def test_the_survey_benchmark_is_per_role_newest_year_first(
    frames: dict[str, pd.DataFrame],
) -> None:
    qa = dd.survey_benchmark(frames["fct_salary_survey"], role="qa")

    assert qa["survey_year"].tolist() == [2025, 2024]
    assert dd.survey_benchmark(frames["fct_salary_survey"], role="qa", seniority="junior").empty


def test_slo_and_run_tables_use_plain_words() -> None:
    from tests.dashboard_fixtures import STATUS

    slo = dd.slo_table(STATUS)
    runs = dd.runs_table(STATUS)

    assert slo["стан"].tolist() == ["✓ виконано", "… замало даних"]
    assert runs["впали кроки"].tolist() == ["", "parse"]


# ---- the salary calculator -----------------------------------------------------------------------
def test_without_a_trained_model_there_is_no_grid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(dd, "MODEL_DIR", tmp_path / "no-shipped-grid")  # nor one that ships
    write_export(tmp_path)

    assert dd.read_grid(tmp_path) is None


def test_the_grid_is_read_with_its_description(tmp_path: Path) -> None:
    write_export(tmp_path)
    write_grid(tmp_path)

    loaded = dd.read_grid(tmp_path)

    assert loaded is not None
    grid, info = loaded
    assert len(grid) == 6 and info["version"] == 3


def test_a_grid_with_a_missing_column_is_reported(tmp_path: Path) -> None:
    import duckdb

    write_export(tmp_path)
    write_grid(tmp_path)
    path = tmp_path / "salary_model_grid.parquet"
    duckdb.connect().execute(
        f"COPY (SELECT role, seniority FROM '{path}') TO '{path}.new' (FORMAT parquet)"
    )
    (tmp_path / "salary_model_grid.parquet.new").replace(path)

    with pytest.raises(dd.DataError, match="make train"):
        dd.read_grid(tmp_path)


def test_the_lookup_takes_the_closest_experience_on_the_grid() -> None:
    profile = {
        "role": "qa",
        "seniority": "senior",
        "english": "upper-intermediate",
        "city_group": "ukraine",
    }

    found = dd.grid_lookup(GRID, experience=4.4, **profile)  # 5 is closer than 3

    assert found == {"p10": 2000.0, "p50": 3300.0, "p90": 4800.0, "experience_used": 5.0}
    assert dd.grid_lookup(GRID, experience=40.0, **profile)["experience_used"] == 10.0  # type: ignore[index]


def test_a_profile_that_is_not_in_the_grid_gets_none() -> None:
    assert (
        dd.grid_lookup(
            GRID,
            role="dev",
            seniority="senior",
            experience=3.0,
            english="intermediate",
            city_group="ukraine",
        )
        is None
    )


# ---- the analyst's views: ranking, totals, health ------------------------------------------------
def _ranking(frames: dict[str, pd.DataFrame], **kwargs: object) -> pd.DataFrame:
    return dd.skill_ranking(
        frames["fct_skill_demand_monthly"], frames["dim_skill"], frames["fct_salary_by_skill"],
        month=NOV, **kwargs,
    )  # fmt: skip


def test_the_ranking_orders_by_share_then_name_and_adds_required_share_and_salary(
    frames: dict[str, pd.DataFrame],
) -> None:
    ranking = _ranking(frames)

    assert ranking["canonical"].tolist() == ["Django", "Docker", "Python", "SQL"]
    python = ranking[ranking["canonical"] == "Python"].iloc[0]
    assert python["required_share"] == pytest.approx(2 / 3)
    assert python["salary_median"] == 3000 and pd.isna(ranking.iloc[0]["salary_median"])


def test_the_change_is_in_percentage_points_against_the_previous_month(
    frames: dict[str, pd.DataFrame],
) -> None:
    ranking = _ranking(frames, previous=date(2026, 10, 1))

    python = ranking[ranking["canonical"] == "Python"].iloc[0]
    assert python["change_pp"] == pytest.approx((0.6667 - 0.5) * 100)
    assert ranking[ranking["canonical"] == "Django"]["change_pp"].isna().all()  # not seen then


def test_without_a_previous_month_there_is_no_change(frames: dict[str, pd.DataFrame]) -> None:
    assert _ranking(frames)["change_pp"].isna().all()


def test_months_are_newest_first_and_a_young_dataset_keeps_its_small_months(
    frames: dict[str, pd.DataFrame],
) -> None:
    demand = frames["fct_skill_demand_monthly"]

    assert dd.month_options(demand) == [NOV, date(2026, 10, 1)]
    assert dd.month_options(demand, min_vacancies=3) == [NOV]  # October has only 2 vacancies


def test_the_salary_ranking_is_highest_median_first_and_can_demand_more_vacancies(
    frames: dict[str, pd.DataFrame],
) -> None:
    salary = pd.concat(
        [
            frames["fct_salary_by_skill"],
            pd.DataFrame(
                {"skill_id": ["sql"], "vacancies_with_salary": [9], "salary_p25": [3000.0],
                 "salary_median": [4000.0], "salary_p75": [5000.0]}
            ),
        ]
    )  # fmt: skip

    assert dd.salary_ranking(salary, frames["dim_skill"])["canonical"].tolist() == ["SQL", "Python"]
    assert dd.salary_ranking(salary, frames["dim_skill"], min_vacancies=5)[
        "canonical"
    ].tolist() == ["SQL"]


def test_market_totals_sum_each_day_over_the_slice(frames: dict[str, pd.DataFrame]) -> None:
    totals = dd.market_totals(frames["fct_market_daily"])

    assert totals["date"].tolist() == [date(2026, 11, 1), date(2026, 11, 2)]
    assert totals["open_vacancies"].tolist() == [16, 17]
    assert totals["closed_vacancies"].tolist() == [0, 2]


def test_open_by_level_names_the_unknown_one_in_ukrainian() -> None:
    market = pd.DataFrame(
        {"date": [date(2026, 11, 1)] * 2, "seniority": ["unknown", "senior"],
         "open_vacancies": [30, 10]}
    )  # fmt: skip

    levels = dd.open_by_seniority(market)

    assert levels["seniority"].tolist() == ["не вказано", "senior"]
    assert dd.open_by_seniority(market.iloc[0:0]).empty


def _status(slo: list[bool | None], checks: list[str]) -> dict[str, object]:
    return {
        "slo": [{"ok": ok} for ok in slo],
        "dq_latest": [{"status": status} for status in checks],
    }


@pytest.mark.parametrize(
    ("slo", "checks", "tone"),
    [
        ([True, True], ["pass"], "ok"),
        ([True, None], ["pass", "warn"], "warn"),
        ([True, False], ["pass"], "bad"),
        ([True], ["error"], "bad"),
        ([None, None], [], "neutral"),
    ],
)
def test_health_is_the_worst_state_of_the_slos_and_checks(
    slo: list[bool | None], checks: list[str], tone: str
) -> None:
    assert dd.health(_status(slo, checks))[0] == tone


def test_health_counts_in_its_detail() -> None:
    tone, headline, detail = dd.health(_status([True, True, None], ["pass"]))

    assert (tone, headline, detail) == ("ok", "Усе в нормі", "SLO виконано: 2 з 3")


def test_numbers_are_grouped_with_a_no_break_space_and_times_are_shown_in_utc() -> None:
    assert dd.fmt_int(1234567.4) == "1\u00a0234\u00a0567" and dd.fmt_int(0) == "0"
    assert dd.stamp("2026-11-09T04:15:00+00:00") == "09.11.2026 04:15 UTC"
    assert dd.stamp("2026-11-09T06:15:00+02:00") == "09.11.2026 04:15 UTC"
    assert dd.stamp("2026-11-09T04:15:00") == "09.11.2026 04:15 UTC"  # no zone: UTC


def test_a_graph_keeps_only_the_strongest_links_and_the_skills_they_touch() -> None:
    skills = pd.DataFrame({"skill_id": list("abcd"), "canonical": list("ABCD")})
    clusters = pd.DataFrame({"skill_id": list("abcd"), "cluster_id": [1] * 4})
    pairs = pd.DataFrame(
        {"skill_a": ["a", "a", "c"], "skill_b": ["b", "c", "d"], "npmi": [0.9, 0.6, 0.1]}
    )

    edges, qualified = dd.stack_edges(pairs, clusters, 1, min_npmi=0.5)
    dot = dd.stack_dot(pairs, clusters, skills, 1, min_npmi=0.5)

    assert qualified == 2 and edges["npmi"].tolist() == [0.9, 0.6]
    assert dot.count(" -- ") == 2 and '"D";' not in dot  # D has no strong link: not drawn


def test_a_huge_cluster_is_capped_so_the_graph_stays_readable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ids = [f"s{i}" for i in range(30)]
    clusters = pd.DataFrame({"skill_id": ids, "cluster_id": [1] * 30})
    pairs = pd.DataFrame(
        [{"skill_a": a, "skill_b": b, "npmi": 0.9} for i, a in enumerate(ids) for b in ids[i + 1 :]]
    )  # 435 links

    edges, qualified = dd.stack_edges(pairs, clusters, 1)

    assert len(edges) == dd.STACK_EDGE_LIMIT and qualified == 435


# ---- the vacancy catalog -----------------------------------------------------------------------
@pytest.fixture
def vacancies(tmp_path: Path) -> pd.DataFrame:
    write_catalog(tmp_path)
    loaded = dd.read_catalog(tmp_path)
    assert loaded is not None
    return loaded


def _ids(frame: pd.DataFrame) -> list[str]:
    return sorted(frame["vacancy_id"])


def test_an_export_without_the_catalog_gives_none_not_an_error(tmp_path: Path) -> None:
    write_export(tmp_path)

    assert dd.read_catalog(tmp_path) is None


def test_the_catalog_is_read_with_blanks_filled_and_helper_columns_added(
    vacancies: pd.DataFrame,
) -> None:
    unnamed = vacancies[vacancies["vacancy_id"] == "v5"].iloc[0]

    assert unnamed["company"] == "" and unnamed["seniority"] == dd.NO_LEVEL
    top = vacancies.set_index("vacancy_id")["salary_top"]
    assert top["v1"] == 4500 and top["v2"] == 2000 and top["v4"] == 1500 and pd.isna(top["v3"])
    assert vacancies.set_index("vacancy_id")["n_skills"]["v1"] == 3


def test_a_catalog_lacking_a_column_says_to_update_the_export(tmp_path: Path) -> None:
    write_catalog(tmp_path)
    path = tmp_path / dd.CATALOG_FILE
    pd.read_parquet(path).drop(columns=["skills"]).to_parquet(path, index=False)

    with pytest.raises(dd.DataError, match="skills"):
        dd.read_catalog(tmp_path)


def test_the_catalog_columns_the_dashboard_reads_are_the_ones_the_contract_publishes() -> None:
    published = {name: {c for c, _ in cols} for name, cols in contracts(SCHEMA_FILE).items()}

    # the group of a direction is published, but an export from before it still works
    assert published["fct_vacancy_catalog"] == dd.CATALOG_COLUMNS | {dd.GROUP}
    assert set(catalog().columns) == dd.CATALOG_COLUMNS


def test_with_no_filter_set_every_vacancy_passes(vacancies: pd.DataFrame) -> None:
    assert len(dd.filter_catalog(vacancies)) == 6


def test_the_search_needs_every_word_in_any_case_and_scores_what_it_finds(
    vacancies: pd.DataFrame,
) -> None:
    assert _ids(dd.filter_catalog(vacancies, query="PYTHON")) == ["v1", "v2", "v6"]  # v6: a skill
    assert _ids(dd.filter_catalog(vacancies, query="acme")) == ["v1", "v3"]  # by company
    assert _ids(dd.filter_catalog(vacancies, query="python senior")) == ["v1", "v6"]  # in any field
    assert dd.filter_catalog(vacancies, query="python  nothing").empty
    scored = dd.filter_catalog(vacancies, query="python").set_index("vacancy_id")["relevance"]
    assert scored["v1"] > scored["v6"]  # the title counts for more than a skill
    assert "relevance" not in dd.filter_catalog(vacancies, query="  ").columns


def test_a_city_filter_reads_both_spellings_and_any_of_a_list(vacancies: pd.DataFrame) -> None:
    moved = vacancies.assign(locations=["Kyiv, Львів", "Київ", "", "Lviv", "", ""])

    assert _ids(dd.filter_catalog(moved, cities=["Київ"])) == ["v1", "v2"]
    assert _ids(dd.filter_catalog(moved, cities=["Львів"])) == ["v1", "v4"]
    assert dd.city_options(moved) == ["Київ", "Львів"]
    assert dd.cities_of("Kyiv, Київ, , Remote") == ["Київ", "Remote"]


def test_an_experience_limit_leaves_out_longer_and_unnamed_requirements(
    vacancies: pd.DataFrame,
) -> None:
    asked = vacancies.assign(experience_years=[1.0, 2.0, 3.0, 5.0, None, 0.5])

    assert _ids(dd.filter_catalog(asked, max_experience=2)) == ["v1", "v2", "v6"]


def test_the_catalog_is_read_with_plain_titles_and_one_spelling_for_a_city(
    tmp_path: Path,
) -> None:
    write_catalog(tmp_path)
    path = tmp_path / dd.CATALOG_FILE
    frame = pd.read_parquet(path)
    frame.loc[0, "title"] = "𝗦𝗲𝗻𝗶𝗼𝗿   Python Developer"
    frame.loc[0, "locations"] = "Kyiv, Київ"
    frame.to_parquet(path, index=False)

    catalog = dd.read_catalog(tmp_path)

    assert catalog is not None
    first = catalog.iloc[0]

    assert (first["title"], first["locations"]) == ("Senior Python Developer", "Київ")


def test_category_level_and_source_filters(vacancies: pd.DataFrame) -> None:
    assert _ids(dd.filter_catalog(vacancies, categories=["QA", "Java"])) == ["v3", "v4"]
    assert _ids(dd.filter_catalog(vacancies, levels=["senior"])) == ["v1", "v6"]
    assert _ids(dd.filter_catalog(vacancies, levels=[dd.NO_LEVEL])) == ["v5"]
    assert _ids(dd.filter_catalog(vacancies, sources=["djinni"])) == ["v2", "v4"]


def test_skills_can_be_required_together_or_one_of(vacancies: pd.DataFrame) -> None:
    both = dd.filter_catalog(vacancies, skills=["Docker", "Python"])
    either = dd.filter_catalog(vacancies, skills=["Docker", "Python"], all_skills=False)

    assert _ids(both) == ["v1", "v6"]
    assert _ids(either) == ["v1", "v2", "v3", "v6"]


def test_open_salary_remote_and_date_filters(vacancies: pd.DataFrame) -> None:
    assert "v4" not in _ids(dd.filter_catalog(vacancies, only_open=True))
    assert _ids(dd.filter_catalog(vacancies, with_salary=True)) == ["v1", "v2", "v4", "v6"]
    assert _ids(dd.filter_catalog(vacancies, remote_only=True)) == ["v1", "v3", "v6"]
    assert _ids(dd.filter_catalog(vacancies, listed_since=date(2026, 11, 7))) == ["v1", "v4", "v6"]


def test_a_minimum_salary_compares_with_the_top_of_the_range_and_drops_vacancies_without_one(
    vacancies: pd.DataFrame,
) -> None:
    assert _ids(dd.filter_catalog(vacancies, min_salary=3000)) == ["v1", "v6"]
    assert _ids(dd.filter_catalog(vacancies, min_salary=1)) == ["v1", "v2", "v4", "v6"]


def test_filters_combine(vacancies: pd.DataFrame) -> None:
    result = dd.filter_catalog(vacancies, skills=["Docker"], remote_only=True, levels=["senior"])

    assert _ids(result) == ["v1", "v6"]


@pytest.mark.parametrize(
    ("how", "expected"),
    [
        # the closed v4 comes after every open vacancy, whatever the order
        ("Нові спочатку", ["v6", "v1", "v2", "v3", "v5", "v4"]),
        ("Зарплата: від більшої", ["v6", "v1", "v2", "v3", "v5", "v4"]),  # no salary: newest first
        ("Зарплата: від меншої", ["v2", "v1", "v6", "v3", "v5", "v4"]),
        ("Більше навичок", ["v1", "v6", "v2", "v3", "v5", "v4"]),
        ("Назва А–Я", ["v6", "v2", "v5", "v3", "v1", "v4"]),
    ],
)
def test_the_catalog_sorts_in_each_order(
    vacancies: pd.DataFrame, how: str, expected: list[str]
) -> None:
    assert dd.sort_catalog(vacancies, how)["vacancy_id"].tolist() == expected


def test_of_two_listed_on_one_day_the_one_with_a_salary_comes_first(
    vacancies: pd.DataFrame,
) -> None:
    same = vacancies.assign(first_listed_on=date(2026, 11, 1))

    order = dd.sort_catalog(same, dd.NEWEST)["vacancy_id"].tolist()

    assert order[:3] == ["v1", "v6", "v2"]  # with a salary, then the more skills


def test_names_follow_the_ukrainian_alphabet_whatever_the_case_and_quotes(
    vacancies: pd.DataFrame,
) -> None:
    named = vacancies.assign(
        title=["яблуко", "«Інженер»", "Їжак", "Zeta", "Ґава", "Гуру"], is_open=True
    )

    titles = dd.sort_catalog(named, "Назва А–Я")["title"].tolist()

    assert titles == ["Zeta", "Гуру", "Ґава", "«Інженер»", "Їжак", "яблуко"]


def test_a_vacancy_without_a_company_is_last_by_company(vacancies: pd.DataFrame) -> None:
    named = vacancies.assign(company=["", "Beta", "acme", "Delta", "Gamma", "Омега"], is_open=True)

    order = dd.sort_catalog(named, "Компанія А–Я")["company"].tolist()

    assert order == ["acme", "Beta", "Delta", "Gamma", "Омега", ""]


def test_relevance_and_match_are_offered_only_to_a_selection_that_has_them(
    vacancies: pd.DataFrame,
) -> None:
    searched = dd.filter_catalog(vacancies, query="python")

    assert dd.sort_options(vacancies)[0] == dd.NEWEST
    assert dd.sort_options(searched)[0] == dd.RELEVANCE
    assert dd.sort_catalog(searched, dd.RELEVANCE)["vacancy_id"].tolist() == ["v1", "v2", "v6"]


def test_a_salary_reads_as_a_range_a_lower_bound_an_upper_bound_or_nothing() -> None:
    nbsp = "\u00a0"

    assert dd.salary_label(3000, 4500) == f"3{nbsp}000–4{nbsp}500 $"
    assert dd.salary_label(2000, None) == f"від 2{nbsp}000 $"
    assert dd.salary_label(None, 1500) == f"до 1{nbsp}500 $"
    assert dd.salary_label(2000, 2000) == f"2{nbsp}000 $"
    assert dd.salary_label(None, None) == "" and dd.salary_label(float("nan"), float("nan")) == ""


def test_skill_counts_describe_the_selection_not_the_whole_market(vacancies: pd.DataFrame) -> None:
    counts = dd.skill_counts(vacancies)

    assert counts["skill"].tolist() == ["Docker", "Python", "SQL", "Django", "Java"]
    assert counts["vacancies"].tolist() == [3, 3, 2, 1, 1]
    assert counts["share"].iloc[0] == pytest.approx(0.5)
    assert dd.skill_counts(vacancies.iloc[0:0]).empty
    assert dd.skill_counts(vacancies, top=2)["skill"].tolist() == ["Docker", "Python"]


def test_company_counts_skip_unnamed_vacancies(vacancies: pd.DataFrame) -> None:
    counts = dd.company_counts(vacancies)

    assert counts["company"].tolist() == ["Acme", "Beta", "Delta", "Gamma"]
    assert counts["vacancies"].tolist() == [2, 1, 1, 1]


def test_filter_options_are_alphabetical(vacancies: pd.DataFrame) -> None:
    assert dd.catalog_options(vacancies, "category") == [
        "DevOps", "Java", "Product Manager", "Python", "QA",
    ]  # fmt: skip
    assert dd.skill_options(vacancies) == ["Django", "Docker", "Java", "Python", "SQL"]


def test_names_are_ordered_a_to_z_then_the_ukrainian_alphabet_whatever_the_case() -> None:
    names = ["яблуко", "qa", "Інженер", "DevOps", "Єнот", "Ґава", "Гора", "Йод", "Іван", "Їжак"]

    assert dd.alphabetical([*names, ".NET", "android"]) == [
        ".NET", "android", "DevOps", "qa",
        "Гора", "Ґава", "Єнот", "Іван", "Інженер", "Їжак", "Йод", "яблуко",
    ]  # fmt: skip


def test_the_catch_all_names_close_the_list() -> None:
    assert dd.alphabetical(["Python", "Other", "Дизайн", "Інше", "QA"]) == [
        "Python", "QA", "Дизайн", "Other", "Інше",
    ]  # fmt: skip


def test_levels_are_offered_from_the_first_step_up_not_by_letter(vacancies: pd.DataFrame) -> None:
    offered = dd.catalog_options(
        vacancies.assign(seniority=["senior", "junior", "lead", "middle", "intern", ""]),
        "seniority",
    )

    assert offered == ["intern", "junior", "middle", "senior", "lead"]


def test_the_table_shows_readable_columns_with_the_salary_as_text_and_the_link_last(
    vacancies: pd.DataFrame,
) -> None:
    table = dd.catalog_table(dd.sort_catalog(vacancies, "Нові спочатку"))

    assert list(table.columns) == [
        "Назва", "Компанія", "Напрямок", "Рівень", "Зарплата", "Навички", "Де", "Джерело",
        "З'явилась", "Посилання",
    ]  # fmt: skip
    first = table.iloc[0]  # v6, the newest
    assert first["Назва"] == "DevOps Engineer" and first["Зарплата"] == f"5{NBSP}000–7{NBSP}000 $"
    assert first["Де"] == "віддалено" and first["Посилання"] == "https://example.com/v6"
    unnamed = table[table["Посилання"] == "https://example.com/v5"].iloc[0]
    assert unnamed["Рівень"] == "—"  # v5 names no level


@pytest.mark.parametrize("start", ["=", "+", "-", "@"])
def test_the_downloaded_file_never_starts_a_spreadsheet_formula(start: str) -> None:
    frame = catalog().head(1).assign(seniority="x", salary_top=None)
    frame["title"] = f"{start}HYPERLINK(1)"

    text = dd.catalog_csv(frame).decode("utf-8-sig")

    assert f"\n'{start}HYPERLINK(1)," in text


def test_the_downloaded_file_opens_in_excel_and_leads_with_the_match(
    vacancies: pd.DataFrame,
) -> None:
    data = dd.catalog_csv(vacancies.assign(match=0.4))

    assert data.startswith(b"\xef\xbb\xbf")  # the mark by which Excel reads UTF-8
    lines = data.decode("utf-8-sig").splitlines()
    assert lines[0].startswith("Збіг, %,") or lines[0].startswith('"Збіг, %",')
    assert lines[1].startswith("40,")


def test_where_says_the_city_and_whether_it_is_remote() -> None:
    assert dd.where_label("Київ", True) == "Київ · віддалено"
    assert dd.where_label("Київ", False) == "Київ"
    assert dd.where_label("", True) == "віддалено" and dd.where_label("", None) == ""


def test_a_row_names_at_most_six_skills_and_counts_the_rest() -> None:
    frame = catalog()
    frame.at[0, "skills"] = list("ABCDEFGH")

    table = dd.catalog_table(frame.assign(seniority="x", salary_top=None))

    assert table.iloc[0]["Навички"] == "A, B, C, D, E, F +2"


def test_the_median_salary_uses_the_middle_of_each_range(vacancies: pd.DataFrame) -> None:
    assert dd.median_salary(vacancies) == pytest.approx(2875)  # 1500, 2000, 3750, 6000
    assert dd.median_salary(vacancies[vacancies["salary_top"].isna()]) is None


def test_novelty_counts_the_days_up_to_the_newest_listing(vacancies: pd.DataFrame) -> None:
    assert dd.listed_within(vacancies, 1) == 1  # only 9 November
    assert dd.listed_within(vacancies, 2) == 2  # 9 and 8
    assert dd.listed_within(vacancies, 3) == 3  # 9, 8 and 7 (the closed v4 counts too)
    assert dd.listed_within(vacancies, 30) == 6
    assert dd.listed_within(vacancies.iloc[0:0], 7) == 0


def test_missing_locations_read_as_empty_text(tmp_path: Path) -> None:
    write_catalog(tmp_path)
    path = tmp_path / dd.CATALOG_FILE
    frame = pd.read_parquet(path)
    frame["locations"] = None
    frame.to_parquet(path, index=False)

    loaded = dd.read_catalog(tmp_path)

    assert loaded is not None and (loaded["locations"] == "").all()


# ---- the home page: breakdowns, directions, runs -------------------------------------------------
def test_a_metric_is_split_by_source_with_the_biggest_first(
    frames: dict[str, pd.DataFrame],
) -> None:
    daily, order = dd.daily_breakdown(frames["fct_market_daily"], "open_vacancies", "source")

    assert order == ["dou", "djinni"]  # dou has 22 open vacancy-days, djinni 11
    pivot = daily.pivot(index="date", columns="series", values="value")
    assert pivot["dou"].tolist() == [10, 12] and pivot["djinni"].tolist() == [6, 5]


def test_the_tail_of_a_breakdown_is_folded_into_others(frames: dict[str, pd.DataFrame]) -> None:
    daily, order = dd.daily_breakdown(
        frames["fct_market_daily"], "open_vacancies", "category", top=1
    )

    assert order == ["Python", dd.OTHER]
    assert daily[daily["series"] == dd.OTHER]["value"].tolist() == [6, 5]  # QA, folded


def test_a_source_is_never_folded_and_an_unknown_level_is_named() -> None:
    market = pd.DataFrame(
        {
            "date": [date(2026, 11, 1)] * 3,
            "source": ["dou", "djinni", "dou"],
            "seniority": ["unknown", "senior", "unknown"],
            "category": ["a", "b", "c"],
            "open_vacancies": [5, 3, 2],
        }
    )

    _, by_source = dd.daily_breakdown(market, "open_vacancies", "source", top=1)
    _, by_level = dd.daily_breakdown(market, "open_vacancies", "seniority")

    assert by_source == ["dou", "djinni"] and by_level == ["не вказано", "senior"]


def test_the_biggest_directions_come_with_their_share_and_top_skills(
    frames: dict[str, pd.DataFrame],
) -> None:
    with_skills = dd.direction_stats(frames["fct_market_daily"], catalog())
    without = dd.direction_stats(frames["fct_market_daily"])

    assert with_skills["category"].tolist() == ["Python", "QA"]
    assert with_skills["open"].tolist() == [12, 5]
    assert with_skills["share"].iloc[0] == pytest.approx(12 / 17)
    assert with_skills["skills"].iloc[0] == ["Python", "Django", "Docker"]
    assert with_skills["skills"].iloc[1] == ["Docker", "SQL"]
    assert without["skills"].iloc[0] == []
    assert dd.direction_stats(frames["fct_market_daily"].iloc[0:0]).empty


def test_the_runs_are_squares_oldest_first_with_a_tone() -> None:
    from tests.dashboard_fixtures import STATUS

    states = dd.run_states(STATUS)

    assert states == [("2026-11-08: failed", "bad"), ("2026-11-09: success", "ok")]
    assert dd.run_states(STATUS, last=1) == [("2026-11-09: success", "ok")]
    assert dd.run_states({}) == []


def test_a_long_selection_is_shortened_for_a_tag() -> None:
    assert dd.short_list([]) == "" and dd.short_list(["a"]) == "a"
    assert dd.short_list(["a", "b"]) == "a, b" and dd.short_list(["a", "b", "c", "d"]) == "a, b +2"
    assert dd.short_list(["a", "b", "c", "d"], 3) == "a, b, c +1"


# ---- the vacancy next to the market, parts of a whole, activity -------------------------
def _market_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "date": [date(2026, 11, 1)] * 2 + [date(2026, 11, 2)] * 6,
            "source": ["dou", "djinni"] * 4,
            "category": ["Python", "Python", "QA", "Java", "Go", "Rust", "C++", "PHP"],
            "seniority": ["senior"] * 8,
            "open_vacancies": [99, 99, 10, 9, 8, 7, 6, 5],
        }
    )


def test_skill_shares_map_names_to_the_months_share() -> None:
    frames = tables()

    shares = dd.skill_shares(frames["fct_skill_demand_monthly"], frames["dim_skill"], month=NOV)

    assert shares == {"Python": 0.6667, "Django": 0.6667, "Docker": 0.6667, "SQL": 0.3333}
    other_month = date(2020, 1, 1)
    assert (
        dd.skill_shares(frames["fct_skill_demand_monthly"], frames["dim_skill"], month=other_month)
        == {}
    )


def _loaded_catalog(tmp_path: Path) -> pd.DataFrame:
    write_catalog(tmp_path)
    loaded = dd.read_catalog(tmp_path)
    assert loaded is not None
    return loaded


def test_a_vacancy_is_compared_with_the_skills_market_and_its_direction(tmp_path: Path) -> None:
    vacancies = _loaded_catalog(tmp_path)
    row = vacancies[vacancies["vacancy_id"] == "v1"].iloc[0]

    result = dd.vacancy_analysis(row, vacancies, {"Python": 0.7, "Django": 0.2, "Docker": 0.4})

    assert [s["skill"] for s in result["skills"]] == ["Python", "Docker", "Django"]  # by share
    assert [s["required"] for s in result["skills"]] == [True, False, True]
    assert result["salary"]["mid"] == 3750.0
    assert result["salary"]["peer_median"] is None  # fewer than PEER_MIN salaries in the direction
    assert result["similar"] == 0  # the vacancy itself is not its own neighbour


def test_a_skill_the_market_does_not_know_has_no_share_and_sorts_last(tmp_path: Path) -> None:
    vacancies = _loaded_catalog(tmp_path)
    row = vacancies[vacancies["vacancy_id"] == "v1"].iloc[0]

    result = dd.vacancy_analysis(row, vacancies, {"Python": 0.7})

    assert result["skills"][0]["skill"] == "Python"
    assert [s["share"] for s in result["skills"][1:]] == [None, None]


def test_a_ring_has_at_most_top_plus_one_parts_and_folds_the_rest() -> None:
    shares = dd.latest_shares(_market_frame(), "category", top=4)

    assert shares["label"].tolist() == ["QA", "Java", "Go", "Rust", dd.OTHER]
    assert shares["value"].tolist() == [10, 9, 8, 7, 11]  # the first day is not counted
    assert shares["share"].sum() == pytest.approx(1.0)
    assert dd.latest_shares(_market_frame().iloc[0:0], "category").empty


def test_the_activity_grid_ends_today_and_levels_follow_the_steps() -> None:
    today = date(2026, 11, 10)  # a Tuesday
    grid = dd.activity_grid({"2026-11-10": 3, "2026-11-09": 1, "2026-11-08": 0}, today, weeks=2)

    assert grid["date"].iloc[-1] == today and grid["week"].max() == 1
    assert grid["weekday"].iloc[0] == 0 and len(grid) == 7 + 2  # a Monday, one week and Mon-Tue
    by_day = dict(zip(grid["date"], grid["level"], strict=True))
    assert by_day[today] == 2 and by_day[date(2026, 11, 9)] == 1 and by_day[date(2026, 11, 8)] == 0


def test_a_page_stays_inside_the_list() -> None:
    assert dd.page_of(40, 0, 15) == (0, 0, 15)
    assert dd.page_of(40, 2, 15) == (2, 30, 40)  # the last page is the short one
    assert dd.page_of(40, 9, 15) == (2, 30, 40)  # past the end: the last page
    assert dd.page_of(40, -3, 15) == (0, 0, 15)
    assert dd.page_of(0, 0, 15) == (0, 0, 0)  # an empty list has one empty page


def test_the_age_of_the_export_in_words_and_a_clock_that_is_a_little_behind() -> None:
    now = datetime(2026, 11, 18, 12, 0, tzinfo=UTC)

    assert dd.age_minutes("2026-11-18T11:48:00+00:00", now) == 12
    assert dd.age_minutes("2026-11-18T11:00:00", now) == 60  # no zone: UTC, as the exports are
    assert dd.age_minutes("2026-11-18T12:05:00+00:00", now) == 0  # never negative
    assert [dd.age_text(m) for m in (0, 12, 59, 60, 300, 47 * 60, 48 * 60, 5 * 24 * 60)] == [
        "щойно", "12 хв тому", "59 хв тому", "1 год тому", "5 год тому", "47 год тому",
        "2 дн тому", "5 дн тому",
    ]  # fmt: skip


def test_a_city_abroad_counts_for_its_country_too(vacancies: pd.DataFrame) -> None:
    moved = vacancies.assign(
        locations=["Варшава (Польща)", "Польща, Варшава (Польща)", "Київ", "", "", ""]
    )

    assert _ids(dd.filter_catalog(moved, cities=["Польща"])) == ["v1", "v2"]
    assert _ids(dd.filter_catalog(moved, cities=["Варшава (Польща)"])) == ["v1", "v2"]
    counts = dd.city_counts(moved)
    assert (counts["Польща"], counts["Варшава (Польща)"]) == (2, 2)


def test_a_remote_country_is_filtered_as_the_country(vacancies: pd.DataFrame) -> None:
    moved = vacancies.assign(locations=["Poland (remote)", "Польща", "Київ", "", "", ""])

    assert _ids(dd.filter_catalog(moved, cities=["Польща"])) == ["v1", "v2"]
    assert dd.city_options(moved) == ["Київ", "Польща"]


def test_the_last_days_are_counted_by_the_calendar_not_by_rows() -> None:
    days = pd.to_datetime(["2026-11-01", "2026-11-20", "2026-11-24", "2026-11-30", "2026-11-30"])
    market = pd.DataFrame({"date": days})

    assert dd.last_days(market, 7) == list(days[[2, 3]])
    assert dd.last_days(market, 30) == list(days[:4])
    assert dd.last_days(market.iloc[:0], 7) == []


def _days(open_: list[int], new: list[int], closed: list[int]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "date": pd.date_range("2026-11-20", periods=len(open_)),
            "open_vacancies": open_, "new_vacancies": new, "closed_vacancies": closed,
        }
    )  # fmt: skip


def test_the_figures_of_the_last_day_are_set_against_the_day_and_the_week_before() -> None:
    totals = _days([100] * 8 + [1110], [10] * 8 + [14], [5] * 8 + [2])

    assert dd.day_notes(totals) == (
        "+1\u00a0010 до вчора",
        "середнє за тиждень: 10",
        "середнє за тиждень: 5",
    )


def test_a_fall_of_open_vacancies_has_a_minus_and_one_day_has_no_notes() -> None:
    assert dd.day_notes(_days([100, 97], [1, 1], [4, 4]))[0] == "\u22123 до вчора"
    assert dd.day_notes(_days([100], [1], [1])) == ("", "", "")
