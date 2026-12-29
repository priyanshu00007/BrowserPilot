import os
from pathlib import Path

ENV_PATH = Path(__file__).resolve().parent / ".env"

FIRECRAWL_API_KEY = ""
AI_PROVIDER = "ollama"        # "ollama" or "cloud"
OLLAMA_MODEL = "qwen2.5:3b"
OLLAMA_HOST = "http://localhost:11434"
OLLAMA_NUM_CTX = 2048
CLOUD_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
CLOUD_API_KEY = ""
CLOUD_MODEL = "gemini-2.5-flash"
HEADLESS = True

def reload_config():
    global FIRECRAWL_API_KEY, AI_PROVIDER, OLLAMA_MODEL, OLLAMA_HOST, OLLAMA_NUM_CTX
    global CLOUD_BASE_URL, CLOUD_API_KEY, CLOUD_MODEL, HEADLESS

    env_vals = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env_vals[k.strip()] = v.strip().strip('"').strip("'")

    FIRECRAWL_API_KEY = env_vals.get("FIRECRAWL_API_KEY", os.getenv("FIRECRAWL_API_KEY", "")).strip()
    AI_PROVIDER = env_vals.get("AI_PROVIDER", "ollama").strip().lower()
    OLLAMA_MODEL = env_vals.get("OLLAMA_MODEL", "qwen2.5:3b").strip()
    OLLAMA_HOST = env_vals.get("OLLAMA_HOST", "http://localhost:11434").strip()
    OLLAMA_NUM_CTX = int(env_vals.get("OLLAMA_NUM_CTX", "2048"))
    CLOUD_BASE_URL = env_vals.get("CLOUD_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/").strip()
    CLOUD_API_KEY = env_vals.get("CLOUD_API_KEY", "").strip()
    CLOUD_MODEL = env_vals.get("CLOUD_MODEL", "gemini-2.5-flash").strip()
    HEADLESS = env_vals.get("HEADLESS", "true").strip().lower() == "true"

def save_settings(updates: dict):
    existing = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                existing[k.strip()] = v.strip()

    for k, v in updates.items():
        if v is not None:
            existing[k] = str(v)

    lines = [f"{k}={v}" for k, v in existing.items()]
    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    reload_config()

def get_public_settings() -> dict:
    reload_config()
    return {
        "firecrawl_api_key": FIRECRAWL_API_KEY,
        "ai_provider": AI_PROVIDER,
        "ollama_model": OLLAMA_MODEL,
        "ollama_host": OLLAMA_HOST,
        "ollama_num_ctx": OLLAMA_NUM_CTX,
        "cloud_base_url": CLOUD_BASE_URL,
        "cloud_api_key": CLOUD_API_KEY,
        "cloud_model": CLOUD_MODEL,
        "headless": HEADLESS,
    }

reload_config()