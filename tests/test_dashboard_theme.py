import re
from pathlib import Path

from jobmarket import dashboard_theme as t


def test_the_stylesheet_carries_the_surface_and_the_accent() -> None:
    css = t.css()

    assert css.startswith("<style>") and css.endswith("</style>")
    assert f"--bg: {t.BG}" in css and f"--accent: {t.ACCENT}" in css


def test_the_stylesheet_has_balanced_braces() -> None:
    assert t.css().count("{") == t.css().count("}")


def test_a_pill_pairs_a_word_with_an_icon_so_state_is_not_colour_alone() -> None:
    for tone, icon in (("ok", "✓"), ("warn", "▲"), ("bad", "✕"), ("neutral", "●")):
        html = t.pill("текст", tone)
        assert icon in html and "текст" in html


def test_an_unknown_tone_falls_back_to_neutral() -> None:
    assert "●" in t.pill("x", "nonsense")


def test_text_is_escaped_in_every_piece() -> None:
    nasty = '<script>alert("x")</script>'

    for html in (
        t.pill(nasty), t.hero(nasty, nasty, [t.pill(nasty)]), t.section(nasty, 1),
        t.card_title(nasty, nasty),
    ):  # fmt: skip
        assert "<script>" not in html


def test_a_page_has_one_heading_and_optional_chips() -> None:
    plain = t.hero("Вакансії · каталог")
    full = t.hero("Вакансії · каталог", "підзаголовок", [t.pill("ok", "ok")])

    assert plain.count("<h1") == 1 and '<h1 class="dw-page">Вакансії · каталог</h1>' in plain
    assert plain.count("Вакансії") == 1 and "dw-pills" not in plain
    assert "підзаголовок" in full and "dw-pills" in full


def test_the_home_heading_is_the_big_one() -> None:
    assert '<h1 class="dw-title">Ринок</h1>' in t.hero("Ринок", display=True)


def test_a_section_label_is_numbered_with_two_digits() -> None:
    assert "<b>07</b>" in t.section("Показники", 7) and "<b>" not in t.section("Показники")


def test_chart_colours_are_four_fixed_ones_and_the_muted_mark_is_not_one_of_them() -> None:
    assert t.SERIES == ("#E85002", "#2E8FD0", "#2FB5A3", "#E3C34F")  # orange leads
    assert t.MUTED_MARK not in t.SERIES and len(set(t.SERIES)) == 4
    assert all(re.fullmatch(r"#[0-9A-F]{6}", colour) for colour in (*t.SERIES, t.ACCENT, t.BG))


def _luminance(hex_colour: str) -> float:
    channels = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(a: str, b: str) -> float:
    high, low = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_text_and_marks_are_readable_on_the_surfaces() -> None:
    for surface in (t.BG, t.CARD):
        assert _contrast(t.INK_3, surface) >= 4.5  # muted text
        assert _contrast(t.INK, surface) >= 7
    for mark in (*t.SERIES, t.MUTED_MARK):
        assert _contrast(mark, t.CARD) >= 3  # a mark needs 3:1
    for text_colour in (t.ACCENT, *t.DOMAINS.values()):
        assert _contrast(text_colour, t.CARD) >= 4.5  # these are worn by small text


def test_the_page_is_near_black_like_githubs_and_the_text_light() -> None:
    assert t.BG == "#0D1117" and t.CARD == "#161B22"  # GitHub's canvas and its card
    assert _luminance(t.BG) < 0.01 and _luminance(t.CARD) < 0.02
    assert _luminance(t.INK) > 0.8  # light text on it


def test_a_block_has_the_ink_that_reads_on_it() -> None:
    assert _contrast(t.ON_BLOCK, t.SILVER) >= 7 and _contrast(t.ON_BLOCK, t.ACCENT) >= 4.5
    assert _contrast("#FFFFFF", t.GRAPHITE) >= 7  # the graphite block: white


def test_skill_tags_mark_the_required_ones_and_escape_the_text() -> None:
    html = t.chips(["Python", "<b>x</b>", "SQL"], ["Python"])

    assert '<span class="dw-chip req">Python</span>' in html
    assert '<span class="dw-chip">SQL</span>' in html and "<b>" not in html
    assert t.chips([]) == ""


def test_a_fact_list_leaves_out_empty_values_and_escapes_the_rest() -> None:
    html = t.facts([("Компанія", "Acme <i>"), ("Де", ""), ("Рівень", "senior")])

    assert "<dt>Компанія</dt><dd>Acme &lt;i&gt;</dd>" in html and "Де" not in html
    assert t.facts([("a", "")]) == ""


def test_a_sidebar_label_is_escaped() -> None:
    assert "&lt;" in t.side_label("<x>") and "dw-side-label" in t.side_label("Пошук")


def test_the_style_is_soft_signal_a_heavy_grotesque_dot_numbers_and_three_colours() -> None:
    css = t.css()

    assert "'Inter'" in css and "'Doto'" in css and "font-weight: 800" in css
    assert (t.SILVER, t.ACCENT, t.GRAPHITE) == ("#A7A7A7", "#E85002", "#333333")  # three colours
    assert _contrast(t.ACCENT, t.CARD) >= 4.5  # what small text needs
    assert f"--silver: {t.SILVER}" in css and f"--graphite: {t.GRAPHITE}" in css
    assert "--powder" not in css and "--violet" not in css and "--lavender" not in css
    assert "clip-path: polygon" not in css  # no stepped corners
    assert 'content: "$ "' not in css and 'content: "// "' not in css  # no terminal props
    assert "counter(dw-sec, decimal-leading-zero)" in css  # sections number themselves
    assert "prefers-reduced-motion" in css


def test_the_menu_has_no_panel_of_its_own() -> None:
    css = t.css()

    assert '[data-testid="stSidebar"] { background: transparent; border-right: 0; }' in css


def test_bracket_statistics_are_escaped_and_arrive_one_after_another() -> None:
    html = t.stats([("Відкрито", "6 710"), ("<b>x</b>", "1")])

    assert "<em>Відкрито:</em><b>6 710</b>" in html and "<b>x</b>" not in html
    assert 'style="--i:0"' in html and 'style="--i:1"' in html


def test_the_pulse_strip_has_a_square_per_run_with_a_label() -> None:
    html = t.pulse([("09.11: success", "ok"), ("10.11: failed", "bad"), ("x", "nonsense")])

    assert html.count("<span") == 3 and 'class="ok"' in html and 'class="bad"' in html
    assert 'title="09.11: success"' in html and 'class="neutral"' in html


def test_a_legend_lists_the_series_with_their_colours_in_order() -> None:
    html = t.legend(["dou", "<i>djinni</i>"], [t.SERIES[0], t.SERIES[1]])

    assert html.index("dou") < html.index("djinni") and t.SERIES[1] in html
    assert "<i>djinni</i>" not in html  # the name is escaped


def test_the_typed_line_has_its_whole_text_for_readers() -> None:
    html = t.typed("вакансії · навички")

    assert "вакансії · навички" in html and "--chars:18ch" in html


def test_a_hero_can_type_its_subtitle() -> None:
    assert "dw-typed" in t.hero("a", "line", typed_subtitle=True)
    assert "dw-typed" not in t.hero("a", "line")


def test_a_direction_tile_shows_its_share_and_skills_and_is_escaped() -> None:
    html = t.direction_tile(2, "<QA>", "294", 0.07, ["Python", "SQL"])

    assert "&lt;QA&gt;" in html and "294" in html and "width:7%" in html
    assert "Python" in html and 'style="--i:2"' in html
    assert "width:2%" in t.direction_tile(0, "x", "1", 0.0, [])  # never an invisible meter
    assert "width:100%" in t.direction_tile(0, "x", "1", 7.0, [])


def test_a_vacancy_tile_says_when_the_company_or_salary_is_missing() -> None:
    bare = t.vacancy_tile(0, "Dev", "", "", [])
    full = t.vacancy_tile(1, "Dev", "Acme", "2 000 $", ["Python"])

    assert "компанія не вказана" in bare and "dw-vac-pay" not in bare
    assert "Acme" in full and "2 000 $" in full and "Python" in full


def test_active_filters_are_shown_as_tags_or_as_a_quiet_note() -> None:
    assert "фільтри не задано" in t.active_filters([])
    tags = t.active_filters([("Джерело", "dou"), ("Пошук", "<x>")])

    assert tags.count("dw-tag") == 2 and "Джерело: dou" in tags and "&lt;x&gt;" in tags


def test_a_count_badge_is_empty_for_zero() -> None:
    assert t.count_badge(0) == "" and ">3<" in t.count_badge(3)


def test_the_motion_has_a_way_out_and_filters_have_an_active_look() -> None:
    css = t.css()

    assert "prefers-reduced-motion" in css and "animation: none !important" in css
    assert 'button[kind="pillsActive"]' in css and 'has([data-baseweb="tag"])' in css


def test_the_pet_card_shows_the_stage_level_and_a_bounded_experience_bar() -> None:
    html = t.pet("<svg></svg>", "Жабеня <b>", 3, 0.4, "40 / 100 XP", ["серія: 2 дн."])

    assert "<svg></svg>" in html and "рівень 3" in html and "width:40%" in html
    assert "&lt;b&gt;" in html and "серія: 2 дн." in html
    assert "width:2%" in t.pet("", "x", 1, 0.0, "", []) and "width:100%" in t.pet(
        "", "x", 1, 3.0, "", []
    )


def test_medals_light_the_earned_ones_and_carry_the_hint() -> None:
    html = t.medals([("Перший крок", "дайте відповідь", True), ("Оффер <i>", "мрія", False)])

    assert html.count('class="dw-medal on"') == 1 and html.count('<span class="dw-medal') == 2
    assert 'title="дайте відповідь"' in html and "&lt;i&gt;" in html


def test_the_frog_has_its_motion_and_the_page_is_never_dimmed_during_a_rerun() -> None:
    css = t.css()

    assert "@keyframes dw-bob" in css and "@keyframes dw-blink-lid" in css
    assert '[data-stale="true"] { opacity: 1 !important' in css  # smoother reruns


def test_every_font_size_comes_from_the_one_scale() -> None:
    """Twenty-one ad-hoc sizes made the page look out of proportion; there are six steps now."""
    css = t.css()
    sizes = re.findall(r"font-size:\s*([^;}]+)", css)

    assert sizes and all(
        s.strip().startswith("var(--fs-") or s.strip().endswith("em") for s in sizes
    ), sizes
    steps = re.findall(r"--fs-([a-z0-9]+):\s*([0-9.]+)rem", css)
    assert [name for name, _ in steps] == ["xs", "sm", "md", "lg", "xl", "2xl"]
    values = [float(v) for _, v in steps]
    assert values == sorted(values) and values[0] >= 0.75 and values[-1] <= 2.5


def test_the_spacing_scale_is_used_for_the_main_boxes() -> None:
    css = t.css()

    assert "--s4: 1rem" in css and "padding: var(--s4)" in css


def test_cards_in_a_row_are_as_tall_as_the_tallest_and_the_menu_sections_cannot_be_folded() -> None:
    css = t.css()

    assert '[data-testid="stHorizontalBlock"] { align-items: stretch; }' in css
    assert "height: 100%" in css and "min-height: 8rem" in css
    assert '[data-testid="stNavSectionHeader"] { pointer-events: none' in css
    assert (
        '[data-testid="stNavSectionHeader"] [data-testid="stIconMaterial"] { display: none; }'
        in css
    )


# ---- colours per part of the product, the avatar, a to-do, key caps, a vacancy's skills ------
def test_a_section_and_stats_wear_the_colour_of_their_domain() -> None:
    assert 'class="dw-section dw-d-jobs"' in t.section("Вакансії", domain="jobs")
    assert "dw-d-" not in t.section("Без розділу")
    assert "dw-d-" not in t.section("Вигадане", domain="nowhere")  # unknown: no class at all
    assert "dw-d-market" in t.stats([("Відкрито", "1")], "market")
    assert set(t.DOMAINS) == {"jobs", "grow", "market", "system"}


def test_a_todo_says_where_it_leads_and_escapes_the_text() -> None:
    html = t.todo("Практика", "<b>5</b> відповідей", "grow")

    assert "dw-d-grow" in html and "Практика" in html
    assert "<b>5</b>" not in html and "&lt;b&gt;5&lt;/b&gt;" in html


def test_the_avatar_shows_the_name_level_and_a_bounded_bar() -> None:
    low = t.avatar("<svg></svg>", "Ярослав", 3, "Жабеня", 0.0, ["серія 2 дн."])
    high = t.avatar("<svg></svg>", "<i>x</i>", 3, "Жабеня", 7.0, [])

    assert "Ярослав" in low and "рівень 3" in low and "серія 2 дн." in low
    assert 'style="width:2%"' in low  # an empty bar still shows a sliver
    assert 'style="width:100%"' in high and "<i>x</i>" not in high


def test_key_caps_are_one_per_key_and_escaped() -> None:
    html = t.kbd("g", "<")

    assert html.count('class="dw-kbd"') == 2 and "&lt;" in html


def test_skill_rows_mark_required_known_and_unknown_share() -> None:
    html = t.skill_rows(
        [
            {"skill": "Python", "share": 0.5, "required": True, "mine": True},
            {"skill": "Rust", "share": None, "required": False, "mine": False},
        ]
    )

    assert html.count("dw-skillrow") == 2 and html.count(" req") == 1
    assert 'class="dw-name mine">Python' in html and "50% ринку" in html
    assert "— ринку" in html and 'style="width:0%"' in html  # no share: no bar, an honest dash


def test_an_arrival_animation_only_plays_while_the_page_is_entering() -> None:
    css = t.css()
    arrivals = ("dw-type", "dw-grow")
    rules = re.findall(r"([^{}]+)\{([^{}]*animation:[^{}]*)\}", css)
    arriving = [(sel.strip(), body) for sel, body in rules if any(a in body for a in arrivals)]

    assert arriving  # the arrivals exist ...
    # ... but never on their own: a rerun after a click would play them again and read as lag
    assert all(sel.startswith("html.dw-enter") for sel, _ in arriving)
    assert 'stVerticalBlockBorderWrapper"]:has(' not in css  # :has() over every wrapper is slow


def test_nothing_moves_per_element_on_arrival() -> None:
    css = t.css()

    # a staggered rise or a wipe shows the page being built, which read as jumping
    assert "dw-rise" not in css and "dw-wipe" not in css and "animation-delay" not in css


def test_a_held_page_shows_itself_even_if_the_script_never_releases_it() -> None:
    css = t.css()

    assert re.search(
        r"html:not\(\.dw-go\) [^{]*\{[^}]*opacity: 0;[^}]*dw-unhide 0s 2s forwards", css
    )


def test_the_toolbar_of_tables_and_charts_is_hidden_everywhere() -> None:
    css = t.css()

    assert '[data-testid="stElementToolbar"]' in css and "display: none !important" in css


def test_every_part_of_the_product_wears_the_same_orange() -> None:
    # one colour, so that the menu, the labels and the marks read as one system, not as four themes
    assert set(t.DOMAINS.values()) == {t.ACCENT}
    assert set(t.DOMAINS) == {"jobs", "grow", "market", "system"}  # the names stay


def test_the_open_page_of_the_menu_has_no_colour_only_a_quiet_pill() -> None:
    css = t.css()

    assert 'a[aria-current="page"] {\n  background: rgba(255, 255, 255, 0.09) !important; }' in css
    assert 'a[aria-current="page"] * {\n  color: var(--ink) !important; font-weight: 600; }' in css
    assert 'a[aria-current="page"] { background: var(--accent)' not in css
    assert "border-left-color: var(--dom, var(--accent)) !important" not in css


def test_the_pager_is_two_round_buttons_with_the_count_between_them() -> None:
    css = t.css()

    assert ".st-key-cat_back button, .st-key-cat_next button" in css
    assert "border-radius: 50%" in css[css.index(".st-key-cat_back button, .st-key-cat_next") :]
    assert ".dw-pager { text-align: center;" in css  # between the buttons, not at the far right
    assert "flex: 0 0 2.5rem !important" in css  # the columns are as wide as the buttons


def test_a_ring_is_bounded_labelled_and_coloured_by_its_domain() -> None:
    low, high = t.ring(-1.0, "ціль", "grow"), t.ring(7.0, "<b>x</b>", "jobs")

    assert '--p:0"' in low and "0%" in low and "dw-d-grow" in low
    assert '--p:100"' in high and "dw-d-jobs" in high
    assert "<b>x</b>" not in high and "&lt;b&gt;x&lt;/b&gt;" in high
    assert 'role="img"' in high and "aria-label" in high  # a reader gets the figure as text


def test_the_menu_has_no_group_headings_only_gaps_between_the_groups() -> None:
    css = t.css()
    app = (Path(__file__).parent.parent / "dashboard" / "app.py").read_text(encoding="utf-8")

    keys = re.findall(r'sections\["([^"]*)"\]', app)
    assert keys and all(set(key) <= {"\\", "u", "2", "0", "b"} for key in keys)  # only \u200b
    assert "Аналітика" not in app and "Розвиток" not in app  # no visible name of a group
    assert '[data-testid="stNavSectionHeader"] { height: 0.1rem;' in css  # the gap


def test_the_open_page_of_the_menu_is_a_squarish_block_not_a_pill() -> None:
    css = t.css()

    assert '[data-testid="stSidebarNavLink"] { border-radius: 10px !important;' in css
    assert "border-radius: 999px !important; border-left: 0 !important;" not in css


def test_a_menu_group_takes_its_colour_from_its_page_not_from_its_place() -> None:
    css = t.css()

    assert "div:nth-child(2) { --dom" not in css  # a position breaks when a group is missing
    for page, domain in (("catalog", "jobs"), ("learn", "grow"), ("market", "market"),
                         ("system", "system")):  # fmt: skip
        assert f'div:has(a[href$="{page}"]) {{ --dom: var(--d-{domain}); }}' in css


def test_a_tip_is_a_question_mark_that_carries_its_text_and_escapes_it() -> None:
    html = t.tip("<b>x</b> пояснення")

    assert ">?</span>" in html and 'data-tip="&lt;b&gt;x&lt;/b&gt; пояснення"' in html
    assert 'tabindex="0"' in html and 'aria-label="' in html  # reachable by keyboard and a reader
    assert "<b>x</b>" not in html


def test_a_cards_explanation_is_a_tip_beside_its_title_not_a_line_of_text() -> None:
    html = t.card_title("Розріз", "Пояснення")

    assert html.count("dw-tip") == 1 and "dw-card-note" not in html
    assert t.card_title("Без пояснення") == '<div class="dw-card-title">Без пояснення</div>'


def test_a_tip_shows_on_hover_and_on_focus_and_tiles_are_not_cut() -> None:
    css = t.css()

    assert ".dw-tip:hover::after, .dw-tip:focus::after { opacity: 1; }" in css
    assert ".dw-dir { min-height: 12rem; }" in css and ".dw-vac { min-height: 11rem; }" in css
    assert "overflow: hidden; }\n.dw-vac" not in css  # a tile grows with its tags


def test_a_phone_gets_a_burger_icon_on_the_right_and_a_cross_to_close_it() -> None:
    css = t.css()

    assert "linear-gradient(currentColor 0 0)" in css  # three lines, drawn, not a text arrow
    assert 'stExpandSidebarButton"] [data-testid="stIconMaterial"]' in css  # the bare arrow is gone
    assert 'content: "Меню"' not in css  # an icon, as in most services
    assert "justify-content: space-between" in css  # the mark left, the burger right
    assert "linear-gradient(45deg, transparent calc(50% - 1px), currentColor" in css  # the cross,
    assert "linear-gradient(-45deg, transparent calc(50% - 1px), currentColor" in css  # drawn too
    assert css.index("linear-gradient(currentColor 0 0)") > css.index("@media (max-width: 768px)")


def test_the_burger_and_the_cross_are_bare_icons_of_one_size_with_no_box() -> None:
    css = t.css()
    phone = css[css.index("a phone: the top bar is the mark on the left") :]
    phone = phone[: phone.index("_SITE") if "_SITE" in phone else None]
    both = phone[phone.index('[data-testid="stExpandSidebarButton"],') :]

    # one rule for both: the same size, no border, no background: they line up and match
    assert "width: 2.75rem;\n    height: 2.75rem;" in both
    assert "border: 0; border-radius: 10px;" in both and "background: transparent" in both
    assert "var(--line-2)" not in both[: both.index("}")]  # no outline round them


def test_the_phone_drawer_and_the_top_bar_are_solid_not_frosted() -> None:
    css = t.css()
    drawer = css[css.index("a phone: the menu is a drawer over the page") :]
    drawer = drawer[: drawer.index("/* a row per day")]

    assert '[data-testid="stSidebar"] { background: var(--bg); border-right: 1px solid' in drawer
    assert '[data-testid="stHeader"] { background: var(--bg);' in drawer
    assert "backdrop-filter" not in drawer and "rgba(13, 17, 23, 0.55)" not in css


def test_the_phone_menu_is_a_plain_panel_without_a_floating_outline() -> None:
    css = t.css()

    assert "border-radius: 0 28px 28px 0" not in css and "inset -1px 0 0" not in css


def test_nothing_on_a_dark_page_keeps_a_light_theme_colour() -> None:
    css = t.css()

    assert "251, 243, 225" not in css  # the cream of the old page
    tag = css.split('[data-baseweb="tag"] {', 1)[1].split("}", 1)[0]
    assert "color: #FFFFFF !important" not in tag  # white on the orange would be 3.8:1


def test_the_foot_of_the_menu_shows_only_the_age_of_the_data() -> None:
    fresh = t.sidefoot("12 хв <тому>", True)
    old = t.sidefoot("3 дн тому", False)

    assert 'class="dw-live"' in fresh and "12 хв &lt;тому&gt;" in fresh  # escaped
    assert 'class="dw-live old"' in old  # the dot turns amber when the data is too old
    assert "<a " not in fresh and "github" not in fresh.lower()  # no link down there


def test_a_heading_has_no_chain_icon_and_the_mark_looks_like_the_button_it_is() -> None:
    css = t.css()

    assert '[data-testid="stHeaderActionElements"] { display: none !important; }' in css
    assert '[data-testid="stLogoLink"] { cursor: pointer;' in css


def test_a_desktop_sidebar_has_one_fixed_width_and_cannot_be_dragged() -> None:
    css = t.css()
    desktop = css[css.index("a desktop: the sidebar is one fixed width") :]
    desktop = desktop[: desktop.index("@media (max-width: 640px)")]

    assert "@media (min-width: 769px)" in desktop
    assert "width: 300px !important; min-width: 300px !important;" in desktop
    assert 'stSidebarResizeHandle"]' in desktop and "display: none !important" in desktop


def test_a_phone_gets_smaller_type_tighter_corners_and_gaps_in_one_closing_block() -> None:
    css = t.css()
    phone = css[css.index("a phone, in the manner of GitHub's") :]

    assert (
        "html { font-size: 0.9375em; }" in phone
    )  # every size is in rem: one root size shrinks all
    assert "--r: 12px" in phone and "padding: 3rem 0.75rem 2.5rem" in phone
    assert css.rindex("@media (max-width: 640px)") > css.index(".dw-dir { min-height: 12rem")


def test_the_fit_block_escapes_the_skills_and_counts_the_ones_over_the_limit() -> None:
    have = [f"s{n}" for n in range(t.FIT_CHIPS + 2)]

    html = t.fit_card(0.4, "Підходить", "резюме", "ok", have, ["<b>x</b>"])

    assert "<b>40%</b>" in html and "&lt;b&gt;x&lt;/b&gt;" in html and "<b>x</b>" not in html
    assert "+2" in html and f"s{t.FIT_CHIPS + 1}" not in html


def test_a_flow_dot_is_one_round_size_however_narrow_the_screen() -> None:
    rule = re.search(r"\.dw-flow-side i \{[^}]*\}", t.css())
    side = re.search(r"\.dw-flow-side \{[^}]*\}", t.css())

    assert rule is not None and side is not None
    assert "var(--dw-n)" in rule.group() and "aspect-ratio: 1" in rule.group()
    assert "flex: none" in rule.group()  # no dot shrinks on its own
    assert "align-items: center" in side.group()  # a stretched dot turns into an oval
    assert len(re.findall(r"\.dw-flow-side i \{", t.css())) == 1


def test_a_long_page_link_wraps_instead_of_being_cut_off() -> None:
    rule = re.search(r'\[data-testid="stPageLink"\] a span:has\(p\)[^{]*\{[^}]*\}', t.css())

    assert rule is not None and "white-space: normal" in rule.group()


def test_a_ring_of_days_does_not_touch_the_bottom_of_its_card() -> None:
    # Streamlit pulls the end of a markdown block up by 1rem; the ring is the last one in its card
    rule = re.search(r"\.dw-radial \{[^}]*\}", t.css())

    assert rule and "padding-bottom: 1rem" in rule.group()


def test_a_tip_stays_inside_its_line_so_it_cannot_widen_the_page() -> None:
    css = t.css()

    assert ".dw-card-title, .dw-tipline, .dw-fl { position: relative; }" in css
    tip = css.split(".dw-tip {", 1)[1].split("}", 1)[0]
    assert "position:" not in tip  # the line, not the mark, holds the open text
    assert "max-width: min(21rem, 100%)" in css


def test_a_phone_menu_is_solid() -> None:
    css = t.css()

    assert "backdrop-filter" not in css  # no frosted glass: the drawer and the bar are solid
    assert '[data-testid="stSidebar"] { background: var(--bg);' in css
    assert "max-width: 768px" in css  # on a desktop the menu stays panel-less


def test_the_labels_of_the_figures_do_not_wrap() -> None:
    assert ".dw-stat em { color: var(--ink-2); white-space: nowrap;" in t.css()


def _at_every_width(css: str) -> str:
    """The rules of the stylesheet that no media query guards (the start of each block)."""
    return css.split("/* what does not fit a narrow window")[1].split("@media", 1)[0]


def test_tiles_that_do_not_fit_side_by_side_go_to_the_next_line() -> None:
    rules = _at_every_width(t.css())

    assert ':has(> [data-testid="stColumn"] .dw-dir)' in rules
    assert ':has(> [data-testid="stColumn"] .dw-vac)' in rules
    assert "flex-wrap: wrap" in rules and "min-width: 12rem !important" in rules


def test_choices_that_do_not_fit_their_column_are_not_cut_off() -> None:
    rules = _at_every_width(t.css())

    assert '[data-testid="stButtonGroup"] [role="toolbar"] { flex-wrap: wrap;' in rules


def test_the_label_of_a_metric_wraps_instead_of_being_cut() -> None:
    rules = _at_every_width(t.css())

    assert '[data-testid="stMetricLabel"] *' in rules and "white-space: normal !important" in rules


def test_a_text_field_hides_the_hint_and_counter_that_cover_its_text() -> None:
    css = t.css()

    assert '[data-testid="InputInstructions"] { display: none; }' in css
    assert '[data-testid="stTextInputField"] { text-overflow: ellipsis; }' in css


def test_the_columns_of_a_skill_row_shrink_with_a_narrow_panel() -> None:
    rule = re.search(r"\.dw-skillrow \{[^}]*\}", t.css())

    assert rule and "minmax(0, 11rem) minmax(1.5rem, 1fr) 5.5rem" in rule.group()


def test_a_chosen_filter_is_the_accent_with_dark_ink_so_it_reads_at_a_glance() -> None:
    css = t.css()
    tag = css.split('[data-baseweb="tag"] {', 1)[1].split("}", 1)[0]
    pills = re.search(r'\[data-testid="stBaseButton-pillsActive"\] \{ background[^}]*\}', css)

    assert "background: var(--accent) !important" in tag and "color: var(--on-block)" in tag
    assert pills and "background: var(--accent) !important" in pills.group()
    assert "color: var(--on-block) !important" in pills.group()


def test_the_heat_of_the_practice_grid_climbs_from_dark_to_the_accent() -> None:
    from jobmarket import dashboard_charts as charts

    steps = [_luminance(colour) for colour in charts.HEAT]

    assert steps == sorted(steps)
    assert len(set(charts.HEAT)) == len(charts.HEAT)


def test_a_figure_can_carry_a_note_under_its_number() -> None:
    with_note = t.stats([("Відкрито", "6 710", "+3 до вчора <i>")])
    without = t.stats([("Відкрито", "6 710")])

    assert "<small>+3 до вчора &lt;i&gt;</small>" in with_note
    assert "<small>" not in without
