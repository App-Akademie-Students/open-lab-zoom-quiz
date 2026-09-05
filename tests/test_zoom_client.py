import pytest

from app.clients.zoom_client import ZoomClient
from app.models.quiz import MatchingPair, MatchingQuestion, Quiz, RankOrderQuestion, SingleQuestion


def test_choice_question_payload_unchanged():
    question = SingleQuestion(name="F", answers=["A", "B"], right_answers=["A"])
    quiz = Quiz(title="T", questions=[question])

    payload = ZoomClient._build_poll_payload(quiz)

    assert payload["questions"][0] == {
        "name": "F",
        "type": "single",
        "answers": ["A", "B"],
        "answer_required": True,
        "right_answers": ["A"],
    }


def test_explanation_is_not_sent_to_zoom():
    question = SingleQuestion(
        name="F", answers=["A", "B"], right_answers=["A"], explanation="A ist korrekt."
    )
    quiz = Quiz(title="T", questions=[question])

    payload = ZoomClient._build_poll_payload(quiz)

    assert "explanation" not in payload["questions"][0]


def test_matching_question_maps_to_answers_and_prompts():
    question = MatchingQuestion(
        name="Ordne die Technologien ihrer Aufgabe zu.",
        pairs=[
            MatchingPair(left="React", right="Frontend"),
            MatchingPair(left="FastAPI", right="Backend"),
            MatchingPair(left="PostgreSQL", right="Datenbank"),
        ],
    )
    quiz = Quiz(title="T", questions=[question])

    payload = ZoomClient._build_poll_payload(quiz)

    assert payload["questions"][0] == {
        "name": "Ordne die Technologien ihrer Aufgabe zu.",
        "type": "matching",
        "answers": ["Frontend", "Backend", "Datenbank"],
        "prompts": [
            {"prompt_question": "React", "prompt_right_answers": ["Frontend"]},
            {"prompt_question": "FastAPI", "prompt_right_answers": ["Backend"]},
            {"prompt_question": "PostgreSQL", "prompt_right_answers": ["Datenbank"]},
        ],
        "answer_required": True,
    }


def test_rank_order_question_maps_positions_to_prompts():
    question = RankOrderQuestion(
        name="Bringe die Schritte in die richtige Reihenfolge.",
        items=["DNS-Aufloesung", "TCP-Verbindung", "HTTP-Request", "HTTP-Response"],
        correct_order=["DNS-Aufloesung", "TCP-Verbindung", "HTTP-Request", "HTTP-Response"],
    )
    quiz = Quiz(title="T", questions=[question])

    payload = ZoomClient._build_poll_payload(quiz)

    assert payload["questions"][0] == {
        "name": "Bringe die Schritte in die richtige Reihenfolge.",
        "type": "rank_order",
        "answers": ["DNS-Aufloesung", "TCP-Verbindung", "HTTP-Request", "HTTP-Response"],
        "prompts": [
            {"prompt_question": "1", "prompt_right_answers": ["DNS-Aufloesung"]},
            {"prompt_question": "2", "prompt_right_answers": ["TCP-Verbindung"]},
            {"prompt_question": "3", "prompt_right_answers": ["HTTP-Request"]},
            {"prompt_question": "4", "prompt_right_answers": ["HTTP-Response"]},
        ],
        "answer_required": True,
    }


def test_matching_question_rejects_more_than_16_answers():
    question = MatchingQuestion(
        name="Zu viele Paare",
        pairs=[MatchingPair(left=f"L{i}", right=f"R{i}") for i in range(17)],
    )
    quiz = Quiz(title="T", questions=[question])

    with pytest.raises(ValueError, match="maximal 16"):
        ZoomClient._build_poll_payload(quiz)


def test_matching_question_rejects_more_than_10_prompts_even_under_16_answers():
    question = MatchingQuestion(
        name="11 Paare",
        pairs=[MatchingPair(left=f"L{i}", right=f"R{i}") for i in range(11)],
    )
    quiz = Quiz(title="T", questions=[question])

    with pytest.raises(ValueError, match="zwischen 2 und 10"):
        ZoomClient._build_poll_payload(quiz)


def test_rank_order_question_rejects_more_than_7_answers():
    question = RankOrderQuestion(
        name="Zu viele Schritte",
        items=[f"S{i}" for i in range(8)],
        correct_order=[f"S{i}" for i in range(8)],
    )
    quiz = Quiz(title="T", questions=[question])

    with pytest.raises(ValueError, match="maximal 7"):
        ZoomClient._build_poll_payload(quiz)
