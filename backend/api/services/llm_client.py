"""LLM client abstraction — supports Ollama (local) and Anthropic (cloud).

Uses Ollama by default for local development without API keys.
Set LLM_PROVIDER=anthropic and ANTHROPIC_API_KEY to use Claude instead.
"""

import os
from typing import Optional

import httpx

LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "ollama")  # "ollama" or "anthropic"
OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "gemma4:e4b")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")


class LLMClient:
    """Unified LLM client that routes to Ollama or Anthropic."""

    def __init__(
        self,
        provider: Optional[str] = None,
        ollama_model: Optional[str] = None,
        anthropic_key: Optional[str] = None,
    ):
        self.provider = provider or LLM_PROVIDER
        self.ollama_model = ollama_model or OLLAMA_MODEL
        self.anthropic_key = anthropic_key or ANTHROPIC_API_KEY

        # Auto-detect: if no Anthropic key, fall back to Ollama
        if self.provider == "anthropic" and not self.anthropic_key:
            self.provider = "ollama"

    async def generate(
        self,
        prompt: str,
        system: Optional[str] = None,
        max_tokens: int = 4000,
    ) -> str:
        """Generate text from the LLM."""
        if self.provider == "ollama":
            return await self._generate_ollama(prompt, system, max_tokens)
        else:
            return self._generate_anthropic(prompt, system, max_tokens)

    async def _generate_ollama(
        self, prompt: str, system: Optional[str], max_tokens: int
    ) -> str:
        """Generate via local Ollama instance."""
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        async with httpx.AsyncClient(timeout=600) as client:
            response = await client.post(
                f"{OLLAMA_BASE_URL}/api/chat",
                json={
                    "model": self.ollama_model,
                    "messages": messages,
                    "stream": False,
                    "options": {
                        "num_predict": max_tokens,
                        "temperature": 0.7,
                    },
                },
            )
            response.raise_for_status()
            data = response.json()
            return data.get("message", {}).get("content", "")

    def _generate_anthropic(
        self, prompt: str, system: Optional[str], max_tokens: int
    ) -> str:
        """Generate via Anthropic API."""
        import anthropic

        client = anthropic.Anthropic(api_key=self.anthropic_key)
        kwargs = {
            "model": ANTHROPIC_MODEL,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system:
            kwargs["system"] = system

        message = client.messages.create(**kwargs)
        return message.content[0].text

    async def health_check(self) -> dict:
        """Check if the LLM backend is available."""
        if self.provider == "ollama":
            try:
                async with httpx.AsyncClient(timeout=5) as client:
                    response = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
                    models = [
                        m["name"] for m in response.json().get("models", [])
                    ]
                    return {
                        "provider": "ollama",
                        "status": "healthy",
                        "model": self.ollama_model,
                        "available_models": models,
                    }
            except Exception as e:
                return {"provider": "ollama", "status": "unhealthy", "error": str(e)}
        else:
            return {
                "provider": "anthropic",
                "status": "configured" if self.anthropic_key else "no_api_key",
                "model": ANTHROPIC_MODEL,
            }
