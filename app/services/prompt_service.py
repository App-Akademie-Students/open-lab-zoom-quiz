import json

from app.models.quiz import QuestionType, QuizGenerationParams, QuizQuestion

_SINGLE_TYPE_RULES = """Fragetyp-Vorgaben für "single":
- Erzeuge genau eine richtige Antwort pro Frage ("right_answers" enthält genau 1 Element).
- Alle übrigen Antworten sind eindeutig falsch."""

_MULTIPLE_TYPE_RULES = """Fragetyp-Vorgaben für "multiple":
- Erzeuge mindestens zwei richtige Antworten pro Frage ("right_answers" enthält mindestens 2 Elemente).
- Die Anzahl richtiger Antworten darf variieren (z. B. 2 oder 3 von {count}) - wähle sie fachlich sinnvoll, nicht immer dieselbe Anzahl.
- Der Fragetext muss eindeutig erkennen lassen, dass mehrere Antworten richtig sein können, z. B. "Welche der folgenden Aussagen treffen zu?" oder mit explizitem Hinweis "Mehrere Antworten sind möglich."
- Alle als richtig markierten Antworten müssen tatsächlich korrekt sein; keine weitere, nicht markierte Antwort darf ebenfalls korrekt sein.
- Keine teilweise richtigen Antworten und keine inhaltlich überlappenden oder semantisch identischen Antwortoptionen."""

_MATCHING_TYPE_RULES = """Fragetyp-Vorgaben für "matching":
- Erzeuge {count} Zuordnungspaare ("pairs"), jeweils mit "left" und "right".
- Jede linke Seite muss eindeutig genau einer rechten Seite zuzuordnen sein - keine doppeldeutigen Zuordnungen, bei denen mehrere rechte Werte plausibel passen würden.
- Keine identischen Werte innerhalb der linken Seiten, keine identischen Werte innerhalb der rechten Seiten.
- Der Fragetext muss klarstellen, dass es sich um eine Zuordnungsaufgabe handelt."""

_RANK_ORDER_TYPE_RULES = """Fragetyp-Vorgaben für "rank_order":
- Erzeuge {count} Elemente ("items") mit einer fachlich eindeutig richtigen Reihenfolge ("correct_order").
- Verwende ausschließlich Abläufe/Schritte mit echter, eindeutig festgelegter Reihenfolge - keine Schritte, deren Reihenfolge beliebig oder austauschbar wäre.
- Erzeuge keine doppeldeutigen Abläufe, bei denen mehrere Reihenfolgen fachlich vertretbar wären."""

_UNDERSTANDING_HINT = (
    "- Prüfe bevorzugt Verständnis, Anwendung, Bewertung und Transfer des Themas "
    "statt reiner Begriffs- oder Faktenabfrage. Reine Begriffsabfragen sind zu vermeiden."
)
_BASIC_HINT = (
    "- Fragen dürfen grundlegend sein, müssen aber trotzdem fachlich präzise, "
    "eindeutig und nicht trivial erraten werden können."
)

_UNIVERSAL_QUALITY_RULES = """Qualitätsanforderungen (unbedingt einhalten):
- Keine unnötig trivialen Fragen, die ohne Fachwissen erraten werden können.
- Keine doppelten oder inhaltlich sehr ähnlichen Fragen innerhalb des Sets.
- Jede Frage muss auch ohne zusätzlichen Kontext eindeutig verständlich sein."""

_CHOICE_QUALITY_RULES = """- Alle falschen Antworten (Distraktoren) müssen plausibel und thematisch passend sein - keine offensichtlich absurden oder leicht auszuschließenden Antworten.
- Keine teilweise richtigen Antworten - jede Antwort ist entweder eindeutig richtig oder eindeutig falsch.
- Die richtigen Antworten dürfen sich nicht durch Länge, Formulierung oder Detailgrad von den Distraktoren unterscheiden - sie dürfen nicht "auffallen".
- Keine Sammelantworten wie "Alle genannten" oder "Keine der genannten"."""

_EXPLANATION_RULE = (
    '- Ergänze pro Frage das Feld "explanation": eine kurze, fachlich fundierte Begründung '
    "(1-3 Sätze) in ganzen deutschen Sätzen, warum die richtige Lösung korrekt ist. "
    "Bei den Typen \"single\"/\"multiple\" nach Möglichkeit auch, warum die übrigen Antworten "
    "nicht zutreffen. Die Erklärung darf die Frage nicht trivial verraten, wenn sie isoliert gelesen wird."
)


def _structure_count(params: QuizGenerationParams) -> int:
    """Anzahl Antworten/Paare/Elemente pro Frage - rank_order braucht mindestens 3."""
    if params.question_type == "rank_order":
        return max(params.num_answers, 3)
    return params.num_answers


def _structure_count_line(params: QuizGenerationParams) -> str:
    count = _structure_count(params)
    if params.question_type == "matching":
        return f"- Jede Frage hat genau {count} Zuordnungspaare"
    if params.question_type == "rank_order":
        return f"- Jede Frage hat genau {count} Elemente in der Reihenfolge"
    return f"- Jede Frage hat genau {count} Antwortmöglichkeiten"


def _type_rules(params: QuizGenerationParams) -> str:
    count = _structure_count(params)
    if params.question_type == "multiple":
        return _MULTIPLE_TYPE_RULES.format(count=count)
    if params.question_type == "matching":
        return _MATCHING_TYPE_RULES.format(count=count)
    if params.question_type == "rank_order":
        return _RANK_ORDER_TYPE_RULES.format(count=count)
    return _SINGLE_TYPE_RULES


def _quality_rules(question_type: QuestionType) -> str:
    if question_type in ("single", "multiple"):
        return _UNIVERSAL_QUALITY_RULES + "\n" + _CHOICE_QUALITY_RULES
    return _UNIVERSAL_QUALITY_RULES


def _right_answers_rule(question_type: QuestionType) -> str:
    if question_type == "multiple":
        return (
            '- "right_answers" muss mindestens zwei Einträge enthalten, jeder davon exakt '
            'einem Eintrag aus "answers" entsprechend, ohne Duplikate.'
        )
    return '- "right_answers" muss genau ein Element enthalten, das exakt einem Eintrag aus "answers" entspricht.'


def _structure_rules(params: QuizGenerationParams) -> str:
    count = _structure_count(params)
    if params.question_type == "matching":
        return (
            f'- "pairs" muss genau {count} Einträge enthalten, jeweils mit "left" und "right".\n'
            '- Jeder "left"-Wert darf nur einmal vorkommen, jeder "right"-Wert darf nur einmal vorkommen '
            "(eindeutige 1:1-Zuordnung, keine Duplikate)."
        )
    if params.question_type == "rank_order":
        return (
            f'- "items" muss genau {count} inhaltlich verschiedene Einträge enthalten.\n'
            '- "correct_order" muss exakt dieselben Einträge wie "items" enthalten (keine fehlenden/zusätzlichen '
            "Einträge), nur in der fachlich eindeutig richtigen Reihenfolge."
        )
    return f'- "answers" muss pro Frage genau {count} Einträge enthalten.\n' + _right_answers_rule(
        params.question_type
    )


def _json_example(question_type: QuestionType) -> str:
    if question_type == "single":
        return """    {
      "name": "Fragetext",
      "type": "single",
      "answer_required": true,
      "answers": ["Antwort 1", "Antwort 2", "Antwort 3", "Antwort 4"],
      "right_answers": ["Antwort 2"],
      "explanation": "Kurze Begründung, warum Antwort 2 korrekt ist und die übrigen nicht."
    }"""
    if question_type == "multiple":
        return """    {
      "name": "Fragetext",
      "type": "multiple",
      "answer_required": true,
      "answers": ["Antwort 1", "Antwort 2", "Antwort 3", "Antwort 4"],
      "right_answers": ["Antwort 2", "Antwort 3"],
      "explanation": "Kurze Begründung, warum Antwort 2 und 3 korrekt sind und die übrigen nicht."
    }"""
    if question_type == "matching":
        return """    {
      "name": "Fragetext",
      "type": "matching",
      "answer_required": true,
      "pairs": [
        {"left": "Python", "right": "Data Science / AI"},
        {"left": "Rust", "right": "Systems Programming"},
        {"left": "TypeScript", "right": "Web Frontend"}
      ],
      "explanation": "Kurze Begründung, warum diese Zuordnung die fachlich richtige ist."
    }"""
    return """    {
      "name": "Fragetext",
      "type": "rank_order",
      "answer_required": true,
      "items": ["Schritt A", "Schritt B", "Schritt C"],
      "correct_order": ["Schritt A", "Schritt B", "Schritt C"],
      "explanation": "Kurze Begründung, warum diese Reihenfolge die fachlich richtige ist."
    }"""


def _review_correctness_criteria(question_type: QuestionType) -> str:
    if question_type == "multiple":
        return (
            "- Sind alle als richtig markierten Antworten tatsächlich korrekt?\n"
            "- Ist wirklich keine weitere, nicht markierte Antwort ebenfalls korrekt?\n"
            "- Ist die Anzahl richtiger Antworten fachlich sinnvoll (nicht zu viele, nicht zu wenige)?\n"
            "- Gibt es teilweise richtige, überlappende oder semantisch identische Antwortoptionen? "
            "Falls ja: korrigieren oder verwerfen.\n"
            "- Sind die Distraktoren plausibel, oder offensichtlich falsch/absurd?\n"
            "- Fallen die richtigen Antworten sprachlich auf (Länge, Formulierung, Detailgrad)? "
            "Falls ja: Formulierungen angleichen."
        )
    if question_type == "matching":
        return (
            "- Ist jede Zuordnung eindeutig - lässt sich jede linke Seite nur einer rechten Seite plausibel zuordnen?\n"
            "- Gibt es alternative, ebenfalls plausible Zuordnungen? Falls ja: Paare anpassen oder Frage verwerfen.\n"
            "- Sind alle Paare fachlich korrekt?"
        )
    if question_type == "rank_order":
        return (
            "- Ist die Reihenfolge wirklich eindeutig?\n"
            "- Könnten einzelne Schritte vertauscht werden, ohne fachlich falsch zu sein? "
            "Falls ja: Frage anpassen oder verwerfen.\n"
            "- Ist der gesamte Ablauf korrekt?"
        )
    return (
        "- Ist genau eine Antwort eindeutig richtig?\n"
        "- Gibt es eine zweite, ebenfalls vertretbare Antwort? Falls ja: Frage korrigieren oder verwerfen.\n"
        "- Sind die Distraktoren plausibel, oder offensichtlich falsch/absurd?\n"
        "- Fällt die richtige Antwort sprachlich auf (Länge, Formulierung, Detailgrad)? "
        "Falls ja: Formulierungen angleichen."
    )


def build_prompt(params: QuizGenerationParams, count: int | None = None) -> str:
    """Erzeugt aus den validierten Benutzereingaben den Prompt zur Fragen-Generierung.

    `count` erlaubt es dem Quiz-Service, bewusst mehr Kandidaten als `params.num_questions`
    anzufordern (für die Qualitätsstufen Standard/Hoch), ohne den Prompt-Aufbau zu duplizieren.
    Die Struktur der einzelnen Frage (answers/right_answers vs. pairs vs. items/correct_order)
    richtet sich strikt nach `params.question_type`.
    """
    question_count = count if count is not None else params.num_questions
    difficulty_hint = _UNDERSTANDING_HINT if params.level in ("Fortgeschritten", "Experte") else _BASIC_HINT

    return f"""Erstelle {question_count} Quizfragen vom Typ "{params.question_type}" zum Thema "{params.topic}".

Rahmenbedingungen:
- Schwierigkeitsgrad: {params.level}
- Fragentyp: {params.question_type}
{_structure_count_line(params)}

{_type_rules(params)}

{_quality_rules(params.question_type)}
- Berücksichtige den Schwierigkeitsgrad "{params.level}" konsequent.
{difficulty_hint}

Gib ausschließlich ein JSON-Objekt in exakt folgendem Format zurück, ohne zusätzlichen Text:

{{
  "questions": [
{_json_example(params.question_type)}
  ]
}}

Regeln:
- Das JSON-Objekt muss genau {question_count} Einträge in "questions" enthalten.
{_structure_rules(params)}
{_EXPLANATION_RULE}
- Verwende Deutsch für alle Texte, außer wenn Fachbegriffe international gebräuchlich sind.
- Formuliere Fragen passend zum Schwierigkeitsgrad "{params.level}".
- Jede Frage muss exakt zum Fragetyp "{params.question_type}" passen - erzeuge niemals Felder eines anderen Fragetyps.
"""


def build_review_prompt(params: QuizGenerationParams, candidates: list[QuizQuestion]) -> str:
    """Erzeugt den Prompt für den zweiten AI-Aufruf (Qualitätsstufe "Hoch").

    Die AI erhält die Kandidaten im selben JSON-Schema, das auch `build_prompt`
    verlangt, und muss überarbeitete/aussortierte Fragen wieder in genau diesem
    Schema zurückgeben - dadurch kann derselbe Provider-Aufruf und dieselbe
    JSON-Validierung wie bei der Kandidaten-Generierung wiederverwendet werden.
    `model_dump(exclude=...)` liefert dabei automatisch die zum jeweiligen Fragetyp
    passenden Felder (answers/right_answers, pairs oder items/correct_order); die rein
    interne `id` (Frage- und Matching-Paar-Ebene) wird dabei konsequent ausgeblendet.
    """
    candidates_json = json.dumps(
        [
            candidate.model_dump(exclude={"id": True, "pairs": {"__all__": {"id"}}})
            for candidate in candidates
        ],
        ensure_ascii=False,
        indent=2,
    )

    return f"""Du bist Prüfer für Quizfragen vom Typ "{params.question_type}" zum Thema "{params.topic}" \
(Schwierigkeitsgrad: {params.level}).

Hier sind {len(candidates)} Fragenkandidaten:

{candidates_json}

Prüfe jede Frage kritisch anhand dieser Kriterien:
{_review_correctness_criteria(params.question_type)}
- Passt die Frage zum Schwierigkeitsgrad "{params.level}"?
- Ist die Frage fachlich korrekt?
- Ist die Frage klar und verständlich formuliert - auch ohne zusätzlichen Kontext?
- Ist die Frage inhaltlich zu ähnlich zu einer anderen Frage aus der Liste? Falls ja: eine der beiden entfernen.
- Prüft die Frage Verständnis/Anwendung oder nur triviales Faktenwissen? Triviale Fragen aussortieren oder anspruchsvoller umformulieren.

- Ist die "explanation" vorhanden, fachlich korrekt und deckt sie sich mit der markierten richtigen Lösung? Falls sie fehlt oder unpassend ist: ergänzen bzw. korrigieren.

Überarbeite schwache, aber reparierbare Fragen. Verwirf Fragen, die sich nicht sinnvoll reparieren lassen.
Wähle am Ende genau die {params.num_questions} besten Fragen aus dem Kandidatenpool aus.

Gib ausschließlich ein JSON-Objekt in exakt folgendem Format zurück, ohne zusätzlichen Text:

{{
  "questions": [
{_json_example(params.question_type)}
  ]
}}

Regeln:
- Das JSON-Objekt muss genau {params.num_questions} Einträge in "questions" enthalten.
{_structure_rules(params)}
{_EXPLANATION_RULE}
- Jede Frage muss weiterhin exakt zum Fragetyp "{params.question_type}" passen.
- Verwende Deutsch für alle Texte.
"""
