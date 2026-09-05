import json
from abc import ABC, abstractmethod

from pydantic import ValidationError

from app.models.quiz import QuizQuestion, QuizQuestionsPayload


class AIProvider(ABC):
    """Abstraktes Interface für AI-Provider, die Quizfragen erzeugen."""

    @abstractmethod
    def generate_questions(self, prompt: str) -> list[QuizQuestion]:
        raise NotImplementedError


def parse_questions_from_json(raw_content: str) -> list[QuizQuestion]:
    """Parst und validiert die rohe JSON-Antwort eines AI-Providers.

    Wird von allen konkreten Providern genutzt, damit jeder Provider nur
    für die Beschaffung der rohen Antwort zuständig ist.
    """
    try:
        data = json.loads(raw_content)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Antwort des AI-Providers ist kein gültiges JSON: {exc}") from exc

    try:
        payload = QuizQuestionsPayload.model_validate(data)
    except ValidationError as exc:
        raise ValueError(
            f"Antwort des AI-Providers entspricht nicht dem erwarteten Format: {exc}"
        ) from exc

    return payload.questions
