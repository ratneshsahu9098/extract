import json
from pathlib import Path
from typing import Optional

import httpx

from .config import Config
from .logger import get_logger
from .models import InvoiceData

log = get_logger("webhooks")


def get_webhook_urls(config: Config) -> list[str]:
    urls = config.get("webhooks", "urls", default=[])
    env_urls = config.get("webhooks", "env_url", default="")
    if isinstance(urls, str):
        urls = [urls]
    if env_urls:
        urls.append(env_urls)
    return list(set(u for u in urls if u))


def fire_webhooks(data: InvoiceData, source_file: str = "", config: Optional[Config] = None):
    cfg = config or Config()
    urls = get_webhook_urls(cfg)

    if not urls:
        return

    payload = {
        "event": "invoice.extracted",
        "source_file": source_file,
        "data": data.to_dict(),
        "completeness_pct": data.completeness_pct,
        "missing_fields": data.missing_fields,
    }

    for url in urls:
        try:
            resp = httpx.post(
                url,
                json=payload,
                timeout=10.0,
                headers={"Content-Type": "application/json"},
            )
            resp.raise_for_status()
            log.info("Webhook sent to %s: %s", url, resp.status_code)
        except Exception as e:
            log.warning("Webhook failed for %s: %s", url, e)
