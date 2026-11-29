"""Unit and integration tests for StudyForge AI."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from studyforge.doc_indexer import (
    DocumentIndexError,
    extract_and_chunk_pdf,
    format_grounding_context,
    retrieve_relevant_chunks,
)
from studyforge.flashcards import FlashcardDeckPayload, FlashcardItem, FlashcardService
from studyforge.llm_engine import GeminiEngine, LLMServiceError, normalize_api_error
from studyforge.quiz_engine import QuizPayload, QuizQuestion, QuizService
from studyforge.storage import StudioStorage
from studyforge.studio_prompts import build_studio_system_prompt


class TestStudioStorage(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test.db"
        self.storage = StudioStorage(self.db_path)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_session_and_turns_lifecycle(self) -> None:
        session = self.storage.create_session(title="DSA Prep", subject="Data Structures & Algorithms")
        self.assertEqual(session["title"], "DSA Prep")

        self.storage.add_turn(session["id"], "user", "What is a heap?")
        self.storage.add_turn(session["id"], "assistant", "A heap is a complete binary tree.")
        turns = self.storage.get_turns(session["id"])
        self.assertEqual(len(turns), 2)
        self.assertEqual(turns[0]["role"], "user")

        self.storage.delete_last_assistant_turn(session["id"])
        self.assertEqual(len(self.storage.get_turns(session["id"])), 1)

        self.storage.clear_turns(session["id"])
        self.assertEqual(len(self.storage.get_turns(session["id"])), 0)

    def test_flashcards_and_analytics(self) -> None:
        deck_id = self.storage.create_flashcard_deck(
            title="OS Basics",
            subject="Operating Systems",
            source_label="Topic Prompt",
            cards=[
                {"front": "What is a process?", "back": "A program in execution.", "hint": "Active state"},
                {"front": "What is deadlock?", "back": "Circular wait for resources.", "hint": "4 conditions"},
            ],
        )
        cards = self.storage.get_deck_cards(deck_id)
        self.assertEqual(len(cards), 2)

        self.storage.update_card_confidence(cards[0]["id"], "mastered")
        self.storage.record_quiz_run(topic="OS", subject="Operating Systems", score=4, total_questions=5)

        summary = self.storage.get_analytics_summary()
        self.assertEqual(summary["total_cards"], 2)
        self.assertEqual(summary["mastered_cards"], 1)
        self.assertEqual(summary["quizzes_taken"], 1)
        self.assertEqual(summary["avg_accuracy"], 80.0)


class TestDocIndexer(unittest.TestCase):
    def test_empty_pdf_raises(self) -> None:
        with self.assertRaises(DocumentIndexError):
            extract_and_chunk_pdf(b"")

    def test_bm25_retrieval_prefers_relevant_chunk(self) -> None:
        chunks = [
            {"page_number": 1, "chunk_index": 0, "text": "Photosynthesis converts sunlight into glucose in plants."},
            {"page_number": 2, "chunk_index": 1, "text": "Quicksort uses a pivot element to partition arrays efficiently."},
            {"page_number": 3, "chunk_index": 2, "text": "TCP provides reliable ordered byte-stream delivery over IP."},
        ]
        top = retrieve_relevant_chunks("How does quicksort partition arrays?", chunks, top_k=1)
        self.assertEqual(len(top), 1)
        self.assertEqual(top[0]["page_number"], 2)
        formatted = format_grounding_context(top)
        self.assertIn("[Page 2]", formatted)


class TestServicesAndPrompts(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.storage = StudioStorage(Path(self.tmp.name) / "svc.db")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_flashcard_service_persists_generated_deck(self) -> None:
        mock_engine = MagicMock(spec=GeminiEngine)
        mock_engine.generate_structured.return_value = FlashcardDeckPayload(
            deck_title="Python Generators",
            cards=[
                FlashcardItem(front="What keyword creates a generator?", back="yield", hint="Pauses function"),
            ],
        )
        svc = FlashcardService(self.storage, mock_engine)
        deck_id = svc.generate_deck(topic="Generators", subject="Python Programming", count=1)
        cards = self.storage.get_deck_cards(deck_id)
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0]["back"], "yield")

    def test_quiz_service_grading(self) -> None:
        mock_engine = MagicMock(spec=GeminiEngine)
        svc = QuizService(self.storage, mock_engine)
        questions = [
            QuizQuestion(
                question="Time complexity of binary search?",
                options=["O(n)", "O(log n)", "O(n^2)", "O(1)"],
                correct_index=1,
                explanation="Halves search space each step.",
            ),
            QuizQuestion(
                question="FIFO data structure?",
                options=["Stack", "Queue", "Tree", "Graph"],
                correct_index=1,
                explanation="Queue is First-In-First-Out.",
            ),
        ]
        res = svc.grade_and_save(
            topic="DSA",
            subject="Data Structures & Algorithms",
            questions=questions,
            user_answers={0: 1, 1: 0},
        )
        self.assertEqual(res["score"], 1)
        self.assertEqual(res["total"], 2)
        self.assertEqual(res["percent"], 50.0)

    def test_error_normalization_and_prompt_builder(self) -> None:
        err = normalize_api_error(ValueError("Missing API key"), "gemini-2.5-flash")
        self.assertIsInstance(err, LLMServiceError)
        self.assertEqual(err.category, "missing_key")

        prompt = build_studio_system_prompt(
            subject="Physics",
            persona="Exam Strategist",
            depth="Advanced",
            academic_tier="Undergraduate",
            has_document_context=True,
        )
        self.assertIn("StudyForge AI", prompt)
        self.assertIn("[Page X]", prompt)


if __name__ == "__main__":
    unittest.main()
