#!/usr/bin/env python3
"""Quick test to verify Ollama + Gemma 4 is working for the project."""

import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.api.services.llm_client import LLMClient


async def main():
    print("=" * 55)
    print(" NSW Permit AI — Ollama / Gemma 4 Test")
    print("=" * 55)

    llm = LLMClient()

    # 1. Health check
    print("\n1. LLM Health Check...")
    status = await llm.health_check()
    print(f"   Provider: {status['provider']}")
    print(f"   Status:   {status['status']}")
    if "model" in status:
        print(f"   Model:    {status['model']}")
    if "available_models" in status:
        print(f"   Available: {', '.join(status['available_models'][:5])}")

    if status["status"] != "healthy":
        print("\n   Ollama is not running or model not available.")
        print("   Start Ollama:  ollama serve")
        print("   Pull model:    ollama pull gemma4:e4b")
        sys.exit(1)

    # 2. Simple generation test
    print("\n2. Quick Generation Test...")
    start = time.time()
    result = await llm.generate(
        "In one sentence, what is a Development Application (DA) in NSW Australia?",
        max_tokens=100,
    )
    elapsed = time.time() - start
    print(f"   Response ({elapsed:.1f}s): {result[:200]}")

    # 3. Planning-specific test
    print("\n3. NSW Planning Knowledge Test...")
    start = time.time()
    result = await llm.generate(
        "List the 5 main permits needed for a new residential build in NSW. "
        "Be concise — one line each.",
        system="You are an expert NSW planning consultant. Be concise and accurate.",
        max_tokens=300,
    )
    elapsed = time.time() - start
    print(f"   Response ({elapsed:.1f}s):")
    for line in result.strip().split("\n")[:7]:
        print(f"   {line}")

    # 4. Document generation test
    print("\n4. Cover Letter Generation Test...")
    start = time.time()
    result = await llm.generate(
        "Write a brief 3-sentence DA cover letter to City of Parramatta Council "
        "for a dual occupancy at 15 Acacia Street, Parramatta. Use Australian English.",
        max_tokens=200,
    )
    elapsed = time.time() - start
    print(f"   Response ({elapsed:.1f}s): {result[:300]}")

    print("\n" + "=" * 55)
    print(" All Ollama tests passed!")
    print(f" Model: {status.get('model', 'unknown')}")
    print(" The project is ready to use without any API keys.")
    print("=" * 55)


if __name__ == "__main__":
    asyncio.run(main())
