import os

import requests

from app.models.quiz import QuizQuestion
from app.providers.base import AIProvider, parse_questions_from_json

DEFAULT_BASE_URL = "http://localhost:11434"
DEFAULT_MODEL = "llama3"


class LocalProvider(AIProvider):
    """Vorbereitete Anbindung an ein lokal laufendes Sprachmodell.

    Diese Implementierung nimmt eine Ollama-kompatible HTTP-Schnittstelle an
    (siehe LOCAL_MODEL_URL / LOCAL_MODEL_NAME) und ist noch nicht produktiv
    getestet. Sie dient als Ausgangspunkt, um später ohne Änderungen an
    QuizService oder app.py einen lokalen Provider aktivieren zu können.
    """

    def __init__(self, base_url: str | None = None, model: str | None = None) -> None:
        self._base_url = base_url or os.getenv("LOCAL_MODEL_URL", DEFAULT_BASE_URL)
        self._model = model or os.getenv("LOCAL_MODEL_NAME", DEFAULT_MODEL)

    def generate_questions(self, prompt: str) -> list[QuizQuestion]:
        response = requests.post(
            f"{self._base_url}/api/generate",
            json={
                "model": self._model,
                "prompt": prompt,
                "format": "json",
                "stream": False,
            },
            timeout=120,
        )
        response.raise_for_status()

        raw_content = response.json().get("response", "")
        if not raw_content:
            raise ValueError("Der lokale AI-Provider hat keine Antwort geliefert.")

        return parse_questions_from_json(raw_content)
