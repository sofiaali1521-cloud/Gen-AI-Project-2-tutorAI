"""SQLite persistence layer for StudyForge AI."""

from __future__ import annotations

import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


class StorageError(Exception):
    """Raised when local SQLite operations fail."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class StudioStorage:
    """Manages study sessions, chat turns, PDFs, flashcard decks, and quiz runs."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        try:
            conn = sqlite3.connect(self.db_path, timeout=15)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON;")
            yield conn
            conn.commit()
        except sqlite3.Error as exc:
            raise StorageError(f"Database error: {exc}") from exc
        finally:
            if "conn" in locals():
                conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS study_sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    persona TEXT NOT NULL,
                    depth TEXT NOT NULL,
                    academic_tier TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chat_turns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES study_sessions(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    page_count INTEGER NOT NULL,
                    char_count INTEGER NOT NULL,
                    uploaded_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS document_chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    document_id TEXT NOT NULL,
                    page_number INTEGER NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS flashcard_decks (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    source_label TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS flashcards (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    deck_id TEXT NOT NULL,
                    front TEXT NOT NULL,
                    back TEXT NOT NULL,
                    hint TEXT NOT NULL DEFAULT '',
                    confidence TEXT NOT NULL DEFAULT 'new',
                    FOREIGN KEY (deck_id) REFERENCES flashcard_decks(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS quiz_runs (
                    id TEXT PRIMARY KEY,
                    topic TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    score INTEGER NOT NULL,
                    total_questions INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    # --- Study Sessions ---
    def create_session(
        self,
        *,
        title: str = "New Study Session",
        subject: str = "Computer Science",
        persona: str = "Concept Builder",
        depth: str = "Intermediate",
        academic_tier: str = "Undergraduate",
    ) -> dict[str, Any]:
        session_id = uuid.uuid4().hex[:12]
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO study_sessions (
                    id, title, subject, persona, depth, academic_tier, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (session_id, title, subject, persona, depth, academic_tier, now, now),
            )
        return self.get_session(session_id)  # type: ignore[return-value]

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM study_sessions WHERE id = ?",
                (session_id,),
            ).fetchone()
            return dict(row) if row else None

    def list_sessions(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM study_sessions ORDER BY updated_at DESC"
            ).fetchall()
            return [dict(r) for r in rows]

    def update_session_meta(
        self,
        session_id: str,
        *,
        title: str | None = None,
        subject: str | None = None,
        persona: str | None = None,
        depth: str | None = None,
        academic_tier: str | None = None,
    ) -> None:
        current = self.get_session(session_id)
        if not current:
            return
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE study_sessions
                SET title = ?, subject = ?, persona = ?, depth = ?, academic_tier = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    title or current["title"],
                    subject or current["subject"],
                    persona or current["persona"],
                    depth or current["depth"],
                    academic_tier or current["academic_tier"],
                    _utc_now(),
                    session_id,
                ),
            )

    def delete_session(self, session_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM study_sessions WHERE id = ?", (session_id,))

    # --- Chat Turns ---
    def add_turn(self, session_id: str, role: str, content: str) -> int:
        now = _utc_now()
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO chat_turns (session_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                (session_id, role, content, now),
            )
            conn.execute(
                "UPDATE study_sessions SET updated_at = ? WHERE id = ?",
                (now, session_id),
            )
            return int(cur.lastrowid or 0)

    def get_turns(self, session_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, session_id, role, content, created_at FROM chat_turns WHERE session_id = ? ORDER BY id ASC",
                (session_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def clear_turns(self, session_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM chat_turns WHERE session_id = ?", (session_id,))

    def delete_last_assistant_turn(self, session_id: str) -> None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id FROM chat_turns WHERE session_id = ? AND role = 'assistant' ORDER BY id DESC LIMIT 1",
                (session_id,),
            ).fetchone()
            if row:
                conn.execute("DELETE FROM chat_turns WHERE id = ?", (row["id"],))

    # --- Documents & Chunks ---
    def save_document(
        self,
        *,
        filename: str,
        page_count: int,
        chunks: list[tuple[int, int, str]],
    ) -> str:
        doc_id = uuid.uuid4().hex[:10]
        char_count = sum(len(c[2]) for c in chunks)
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO documents (id, filename, page_count, char_count, uploaded_at) VALUES (?, ?, ?, ?, ?)",
                (doc_id, filename, page_count, char_count, _utc_now()),
            )
            conn.executemany(
                "INSERT INTO document_chunks (document_id, page_number, chunk_index, text) VALUES (?, ?, ?, ?)",
                [(doc_id, page_no, idx, text) for page_no, idx, text in chunks],
            )
        return doc_id

    def list_documents(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM documents ORDER BY uploaded_at DESC"
            ).fetchall()
            return [dict(r) for r in rows]

    def get_document_chunks(self, doc_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT page_number, chunk_index, text FROM document_chunks WHERE document_id = ? ORDER BY chunk_index ASC",
                (doc_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def delete_document(self, doc_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))

    # --- Flashcard Decks ---
    def create_flashcard_deck(
        self,
        *,
        title: str,
        subject: str,
        source_label: str,
        cards: list[dict[str, str]],
    ) -> str:
        deck_id = uuid.uuid4().hex[:10]
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO flashcard_decks (id, title, subject, source_label, created_at) VALUES (?, ?, ?, ?, ?)",
                (deck_id, title, subject, source_label, _utc_now()),
            )
            conn.executemany(
                "INSERT INTO flashcards (deck_id, front, back, hint, confidence) VALUES (?, ?, ?, ?, 'new')",
                [(deck_id, c["front"], c["back"], c.get("hint", "")) for c in cards],
            )
        return deck_id

    def list_flashcard_decks(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT d.*,
                       COUNT(f.id) AS card_count,
                       SUM(CASE WHEN f.confidence = 'mastered' THEN 1 ELSE 0 END) AS mastered_count
                FROM flashcard_decks d
                LEFT JOIN flashcards f ON d.id = f.deck_id
                GROUP BY d.id
                ORDER BY d.created_at DESC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def get_deck_cards(self, deck_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM flashcards WHERE deck_id = ? ORDER BY id ASC",
                (deck_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def update_card_confidence(self, card_id: int, confidence: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE flashcards SET confidence = ? WHERE id = ?",
                (confidence, card_id),
            )

    def delete_flashcard_deck(self, deck_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM flashcard_decks WHERE id = ?", (deck_id,))

    # --- Quiz Runs ---
    def record_quiz_run(
        self,
        *,
        topic: str,
        subject: str,
        score: int,
        total_questions: int,
    ) -> str:
        run_id = uuid.uuid4().hex[:10]
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO quiz_runs (id, topic, subject, score, total_questions, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (run_id, topic, subject, score, total_questions, _utc_now()),
            )
        return run_id

    def list_quiz_runs(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM quiz_runs ORDER BY created_at DESC"
            ).fetchall()
            return [dict(r) for r in rows]

    def get_analytics_summary(self) -> dict[str, Any]:
        with self._connect() as conn:
            sessions = conn.execute("SELECT COUNT(*) FROM study_sessions").fetchone()[0]
            turns = conn.execute("SELECT COUNT(*) FROM chat_turns WHERE role = 'user'").fetchone()[0]
            docs = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            total_cards = conn.execute("SELECT COUNT(*) FROM flashcards").fetchone()[0]
            mastered_cards = conn.execute(
                "SELECT COUNT(*) FROM flashcards WHERE confidence = 'mastered'"
            ).fetchone()[0]
            quiz_rows = conn.execute("SELECT score, total_questions FROM quiz_runs").fetchall()
            total_q = sum(r["total_questions"] for r in quiz_rows)
            total_s = sum(r["score"] for r in quiz_rows)
            avg_accuracy = round((total_s / total_q) * 100, 1) if total_q else 0.0
            return {
                "sessions": sessions,
                "questions_asked": turns,
                "documents": docs,
                "total_cards": total_cards,
                "mastered_cards": mastered_cards,
                "quizzes_taken": len(quiz_rows),
                "avg_accuracy": avg_accuracy,
            }
