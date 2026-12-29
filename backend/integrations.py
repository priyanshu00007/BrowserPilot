import httpx

async def send_to_webhook(webhook_url: str, goal: str, companies: list[dict], report: dict | None = None) -> str:
    """
    Sends results automatically to:
    - Slack Incoming Webhook (hooks.slack.com)
    - Discord Webhook (discord.com/api/webhooks)
    - Google Sheets Apps Script Web App / Zapier / Make (clean JSON payload)
    """
    if not webhook_url or not webhook_url.startswith("http"):
        return "Invalid webhook URL"

    url_low = webhook_url.lower()
    if "hooks.slack.com" in url_low:
        lines = [f"*BrowserPilot Mission Complete:* {goal}", f"*Verified Companies ({len(companies)}):*"]
        for c in companies[:10]:
            lines.append(f"• *{c['name']}* ({c['category']}) — {c.get('email') or 'No email'} | {c['website']}")
        payload = {"text": "\n".join(lines)}

    elif "discord.com/api/webhooks" in url_low:
        lines = [f"**BrowserPilot:** {goal} (**{len(companies)}** companies)"]
        for c in companies[:10]:
            lines.append(f"- **{c['name']}** ({c['category']}) | {c.get('email') or '—'} | <{c['website']}>")
        payload = {"content": "\n".join(lines)[:1900]}

    else:
        # Google Sheets Apps Script / Make / Zapier / n8n format
        payload = {
            "source": "BrowserPilot",
            "goal": goal,
            "count": len(companies),
            "companies": companies,
            "report": report,
        }

    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
        resp = await client.post(webhook_url, json=payload)
        resp.raise_for_status()
        return f"Sent {len(companies)} records (HTTP {resp.status_code})"