"""Study Insights & Analytics view for StudyForge AI."""

from __future__ import annotations

import streamlit as st

from studyforge.storage import StudioStorage


def render_analytics_view(storage: StudioStorage) -> None:
    """Display study metrics, quiz history, and flashcard mastery."""
    st.markdown(
        """
        <div class="sf-hero">
            <h2>📊 Study Insights</h2>
            <p>Track your questions, flashcard mastery, and quiz accuracy across subjects.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    summary = storage.get_analytics_summary()
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Study Sessions", summary["sessions"])
    m2.metric("Questions Asked", summary["questions_asked"])
    m3.metric(
        "Cards Mastered",
        f"{summary['mastered_cards']}/{summary['total_cards']}",
    )
    m4.metric("Avg Quiz Accuracy", f"{summary['avg_accuracy']}%")

    st.divider()

    col_left, col_right = st.columns(2)
    with col_left:
        st.subheader("🎯 Recent Quiz Runs")
        runs = storage.list_quiz_runs()
        if not runs:
            st.info("Complete a quiz in the Quiz Arena to see your score history.")
        else:
            for r in runs[:10]:
                pct = round((r["score"] / r["total_questions"]) * 100, 1) if r["total_questions"] else 0
                st.write(
                    f"- **{r['topic']}** ({r['subject']}) — **{r['score']}/{r['total_questions']}** ({pct}%)"
                )

    with col_right:
        st.subheader("🃏 Flashcard Decks")
        decks = storage.list_flashcard_decks()
        if not decks:
            st.info("Create a flashcard deck in the Flashcard Studio to track mastery.")
        else:
            for d in decks[:10]:
                mastered = d["mastered_count"] or 0
                total = d["card_count"] or 0
                st.write(f"- **{d['title']}** ({d['subject']}) — {mastered}/{total} mastered")
