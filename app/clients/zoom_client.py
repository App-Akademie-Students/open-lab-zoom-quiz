import os

import requests
from dotenv import load_dotenv

from app.models.quiz import MatchingQuestion, MultipleQuestion, Quiz, QuizQuestion, RankOrderQuestion, SingleQuestion

load_dotenv()

ZOOM_OAUTH_URL = "https://zoom.us/oauth/token"
ZOOM_API_BASE_URL = "https://api.zoom.us/v2"

# Zoom-Limits laut aktueller API-Dokumentation für "matching"/"rank_order"-Poll-Fragen.
_MATCHING_MAX_ANSWERS = 16
_RANK_ORDER_MAX_ANSWERS = 7
_PROMPTS_MIN = 2
_PROMPTS_MAX = 10


class ZoomClient:
    """Kapselt sämtliche Zoom REST API-Aufrufe.

    Aktuell wird nur das Anlegen einer Quiz-Umfrage für ein bestehendes
    Webinar unterstützt. Das Erstellen neuer Webinare ist bewusst noch nicht
    implementiert, kann aber später als weitere Methode ergänzt werden.
    """

    def __init__(
        self,
        account_id: str | None = None,
        client_id: str | None = None,
        client_secret: str | None = None,
    ) -> None:
        self._account_id = account_id or os.getenv("ZOOM_ACCOUNT_ID")
        self._client_id = client_id or os.getenv("ZOOM_CLIENT_ID")
        self._client_secret = client_secret or os.getenv("ZOOM_CLIENT_SECRET")

    def get_access_token(self) -> str:
        response = requests.post(
            ZOOM_OAUTH_URL,
            params={
                "grant_type": "account_credentials",
                "account_id": self._account_id,
            },
            auth=(self._client_id, self._client_secret),
            timeout=30,
        )
        response.raise_for_status()
        return response.json()["access_token"]

    def get_polls(self, access_token: str, webinar_id: str) -> dict:
        url = f"{ZOOM_API_BASE_URL}/webinars/{webinar_id}/polls"
        response = requests.get(
            url,
            headers=self._auth_headers(access_token),
            timeout=30,
        )
        response.raise_for_status()
        return response.json()

    def create_poll(self, access_token: str, webinar_id: str, quiz: Quiz) -> dict:
        url = f"{ZOOM_API_BASE_URL}/webinars/{webinar_id}/polls"
        payload = self._build_poll_payload(quiz)
        response = requests.post(
            url,
            headers=self._auth_headers(access_token),
            json=payload,
            timeout=30,
        )
        if not response.ok:
            raise RuntimeError(
                f"Zoom API Fehler {response.status_code}: {response.text}\n"
                f"Payload: {payload}"
            )
        return response.json()

    @staticmethod
    def _build_poll_payload(quiz: Quiz) -> dict:
        return {
            "title": quiz.title,
            "poll_type": 3,
            "anonymous": False,
            "questions": [_question_to_zoom_payload(question) for question in quiz.questions],
        }

    @staticmethod
    def _auth_headers(access_token: str) -> dict:
        return {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }


def _question_to_zoom_payload(question: QuizQuestion) -> dict:
    """Wandelt eine interne Quizfrage in das für Zoom passende REST-Fragment um.

    Die interne Modellierung (v. a. bei `matching`/`rank_order`) weicht bewusst von der
    Zoom-Struktur ab; die Umwandlung ist hier - und nur hier - zentralisiert, damit
    `quiz.model_dump()` niemals direkt an Zoom gesendet wird.
    """
    match question.type:
        case "single" | "multiple":
            return _choice_question_to_zoom_payload(question)
        case "matching":
            return _matching_question_to_zoom_payload(question)
        case "rank_order":
            return _rank_order_question_to_zoom_payload(question)


def _choice_question_to_zoom_payload(question: SingleQuestion | MultipleQuestion) -> dict:
    return {
        "name": question.name,
        "type": question.type,
        "answers": question.answers,
        "answer_required": question.answer_required,
        "right_answers": question.right_answers,
    }


def _matching_question_to_zoom_payload(question: MatchingQuestion) -> dict:
    # Zoom kennt keine "Paare" - stattdessen einen Pool von "answers" (rechte Seiten) und
    # "prompts" (linke Seiten), die jeweils per prompt_right_answers auf eine der answers
    # zeigen. Da unser Modell pro Paar eindeutige rechte Werte erzwingt, entspricht die
    # Anzahl der answers immer der Anzahl der prompts.
    answers = [pair.right for pair in question.pairs]
    prompts = [{"prompt_question": pair.left, "prompt_right_answers": [pair.right]} for pair in question.pairs]

    _validate_zoom_limits(question_type="matching", answers=answers, prompts=prompts, max_answers=_MATCHING_MAX_ANSWERS)

    return {
        "name": question.name,
        "type": question.type,
        "answers": answers,
        "prompts": prompts,
        "answer_required": question.answer_required,
    }


def _rank_order_question_to_zoom_payload(question: RankOrderQuestion) -> dict:
    # Zoom kennt keine "correct_order" - stattdessen einen Pool von "answers" (die Elemente)
    # und "prompts", die je Position (als prompt_question) auf das dort richtige Element zeigen.
    answers = list(question.items)
    prompts = [
        {"prompt_question": str(position), "prompt_right_answers": [value]}
        for position, value in enumerate(question.correct_order, start=1)
    ]

    _validate_zoom_limits(
        question_type="rank_order", answers=answers, prompts=prompts, max_answers=_RANK_ORDER_MAX_ANSWERS
    )

    return {
        "name": question.name,
        "type": question.type,
        "answers": answers,
        "prompts": prompts,
        "answer_required": question.answer_required,
    }


def _validate_zoom_limits(*, question_type: str, answers: list, prompts: list, max_answers: int) -> None:
    """Prüft die Zoom-Limits für 'matching'/'rank_order', bevor der Payload verschickt wird."""
    if len(answers) > max_answers:
        raise ValueError(
            f"Zoom erlaubt für Fragetyp '{question_type}' maximal {max_answers} Antworten, "
            f"diese Frage hat {len(answers)}. Bitte die Frage entsprechend kürzen."
        )

    if not _PROMPTS_MIN <= len(prompts) <= _PROMPTS_MAX:
        raise ValueError(
            f"Zoom erlaubt für Fragetyp '{question_type}' zwischen {_PROMPTS_MIN} und {_PROMPTS_MAX} "
            f"Prompts, diese Frage hat {len(prompts)}."
        )
