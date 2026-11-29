"""AI-powered Flashcard Deck generator and spaced-confidence manager."""

from __future__ import annotations

from pydantic import BaseModel, Field

from studyforge.llm_engine import GeminiEngine
from studyforge.storage import StudioStorage


class FlashcardItem(BaseModel):
    front: str = Field(..., min_length=3, description="Concise question, term, or prompt")
    back: str = Field(..., min_length=3, description="Clear, accurate answer or explanation")
    hint: str = Field(default="", description="Optional short memory cue")


class FlashcardDeckPayload(BaseModel):
    deck_title: str = Field(..., min_length=3)
    cards: list[FlashcardItem] = Field(..., min_length=1)


class FlashcardService:
    """Generates, stores, and tracks mastery for study flashcard decks."""

    def __init__(self, storage: StudioStorage, engine: GeminiEngine) -> None:
        self.storage = storage
        self.engine = engine

    def generate_deck(
        self,
        *,
        topic: str,
        subject: str,
        count: int = 8,
        depth: str = "Intermediate",
        document_context: str = "",
        source_label: str = "Topic Prompt",
    ) -> str:
        """Generate a structured flashcard deck via Gemini and persist it."""
        context_block = (
            f"\n\nGround the cards in these study excerpts:\n{document_context}"
            if document_context.strip()
            else ""
        )
        system_instruction = (
            "You are an expert instructional designer creating high-retention active-recall flashcards. "
            "Each card must test one atomic concept with a crisp front prompt, an accurate back answer, "
            "and a brief optional hint."
        )
        user_prompt = (
            f"Create {count} flashcards for Subject: '{subject}', Topic: '{topic}', "
            f"Depth: '{depth}'.{context_block}"
        )

        payload: FlashcardDeckPayload = self.engine.generate_structured(
            system_instruction=system_instruction,
            user_prompt=user_prompt,
            schema=FlashcardDeckPayload,
            temperature=0.35,
        )

        cards_data = [
            {"front": c.front.strip(), "back": c.back.strip(), "hint": c.hint.strip()}
            for c in payload.cards[:count]
        ]
        return self.storage.create_flashcard_deck(
            title=payload.deck_title.strip() or topic,
            subject=subject,
            source_label=source_label,
            cards=cards_data,
        )
