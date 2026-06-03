import pytest
import yaml
from pathlib import Path
from pdf_extracter.config import Config, DEFAULT_CONFIG


class TestConfig:
    def test_defaults(self):
        cfg = Config()
        assert cfg.extraction_preferred == "pdfplumber"
        assert cfg.form_filling_enabled is False
        assert cfg.db_path.name == "invoices.db"
        assert "data" in str(cfg.db_path.parent)
        assert cfg.log_level == "INFO"

    def test_load_config(self, tmp_path):
        config_data = {
            "extraction": {"preferred": "pymupdf"},
            "logging": {"level": "DEBUG"},
        }
        cfg_path = tmp_path / "test_config.yaml"
        with open(cfg_path, "w") as f:
            yaml.dump(config_data, f)

        cfg = Config(cfg_path)
        assert cfg.extraction_preferred == "pymupdf"
        assert cfg.log_level == "DEBUG"
        assert cfg.extraction_fallback == "pymupdf"

    def test_get_nested(self):
        cfg = Config()
        val = cfg.get("extraction", "preferred")
        assert val == "pdfplumber"

    def test_get_default(self):
        cfg = Config()
        val = cfg.get("nonexistent", "key", default="fallback")
        assert val == "fallback"

    def test_form_mappings(self):
        cfg = Config()
        assert isinstance(cfg.form_mappings, dict)

    def test_write_default(self, tmp_path):
        cfg = Config()
        p = cfg.write_default(tmp_path / "default.yaml")
        assert p.exists()
        with open(p) as f:
            written = yaml.safe_load(f)
        assert written["extraction"]["preferred"] == "pdfplumber"

    def test_custom_db_path(self, tmp_path):
        config_data = {"database": {"path": str(tmp_path / "custom.db")}}
        cfg_path = tmp_path / "cfg.yaml"
        with open(cfg_path, "w") as f:
            yaml.dump(config_data, f)
        cfg = Config(cfg_path)
        assert "custom.db" in str(cfg.db_path)

    def test_properties(self):
        cfg = Config()
        assert cfg.templates_dir == Path("templates")
        assert cfg.filled_forms_dir == Path("output/filled_forms")
        assert cfg.export_output_dir == Path("output")
        assert cfg.log_file == "logs/pdf_extracter.log"
