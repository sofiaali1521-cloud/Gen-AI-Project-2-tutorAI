"""Interactive Quiz Arena view for StudyForge AI."""

from __future__ import annotations

import streamlit as st

from studyforge.doc_indexer import format_grounding_context
from studyforge.llm_engine import LLMServiceError
from studyforge.quiz_engine import QuizPayload, QuizService
from studyforge.storage import StudioStorage
from ui.sidebar import StudioState


def render_quiz_view(
    storage: StudioStorage,
    quiz_svc: QuizService,
    state: StudioState,
    *,
    auto_pdf: bool = False,
) -> None:
    """Render MCQ quiz generator, interactive test form, and results breakdown."""
    st.markdown(
        """
        <div class="sf-hero">
            <h2>🎯 Quiz Arena</h2>
            <p>Test your understanding with auto-graded conceptual MCQs and detailed explanations.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("📝 Configure New Quiz", expanded=auto_pdf or "sf_active_quiz" not in st.session_state):
        c1, c2 = st.columns([2, 1])
        topic = c1.text_input(
            "Quiz Topic",
            value=state.active_doc_name or state.subject,
            placeholder="e.g. Recursion & Dynamic Programming",
        )
        num_q = c2.slider("Questions", min_value=3, max_value=10, value=5)
        use_pdf = st.checkbox(
            f"Use active PDF ({state.active_doc_name})",
            value=bool(state.active_doc_id),
            disabled=not bool(state.active_doc_id),
            key="quiz_use_pdf",
        )

        if st.button("⚡ Start Quiz", type="primary"):
            if not topic.strip():
                st.warning("Please enter a quiz topic.")
            else:
                doc_ctx = ""
                if use_pdf and state.active_doc_id:
                    chunks = storage.get_document_chunks(state.active_doc_id)
                    doc_ctx = format_grounding_context(chunks[:6])
                with st.spinner("Crafting quiz questions..."):
                    try:
                        payload = quiz_svc.create_quiz(
                            topic=topic.strip(),
                            subject=state.subject,
                            num_questions=num_q,
                            depth=state.depth,
                            document_context=doc_ctx,
                        )
                        st.session_state["sf_active_quiz"] = payload.model_dump()
                        st.session_state["sf_quiz_topic"] = topic.strip()
                        st.session_state.pop("sf_quiz_result", None)
                        st.rerun()
                    except LLMServiceError as exc:
                        st.error(exc.message)

    raw_quiz = st.session_state.get("sf_active_quiz")
    if raw_quiz:
        payload = QuizPayload.model_validate(raw_quiz)
        st.subheader(payload.title)

        result = st.session_state.get("sf_quiz_result")
        if result is None:
            with st.form("sf_quiz_form"):
                answers: dict[int, int] = {}
                for idx, q in enumerate(payload.questions):
                    st.markdown(f"**Q{idx + 1}. {q.question}**")
                    choice = st.radio(
                        f"Select answer for Q{idx + 1}",
                        options=list(range(len(q.options))),
                        format_func=lambda i, opts=q.options: opts[i],
                        index=None,
                        key=f"sf_q_{idx}",
                        label_visibility="collapsed",
                    )
                    if choice is not None:
                        answers[idx] = choice
                    st.divider()

                submitted = st.form_submit_button("✅ Submit Answers", type="primary")
                if submitted:
                    res = quiz_svc.grade_and_save(
                        topic=st.session_state.get("sf_quiz_topic", payload.title),
                        subject=state.subject,
                        questions=payload.questions,
                        user_answers=answers,
                    )
                    st.session_state["sf_quiz_result"] = res
                    st.rerun()
        else:
            st.success(
                f"Score: **{result['score']} / {result['total']}** ({result['percent']}%)"
            )
            for item in result["details"]:
                icon = "✅" if item["is_correct"] else "❌"
                with st.expander(f"{icon} Q{item['index'] + 1}: {item['question']}", expanded=not item["is_correct"]):
                    chosen = item["chosen"]
                    chosen_text = item["options"][chosen] if chosen is not None else "No answer selected"
                    correct_text = item["options"][item["correct_index"]]
                    st.write(f"**Your answer:** {chosen_text}")
                    st.write(f"**Correct answer:** {correct_text}")
                    st.info(item["explanation"])

            if st.button("🔁 Take Another Quiz"):
                st.session_state.pop("sf_active_quiz", None)
                st.session_state.pop("sf_quiz_result", None)
                st.rerun()
