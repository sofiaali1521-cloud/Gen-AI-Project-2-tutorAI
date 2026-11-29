"""Interactive Flashcard Studio view for active recall."""

from __future__ import annotations

import streamlit as st

from studyforge.doc_indexer import format_grounding_context
from studyforge.flashcards import FlashcardService
from studyforge.llm_engine import LLMServiceError
from studyforge.storage import StudioStorage
from ui.sidebar import StudioState


def render_flashcards_view(
    storage: StudioStorage,
    flashcard_svc: FlashcardService,
    state: StudioState,
    *,
    auto_pdf: bool = False,
) -> None:
    """Render deck generator and interactive flip-card reviewer."""
    st.markdown(
        """
        <div class="sf-hero">
            <h2>🃏 Flashcard Studio</h2>
            <p>Turn any topic or uploaded PDF into active-recall flashcards and track your mastery.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("✨ Create New Flashcard Deck", expanded=auto_pdf or not storage.list_flashcard_decks()):
        c1, c2 = st.columns([2, 1])
        topic = c1.text_input(
            "Topic or Focus",
            value=state.active_doc_name or state.subject,
            placeholder="e.g. Binary Search Trees, Normalization, Newton's Laws",
        )
        count = c2.slider("Number of Cards", min_value=4, max_value=15, value=8)
        use_pdf = st.checkbox(
            f"Ground in active PDF ({state.active_doc_name})",
            value=bool(state.active_doc_id),
            disabled=not bool(state.active_doc_id),
        )
        if st.button("🚀 Generate Deck", type="primary"):
            if not topic.strip():
                st.warning("Enter a topic name first.")
            else:
                doc_ctx = ""
                src_label = "Topic Prompt"
                if use_pdf and state.active_doc_id:
                    chunks = storage.get_document_chunks(state.active_doc_id)
                    doc_ctx = format_grounding_context(chunks[:6])
                    src_label = state.active_doc_name or "PDF"
                with st.spinner("Forging flashcards..."):
                    try:
                        deck_id = flashcard_svc.generate_deck(
                            topic=topic.strip(),
                            subject=state.subject,
                            count=count,
                            depth=state.depth,
                            document_context=doc_ctx,
                            source_label=src_label,
                        )
                        st.session_state["sf_selected_deck"] = deck_id
                        st.session_state["sf_card_idx"] = 0
                        st.session_state["sf_card_flipped"] = False
                        st.success("Deck created!")
                        st.rerun()
                    except LLMServiceError as exc:
                        st.error(exc.message)

    decks = storage.list_flashcard_decks()
    if not decks:
        st.info("No flashcard decks yet. Generate your first deck above!")
        return

    deck_ids = [d["id"] for d in decks]
    selected_id = st.session_state.get("sf_selected_deck")
    if selected_id not in deck_ids:
        selected_id = deck_ids[0]
        st.session_state["sf_selected_deck"] = selected_id

    col_sel, col_del = st.columns([4, 1])
    deck_map = {
        d["id"]: f"{d['title']} · {d['mastered_count'] or 0}/{d['card_count']} mastered ({d['source_label']})"
        for d in decks
    }
    chosen_deck = col_sel.selectbox(
        "Select Deck",
        options=deck_ids,
        index=deck_ids.index(selected_id),
        format_func=lambda did: deck_map.get(did, did),
    )
    if chosen_deck != selected_id:
        st.session_state["sf_selected_deck"] = chosen_deck
        st.session_state["sf_card_idx"] = 0
        st.session_state["sf_card_flipped"] = False
        st.rerun()

    if col_del.button("🗑️ Delete Deck", use_container_width=True):
        storage.delete_flashcard_deck(chosen_deck)
        st.session_state.pop("sf_selected_deck", None)
        st.rerun()

    cards = storage.get_deck_cards(chosen_deck)
    if not cards:
        return

    idx = st.session_state.get("sf_card_idx", 0) % len(cards)
    flipped = st.session_state.get("sf_card_flipped", False)
    card = cards[idx]

    st.progress((idx + 1) / len(cards), text=f"Card {idx + 1} of {len(cards)} · Status: {card['confidence'].upper()}")

    side_label = "Answer" if flipped else "Prompt"
    side_body = card["back"] if flipped else card["front"]
    st.markdown(
        f"""
        <div class="sf-flashcard">
            <div class="sf-flashcard-label">{side_label}</div>
            <div class="sf-flashcard-body">{side_body}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if card.get("hint") and not flipped:
        with st.expander("💡 Show Hint"):
            st.write(card["hint"])

    b_prev, b_flip, b_next = st.columns(3)
    if b_prev.button("⬅️ Previous", use_container_width=True):
        st.session_state["sf_card_idx"] = (idx - 1) % len(cards)
        st.session_state["sf_card_flipped"] = False
        st.rerun()

    if b_flip.button("🔄 Flip Card", type="primary", use_container_width=True):
        st.session_state["sf_card_flipped"] = not flipped
        st.rerun()

    if b_next.button("Next ➡️", use_container_width=True):
        st.session_state["sf_card_idx"] = (idx + 1) % len(cards)
        st.session_state["sf_card_flipped"] = False
        st.rerun()

    st.caption("Rate your recall:")
    r1, r2, r3 = st.columns(3)
    if r1.button("🔁 Needs Review", use_container_width=True):
        storage.update_card_confidence(card["id"], "review")
        st.session_state["sf_card_idx"] = (idx + 1) % len(cards)
        st.session_state["sf_card_flipped"] = False
        st.rerun()
    if r2.button("👍 Good", use_container_width=True):
        storage.update_card_confidence(card["id"], "good")
        st.session_state["sf_card_idx"] = (idx + 1) % len(cards)
        st.session_state["sf_card_flipped"] = False
        st.rerun()
    if r3.button("⭐ Mastered", use_container_width=True):
        storage.update_card_confidence(card["id"], "mastered")
        st.session_state["sf_card_idx"] = (idx + 1) % len(cards)
        st.session_state["sf_card_flipped"] = False
        st.rerun()
