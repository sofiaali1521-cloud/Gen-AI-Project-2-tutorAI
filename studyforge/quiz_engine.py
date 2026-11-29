"""Structured MCQ quiz generation and evaluation for StudyForge AI."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from studyforge.llm_engine import GeminiEngine
from studyforge.storage import StudioStorage


class QuizQuestion(BaseModel):
    question: str = Field(..., min_length=5)
    options: list[str] = Field(..., min_length=4, max_length=4)
    correct_index: int = Field(..., ge=0, le=3)
    explanation: str = Field(..., min_length=5)
    difficulty: Literal["Foundational", "Intermediate", "Advanced"] = "Intermediate"


class QuizPayload(BaseModel):
    title: str = Field(..., min_length=3)
    questions: list[QuizQuestion] = Field(..., min_length=1)


class QuizService:
    """Creates, grades, and logs interactive quizzes."""

    def __init__(self, storage: StudioStorage, engine: GeminiEngine) -> None:
        self.storage = storage
        self.engine = engine

    def create_quiz(
        self,
        *,
        topic: str,
        subject: str,
        num_questions: int = 5,
        depth: str = "Intermediate",
        document_context: str = "",
    ) -> QuizPayload:
        """Generate a validated set of 4-option MCQs."""
        context_block = (
            f"\n\nBase questions on these uploaded study excerpts:\n{document_context}"
            if document_context.strip()
            else ""
        )
        system_instruction = (
            "You are an assessment specialist designing fair, conceptual multiple-choice questions. "
            "Every question must have exactly 4 distinct options, a valid 0-based correct_index (0-3), "
            "and a clear explanation of why the correct option is right and distractors are wrong."
        )
        user_prompt = (
            f"Generate {num_questions} multiple-choice questions on '{topic}' "
            f"(Subject: {subject}, Difficulty: {depth}).{context_block}"
        )

        payload: QuizPayload = self.engine.generate_structured(
            system_instruction=system_instruction,
            user_prompt=user_prompt,
            schema=QuizPayload,
            temperature=0.3,
        )
        payload.questions = payload.questions[:num_questions]
        return payload

    def grade_and_save(
        self,
        *,
        topic: str,
        subject: str,
        questions: list[QuizQuestion],
        user_answers: dict[int, int],
    ) -> dict:
        """Compute quiz score, per-question breakdown, and save to SQLite."""
        correct = 0
        details = []
        for idx, q in enumerate(questions):
            chosen = user_answers.get(idx)
            is_right = chosen == q.correct_index
            if is_right:
                correct += 1
            details.append(
                {
                    "index": idx,
                    "question": q.question,
                    "options": q.options,
                    "chosen": chosen,
                    "correct_index": q.correct_index,
                    "is_correct": is_right,
                    "explanation": q.explanation,
                }
            )

        total = len(questions)
        self.storage.record_quiz_run(
            topic=topic,
            subject=subject,
            score=correct,
            total_questions=total,
        )
        pct = round((correct / total) * 100, 1) if total else 0.0
        return {"score": correct, "total": total, "percent": pct, "details": details}
