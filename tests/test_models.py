import pytest
from pydantic import ValidationError

from app.models.quiz import (
    MatchingPair,
    MatchingQuestion,
    MultipleQuestion,
    QuizGenerationParams,
    RankOrderQuestion,
    SingleQuestion,
)


def test_quiz_question_valid():
    question = SingleQuestion(
        name="Welche Sprache besitzt keine Garbage Collection?",
        answers=["Java", "Python", "Rust", "C#"],
        right_answers=["Rust"],
    )
    assert question.type == "single"


def test_quiz_question_explanation_defaults_to_empty_and_is_stripped():
    question = SingleQuestion(name="Frage", answers=["A", "B"], right_answers=["A"])
    assert question.explanation == ""

    with_explanation = SingleQuestion(
        name="Frage",
        answers=["A", "B"],
        right_answers=["A"],
        explanation="  A ist korrekt, weil ...  ",
    )
    assert with_explanation.explanation == "A ist korrekt, weil ..."


def test_quiz_question_right_answer_not_in_answers():
    with pytest.raises(ValidationError):
        SingleQuestion(name="Frage", answers=["A", "B"], right_answers=["C"])


def test_quiz_question_single_type_requires_one_right_answer():
    with pytest.raises(ValidationError):
        SingleQuestion(name="Frage", answers=["A", "B", "C"], right_answers=["A", "B"])


def test_quiz_question_needs_at_least_two_answers():
    with pytest.raises(ValidationError):
        SingleQuestion(name="Frage", answers=["A"], right_answers=["A"])


def test_multiple_question_requires_at_least_two_right_answers():
    with pytest.raises(ValidationError):
        MultipleQuestion(name="Frage", answers=["A", "B", "C"], right_answers=["A"])

    question = MultipleQuestion(name="Frage", answers=["A", "B", "C"], right_answers=["A", "B"])
    assert question.type == "multiple"


def test_matching_question_requires_at_least_two_pairs():
    with pytest.raises(ValidationError):
        MatchingQuestion(name="Frage", pairs=[MatchingPair(left="A", right="X")])


def test_matching_question_rejects_duplicate_left_values():
    with pytest.raises(ValidationError):
        MatchingQuestion(
            name="Frage",
            pairs=[MatchingPair(left="A", right="X"), MatchingPair(left="A", right="Y")],
        )


def test_rank_order_question_requires_at_least_three_items():
    with pytest.raises(ValidationError):
        RankOrderQuestion(name="Frage", items=["A", "B"], correct_order=["A", "B"])


def test_rank_order_question_correct_order_must_match_items():
    with pytest.raises(ValidationError):
        RankOrderQuestion(name="Frage", items=["A", "B", "C"], correct_order=["A", "B"])

    question = RankOrderQuestion(name="Frage", items=["A", "B", "C"], correct_order=["C", "A", "B"])
    assert question.type == "rank_order"


def test_quiz_generation_params_webinar_id_must_be_numeric():
    with pytest.raises(ValidationError):
        QuizGenerationParams(
            webinar_id="abc",
            quiz_name="Testquiz",
            num_questions=5,
            topic="Testthema",
            level="Fortgeschritten",
            num_answers=4,
        )


def test_quiz_generation_params_quiz_name_must_not_be_empty():
    with pytest.raises(ValidationError):
        QuizGenerationParams(
            webinar_id="123456789",
            quiz_name="   ",
            num_questions=5,
            topic="Testthema",
            level="Fortgeschritten",
            num_answers=4,
        )


def test_quiz_generation_params_valid():
    params = QuizGenerationParams(
        webinar_id="123456789",
        quiz_name="  Testquiz  ",
        num_questions=5,
        topic="Zukunft von Programmiersprachen",
        level="Fortgeschritten",
        num_answers=4,
    )
    assert params.question_type == "single"
    assert params.quiz_name == "Testquiz"
