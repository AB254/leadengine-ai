import logging
import os
from datetime import datetime
from rich.logging import RichHandler
from rich.console import Console

console = Console()


def setup_logger(name: str = "lead_gen", log_dir: str = "logs") -> logging.Logger:
    os.makedirs(log_dir, exist_ok=True)
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)

    if not logger.handlers:
        rich_handler = RichHandler(console=console, rich_tracebacks=True, show_time=True)
        rich_handler.setLevel(logging.INFO)
        logger.addHandler(rich_handler)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_handler = logging.FileHandler(
            os.path.join(log_dir, f"lead_gen_{timestamp}.log"), encoding="utf-8"
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(
            logging.Formatter("%(asctime)s | %(name)s | %(levelname)s | %(message)s")
        )
        logger.addHandler(file_handler)

    return logger


logger = setup_logger()
