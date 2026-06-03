import logging
import logging.handlers
import sys
from pathlib import Path


_LOG_LEVELS = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
}

_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DATE_FMT = "%Y-%m-%d %H:%M:%S"


def setup_logger(
    name: str = "pdf_extracter",
    level: str = "INFO",
    log_file: str | Path | None = "logs/pdf_extracter.log",
) -> logging.Logger:
    logger = logging.getLogger(name)

    if logger.handlers:
        return logger

    lvl = _LOG_LEVELS.get(level.upper(), logging.INFO)
    logger.setLevel(lvl)

    formatter = logging.Formatter(_FORMAT, datefmt=_DATE_FMT)

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.handlers.RotatingFileHandler(
            str(log_path), maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
        )
        fh.setFormatter(formatter)
        logger.addHandler(fh)

    return logger


def get_logger(name: str = "pdf_extracter") -> logging.Logger:
    return logging.getLogger(name)
