"""Custom Warm-Slate & Emerald/Amber Studio CSS for StudyForge AI."""

from __future__ import annotations

import streamlit as st

STUDIO_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

:root {
    --sf-bg: #111615;
    --sf-surface: #18201e;
    --sf-card: #1e2825;
    --sf-border: #2d3b36;
    --sf-accent: #10b981;
    --sf-amber: #f59e0b;
    --sf-text: #eef2f0;
    --sf-muted: #9caea7;
}

html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
}

.stApp {
    background: radial-gradient(circle at top right, #162621 0%, #111615 55%);
    color: var(--sf-text);
}

.sf-hero {
    background: linear-gradient(135deg, rgba(16, 185, 129, 0.14), rgba(245, 158, 11, 0.08));
    border: 1px solid var(--sf-border);
    border-radius: 16px;
    padding: 1.15rem 1.4rem;
    margin-bottom: 1rem;
}

.sf-hero h2 {
    margin: 0 0 0.25rem 0;
    font-size: 1.35rem;
    font-weight: 700;
    letter-spacing: -0.02em;
}

.sf-hero p {
    margin: 0;
    color: var(--sf-muted);
    font-size: 0.92rem;
}

.sf-badge {
    display: inline-block;
    padding: 0.2rem 0.6rem;
    border-radius: 999px;
    font-size: 0.75rem;
    font-weight: 600;
    background: rgba(16, 185, 129, 0.16);
    color: #6ee7b7;
    border: 1px solid rgba(16, 185, 129, 0.35);
    margin-right: 0.4rem;
}

.sf-flashcard {
    background: linear-gradient(160deg, #1d2824 0%, #161e1c 100%);
    border: 1px solid #2e423b;
    border-radius: 18px;
    padding: 2rem 1.75rem;
    min-height: 210px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    text-align: center;
    box-shadow: 0 12px 30px rgba(0, 0, 0, 0.28);
    margin: 0.75rem 0 1rem 0;
}

.sf-flashcard-label {
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.12em;
    color: var(--sf-amber);
    font-weight: 700;
    margin-bottom: 0.75rem;
}

.sf-flashcard-body {
    font-size: 1.2rem;
    font-weight: 600;
    line-height: 1.5;
    color: var(--sf-text);
}

.sf-stat-card {
    background: var(--sf-card);
    border: 1px solid var(--sf-border);
    border-radius: 14px;
    padding: 1rem 1.1rem;
}
</style>
"""


def inject_studio_theme() -> None:
    """Inject StudyForge AI custom theme CSS."""
    st.markdown(STUDIO_CSS, unsafe_allow_html=True)
