import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from jobmarket import dashboard_mobile as mobile
from jobmarket import dashboard_theme as t

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


# a page with a sidebar and its two buttons, a window that can be resized and a clock moved by hand
_PAGE = """
const state = { narrow: %(narrow)s, open: %(open)s };
let tick, resized;
const heard = {};
globalThis.window = globalThis;
globalThis.matchMedia = () => ({
  get matches() { return state.narrow; },
  addEventListener: (type, listener) => { resized = listener; },
});
globalThis.addEventListener = (type, listener) => { heard[type] = listener; };
globalThis.setInterval = (callback) => { tick = callback; return 1; };
globalThis.clearInterval = () => { tick = () => {}; };
const button = (shown, open) => shown ? { click: () => { state.open = open; } } : null;
globalThis.document = { querySelector: (query) => {
  if (query.includes('stExpandSidebarButton')) return button(!state.open, true);
  if (query.includes('stSidebarCollapseButton')) return button(state.open, false);
  return null;
} };
%(script)s
const wait = () => { for (let i = 0; i < 100; i += 1) tick(); };
const resize = (narrow) => { state.narrow = narrow; resized(); wait(); };
const act = (type) => { heard[type]?.(); state.open = !state.open; wait(); };
const tap = () => act('pointerdown');
const press = () => act('keydown');
const seen = [];
const look = () => seen.push(state.open);
%(steps)s
console.log(JSON.stringify(seen));
"""


def _sidebar(tmp_path: Path, steps: str, *, narrow: bool, opened: bool = True) -> list[bool]:
    """Run the script on a fake page; whether the sidebar is open at each ``look()``."""
    source = tmp_path / "page.js"
    page = _PAGE % {
        "narrow": str(narrow).lower(),
        "open": str(opened).lower(),
        "script": mobile.script().removeprefix("<script>").removesuffix("</script>"),
        "steps": steps,
    }
    source.write_text(page, encoding="utf-8")
    result = subprocess.run(["node", str(source)], capture_output=True, text=True, check=True)
    seen: list[bool] = json.loads(result.stdout)
    return seen


@needs_node
def test_the_drawer_starts_closed_on_a_phone_and_then_obeys_the_visitor(tmp_path: Path) -> None:
    seen = _sidebar(tmp_path, "wait(); look(); tap(); look();", narrow=True)

    assert seen == [False, True]


@needs_node
def test_a_widened_window_gets_its_sidebar_back(tmp_path: Path) -> None:
    # Streamlit closes the sidebar of a narrowed window and leaves it closed
    steps = "wait(); resize(true); state.open = false; wait(); resize(false); look();"

    assert _sidebar(tmp_path, steps, narrow=False) == [True]


@needs_node
def test_a_narrowed_window_gets_a_closed_drawer(tmp_path: Path) -> None:
    assert _sidebar(tmp_path, "wait(); resize(true); look();", narrow=False) == [False]


@needs_node
def test_a_desktop_opens_a_sidebar_that_was_left_closed(tmp_path: Path) -> None:
    assert _sidebar(tmp_path, "wait(); look();", narrow=False, opened=False) == [True]


@needs_node
def test_a_tap_before_the_drawer_is_closed_wins(tmp_path: Path) -> None:
    # Streamlit closed it by itself; the visitor opens it at once and it must stay open
    seen = _sidebar(tmp_path, "tap(); look();", narrow=True, opened=False)

    assert seen == [True]


def test_a_key_press_before_the_drawer_is_closed_wins_too(tmp_path: Path) -> None:
    assert _sidebar(tmp_path, "press(); look();", narrow=True, opened=False) == [True]


def test_the_sidebar_script_uses_the_phone_breakpoint_and_starts_once() -> None:
    code = mobile.script()

    assert f"max-width: {mobile.PHONE_MAX_PX}px" in code  # a phone, not a desktop window
    assert "window.__dwDrawer" in code  # once per page load, not at every rerun


def test_the_phone_breakpoint_is_the_one_the_stylesheet_uses() -> None:
    css = t.css()

    # the menu buttons are hidden only above the breakpoint (a drawer below it needs them)
    hidden = re.search(
        r"@media \(min-width: (\d+)px\) \{\s*\[data-testid=\"stSidebarCollapseButton\"\]", css
    )
    assert hidden and int(hidden.group(1)) == mobile.PHONE_MAX_PX + 1
    assert f"@media (max-width: {mobile.PHONE_MAX_PX}px)" in css  # the drawer's own rules


def test_the_card_of_a_tapped_vacancy_covers_the_screen_when_two_columns_do_not_fit() -> None:
    css = t.css()
    block = re.search(r"@media \(max-width: 1100px\) \{.*?\n\}\n", css, re.DOTALL)
    assert block, "no rules for a page too narrow for a list and a card side by side"
    phone = block.group()

    # on a wide page: a sticky card beside the list, and no "back" button
    assert re.search(
        r"\.st-key-cat_detail, \.st-key-mkt_detail, \.st-key-res_detail \{ position: sticky", css
    )
    assert ".st-key-res_close, .st-key-res_close_open {\n  display: none; }" in css
    # on a narrow one: a card nobody has tapped is hidden, the tapped one (its button has the key
    # *_close_open) is fixed over the whole screen, and the list has the whole row
    assert re.search(
        r"\.st-key-cat_detail, \.st-key-mkt_detail, \.st-key-res_detail \{ display: none; \}", phone
    )
    tapped = (
        r"\.st-key-cat_detail:has\(\.st-key-cat_close_open\)[^{]*"
        r"\{\s*display: flex; position: fixed"
    )
    assert re.search(tapped, phone)
    for rows in ("cat_rows", "mkt_rows", "res_rows"):  # the columns of each list stack
        assert f".st-key-{rows})" in phone
    assert re.search(r"> \[data-testid=\"stColumn\"\] \{ min-width: 100%; flex-basis: 100%", phone)


def test_figures_go_in_pairs_and_every_phone_rule_is_after_the_desktop_ones() -> None:
    css = t.css()

    assert css.rindex("@media (max-width: 640px)") > css.index(".dw-dir { min-height: 12rem")
    assert "calc(50% - 8px) !important" in css  # two metrics to a row


@needs_node
def test_the_drawer_script_is_valid_javascript(tmp_path: Path) -> None:
    body = mobile.script().removeprefix("<script>").removesuffix("</script>")
    source = tmp_path / "drawer.js"
    source.write_text(body, encoding="utf-8")

    result = subprocess.run(["node", "--check", str(source)], capture_output=True, text=True)

    assert result.returncode == 0, result.stderr


def test_the_typed_line_is_plain_text_on_a_phone() -> None:
    css = t.css()
    phone = css[css.index("a phone: Streamlit") :]

    # it is nowrap and wider than the screen while it types; the phone rule must turn that off
    assert re.search(
        r"html\.dw-enter \.dw-typed \{[^}]*white-space: normal;[^}]*animation: none;", phone
    )
