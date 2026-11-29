"""Main Streamlit entrypoint for StudyForge AI – Personal Learning Studio."""

from __future__ import annotations

import streamlit as st

from studyforge.flashcards import FlashcardService
from studyforge.llm_engine import GeminiEngine
from studyforge.quiz_engine import QuizService
from studyforge.settings import load_studio_config
from studyforge.storage import StorageError, StudioStorage
from ui.analytics_view import render_analytics_view
from ui.chat_view import render_chat_view
from ui.flashcards_view import render_flashcards_view
from ui.quiz_view import render_quiz_view
from ui.sidebar import render_sidebar
from ui.theme import inject_studio_theme


def _init_studio() -> tuple[StudioStorage, GeminiEngine, FlashcardService, QuizService]:
    cfg = load_studio_config()
    storage = StudioStorage(cfg.db_path)
    engine = GeminiEngine(api_key=cfg.api_key, model=cfg.model)
    flashcards = FlashcardService(storage=storage, engine=engine)
    quiz = QuizService(storage=storage, engine=engine)
    return storage, engine, flashcards, quiz


def _ensure_session(storage: StudioStorage) -> None:
    sid = st.session_state.get("sf_session_id")
    if sid and storage.get_session(sid):
        return
    existing = storage.list_sessions()
    if existing:
        st.session_state["sf_session_id"] = existing[0]["id"]
    else:
        created = storage.create_session()
        st.session_state["sf_session_id"] = created["id"]


def main() -> None:
    st.set_page_config(
        page_title="StudyForge AI — Personal Learning Studio",
        page_icon="🔥",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_studio_theme()

    try:
        storage, engine, flashcard_svc, quiz_svc = _init_studio()
        _ensure_session(storage)
    except StorageError as exc:
        st.error(f"Storage initialization failed: {exc}")
        st.stop()
        return

    state, triggered_action = render_sidebar(storage, engine)

    nav_items = ["💬 Studio Chat", "🃏 Flashcards", "🎯 Quiz Arena", "📊 Insights"]
    if triggered_action == "doc_flashcards":
        st.session_state["sf_nav"] = nav_items[1]
    elif triggered_action == "doc_quiz":
        st.session_state["sf_nav"] = nav_items[2]

    if "sf_nav" not in st.session_state:
        st.session_state["sf_nav"] = nav_items[0]

    selected = st.radio(
        "Workspace",
        options=nav_items,
        horizontal=True,
        label_visibility="collapsed",
        key="sf_nav",
    )

    if selected == nav_items[0]:
        render_chat_view(storage, engine, state, triggered_action=triggered_action)
    elif selected == nav_items[1]:
        render_flashcards_view(
            storage,
            flashcard_svc,
            state,
            auto_pdf=(triggered_action == "doc_flashcards"),
        )
    elif selected == nav_items[2]:
        render_quiz_view(
            storage,
            quiz_svc,
            state,
            auto_pdf=(triggered_action == "doc_quiz"),
        )
    else:
        render_analytics_view(storage)


if __name__ == "__main__":
    main()
