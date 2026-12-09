import logging
import sys
import threading
from datetime import datetime
from pathlib import Path
from typing import TextIO


_LOG_DIRECTORY = Path.cwd() / "logs"
_LOG_DIRECTORY.mkdir(parents=True, exist_ok=True)
_LOG_PATH = _LOG_DIRECTORY / f"klaude_{datetime.now():%Y-%m-%d_%H-%M-%S-%f}.log"
_OUTPUT_LOCK = threading.RLock()
_LOG_FILE = _LOG_PATH.open("a", encoding="utf-8", buffering=1)


class _TeeStream:
    def __init__(self, terminal: TextIO, log_file: TextIO) -> None:
        self._terminal = terminal
        self._log_file = log_file

    def write(self, text: str) -> int:
        with _OUTPUT_LOCK:
            written = self._terminal.write(text)
            self._log_file.write(text)
            self._log_file.flush()
        return written

    def flush(self) -> None:
        with _OUTPUT_LOCK:
            self._terminal.flush()
            self._log_file.flush()

    def __getattr__(self, name: str):
        return getattr(self._terminal, name)


class _TranscriptFileHandler(logging.FileHandler):
    def emit(self, record: logging.LogRecord) -> None:
        with _OUTPUT_LOCK:
            super().emit(record)


_terminal_stdout = sys.stdout
_terminal_stderr = sys.stderr

# Set root logger to WARNING to suppress noisy third-party library logs.
logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    stream=_terminal_stderr,
)

_file_handler = _TranscriptFileHandler(_LOG_PATH, encoding="utf-8")
_file_handler.setFormatter(
    logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
)
logging.getLogger().addHandler(_file_handler)

sys.stdout = _TeeStream(_terminal_stdout, _LOG_FILE)
sys.stderr = _TeeStream(_terminal_stderr, _LOG_FILE)


def get_logger(name: str) -> logging.Logger:
    # Application loggers run at DEBUG; third-party loggers inherit WARNING.
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)
    return logger
