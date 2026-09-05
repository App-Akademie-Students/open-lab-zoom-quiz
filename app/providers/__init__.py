import os

from app.providers.base import AIProvider
from app.providers.local_provider import LocalProvider
from app.providers.openai_provider import OpenAIProvider

_PROVIDERS: dict[str, type[AIProvider]] = {
    "openai": OpenAIProvider,
    "local": LocalProvider,
}


def get_ai_provider(name: str | None = None) -> AIProvider:
    """Factory für AI-Provider, gesteuert über Parameter oder AI_PROVIDER env var."""
    provider_name = (name or os.getenv("AI_PROVIDER", "openai")).lower()

    try:
        provider_cls = _PROVIDERS[provider_name]
    except KeyError as exc:
        raise ValueError(f"Unbekannter AI-Provider: {provider_name}") from exc

    return provider_cls()
