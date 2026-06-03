import pytest
import logging
from pathlib import Path
from pdf_extracter.logger import setup_logger, get_logger


class TestLogger:
    def test_setup_logger(self, tmp_path):
        log_file = tmp_path / "test.log"
        logger = setup_logger("test_logger", level="DEBUG", log_file=log_file)
        assert logger.level == logging.DEBUG
        assert len(logger.handlers) >= 2

        logger.info("test message")
        assert log_file.exists()
        content = log_file.read_text()
        assert "test message" in content

    def test_get_logger_default(self):
        logger = get_logger()
        assert logger.name == "pdf_extracter"

    def test_get_logger_named(self):
        logger = get_logger("test")
        assert logger.name == "test"

    def test_duplicate_handlers_prevented(self, tmp_path):
        log_file = tmp_path / "dup.log"
        first = setup_logger("dup_test", log_file=log_file)
        second = setup_logger("dup_test", log_file=log_file)
        assert len(first.handlers) == len(second.handlers)
