import re

from jobmarket import dashboard_dots as dots
from jobmarket import dashboard_theme as t

DAY = r'<g class="(dw-day(?: dw-day-last)?)">'  # one spoke of the ring of days


def _fills(svg: str) -> list[str]:
    return re.findall(r'<circle[^>]* fill="([^"]+)"', svg)


def test_a_ring_lights_the_share_of_its_dots_and_says_the_percent() -> None:
    svg = dots.ring(0.25, "ціль дня", colour="#111111", dots=36)

    assert _fills(svg).count("#111111") == 2 * 9  # a quarter of 36, on both circles
    assert ">25%</text>" in svg and 'aria-label="ціль дня: 25%"' in svg


def test_a_ring_is_clamped_to_a_valid_share() -> None:
    assert ">0%</text>" in dots.ring(-3, "x") and ">100%</text>" in dots.ring(7, "x")
    assert dots.REST not in _fills(dots.ring(7, "x"))  # full: no unlit dot


def test_the_days_ring_scales_to_the_busiest_day_and_a_dot_means_the_same_everywhere() -> None:
    html = dots.days_ring(
        ["01.11", "02.11"], [("dou", "#111111", [60, 30]), ("djinni", "#222222", [60, 0])], rows=12
    )

    fills = _fills(html)
    assert fills.count("#111111") == 6 + 3 and fills.count("#222222") == 6  # 10 per dot
    assert "<title>02.11 · разом 30&#10;dou: 30</title>" in html  # real numbers, not dots
    assert "вакансій" not in html and "на крапку ≈ 10<" in html


def test_a_small_part_of_a_spoke_keeps_one_dot_and_a_zero_gets_none() -> None:
    html = dots.days_ring(
        ["d"], [("a", "#111111", [1000]), ("b", "#222222", [1]), ("c", "#333333", [0])], rows=9
    )

    fills = _fills(html)
    assert fills.count("#222222") == 1 and fills.count("#333333") == 0
    assert fills.count("#111111") + fills.count("#222222") <= 9  # never longer than the spoke


def test_a_dot_of_a_days_ring_never_stands_for_less_than_one() -> None:
    html = dots.days_ring(["d"], [("a", "#111111", [3])], rows=9, unit="вакансій")

    assert _fills(html).count("#111111") == 3  # not nine dots for three vacancies
    assert "вакансій на крапку ≈ 1<" in html


def test_a_days_ring_without_data_is_an_empty_figure_not_an_error() -> None:
    assert "немає даних" in dots.days_ring([], []) and "<circle" not in dots.days_ring([], [])
    assert "<circle" not in dots.days_ring(["d"], [("a", "#111111", [0])])


def test_a_hovered_day_takes_the_centre_from_the_latest_one_without_has() -> None:
    """Safari does not restyle ``:has(:hover)`` inside an SVG: two days stood in the centre."""
    svg = dots.days_ring(["01.11", "02.11"], [("a", "#111111", [1.0, 2.0])])
    css = t.css()

    assert svg.rfind('class="dw-day dw-day-last"') > svg.rfind('class="dw-day"')
    assert ".dw-day:hover ~ .dw-day-last .dw-day-info" in css and ":has(.dw-day" not in css


def test_a_ring_of_few_days_makes_each_spoke_of_several_lanes_of_dots() -> None:
    html = dots.days_ring(["d"], [("a", "#111111", [27])], rows=9, lanes=3, unit="вакансій")

    places = re.findall(r'<circle cx="([^"]+)" cy="([^"]+)" r="[^"]+" fill="#111111"', html)
    assert len(places) == 27 == len(set(places))  # side by side, never on top of each other
    assert "вакансій на крапку ≈ 1<" in html  # a finer dot than one lane could show


def test_the_lanes_of_a_spoke_hold_no_more_than_they_can() -> None:
    html = dots.days_ring(["d"], [("a", "#111111", [1000]), ("b", "#222222", [1])], rows=9, lanes=2)

    fills = _fills(html)
    assert fills.count("#222222") == 1 and fills.count("#111111") == 17


def test_a_ring_of_a_week_spreads_its_days_round_the_whole_circle() -> None:
    days = [f"{d:02d}.11" for d in range(1, 8)]

    week = dots.days_ring(days, [("a", "#111111", [9] * 7)], slots=7)
    few = dots.days_ring(days, [("a", "#111111", [9] * 7)])

    assert dots.REST not in _fills(week)  # no empty place
    assert _fills(few).count(dots.REST) == 7 * 9  # by default a ring has at least fourteen


def test_a_waffle_always_has_a_hundred_dots_and_keeps_a_tiny_part() -> None:
    svg = dots.waffle([("a", "#111111", 995), ("b", "#222222", 4), ("c", "#333333", 1)])

    fills = _fills(svg)
    assert len(fills) == 100
    assert fills.count("#222222") >= 1 and fills.count("#333333") >= 1  # it exists: it is shown
    assert "a: 995 (100%)" in svg or "a: 995 (99%)" in svg  # the tooltip has the true share


def test_a_waffle_of_thirds_adds_up() -> None:
    fills = _fills(dots.waffle([("a", "#1", 1), ("b", "#2", 1), ("c", "#3", 1)]))

    assert len(fills) == 100 and sorted(fills.count(c) for c in ("#1", "#2", "#3")) == [33, 33, 34]


def test_names_are_escaped_everywhere() -> None:
    for svg in (
        dots.ring(0.5, "<b>x</b>"),
        dots.waffle([("<b>x</b>", "#111111", 1)]),
        dots.days_ring(
            ["<b>d</b>"], [("<b>x</b>", "#111111", [1])], caption="<b>c</b>", unit="<b>u</b>"
        ),
        dots.spark([1, 2], caption="<b>x</b>"),
    ):
        assert "<b>" not in svg and "&lt;b&gt;" in svg


def test_a_spark_line_marks_now_with_a_bigger_dot_and_survives_a_flat_series() -> None:
    svg = dots.spark([5, 5, 5], colour=t.ACCENT)

    radii = re.findall(r' r="([^"]+)"', svg)
    assert len(radii) == 3 and float(radii[-1]) > float(radii[0])
    assert "<circle" not in dots.spark([])


def test_the_centre_of_a_days_ring_holds_every_day_and_shows_the_latest_one() -> None:
    html = dots.days_ring(
        ["01.11", "02.11"],
        [("dou", "#111111", [6000, 3000]), ("djinni", "#222222", [1378, 0])],
        caption="відкриті",
        unit="вакансій",
    )

    days = re.findall(DAY, html)
    assert days == ["dw-day", "dw-day dw-day-last"]  # only the latest is shown before a hover
    assert ">7\u00a0378</text>" in html and ">3\u00a0000</text>" in html
    assert ">відкриті</text>" in html  # what the centre counts
    assert "вакансій на крапку ≈ 820<" in html  # and what a dot stands for, in words


def test_the_key_beside_a_days_ring_splits_the_latest_day() -> None:
    html = dots.days_ring(
        ["01.11", "02.11"], [("dou", "#111111", [1, 30]), ("djinni", "#222222", [99, 10])]
    )

    assert html.count("dw-key-row") == 2 and ">75%</b>" in html and ">25%</b>" in html
    assert "02.11 · останній день" in html


def test_a_days_ring_keeps_a_month_and_always_names_the_latest_day() -> None:
    days = [f"{d:02d}.10" for d in range(1, 31)] + [f"{d:02d}.11" for d in range(1, 11)]
    html = dots.days_ring(days, [("a", "#111111", [10.0] * 40)])

    assert len(re.findall(DAY, html)) == 30
    assert "10.10" not in html and "11.10 · разом" in html
    axis = re.findall(r'<text class="dw-dot-axis dw-day-tick"[^>]*>([^<]+)</text>', html)
    assert "10.11" in axis and "09.11" not in axis and len(axis) <= 8


def test_the_key_names_each_part_with_its_share_and_value() -> None:
    html = dots.key([("djinni", "#111111", 6271), ("<b>dou</b>", "#222222", 1107)])

    assert html.count("dw-key-row") == 2 and ">85%</b>" in html and "6\u00a0271" in html
    assert "<b>dou</b>" not in html and "&lt;b&gt;dou&lt;/b&gt;" in html
    assert dots.key([]) == ""


def test_a_balance_puts_arrivals_above_the_axis_and_departures_below_it() -> None:
    svg = dots.balance(
        ["01.11", "02.11"], ("Нові", "#111111", [20, 0]), ("Закриті", "#222222", [10, 30]), rows=6
    )

    ups = [float(y) for y in re.findall(r'cy="([\d.]+)"[^>]* fill="#111111"', svg)]
    downs = [float(y) for y in re.findall(r'cy="([\d.]+)"[^>]* fill="#222222"', svg)]
    axis = float(re.search(r'<line [^>]*y1="([\d.]+)"', svg).group(1))  # type: ignore[union-attr]
    assert ups and all(y < axis for y in ups) and downs and all(y > axis for y in downs)
    assert len(downs) == 2 + 6  # 10 is a third of the peak 30: two dots; 30 fills six
    assert ">30</text>" in svg and "02.11 · Закриті: 30" in svg


def test_a_balance_without_data_is_an_empty_figure() -> None:
    assert "<circle" not in dots.balance([], ("a", "#1", []), ("b", "#2", []))
    assert "<circle" not in dots.balance(["d"], ("a", "#1", [0]), ("b", "#2", [0]))


def test_a_flow_row_has_closed_on_the_left_new_on_the_right_and_the_numbers_at_the_ends() -> None:
    html = dots.flow(
        ["12.11", "13.11"], [361, 20], [163, 0], new_colour="#111111", closed_colour="#222222"
    )

    assert html.count("dw-flow-row") == 2 and "одна крапка ≈ 26" in html  # 361 / 14
    assert html.count("background:#111111") == 14 + 1  # the peak fills 14, 20 keeps one
    assert html.count("background:#222222") == 6  # 163 is 6 dots, 0 has none
    assert ">361</b>" in html and ">163</b>" in html
    assert 'style="--dw-n:14"' in html  # the stylesheet sizes every dot from this


def test_a_flow_without_data_is_empty_and_names_are_escaped() -> None:
    assert dots.flow([], [], [], new_colour="#1", closed_colour="#2") == ""
    assert "<b>d</b>" not in dots.flow(["<b>d</b>"], [1], [1], new_colour="#1", closed_colour="#2")


def test_a_share_bar_has_a_segment_per_part_as_wide_as_its_share() -> None:
    html = dots.share_bar([("dou", "#111111", 25.0), ("<b>djinni</b>", "#222222", 75.0)])

    assert html.count("<span") == 2
    assert "width:25.00%;background:#111111" in html and "width:75.00%;background:#222222" in html
    assert 'title="dou: 25%"' in html and "<b>djinni</b>" not in html  # the name is escaped


def test_a_share_bar_of_nothing_is_nothing() -> None:
    assert dots.share_bar([]) == "" and dots.share_bar([("dou", "#111111", 0.0)]) == ""
