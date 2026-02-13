import asyncio
from typing import Dict, List, Optional
from openai import OpenAI
from app.core.config import settings

_novita_client: Optional[OpenAI] = None

def get_novita_client() -> OpenAI:
    global _novita_client
    if _novita_client is None:
        if not settings.novita_api_key:
            raise RuntimeError("NOVITA_API_KEY is not set")
        _novita_client = OpenAI(api_key=settings.novita_api_key, base_url=settings.novita_base_url)
    return _novita_client

def _novita_chat_sync(messages: List[Dict[str, str]], model: str, max_tokens: int, temperature: float) -> str:
    client = get_novita_client()
    resp = client.chat.completions.create(
        model=model,
        messages=messages,
        max_tokens=max_tokens,
        temperature=temperature,
    )
    return (resp.choices[0].message.content or "").strip()

async def novita_chat(messages: List[Dict[str, str]], model: str, max_tokens: int = 4096, temperature: float = 0.2) -> str:
    return await asyncio.to_thread(_novita_chat_sync, messages, model, max_tokens, temperature)
