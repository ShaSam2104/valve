"""Theme engine: generates and injects CSS from theme_config colors.

Strategy: config.toml is set to light base (Pearl Minimal).
- Light mode: CSS fine-tunes to match Pearl Minimal exactly.
- Dark mode: CSS overrides EVERYTHING aggressively to Charcoal Studio.
  Data grid canvas will still be light (config controls it), but
  all wrapper/header/border elements are overridden.
"""

import streamlit as st
from pathlib import Path
from .theme_config import DARK, LIGHT

STATIC_DIR = Path(__file__).parent.parent / "static"

_base_css: str | None = None


def _get_base_css() -> str:
    global _base_css
    if _base_css is None:
        _base_css = (STATIC_DIR / "base.css").read_text()
    return _base_css


def _generate_theme_css(t: dict) -> str:
    """Generate full theme CSS from a color dict."""
    return f"""
/* ── Generated theme: {t['name']} ── */

:root {{
    --primary-color: {t['primary']} !important;
    --background-color: {t['bg']} !important;
    --secondary-background-color: {t['surface']} !important;
    --text-color: {t['text']} !important;
}}

/* ── App shell ── */
.stApp,
[data-testid="stAppViewContainer"],
[data-testid="stAppViewContainer"] > div,
.main,
.main .block-container {{
    background-color: {t['bg']} !important;
    color: {t['text']} !important;
}}
.stApp > header,
header[data-testid="stHeader"] {{
    background-color: {t['bg']} !important;
}}

/* ── Sidebar — deep targeting ── */
section[data-testid="stSidebar"],
section[data-testid="stSidebar"] > div,
section[data-testid="stSidebar"] > div > div,
section[data-testid="stSidebar"] > div > div > div,
[data-testid="stSidebarContent"],
[data-testid="stSidebarUserContent"],
[data-testid="stSidebarNav"],
[data-testid="stSidebarNavItems"],
section[data-testid="stSidebar"] [data-testid="stVerticalBlockBorderWrapper"],
section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {{
    background-color: {t['surface']} !important;
    color: {t['text']} !important;
}}
section[data-testid="stSidebar"] {{
    border-right: 1px solid {t['border']} !important;
}}
/* Sidebar nav links */
section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"],
[data-testid="stSidebarNav"] a {{
    color: {t['text']} !important;
    border-radius: 8px !important;
}}
section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"]:hover,
[data-testid="stSidebarNav"] a:hover {{
    color: {t['primary']} !important;
    background-color: {t['bg']} !important;
}}
section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"][aria-current="page"],
[data-testid="stSidebarNav"] a[aria-current="page"] {{
    background-color: {t['bg']} !important;
    color: {t['primary']} !important;
    font-weight: 600 !important;
}}
/* Sidebar collapsed control */
[data-testid="stSidebarCollapsedControl"] button {{
    color: {t['text']} !important;
    background-color: {t['surface']} !important;
}}

/* ── Text ── */
.stMarkdown, .stMarkdown p, .stMarkdown li,
h1, h2, h3, h4, h5, h6,
[data-testid="stText"],
label, span {{
    color: {t['text']} !important;
}}
.stCaption, [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{
    color: {t['muted']} !important;
}}

/* ── Form inputs ── */
.stTextInput input,
.stNumberInput input,
.stTextArea textarea,
[data-testid="stTextInput"] input,
[data-testid="stNumberInput"] input {{
    background-color: {t['surface']} !important;
    color: {t['text']} !important;
    border: 1px solid {t['border']} !important;
    border-radius: 8px !important;
}}
.stTextInput input:focus,
.stNumberInput input:focus,
.stTextArea textarea:focus {{
    border-color: {t['primary']} !important;
    box-shadow: 0 0 0 1px {t['primary']} !important;
}}
.stTextInput label, .stNumberInput label, .stTextArea label,
.stSelectbox label, .stFileUploader label, .stToggle label {{
    color: {t['text']} !important;
}}

/* ── Selectbox ── */
[data-testid="stSelectbox"] [data-baseweb="select"] > div,
.stSelectbox > div > div {{
    background-color: {t['surface']} !important;
    color: {t['text']} !important;
    border-color: {t['border']} !important;
    border-radius: 8px !important;
}}
[data-baseweb="popover"] > div,
[data-baseweb="menu"],
[role="listbox"] {{
    background-color: {t['surface']} !important;
    border: 1px solid {t['border']} !important;
}}
[data-baseweb="menu"] [role="option"],
[role="listbox"] li {{
    color: {t['text']} !important;
    background-color: {t['surface']} !important;
}}
[data-baseweb="menu"] [role="option"]:hover,
[role="listbox"] li:hover {{
    background-color: {t['bg']} !important;
}}
[data-baseweb="menu"] [role="option"][aria-selected="true"] {{
    background-color: {t['primary']} !important;
    color: {t['primary_fg']} !important;
}}
/* Selectbox value text */
[data-baseweb="select"] span,
[data-baseweb="select"] [data-testid="stMarkdownContainer"] {{
    color: {t['text']} !important;
}}

/* ── Metric cards ── */
[data-testid="stMetric"] {{
    background-color: {t['surface']} !important;
    border-color: {t['border']} !important;
}}
[data-testid="stMetricLabel"] p, [data-testid="stMetricLabel"] {{
    color: {t['muted']} !important;
}}
[data-testid="stMetricValue"], [data-testid="stMetricValue"] div {{
    color: {t['text']} !important;
}}

/* ── Buttons ── */
.stButton > button,
button[data-testid="stBaseButton-secondary"] {{
    background-color: {t['surface']} !important;
    color: {t['text']} !important;
    border: 1px solid {t['border']} !important;
}}
.stButton > button:hover,
button[data-testid="stBaseButton-secondary"]:hover {{
    background-color: {t['bg']} !important;
    border-color: {t['primary']} !important;
    color: {t['text']} !important;
}}
button[data-testid="stBaseButton-primary"],
button[data-testid="stBaseButton-primaryFormSubmit"],
.stFormSubmitButton > button {{
    background-color: {t['primary']} !important;
    color: {t['primary_fg']} !important;
    border: 1px solid {t['primary']} !important;
}}
button[data-testid="stBaseButton-primary"]:hover,
button[data-testid="stBaseButton-primaryFormSubmit"]:hover {{
    background-color: {t['primary_hover']} !important;
    border-color: {t['primary_hover']} !important;
}}
.stDownloadButton > button {{
    background-color: {t['primary']} !important;
    color: {t['primary_fg']} !important;
    border: 1px solid {t['primary']} !important;
}}

/* ── Expander ── */
[data-testid="stExpander"] {{
    background-color: {t['surface']} !important;
    border-color: {t['border']} !important;
}}
[data-testid="stExpander"] summary,
[data-testid="stExpander"] summary span {{
    color: {t['text']} !important;
}}
[data-testid="stExpander"] [data-testid="stExpanderDetails"] {{
    background-color: {t['surface']} !important;
}}

/* ── Tabs ── */
.stTabs [data-baseweb="tab-list"] {{
    border-bottom: 1px solid {t['border']} !important;
}}
.stTabs [data-baseweb="tab"] {{
    color: {t['muted']} !important;
}}
.stTabs [aria-selected="true"] {{
    color: {t['text']} !important;
}}

/* ── Data editor / dataframe ── */
[data-testid="stDataFrame"] {{
    border: 1px solid {t['border']} !important;
    border-radius: 8px !important;
    overflow: hidden !important;
}}
/* glide-data-grid CSS custom properties (works for DOM-rendered parts) */
:root, [data-testid="stDataFrame"], [data-testid="stDataFrame"] > div {{
    --gdg-bg-cell: {t['surface']};
    --gdg-bg-header: {t['bg']};
    --gdg-bg-header-has-focus: {t['bg']};
    --gdg-bg-header-hovered: {t['bg']};
    --gdg-text-dark: {t['text']};
    --gdg-text-medium: {t['muted']};
    --gdg-text-light: {t['muted']};
    --gdg-text-header: {t['text']};
    --gdg-border-color: {t['border']};
    --gdg-bg-cell-medium: {t['surface']};
    --gdg-accent-color: {t['primary']};
    --gdg-accent-light: {t['primary']}22;
    --gdg-bg-bubble: {t['surface']};
    --gdg-bg-bubble-selected: {t['primary']};
    --gdg-link-color: {t['primary']};
}}
/* Dataframe toolbar */
[data-testid="stDataFrame"] [data-testid="stElementToolbar"] {{
    background-color: {t['surface']} !important;
    border-color: {t['border']} !important;
}}
[data-testid="stDataFrame"] .dvn-scroll-inner {{
    background-color: {t['surface']} !important;
}}

/* ── Toggle ── */
[data-testid="stToggle"] label span {{
    color: {t['text']} !important;
}}

/* ── File uploader ── */
[data-testid="stFileUploader"] section {{
    background-color: {t['surface']} !important;
    border-color: {t['border']} !important;
}}
[data-testid="stFileUploader"] section small {{
    color: {t['muted']} !important;
}}

/* ── Progress bar ── */
.stProgress > div > div > div {{
    background-color: {t['primary']} !important;
}}

/* ── Divider ── */
hr, [data-testid="stDivider"] {{
    border-color: {t['border']} !important;
}}

/* ── Forms ── */
[data-testid="stForm"] {{
    background-color: {t['surface']} !important;
    border: 1px solid {t['border']} !important;
    border-radius: 8px !important;
    padding: 16px !important;
}}

/* ── Alerts ── */
[data-testid="stAlert"] {{
    border-radius: 8px !important;
}}

/* ── Toast ── */
[data-testid="stToast"] {{
    background-color: {t['surface']} !important;
    color: {t['text']} !important;
    border: 1px solid {t['border']} !important;
}}

/* ── Multiselect / tags ── */
[data-baseweb="tag"] {{
    background-color: {t['bg']} !important;
    color: {t['text']} !important;
}}

/* ── Block border wrappers (Streamlit internals) ── */
[data-testid="stVerticalBlockBorderWrapper"],
[data-testid="stVerticalBlock"] {{
    background-color: transparent !important;
}}

/* ── Bottom content (below sidebar items) ── */
section[data-testid="stSidebar"] [data-testid="stBottom"],
section[data-testid="stSidebar"] [data-testid="stBottom"] > div {{
    background-color: {t['surface']} !important;
}}
"""


# Cache generated CSS
_dark_css: str | None = None
_light_css: str | None = None


def _get_dark_css() -> str:
    global _dark_css
    if _dark_css is None:
        _dark_css = _generate_theme_css(DARK)
    return _dark_css


def _get_light_css() -> str:
    global _light_css
    if _light_css is None:
        _light_css = _generate_theme_css(LIGHT)
    return _light_css


def init_theme():
    """Initialize theme state and inject CSS. Call at top of every page."""
    if "theme_dark" not in st.session_state:
        st.session_state.theme_dark = True

    is_dark = st.session_state.theme_dark

    base_css = _get_base_css()
    theme_css = _get_dark_css() if is_dark else _get_light_css()
    full_css = f"<style>{base_css}\n{theme_css}</style>"

    st.markdown(full_css, unsafe_allow_html=True)

    with st.sidebar:
        st.markdown(full_css, unsafe_allow_html=True)


def get_current_colors() -> dict:
    """Return the current theme's color dict. Useful for inline styling."""
    if st.session_state.get("theme_dark", True):
        return DARK
    return LIGHT
