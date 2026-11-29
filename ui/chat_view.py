"""Interactive Learning Studio chat view."""

from __future__ import annotations

import streamlit as st

from studyforge.doc_indexer import format_grounding_context, retrieve_relevant_chunks
from studyforge.llm_engine import GeminiEngine, LLMServiceError
from studyforge.storage import StudioStorage
from studyforge.studio_prompts import build_doc_action_prompt, build_studio_system_prompt
from ui.sidebar import StudioState


def _run_assistant_turn(
    storage: StudioStorage,
    engine: GeminiEngine,
    state: StudioState,
    user_message: str,
    *,
    raw_prompt_override: str | None = None,
) -> None:
    """Persist user message, stream Gemini reply, and save assistant turn."""
    history = storage.get_turns(state.session_id)
    storage.add_turn(state.session_id, "user", user_message)

    # Auto-title new sessions from the first user prompt
    session = storage.get_session(state.session_id)
    if session and session["title"] == "New Study Session" and len(history) == 0:
        short_title = user_message.strip().splitlines()[0][:42]
        if len(user_message.strip()) > 42:
            short_title += "..."
        storage.update_session_meta(state.session_id, title=short_title or "Study Session")

    grounding_text = ""
    if state.active_doc_id and not raw_prompt_override:
        chunks = storage.get_document_chunks(state.active_doc_id)
        relevant = retrieve_relevant_chunks(user_message, chunks, top_k=4)
        grounding_text = format_grounding_context(relevant)

    system_prompt = build_studio_system_prompt(
        subject=state.subject,
        persona=state.persona,
        depth=state.depth,
        academic_tier=state.academic_tier,
        has_document_context=bool(grounding_text or raw_prompt_override),
    )

    final_prompt = raw_prompt_override or (
        f"{user_message}\n\n{grounding_text}" if grounding_text else user_message
    )

    with st.chat_message("user"):
        st.markdown(user_message)

    with st.chat_message("assistant"):
        try:
            full_reply = st.write_stream(
                engine.stream_chat(
                    system_instruction=system_prompt,
                    history=history[-12:],
                    user_prompt=final_prompt,
                )
            )
            if isinstance(full_reply, str) and full_reply.strip():
                storage.add_turn(state.session_id, "assistant", full_reply.strip())
        except LLMServiceError as exc:
            st.error(exc.message)


def render_chat_view(
    storage: StudioStorage,
    engine: GeminiEngine,
    state: StudioState,
    triggered_action: str | None = None,
) -> None:
    """Render the main StudyForge AI chat workspace."""
    doc_badge = (
        f"<span class='sf-badge'>📄 {state.active_doc_name}</span>"
        if state.active_doc_name
        else ""
    )
    st.markdown(
        f"""
        <div class="sf-hero">
            <h2>Learning Studio</h2>
            <p>
                <span class="sf-badge">{state.subject}</span>
                <span class="sf-badge">{state.persona}</span>
                <span class="sf-badge">{state.depth}</span>
                {doc_badge}
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Handle one-click PDF actions from sidebar
    if triggered_action in ("doc_summary", "doc_cheat_sheet") and state.active_doc_id:
        chunks = storage.get_document_chunks(state.active_doc_id)
        excerpts = format_grounding_context(chunks[:8])
        action_key = "summary" if triggered_action == "doc_summary" else "cheat_sheet"
        label = "Summarize this PDF" if action_key == "summary" else "Generate a Revision Cheat Sheet"
        prompt = build_doc_action_prompt(action_key, state.active_doc_name or "Document", excerpts)
        _run_assistant_turn(storage, engine, state, label, raw_prompt_override=prompt)
        st.rerun()

    turns = storage.get_turns(state.session_id)

    if not turns:
        st.info(
            "Ask a question, paste code to review, or pick a quick starter below to begin your session."
        )
        c1, c2, c3 = st.columns(3)
        starter = None
        if c1.button("💡 Explain a core concept", use_container_width=True):
            starter = f"Give me an intuitive overview of the most important foundational concept in {state.subject}."
        if c2.button("📝 Exam-style 5-mark answer", use_container_width=True):
            starter = f"Write a structured 5-mark exam answer on a high-yield topic in {state.subject}."
        if c3.button("🧩 Give me a practice problem", use_container_width=True):
            starter = f"Give me one {state.depth.lower()} practice problem in {state.subject} and wait for my attempt."
        if starter:
            _run_assistant_turn(storage, engine, state, starter)
            st.rerun()

    for turn in turns:
        with st.chat_message(turn["role"]):
            st.markdown(turn["content"])

    # Utility bar for exporting notes or regenerating last reply
    if turns:
        u1, u2 = st.columns([1, 5])
        if u1.button("🔄 Regenerate", help="Regenerate the last assistant response"):
            last_user = next((t["content"] for t in reversed(turns) if t["role"] == "user"), None)
            if last_user:
                storage.delete_last_assistant_turn(state.session_id)
                _run_assistant_turn(storage, engine, state, last_user)
                st.rerun()

        markdown_export = "\n\n---\n\n".join(
            f"**{t['role'].upper()}**:\n\n{t['content']}" for t in turns
        )
        u2.download_button(
            "⬇️ Export Notes (.md)",
            data=markdown_export,
            file_name="studyforge_notes.md",
            mime="text/markdown",
        )

    user_input = st.chat_input(f"Ask StudyForge about {state.subject}...")
    if user_input and user_input.strip():
        _run_assistant_turn(storage, engine, state, user_input.strip())
        st.rerun()
