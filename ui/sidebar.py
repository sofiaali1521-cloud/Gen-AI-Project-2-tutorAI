"""Sidebar controls for StudyForge AI."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import streamlit as st

from studyforge.doc_indexer import DocumentIndexError, extract_and_chunk_pdf
from studyforge.llm_engine import GeminiEngine
from studyforge.settings import (
    ACADEMIC_TIERS,
    DEPTH_LEVELS,
    STUDY_PERSONAS,
    STUDY_SUBJECTS,
    SUPPORTED_MODELS,
)
from studyforge.storage import StudioStorage


@dataclass
class StudioState:
    session_id: str
    subject: str
    persona: str
    depth: str
    academic_tier: str
    active_doc_id: str | None
    active_doc_name: str | None


def render_sidebar(storage: StudioStorage, engine: GeminiEngine) -> tuple[StudioState, str | None]:
    """Render sidebar controls and return (StudioState, optional triggered action)."""
    triggered_action: str | None = None

    with st.sidebar:
        st.markdown("## 🔥 StudyForge AI")
        st.caption("Personal Learning Studio")

        # --- Model & API Key ---
        with st.expander("⚙️ Engine & API Key", expanded=not engine.is_configured):
            selected_model = st.selectbox(
                "Gemini Model",
                options=SUPPORTED_MODELS,
                index=SUPPORTED_MODELS.index(engine.model) if engine.model in SUPPORTED_MODELS else 0,
            )
            api_override = st.text_input(
                "API Key (optional override)",
                type="password",
                placeholder="Paste GEMINI_API_KEY...",
                value=st.session_state.get("sf_api_override", ""),
            )
            st.session_state["sf_api_override"] = api_override
            if api_override.strip():
                engine.set_credentials(api_override.strip(), selected_model)
            else:
                engine.set_credentials(engine.api_key, selected_model)

            if engine.is_configured:
                st.success(f"Connected · `{engine.model}`")
            else:
                st.warning("Add `GEMINI_API_KEY` in `.env` or above.")

        st.divider()

        # --- Study Sessions ---
        st.markdown("### 🗂️ Study Sessions")
        col_new, col_clear = st.columns(2)
        if col_new.button("➕ New", use_container_width=True):
            new_s = storage.create_session(title="New Study Session")
            st.session_state["sf_session_id"] = new_s["id"]
            st.rerun()

        sessions = storage.list_sessions()
        active_id = st.session_state.get("sf_session_id")
        session_ids = [s["id"] for s in sessions]
        if active_id not in session_ids and sessions:
            active_id = sessions[0]["id"]
            st.session_state["sf_session_id"] = active_id

        session_labels = {s["id"]: f"{s['title']} ({s['subject']})" for s in sessions}
        if sessions:
            chosen_id = st.selectbox(
                "Active Session",
                options=session_ids,
                index=session_ids.index(active_id),
                format_func=lambda sid: session_labels.get(sid, sid),
                label_visibility="collapsed",
            )
            if chosen_id != active_id:
                st.session_state["sf_session_id"] = chosen_id
                st.rerun()
            active_id = chosen_id

        if col_clear.button("🧹 Clear Chat", use_container_width=True) and active_id:
            storage.clear_turns(active_id)
            st.rerun()

        current_session: dict[str, Any] = storage.get_session(active_id) or {}

        with st.expander("✏️ Rename / Delete Session", expanded=False):
            new_title = st.text_input("Session Title", value=current_session.get("title", ""))
            c1, c2 = st.columns(2)
            if c1.button("Save", use_container_width=True) and active_id and new_title.strip():
                storage.update_session_meta(active_id, title=new_title.strip())
                st.rerun()
            if c2.button("Delete", use_container_width=True) and active_id and len(sessions) > 1:
                storage.delete_session(active_id)
                st.session_state.pop("sf_session_id", None)
                st.rerun()

        st.divider()

        # --- Learning Profile ---
        st.markdown("### 🎯 Learning Profile")
        saved_subj = current_session.get("subject", STUDY_SUBJECTS[0])
        is_custom = saved_subj not in STUDY_SUBJECTS or saved_subj == "Custom Topic"
        subj_choice = st.selectbox(
            "Subject",
            options=STUDY_SUBJECTS,
            index=STUDY_SUBJECTS.index("Custom Topic") if is_custom else STUDY_SUBJECTS.index(saved_subj),
        )
        if subj_choice == "Custom Topic":
            subject = st.text_input(
                "Enter Custom Topic",
                value="" if saved_subj == "Custom Topic" else saved_subj,
                placeholder="e.g. Distributed Systems",
            ).strip() or "Custom Topic"
        else:
            subject = subj_choice

        persona_keys = list(STUDY_PERSONAS.keys())
        saved_persona = current_session.get("persona", persona_keys[0])
        persona = st.selectbox(
            "Mentor Persona",
            options=persona_keys,
            index=persona_keys.index(saved_persona) if saved_persona in persona_keys else 0,
            help="Changes how StudyForge structures explanations and hints.",
        )

        saved_depth = current_session.get("depth", DEPTH_LEVELS[1])
        depth = st.select_slider(
            "Depth",
            options=DEPTH_LEVELS,
            value=saved_depth if saved_depth in DEPTH_LEVELS else DEPTH_LEVELS[1],
        )

        saved_tier = current_session.get("academic_tier", ACADEMIC_TIERS[1])
        academic_tier = st.selectbox(
            "Academic Tier",
            options=ACADEMIC_TIERS,
            index=ACADEMIC_TIERS.index(saved_tier) if saved_tier in ACADEMIC_TIERS else 1,
        )

        if active_id and (
            subject != current_session.get("subject")
            or persona != current_session.get("persona")
            or depth != current_session.get("depth")
            or academic_tier != current_session.get("academic_tier")
        ):
            storage.update_session_meta(
                active_id,
                subject=subject,
                persona=persona,
                depth=depth,
                academic_tier=academic_tier,
            )

        st.divider()

        # --- PDF Knowledge Vault ---
        st.markdown("### 📚 Knowledge Vault (PDF)")
        uploaded = st.file_uploader("Upload Study PDF", type=["pdf"], label_visibility="collapsed")
        if uploaded is not None:
            file_sig = f"{uploaded.name}:{uploaded.size}"
            if st.session_state.get("sf_last_upload_sig") != file_sig:
                try:
                    pages, chunks = extract_and_chunk_pdf(uploaded.getvalue())
                    doc_id = storage.save_document(
                        filename=uploaded.name,
                        page_count=pages,
                        chunks=chunks,
                    )
                    st.session_state["sf_last_upload_sig"] = file_sig
                    st.session_state["sf_active_doc_id"] = doc_id
                    st.success(f"Indexed `{uploaded.name}` ({pages} pages, {len(chunks)} chunks).")
                except DocumentIndexError as exc:
                    st.error(str(exc))

        docs = storage.list_documents()
        active_doc_id: str | None = None
        active_doc_name: str | None = None
        if docs:
            doc_options = [None] + [d["id"] for d in docs]
            doc_names = {d["id"]: f"{d['filename']} ({d['page_count']}p)" for d in docs}
            cur_doc = st.session_state.get("sf_active_doc_id")
            if cur_doc not in doc_options:
                cur_doc = docs[0]["id"]
            chosen_doc = st.selectbox(
                "Active Document",
                options=doc_options,
                index=doc_options.index(cur_doc),
                format_func=lambda did: "None (General Knowledge)" if did is None else doc_names.get(did, did),
            )
            st.session_state["sf_active_doc_id"] = chosen_doc
            active_doc_id = chosen_doc
            if active_doc_id:
                active_doc_name = next((d["filename"] for d in docs if d["id"] == active_doc_id), None)
                b1, b2 = st.columns(2)
                if b1.button("📝 Summarize", use_container_width=True):
                    triggered_action = "doc_summary"
                if b2.button("⚡ Cheat Sheet", use_container_width=True):
                    triggered_action = "doc_cheat_sheet"
                b3, b4 = st.columns(2)
                if b3.button("🃏 Make Cards", use_container_width=True):
                    triggered_action = "doc_flashcards"
                if b4.button("🎯 PDF Quiz", use_container_width=True):
                    triggered_action = "doc_quiz"

    return (
        StudioState(
            session_id=active_id or "",
            subject=subject,
            persona=persona,
            depth=depth,
            academic_tier=academic_tier,
            active_doc_id=active_doc_id,
            active_doc_name=active_doc_name,
        ),
        triggered_action,
    )
