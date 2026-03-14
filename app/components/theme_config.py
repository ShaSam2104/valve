"""Single source of truth for all theme colors.

To change the theme, edit ONLY the dicts below.
Everything else (CSS, config.toml, login page) reads from here.
"""

DARK = {
    "name": "Charcoal Studio",
    "bg": "#1c1c1e",
    "surface": "#2c2c2e",
    "border": "#3a3a3c",
    "primary": "#0a84ff",
    "primary_hover": "#409cff",
    "accent": "#ff375f",
    "text": "#f2f2f7",
    "muted": "#98989d",
    "success": "#30d158",
    "warning": "#ffd60a",
    "error": "#ff453a",
    # For primary buttons: text on primary bg
    "primary_fg": "#ffffff",
}

LIGHT = {
    "name": "Pearl Minimal",
    "bg": "#f8f9fa",
    "surface": "#ffffff",
    "border": "#dee2e6",
    "primary": "#0066cc",
    "primary_hover": "#0052a3",
    "accent": "#ff6b35",
    "text": "#212529",
    "muted": "#6c757d",
    "success": "#198754",
    "warning": "#ffc107",
    "error": "#dc3545",
    "primary_fg": "#ffffff",
}
