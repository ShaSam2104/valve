"""Shared sidebar: user info, theme toggle, logout."""

import streamlit as st


def render_sidebar():
    """Render the sidebar with user info, theme toggle, and logout."""
    with st.sidebar:
        user = st.session_state.get("user")
        if not user:
            return

        st.markdown(f"**{user['display_name']}**")
        role_label = user["role"].capitalize()
        st.caption(role_label)

        st.divider()

        # Theme toggle — use callback to reliably sync state.
        # The toggle widget key is separate (_tw) from the canonical state key (theme_dark)
        # to avoid Streamlit widget-key vs session-state conflicts.
        def _on_theme_toggle():
            st.session_state.theme_dark = st.session_state._tw

        # Initialize the widget key to match canonical state
        if "_tw" not in st.session_state:
            st.session_state._tw = st.session_state.get("theme_dark", True)

        st.toggle(
            "Dark mode",
            key="_tw",
            on_change=_on_theme_toggle,
        )

        st.divider()

        if st.button("Logout", use_container_width=True):
            for key in list(st.session_state.keys()):
                if key != "migrations_done":
                    del st.session_state[key]
            st.rerun()
