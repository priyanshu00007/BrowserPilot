from ollama import AsyncClient
from pydantic import BaseModel
from config import OLLAMA_MODEL, OLLAMA_HOST, OLLAMA_NUM_CTX

_client = AsyncClient(host=OLLAMA_HOST)

async def ask_qwen(
    system_prompt: str,
    user_prompt: str,
    schema: type[BaseModel] | None = None,
    max_tokens: int = 450,
) -> str | BaseModel:
    kwargs = {
        "model": OLLAMA_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "options": {
            "temperature": 0.1,
            "num_ctx": OLLAMA_NUM_CTX,
            "num_predict": max_tokens,
        },
    }
    if schema is not None:
        kwargs["format"] = schema.model_json_schema()

    response = await _client.chat(**kwargs)
    content = response.message.content

    if schema is not None:
        return schema.model_validate_json(content)
    return content