"""The sidebar: a drawer that starts closed on a phone, always open on a desktop.

The app asks for an open sidebar (``initial_sidebar_state="expanded"``) because on a desktop the
menu is part of the layout, and the stylesheet hides the buttons that would collapse it. On a phone
Streamlit shows it as a drawer over the page, and an open drawer covers most of the screen. So this
script closes the drawer when the page loads on a narrow screen or the window becomes narrow, and
opens the sidebar whenever it is closed on a wide one: Streamlit closes the sidebar of a narrowed
window and does not open it again, which would leave a desktop with no menu and no way to get it.
"""

from typing import Final

# Streamlit's own breakpoint between a drawer and a fixed sidebar (theme.breakpoints.md)
PHONE_MAX_PX: Final = 768

_SCRIPT: Final = """
(() => {
  if (window.__dwDrawer) return;  // once per page load, not at every rerun
  window.__dwDrawer = true;
  const narrow = matchMedia('(max-width: %(px)dpx)');
  const find = (query) => document.querySelector(query);
  let closing = 0;  // how many more looks may close the drawer of a phone
  const phoneStarts = () => { closing = narrow.matches ? 50 : 0; };
  narrow.addEventListener('change', phoneStarts);
  const visitorDecides = () => { closing = 0; };  // from here on, by touch or by keyboard
  addEventListener('pointerdown', visitorDecides, true);
  addEventListener('keydown', visitorDecides, true);
  phoneStarts();
  setInterval(() => {  // a button is in the page only while it has something to do
    if (!narrow.matches) {
      const expand = find('[data-testid="stExpandSidebarButton"]');
      if (expand) expand.click();  // hidden by the stylesheet, but it still works
    } else if (closing > 0) {
      closing -= 1;  // Streamlit may open the drawer a moment after the page appears
      const close = find('[data-testid="stSidebarCollapseButton"] button');
      if (close) { close.click(); closing = 0; }
    }
  }, 200);
})();
"""


def script() -> str:
    """The code to inject once per page load."""
    return f"<script>{_SCRIPT % {'px': PHONE_MAX_PX}}</script>"
