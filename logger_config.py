import logging
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
LOG_PATH = BASE_DIR / "logs" / "delivery.log"


def setup_logging(log_path: Path = LOG_PATH) -> logging.Logger:
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("delivery")
    logger.setLevel(logging.INFO)
    target = str(log_path.resolve())
    has_handler = any(
        isinstance(handler, logging.FileHandler)
        and str(Path(handler.baseFilename).resolve()) == target
        for handler in logger.handlers
    )
    if not has_handler:
        handler = logging.FileHandler(log_path, encoding="utf-8")
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
        )
        logger.addHandler(handler)
    return logger
