import os

from openai import OpenAI

from app.models.quiz import QuizQuestion
from app.providers.base import AIProvider, parse_questions_from_json

DEFAULT_MODEL = "gpt-4o-mini"

SYSTEM_PROMPT = (
    "Du bist ein Assistent, der ausschließlich valides JSON zurückgibt, "
    "ohne zusätzlichen Text, Erklärungen oder Markdown-Formatierung."
)


class OpenAIProvider(AIProvider):
    """Erzeugt Quizfragen über die OpenAI Chat Completions API."""

    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self._client = OpenAI(api_key=api_key or os.getenv("OPENAI_API_KEY"))
        self._model = model or os.getenv("OPENAI_MODEL", DEFAULT_MODEL)

    def generate_questions(self, prompt: str) -> list[QuizQuestion]:
        response = self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0.7,
        )

        raw_content = response.choices[0].message.content
        if not raw_content:
            raise ValueError("Der AI-Provider hat keine Antwort geliefert.")

        return parse_questions_from_json(raw_content)
