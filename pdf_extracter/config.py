import copy
from pathlib import Path
from typing import Any, Optional

import yaml

from .logger import get_logger

log = get_logger("config")

DEFAULT_CONFIG = {
    "extraction": {
        "preferred": "pdfplumber",
        "fallback": "pymupdf",
    },
    "parsing": {
        "regex_patterns": {},
    },
    "forms": {
        "Invoice Form": {
            "fields": ["invoice_no", "invoice_date", "party_name", "amount"],
            "required": ["invoice_no", "invoice_date", "party_name", "amount"],
        },
        "Tax Form": {
            "fields": ["gstin", "invoice_no", "invoice_date", "party_name", "amount"],
            "required": ["gstin", "invoice_no", "amount"],
        },
        "Transport Form": {
            "fields": ["vehicle_no", "origin", "destination", "party_name"],
            "required": ["vehicle_no"],
        },
        "ERP Form": {
            "fields": [
                "invoice_no", "invoice_date", "gstin", "vehicle_no",
                "party_name", "origin", "destination", "amount",
            ],
            "required": ["invoice_no", "gstin", "party_name", "amount"],
        },
    },
    "form_filling": {
        "enabled": False,
        "templates_dir": "templates",
        "output_dir": "output/filled_forms",
        "mappings": {},
    },
    "validation": {
        "strict_gstin": True,
        "strict_vehicle": True,
    },
    "export": {
        "default_formats": ["csv", "json"],
        "output_dir": "output",
    },
    "database": {
        "path": "data/invoices.db",
    },
    "logging": {
        "level": "INFO",
        "file": "logs/pdf_extracter.log",
    },
    "webhooks": {
        "urls": [],
        "env_url": "",
    },
}


class Config:
    def __init__(self, config_path: str | Path | None = None):
        self._data = copy.deepcopy(DEFAULT_CONFIG)
        if config_path:
            self.load(config_path)

    def load(self, config_path: str | Path) -> None:
        path = Path(config_path)
        if not path.exists():
            log.warning("Config file not found: %s, using defaults", path)
            return
        with open(path, "r", encoding="utf-8") as f:
            user_config = yaml.safe_load(f) or {}
        self._deep_merge(self._data, user_config)
        log.info("Loaded configuration from %s", path)

    def _deep_merge(self, base: dict, override: dict) -> None:
        for key, val in override.items():
            if key in base and isinstance(base[key], dict) and isinstance(val, dict):
                self._deep_merge(base[key], val)
            else:
                base[key] = val

    def get(self, *keys: str, default: Any = None) -> Any:
        val = self._data
        for key in keys:
            if isinstance(val, dict):
                val = val.get(key)
                if val is None:
                    return default
            else:
                return default
        return val

    @property
    def extraction_preferred(self) -> str:
        return self.get("extraction", "preferred", default="pdfplumber")

    @property
    def extraction_fallback(self) -> str:
        return self.get("extraction", "fallback", default="pymupdf")

    @property
    def form_mappings(self) -> dict:
        return self.get("form_filling", "mappings", default={})

    @property
    def templates_dir(self) -> Path:
        return Path(self.get("form_filling", "templates_dir", default="templates"))

    @property
    def filled_forms_dir(self) -> Path:
        return Path(self.get("form_filling", "output_dir", default="output/filled_forms"))

    @property
    def form_filling_enabled(self) -> bool:
        return self.get("form_filling", "enabled", default=False)

    @property
    def db_path(self) -> Path:
        return Path(self.get("database", "path", default="data/invoices.db"))

    @property
    def export_output_dir(self) -> Path:
        return Path(self.get("export", "output_dir", default="output"))

    @property
    def log_level(self) -> str:
        return self.get("logging", "level", default="INFO")

    @property
    def log_file(self) -> Optional[str]:
        return self.get("logging", "file")

    def write_default(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(DEFAULT_CONFIG, f, default_flow_style=False, indent=2)
        log.info("Wrote default config to %s", path)
        return path
