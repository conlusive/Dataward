from jobmarket import dashboard_panels as dpn


def test_the_script_installs_once_and_closes_a_list_after_a_choice() -> None:
    code = dpn.script()

    assert "window.__dwPanels" in code  # a rerun does not add a second listener
    assert '[role="option"]' in code and "blur()" in code


def test_done_closes_the_panel_with_escape_and_is_a_plain_button() -> None:
    assert f".{dpn.DONE_CLASS}" in dpn.script() and "'Escape'" in dpn.script()
    assert dpn.done_button() == '<button type="button" class="dw-done">Готово</button>'
