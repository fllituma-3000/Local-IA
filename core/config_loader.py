import json
import logging
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.json"


def setup_logger(name: str = "LEO") -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    handler = logging.StreamHandler()
    formatter = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
        datefmt="%H:%M:%S",
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    return logger


def load_config(config_path: Path = DEFAULT_CONFIG_PATH) -> dict[str, Any]:
    logger = setup_logger("CONFIG")
    if not config_path.exists():
        raise FileNotFoundError(f"No se encontró el archivo de configuración: {config_path}")

    try:
        raw_text = config_path.read_text(encoding="utf-8-sig")
        data = json.loads(raw_text)
        if not isinstance(data, dict):
            raise ValueError("config.json debe contener un objeto JSON en la raíz.")
        return data
    except json.JSONDecodeError as exc:
        logger.error("Error de sintaxis en config.json: %s", exc)
        raise
