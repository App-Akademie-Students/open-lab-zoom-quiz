from typing import Annotated, Literal, Union
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator, model_validator

QuestionType = Literal["single", "multiple", "matching", "rank_order"]
QuizLevel = Literal["Anfänger", "Fortgeschritten", "Experte"]
QuizQuality = Literal["Schnell", "Standard", "Hoch"]


def validate_webinar_id(value: str) -> str:
    """Normalisiert und validiert eine Webinar-ID (nicht leer, rein numerisch).

    Wird sowohl von `QuizGenerationParams` (Validierung vor der Generierung) als
    auch direkt vor dem Zoom-Upload verwendet, da die Webinar-ID unabhängig vom
    generierten Quiz jederzeit geändert werden kann.
    """
    stripped = value.strip()
    if not stripped.isdigit():
        raise ValueError("Webinar-ID muss numerisch sein.")
    return stripped


class QuizQuestionBase(BaseModel):
    """Felder, die alle Fragetypen gemeinsam haben."""

    id: str = Field(default_factory=lambda: uuid4().hex)
    """Rein interne, stabile ID fürs UI (z. B. Streamlit-Widget-Keys) - wird nie an Zoom gesendet."""

    name: str = Field(min_length=1)
    answer_required: bool = True

    explanation: str = ""
    """Optionale Begründung, warum die richtige Lösung korrekt ist. Wird im Editor zur
    Kontrolle angezeigt, aber nie an Zoom gesendet (die Zoom-Poll-API kennt kein solches Feld)."""

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Der Fragetext darf nicht leer sein.")
        return stripped

    @field_validator("explanation")
    @classmethod
    def explanation_stripped(cls, value: str) -> str:
        return value.strip()


class _ChoiceQuestionBase(QuizQuestionBase):
    """Gemeinsame Basis für `single`/`multiple`: freie Antwortliste + richtige Antworten."""

    answers: list[str]
    right_answers: list[str]

    @field_validator("answers")
    @classmethod
    def answers_must_be_valid(cls, value: list[str]) -> list[str]:
        stripped = [answer.strip() for answer in value]

        if len(stripped) < 2:
            raise ValueError("Eine Frage benötigt mindestens zwei Antwortmöglichkeiten.")

        if any(not answer for answer in stripped):
            raise ValueError("Antworten dürfen nicht leer sein.")

        if len(set(stripped)) != len(stripped):
            raise ValueError("Antworten dürfen sich nicht wiederholen.")

        return stripped

    @field_validator("right_answers")
    @classmethod
    def right_answers_must_not_repeat(cls, value: list[str]) -> list[str]:
        stripped = [answer.strip() for answer in value]

        if len(set(stripped)) != len(stripped):
            raise ValueError("Richtige Antworten dürfen sich nicht wiederholen.")

        return stripped

    @model_validator(mode="after")
    def right_answers_must_be_subset(self) -> "_ChoiceQuestionBase":
        if not self.right_answers:
            raise ValueError("Es muss mindestens eine richtige Antwort geben.")

        if not set(self.right_answers).issubset(set(self.answers)):
            raise ValueError("Jede richtige Antwort muss in 'answers' enthalten sein.")

        return self


class SingleQuestion(_ChoiceQuestionBase):
    """Multiple-Choice-Frage mit genau einer richtigen Antwort."""

    type: Literal["single"] = "single"

    @model_validator(mode="after")
    def exactly_one_right_answer(self) -> "SingleQuestion":
        if len(self.right_answers) != 1:
            raise ValueError("Bei Fragetyp 'single' muss genau eine richtige Antwort angegeben sein.")
        return self


class MultipleQuestion(_ChoiceQuestionBase):
    """Multiple-Choice-Frage mit mindestens zwei richtigen Antworten."""

    type: Literal["multiple"] = "multiple"

    @model_validator(mode="after")
    def at_least_two_right_answers(self) -> "MultipleQuestion":
        if len(self.right_answers) < 2:
            raise ValueError("Bei Fragetyp 'multiple' müssen mindestens zwei richtige Antworten angegeben sein.")
        return self


class MatchingPair(BaseModel):
    """Ein Zuordnungspaar (linke Seite ↔ rechte Seite) einer Matching-Frage."""

    id: str = Field(default_factory=lambda: uuid4().hex)
    """Rein interne, stabile ID fürs UI - wird nie an Zoom gesendet."""

    left: str = Field(min_length=1)
    right: str = Field(min_length=1)

    @field_validator("left", "right")
    @classmethod
    def value_must_not_be_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Zuordnungswerte dürfen nicht leer sein.")
        return stripped


class MatchingQuestion(QuizQuestionBase):
    """Zuordnungsfrage: jede linke Seite wird genau einer rechten Seite zugeordnet."""

    type: Literal["matching"] = "matching"
    pairs: list[MatchingPair]

    @model_validator(mode="after")
    def pairs_must_be_valid(self) -> "MatchingQuestion":
        if len(self.pairs) < 2:
            raise ValueError("Eine Zuordnungsfrage benötigt mindestens zwei Paare.")

        lefts = [pair.left for pair in self.pairs]
        rights = [pair.right for pair in self.pairs]

        if len(set(lefts)) != len(lefts):
            raise ValueError("Die linken Werte einer Zuordnungsfrage dürfen sich nicht wiederholen.")

        if len(set(rights)) != len(rights):
            raise ValueError("Die rechten Werte einer Zuordnungsfrage dürfen sich nicht wiederholen.")

        return self


class RankOrderQuestion(QuizQuestionBase):
    """Frage, bei der Elemente in eine eindeutig richtige Reihenfolge zu bringen sind."""

    type: Literal["rank_order"] = "rank_order"
    items: list[str]
    correct_order: list[str]

    @field_validator("items")
    @classmethod
    def items_must_be_valid(cls, value: list[str]) -> list[str]:
        stripped = [item.strip() for item in value]

        if len(stripped) < 3:
            raise ValueError("Eine Rank-Order-Frage benötigt mindestens drei Elemente.")

        if any(not item for item in stripped):
            raise ValueError("Elemente dürfen nicht leer sein.")

        if len(set(stripped)) != len(stripped):
            raise ValueError("Elemente dürfen sich nicht wiederholen.")

        return stripped

    @field_validator("correct_order")
    @classmethod
    def correct_order_entries_must_not_be_blank(cls, value: list[str]) -> list[str]:
        return [item.strip() for item in value]

    @model_validator(mode="after")
    def correct_order_must_match_items(self) -> "RankOrderQuestion":
        if sorted(self.correct_order) != sorted(self.items):
            raise ValueError(
                "'correct_order' muss exakt dieselben Elemente wie 'items' enthalten "
                "(keine fehlenden oder zusätzlichen Einträge)."
            )
        return self


QuizQuestion = Annotated[
    Union[SingleQuestion, MultipleQuestion, MatchingQuestion, RankOrderQuestion],
    Field(discriminator="type"),
]
"""Diskriminierte Union über alle vier Fragetypen (Discriminator: `type`)."""


class QuizQuestionsPayload(BaseModel):
    """Wrapper zur Validierung der rohen JSON-Antwort eines AI-Providers."""

    questions: list[QuizQuestion]


class Quiz(BaseModel):
    """Vollständiges Quiz mit typisierten Fragen (single/multiple/matching/rank_order)."""

    title: str
    poll_type: int = 3
    anonymous: bool = False
    questions: list[QuizQuestion] = Field(min_length=1)


class QuizGenerationParams(BaseModel):
    """Validierte Benutzereingaben aus der Streamlit-Oberfläche."""

    webinar_id: str = Field(min_length=1)
    num_questions: int = Field(ge=1, le=20)
    topic: str = Field(min_length=3)
    level: QuizLevel
    question_type: QuestionType = "single"
    num_answers: int = Field(ge=2, le=6)
    quiz_name: str
    quality: QuizQuality = "Standard"

    @field_validator("webinar_id")
    @classmethod
    def webinar_id_must_be_numeric(cls, value: str) -> str:
        return validate_webinar_id(value)

    @field_validator("quiz_name")
    @classmethod
    def quiz_name_must_not_be_empty(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Quizname darf nicht leer sein.")
        return stripped
