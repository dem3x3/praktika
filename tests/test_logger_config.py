import logging

from logger_config import setup_logging


def test_setup_logging_creates_log_file(tmp_path) -> None:
    log_path = tmp_path / "logs" / "delivery.log"

    logger = setup_logging(log_path)
    logger.info("test message")
    for handler in logger.handlers:
        handler.flush()

    assert logger.level == logging.INFO
    assert log_path.exists()
    assert "test message" in log_path.read_text(encoding="utf-8")

