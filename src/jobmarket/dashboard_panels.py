"""Lists and panels that close the way people expect: after a choice, on "Готово", on Escape.

A Streamlit multiselect keeps its list open after a pick, and a popover closes only on a click
outside it: on a slow host each pick also reruns the page under the open list, which reads as a
lag. This script closes a list as soon as a choice is made (the page then updates once) and lets a
"Готово" button close the panel it sits in. Both reuse what the widgets already do: a list closes
when its field loses focus, a panel closes on Escape.
"""

from typing import Final

DONE_CLASS: Final = "dw-done"

_SCRIPT: Final = """
(() => {
  if (window.__dwPanels) return;  // once per page load, not at every rerun
  window.__dwPanels = true;
  const escape = () => document.dispatchEvent(new KeyboardEvent('keydown', {
    key: 'Escape', code: 'Escape', keyCode: 27, bubbles: true,
  }));
  // a click on the field or the arrow of an open list closes it (by default it opens it again)
  let swallow = false;
  const openBox = (target) => {  // the field of an open list the click is on, or null
    const field = target.closest('[data-testid="stMultiSelect"], [data-testid="stSelectbox"]');
    if (!field) return null;
    const box = field.querySelector('[role="combobox"]');
    if (!box || box.getAttribute('aria-expanded') !== 'true') return null;
    const onToggle = target.closest('[role="combobox"], [aria-haspopup="listbox"]')
      || target.matches('[data-testid="stMultiSelectTagsContainer"], [role="group"]');
    return onToggle ? box : null;
  };
  addEventListener('pointerdown', (event) => {
    const target = event.target;
    const box = target instanceof Element ? openBox(target) : null;
    if (!box) return;
    event.preventDefault();
    event.stopPropagation();
    swallow = true;
    // the focus may sit on the list rather than the field: close it on the field itself
    box.dispatchEvent(new KeyboardEvent('keydown', {
      key: 'Escape', code: 'Escape', keyCode: 27, bubbles: true,
    }));
    box.blur();
  }, true);
  for (const name of ['mousedown', 'pointerup', 'mouseup', 'click']) {
    addEventListener(name, (event) => {
      if (!swallow) return;
      event.preventDefault();
      event.stopPropagation();
      if (name === 'click') swallow = false;
    }, true);
  }
  addEventListener('click', (event) => {
    const target = event.target;
    if (!(target instanceof Element)) return;
    if (target.closest('.%(done)s')) {
      event.preventDefault();
      escape();
      return;
    }
    const option = target.closest('[role="option"]');
    if (option && option.closest('[role="listbox"][aria-multiselectable="true"]')) {
      setTimeout(() => {  // after the widget took the choice and put the focus back
        const field = document.activeElement;
        if (field instanceof HTMLElement) field.blur();
      }, 150);
    }
  }, true);
})();
"""


def script() -> str:
    """The code to inject once per page load."""
    return f"<script>{_SCRIPT % {'done': DONE_CLASS}}</script>"


def done_button() -> str:
    """The "Готово" button at the top of a panel: it closes the panel and changes nothing else."""
    return f'<button type="button" class="{DONE_CLASS}">Готово</button>'
