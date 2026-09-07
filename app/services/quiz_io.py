"""Import und Export eines kompletten Quiz als JSON.

Nutzt bewusst die vorhandene Pydantic-Serialisierung von `Quiz`, damit alle
Fragetypen (single/multiple/matching/rank_order) inklusive Antworten, richtiger
Antwort, Erklärung und `answer_required` ohne zusätzliche Mapping-Logik erhalten
bleiben. Exportiert bzw. importiert wird das interne Quiz-Modell - nicht das
Zoom-Poll-Format; der Zoom-Upload (`app.clients.zoom_client`) bleibt davon
unberührt.

Die rein internen Widget-IDs (`QuizQuestion.id`, `MatchingPair.id`) werden beim
Export bewusst ausgeblendet: Sie sind für Streamlit-Widget-Keys gedacht und
werden beim Import automatisch neu vergeben, sodass ein importiertes Quiz frische,
kollisionsfreie Keys erhält.
"""

import json
import re

from pydantic import ValidationError

from app.models.quiz import Quiz

DEFAULT_EXPORT_FILE_NAME = "open-lab-quiz.json"

_JSON_INDENT = 2
# Blendet die internen IDs auf Frage- und Matching-Paar-Ebene aus (siehe Modul-Docstring).
_EXPORT_EXCLUDE = {"questions": {"__all__": {"id": True, "pairs": {"__all__": {"id": True}}}}}


class QuizImportError(ValueError):
    """Die Datei enthält kein gültiges JSON oder nicht die erwartete Quiz-Struktur."""


def export_quiz_to_json(quiz: Quiz) -> str:
    """Serialisiert das komplette Quiz als eingerücktes JSON (UTF-8-tauglich)."""
    return quiz.model_dump_json(indent=_JSON_INDENT, exclude=_EXPORT_EXCLUDE)


def export_file_name(quiz: Quiz) -> str:
    """Leitet einen Dateinamen aus dem Quiztitel ab, z. B. ``open-lab-spotlight.json``."""
    slug = re.sub(r"[^a-z0-9]+", "-", quiz.title.lower()).strip("-")
    return f"{slug}.json" if slug else DEFAULT_EXPORT_FILE_NAME


def import_quiz_from_json(raw: str | bytes) -> Quiz:
    """Parst und validiert eine zuvor exportierte Quiz-Datei.

    Wirft `QuizImportError` mit einer verständlichen Meldung, wenn die Datei kein
    UTF-8/JSON ist oder die Struktur nicht zum Quiz-Modell passt.
    """
    if isinstance(raw, bytes):
        try:
            raw = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise QuizImportError("Die Datei ist nicht UTF-8-kodiert.") from exc

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise QuizImportError(f"Die Datei enthält kein gültiges JSON: {exc}.") from exc

    if not isinstance(parsed, dict):
        raise QuizImportError(
            "Die Datei muss ein einzelnes Quiz-Objekt enthalten "
            '(z. B. {"title": ..., "questions": [...]}).'
        )

    try:
        return Quiz.model_validate(parsed)
    except ValidationError as exc:
        raise QuizImportError(_format_validation_error(exc)) from exc


def _format_validation_error(exc: ValidationError) -> str:
    details = "\n".join(
        f"- {' → '.join(str(part) for part in error['loc']) or 'Quiz'}: {error['msg']}"
        for error in exc.errors()
    )
    return "Die Datei entspricht nicht der erwarteten Quiz-Struktur:\n" + details
