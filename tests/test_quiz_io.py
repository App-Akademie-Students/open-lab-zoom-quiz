import json
from pathlib import Path

import pytest

from app.models.quiz import (
    MatchingPair,
    MatchingQuestion,
    MultipleQuestion,
    Quiz,
    RankOrderQuestion,
    SingleQuestion,
)
from app.services.quiz_io import (
    QuizImportError,
    export_file_name,
    export_quiz_to_json,
    import_quiz_from_json,
)


def _sample_quiz() -> Quiz:
    return Quiz(
        title="Open Lab Spotlight – Programmiersprachen",
        questions=[
            SingleQuestion(
                name="Welche Sprache hat keine Garbage Collection?",
                answers=["Java", "Python", "Rust", "C#"],
                right_answers=["Rust"],
                explanation="Rust verwaltet Speicher über Ownership statt über einen GC.",
            ),
            MultipleQuestion(
                name="Welche Sprachen sind statisch typisiert?",
                answers=["Python", "TypeScript", "Rust", "Ruby"],
                right_answers=["TypeScript", "Rust"],
                explanation="TypeScript und Rust prüfen Typen zur Compile-Zeit.",
            ),
            MatchingQuestion(
                name="Ordne die Sprache ihrem Einsatzgebiet zu.",
                pairs=[
                    MatchingPair(left="Python", right="Data Science"),
                    MatchingPair(left="Rust", right="Systemnahe Programmierung"),
                ],
                explanation="Die Zuordnung folgt dem jeweils typischen Haupteinsatz.",
            ),
            RankOrderQuestion(
                name="Bringe die Compiler-Phasen in die richtige Reihenfolge.",
                items=["Lexer", "Parser", "Codegen"],
                correct_order=["Lexer", "Parser", "Codegen"],
            ),
        ],
    )


def test_export_contains_full_structure_without_internal_ids():
    payload = json.loads(export_quiz_to_json(_sample_quiz()))

    assert payload["title"] == "Open Lab Spotlight – Programmiersprachen"
    assert [q["type"] for q in payload["questions"]] == ["single", "multiple", "matching", "rank_order"]
    assert payload["questions"][0]["right_answers"] == ["Rust"]
    assert payload["questions"][0]["explanation"].startswith("Rust verwaltet")
    assert "id" not in payload["questions"][0]
    assert all("id" not in pair for pair in payload["questions"][2]["pairs"])


def test_roundtrip_preserves_all_question_data():
    original = _sample_quiz()

    restored = import_quiz_from_json(export_quiz_to_json(original))

    assert restored.model_dump(exclude={"questions": {"__all__": {"id", "pairs"}}}) == original.model_dump(
        exclude={"questions": {"__all__": {"id", "pairs"}}}
    )
    # Frische, kollisionsfreie IDs beim Import (nicht aus der Datei übernommen).
    assert {q.id for q in restored.questions}.isdisjoint({q.id for q in original.questions})


def test_import_accepts_bytes():
    restored = import_quiz_from_json(export_quiz_to_json(_sample_quiz()).encode("utf-8"))
    assert restored.title.startswith("Open Lab Spotlight")


def test_import_rejects_invalid_json():
    with pytest.raises(QuizImportError, match="kein gültiges JSON"):
        import_quiz_from_json("{nicht: valide}")


def test_import_rejects_non_object_json():
    with pytest.raises(QuizImportError, match="einzelnes Quiz-Objekt"):
        import_quiz_from_json("[1, 2, 3]")


def test_import_rejects_wrong_structure_with_readable_message():
    broken = json.dumps(
        {
            "title": "Kaputt",
            "questions": [
                {"name": "F", "type": "single", "answers": ["A", "B"], "right_answers": ["A", "B"]}
            ],
        }
    )
    with pytest.raises(QuizImportError) as excinfo:
        import_quiz_from_json(broken)

    assert "erwarteten Quiz-Struktur" in str(excinfo.value)
    assert "questions" in str(excinfo.value)


def test_import_rejects_quiz_without_questions():
    with pytest.raises(QuizImportError):
        import_quiz_from_json(json.dumps({"title": "Leer", "questions": []}))


def test_import_accepts_existing_example_payload():
    example = Path(__file__).resolve().parent.parent / "quizzes" / "programmiersprachen.json"
    quiz = import_quiz_from_json(example.read_text(encoding="utf-8"))

    assert quiz.questions[0].type == "single"
    assert quiz.questions[0].explanation == ""


def test_export_file_name_is_slugified_with_fallback():
    assert export_file_name(_sample_quiz()) == "open-lab-spotlight-programmiersprachen.json"
    assert export_file_name(Quiz(title="!!!", questions=_sample_quiz().questions)) == "open-lab-quiz.json"
