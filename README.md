# BrowserPilot V3 Pro

**Autonomous Multi-Agent Browser & B2B Intelligence Platform** powered by **Playwright**, **Firecrawl**, **Local AI (Ollama / Qwen)** or **Cloud LLMs**, **FastAPI**, **Next.js**, and a **Chrome / Edge Side-Panel Extension**.

Give BrowserPilot a plain-English goal—such as finding software companies actively hiring in a city, extracting verified leads from directories, or monitoring markets—and its 6 specialized agents plan queries, browse live websites, bypass anti-bot walls, harvest contacts, verify results, and build a structured executive report.

---

## Key Features

- **6-Agent Autonomous Pipeline**
  - **Supervisor Agent:** Plans execution, tracks target counts, manages retries, saves history, and generates structured executive reports.
  - **Research Agent:** Matches goals against a **108+ tool & portal knowledge base** and runs live web searches via Firecrawl.
  - **Navigation Agent:** Drives Playwright Chromium using dynamic DOM element tagging (`[0]`, `[1]`, `[2]`), hunts `/contact` pages, scrolls lazy-loaded lists, and auto-falls back to Firecrawl Scrape on Cloudflare/CAPTCHA blocks.
  - **Form-Filling Agent:** Interacts with search bars and directory filters safely using semantic DOM tags.
  - **Data Extraction Agent:** Converts messy webpage text into strict Pydantic JSON (`name`, `category`, `website`, `email`, `phone`, `address`), with multi-company batch extraction for directories and job boards.
  - **Verification Agent:** Filters placeholders and non-target platforms, validates email formats, deduplicates records, and runs Stage-2 official website & contact enrichment.

- **108+ Built-In Tools & Portal Knowledge Base (`tool_registry.py`)**
  - **Job Portals:** Naukri, LinkedIn, Internshala, Wellfound, Indeed, Glassdoor, Cutshort, Instahyre, AmbitionBox, RemoteOK, YC Work at a Startup, and more.
  - **B2B Directories & Maps:** Clutch, GoodFirms, TopDevelopers, TechBehemoths, SoftwareSuggest, Justdial, IndiaMART, G2, Google Maps, Bing Maps, ZaubaCorp.
  - **Startups, Dev & Market:** Product Hunt, Y Combinator, Crunchbase, Tracxn, YourStory, Inc42, GitHub, Hugging Face, Reddit, Trustpilot.

- **Mission Control Web Dashboard (Next.js + Tailwind CSS)**
  - **True Black (`#000`) & Crisp White (`#FFF`)** theme toggle.
  - **Live Browser Preview:** Streams real-time Playwright JPEG viewport frames directly into the dashboard (plus optional visible desktop browser window mode).
  - **Live Settings Panel:** Configure your Firecrawl API key, switch between **Local Ollama** and **Cloud AI** (Gemini / OpenAI / Groq / OpenRouter), download Ollama models with live progress, and toggle headless/visible browser mode without restarting the server.
  - **SQLite Persistence & Playbooks:** Every mission is saved locally in `browserpilot.db`; save any run as a reusable **Playbook** to replay URLs in seconds without re-searching.
  - **Webhooks & Background Scheduler:** Schedule hourly, daily, or weekly runs and push verified results automatically to **Google Sheets (Apps Script)**, **Slack**, **Discord**, or **CSV / Markdown**.

- **Chrome / Microsoft Edge Side-Panel Extension**
  - Extract verified companies and contacts straight from any **currently open logged-in browser tab**, or launch autonomous missions from your browser sidebar.

---

### mermaid

flowchart LR
    UI["Next.js Dashboard\n(localhost:3000)"] -->|SSE Stream| API["FastAPI + Scheduler\n(localhost:8000)"]
    EXT["Chrome/Edge MV3\nSide-Panel Extension"] -->|REST POST| API

    API --> SUP["Supervisor Agent"]
    SUP --> RES["Research Agent\n(108+ Tools + Firecrawl)"]
    RES --> NAV["Navigation & Form-Fill\n(Playwright DOM Tagger)"]
    NAV -->|Blocked?| FC["Firecrawl Scrape\nAnti-Bot Fallback"]
    NAV --> EXT_AG["Extraction Agent\n(Local Qwen 2.5 3B)"]
    FC --> EXT_AG
    EXT_AG --> VER["Verification & Contact\nEnrichment Agent"]
    VER -->|Loop until Target| SUP

    SUP --> DB[("SQLite DB\nHistory • Playbooks • Schedules")]
    SUP --> OUT["Google Sheets / Slack\nCSV & Executive Report"]

## Architecture

```text
┌─────────────────────────────────────────────────────────────────────────┐
│                   Next.js Dashboard (localhost:3000)                    │
│       Mission Control • 108+ Tools • History • Playbooks • Settings     │
└───────────────────────────────▲─────────────────────────────────────────┘
                                │ SSE Stream / REST API
┌───────────────────────────────▼─────────────────────────────────────────┐
│                   FastAPI Backend (localhost:8000)                      │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │  Supervisor ──▶ Research ──▶ Navigation/Form-Fill ──▶ Extract     │  │
│  │       ▲                                                  │        │  │
│  │       └────────────────── Verification ◀─────────────────┘        │  │
│  └───────────────────────────────────────────────────────────────────┘  │
│   • 7-Tool Browser Engine (Playwright + Firecrawl Anti-Bot Fallback)    │
│   • Hybrid AI Client (Local Ollama Qwen / Cloud OpenAI-Compatible)      │
│   • SQLite DB (Missions, Playbooks, Schedules) + Webhook Integrations   │
└───────────────────────────────▲─────────────────────────────────────────┘
                                │ REST API
┌───────────────────────────────┴─────────────────────────────────────────┐
│            Chrome / Edge MV3 Side-Panel Extension (extension/)          │
└─────────────────────────────────────────────────────────────────────────┘
