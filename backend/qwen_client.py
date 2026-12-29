import json
import re
import httpx
from ollama import AsyncClient
from pydantic import BaseModel
import config

async def ask_qwen(
    system_prompt: str,
    user_prompt: str,
    schema: type[BaseModel] | None = None,
    max_tokens: int = 500,
) -> str | BaseModel:
    config.reload_config()

    # Option A: Cloud OpenAI-Compatible API (Gemini / OpenAI / Groq / OpenRouter)
    if config.AI_PROVIDER == "cloud" and config.CLOUD_API_KEY:
        url = config.CLOUD_BASE_URL.rstrip("/") + "/chat/completions"
        sys_msg = system_prompt
        if schema is not None:
            sys_msg += f"\nReturn ONLY valid JSON matching this schema:\n{json.dumps(schema.model_json_schema())}"

        payload = {
            "model": config.CLOUD_MODEL,
            "messages": [
                {"role": "system", "content": sys_msg},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.1,
            "max_tokens": max_tokens,
        }
        headers = {"Authorization": f"Bearer {config.CLOUD_API_KEY}", "Content-Type": "application/json"}
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]

        if schema is not None:
            match = re.search(r"\{.*\}", content, re.S)
            return schema.model_validate_json(match.group(0) if match else content)
        return content

    # Option B: Local Ollama (Qwen2.5:3b / Qwen3 / Llama3.2)
    client = AsyncClient(host=config.OLLAMA_HOST)
    kwargs = {
        "model": config.OLLAMA_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "options": {
            "temperature": 0.1,
            "num_ctx": config.OLLAMA_NUM_CTX,
            "num_predict": max_tokens,
        },
    }
    if schema is not None:
        kwargs["format"] = schema.model_json_schema()

    response = await client.chat(**kwargs)
    content = response.message.content

    if schema is not None:
        return schema.model_validate_json(content)
    return content