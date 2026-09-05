import difflib

from app.models.quiz import Quiz, QuizGenerationParams, QuizQuestion
from app.providers.base import AIProvider
from app.services.prompt_service import build_prompt, build_review_prompt

_SIMILARITY_THRESHOLD = 0.85

_CANDIDATE_EXTRA_FACTOR: dict[str, tuple[float, int]] = {
    "Standard": (0.4, 2),
    "Hoch": (0.6, 3),
}


def generate_quiz(params: QuizGenerationParams, provider: AIProvider) -> Quiz:
    """Orchestriert AI-Aufruf(e), Qualitätsstufe und Validierung, ohne Streamlit-spezifische Logik."""
    if params.quality == "Schnell":
        questions = generate_candidates(params, provider, params.num_questions)
    elif params.quality == "Standard":
        candidates = generate_candidates(params, provider, _candidate_count(params))
        questions = select_best_questions(candidates, params.num_questions)
    else:  # "Hoch"
        candidates = generate_candidates(params, provider, _candidate_count(params))
        reviewed = review_questions(params, provider, candidates)
        # Falls die Review zu viele Kandidaten verwirft, mit dem ungeprüften Pool auffüllen,
        # damit am Ende trotzdem exakt num_questions Fragen zustande kommen.
        questions = select_best_questions(reviewed + candidates, params.num_questions)

    if not questions:
        raise ValueError("Der AI-Provider hat keine Fragen geliefert.")

    return Quiz(
        title=params.quiz_name,
        questions=questions,
    )


def merge_quiz(existing: Quiz, generated: Quiz) -> Quiz:
    """Hängt neu generierte Fragen an ein bestehendes Quiz an.

    Vorhandene Fragen (inklusive bereits vorgenommener Löschungen/Edits) und der
    bestehende Quizname bleiben unverändert; nur Fragen, die keiner vorhandenen
    Frage textlich stark ähneln, werden ergänzt.
    """
    new_questions = [
        question
        for question in generated.questions
        if not any(_is_similar(question.name, existing_question.name) for existing_question in existing.questions)
    ]

    return Quiz(
        title=existing.title,
        questions=existing.questions + new_questions,
    )


def generate_candidates(
    params: QuizGenerationParams, provider: AIProvider, count: int
) -> list[QuizQuestion]:
    """Erzeugt `count` Fragenkandidaten über einen einzelnen AI-Aufruf."""
    prompt = build_prompt(params, count=count)
    return provider.generate_questions(prompt)


def review_questions(
    params: QuizGenerationParams, provider: AIProvider, candidates: list[QuizQuestion]
) -> list[QuizQuestion]:
    """Lässt die AI die Kandidaten kritisch prüfen, überarbeiten und die besten auswählen."""
    if not candidates:
        return candidates

    prompt = build_review_prompt(params, candidates)
    return provider.generate_questions(prompt)


def select_best_questions(
    candidates: list[QuizQuestion], num_questions: int
) -> list[QuizQuestion]:
    """Entfernt inhaltlich sehr ähnliche Fragen und kürzt auf die gewünschte Anzahl."""
    deduplicated: list[QuizQuestion] = []
    for candidate in candidates:
        if not any(_is_similar(candidate.name, kept.name) for kept in deduplicated):
            deduplicated.append(candidate)

    return deduplicated[:num_questions]


def _candidate_count(params: QuizGenerationParams) -> int:
    factor, minimum_extra = _CANDIDATE_EXTRA_FACTOR[params.quality]
    extra = max(minimum_extra, round(params.num_questions * factor))
    return params.num_questions + extra


def _is_similar(name_a: str, name_b: str) -> bool:
    return difflib.SequenceMatcher(None, name_a.casefold(), name_b.casefold()).ratio() >= _SIMILARITY_THRESHOLD
