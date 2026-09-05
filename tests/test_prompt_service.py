from app.models.quiz import MatchingPair, MatchingQuestion, QuizGenerationParams
from app.services.prompt_service import build_prompt, build_review_prompt


def test_build_prompt_contains_key_parameters():
    params = QuizGenerationParams(
        webinar_id="123456789",
        quiz_name="Testquiz",
        num_questions=5,
        topic="Zukunft von Programmiersprachen",
        level="Fortgeschritten",
        num_answers=4,
    )
    prompt = build_prompt(params)

    assert "5" in prompt
    assert "Zukunft von Programmiersprachen" in prompt
    assert "Fortgeschritten" in prompt
    assert "4" in prompt
    assert '"explanation"' in prompt


def test_build_prompt_matching_mentions_pairs_structure():
    params = QuizGenerationParams(
        webinar_id="123456789",
        quiz_name="Testquiz",
        num_questions=3,
        topic="Programmiersprachen",
        level="Experte",
        num_answers=4,
        question_type="matching",
    )
    prompt = build_prompt(params)

    assert '"pairs"' in prompt
    assert '"left"' in prompt and '"right"' in prompt
    assert '"answers"' not in prompt


def test_build_prompt_rank_order_requires_at_least_three_items():
    params = QuizGenerationParams(
        webinar_id="123456789",
        quiz_name="Testquiz",
        num_questions=3,
        topic="HTTP-Requests",
        level="Fortgeschritten",
        num_answers=2,
        question_type="rank_order",
    )
    prompt = build_prompt(params)

    assert '"items"' in prompt
    assert '"correct_order"' in prompt
    assert "genau 3 Elemente" in prompt


def test_build_review_prompt_excludes_internal_ids():
    params = QuizGenerationParams(
        webinar_id="123456789",
        quiz_name="Testquiz",
        num_questions=1,
        topic="Zuordnung",
        level="Experte",
        num_answers=2,
        question_type="matching",
    )
    candidates = [
        MatchingQuestion(
            name="Ordne zu",
            pairs=[MatchingPair(left="Python", right="Data Science"), MatchingPair(left="Rust", right="Systems")],
        )
    ]
    review_prompt = build_review_prompt(params, candidates)

    assert '"id"' not in review_prompt
    assert "Python" in review_prompt
