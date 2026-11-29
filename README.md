# 🔥 StudyForge AI — Personal Learning Studio

**StudyForge AI** is a modular AI-powered learning workspace built with **Python**, **Streamlit**, **Google Gemini (`google-genai`)**, **PyPDF**, and **SQLite**.

It combines an adaptive study mentor, a PDF Knowledge Vault with BM25 page-cited retrieval, an **Active-Recall Flashcard Studio**, an auto-graded **Quiz Arena**, and a **Study Insights** tracker.

---

## ✨ Features

- **5 Mentor Personas**:
  - **Concept Builder**: Intuition-first explanations, analogies, and 3-bullet recaps.
  - **Socratic Coach**: Guides you with targeted questions instead of spoiling the answer.
  - **Exam Strategist**: Structured 2-mark / 5-mark / 10-mark exam-ready formatting.
  - **Code Reviewer**: Bug diagnosis, clean fixes, and Big-O complexity analysis.
  - **Problem Workshop**: Calibrated practice problems with progressive hints.
- **PDF Knowledge Vault**:
  - Extracts and chunks uploaded PDFs with `pypdf` and retrieves relevant passages using BM25 scoring with `[Page X]` citations.
  - One-click **Summarize**, **Cheat Sheet**, **Make Cards**, and **PDF Quiz** actions.
- **🃏 Flashcard Studio**:
  - Generates structured active-recall flashcard decks from any topic or PDF.
  - Interactive flip cards with hints and mastery tracking (*Needs Review*, *Good*, *Mastered*).
- **🎯 Quiz Arena**:
  - Generates validated 4-option MCQs with per-question explanations and score history.
- **📊 Study Insights**:
  - Tracks total sessions, questions asked, flashcard mastery, and quiz accuracy in SQLite.

---

## 📁 Project Structure

```text
StudyForge-AI/
├── app.py                     # Streamlit entrypoint & workspace router
├── requirements.txt
├── .env.example
├── .gitignore
├── studyforge/
│   ├── __init__.py
│   ├── settings.py            # Config, model catalog, subjects & personas
│   ├── llm_engine.py          # google-genai wrapper (streaming & structured JSON)
│   ├── storage.py             # SQLite persistence for sessions, cards, quizzes, PDFs
│   ├── doc_indexer.py         # PyPDF extraction, chunking & BM25 retrieval
│   ├── studio_prompts.py      # Persona & PDF-action prompt builders
│   ├── flashcards.py          # AI flashcard deck generator
│   └── quiz_engine.py         # MCQ generator & grading service
├── ui/
│   ├── __init__.py
│   ├── theme.py               # Custom Warm-Slate & Emerald/Amber CSS
│   ├── sidebar.py             # Session, profile & PDF Knowledge Vault controls
│   ├── chat_view.py           # Learning Studio chat & Markdown notes export
│   ├── flashcards_view.py     # Interactive flip-card reviewer
│   ├── quiz_view.py           # Quiz Arena form & results breakdown
│   └── analytics_view.py      # Study Insights metrics & history
└── tests/
    └── test_studyforge.py     # Unit & integration tests
```

---

## 🚀 Quick Start

1. **Create & activate a virtual environment** (recommended):
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure your Gemini API key**:
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and set `GEMINI_API_KEY`.

4. **Run StudyForge AI**:
   ```bash
   streamlit run app.py
   ```
