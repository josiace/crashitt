"""Couche IA multi-fournisseurs avec fallback automatique et override manuel."""
import json
import logging

import requests
from django.conf import settings

from ..models import AIProvider

logger = logging.getLogger(__name__)

AI_TIMEOUT = getattr(settings, "AI_TIMEOUT_SECONDS", 45)


class AIError(Exception):
    """Aucun fournisseur n'a pu produire une réponse exploitable."""


def _select_providers() -> list[AIProvider]:
    """Fournisseurs utilisables : forcé d'abord, sinon actifs avec quota restant."""
    providers = list(AIProvider.objects.all())
    for provider in providers:
        provider.reset_usage_if_new_day()

    forced = [p for p in providers if p.is_active and p.force]
    if forced:
        return forced

    available = [p for p in providers if p.is_active and p.has_quota_left]
    return sorted(available, key=lambda p: p.priority)


def _openai_compatible_call(url: str, provider: AIProvider, system: str, user: str) -> str:
    payload = {
        "model": provider.model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 1.0,
        "response_format": {"type": "json_object"},
    }
    headers = {"Authorization": f"Bearer {provider.api_key}"}
    if provider.provider == AIProvider.Name.OPENROUTER:
        headers["HTTP-Referer"] = "https://crash-test.example.com"
        headers["X-Title"] = "Crash Test"
    response = requests.post(url, json=payload, headers=headers, timeout=AI_TIMEOUT)
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]


def _call_gemini(provider: AIProvider, system: str, user: str) -> str:
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{provider.model}:generateContent"
    )
    payload = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"parts": [{"text": user}]}],
        "generationConfig": {
            "temperature": 1.0,
            "responseMimeType": "application/json",
        },
    }
    response = requests.post(
        url,
        json=payload,
        headers={"x-goog-api-key": provider.api_key},
        timeout=AI_TIMEOUT,
    )
    response.raise_for_status()
    data = response.json()
    return data["candidates"][0]["content"]["parts"][0]["text"]


def _call_mistral(provider: AIProvider, system: str, user: str) -> str:
    return _openai_compatible_call(
        "https://api.mistral.ai/v1/chat/completions", provider, system, user
    )


def _call_groq(provider: AIProvider, system: str, user: str) -> str:
    return _openai_compatible_call(
        "https://api.groq.com/openai/v1/chat/completions", provider, system, user
    )


def _call_openrouter(provider: AIProvider, system: str, user: str) -> str:
    return _openai_compatible_call(
        "https://openrouter.ai/api/v1/chat/completions", provider, system, user
    )


_ADAPTERS = {
    AIProvider.Name.GEMINI: _call_gemini,
    AIProvider.Name.MISTRAL: _call_mistral,
    AIProvider.Name.GROQ: _call_groq,
    AIProvider.Name.OPENROUTER: _call_openrouter,
}


def call_ai(system: str, user: str) -> tuple[dict, str]:
    """Appelle les fournisseurs par priorité jusqu'à obtenir un JSON valide.

    Retourne (données_parsees, description_du_fournisseur).
    Lève AIError si tout échoue.
    """
    errors: list[str] = []
    for provider in _select_providers():
        adapter = _ADAPTERS.get(provider.provider)
        if adapter is None:
            continue
        try:
            raw = adapter(provider, system, user)
            data = json.loads(raw)
            provider.requests_today += 1
            provider.save(update_fields=["requests_today"])
            return data, f"{provider.get_provider_display()} / {provider.model}"
        except Exception as exc:  # noqa: BLE001 — tout échec d'un fournisseur déclenche la bascule
            logger.warning("Échec %s (%s) : %s", provider.provider, provider.model, exc)
            errors.append(f"{provider.provider}: {exc}")

    raise AIError("Aucun fournisseur IA disponible. " + " | ".join(errors))


def test_provider(provider: AIProvider) -> tuple[bool, str]:
    """Test de connexion depuis l'admin : appel minimal et réel."""
    try:
        adapter = _ADAPTERS[provider.provider]
        raw = adapter(
            provider,
            "Tu réponds uniquement en JSON.",
            'Réponds exactement {"ok": true}',
        )
        json.loads(raw)
        return True, "La clé répond correctement."
    except Exception as exc:  # noqa: BLE001 — on veut tout remonter à l'admin
        return False, str(exc)
