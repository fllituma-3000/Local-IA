import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from core.config_loader import PROJECT_ROOT, setup_logger


class HistoryManager:
    def __init__(self, config: dict[str, Any]) -> None:
        history_cfg = config.get("history", {})
        self.max_days: int = int(history_cfg.get("max_days", 7))
        self.ask_before_delete: bool = bool(history_cfg.get("ask_before_delete", True))
        self.history_dir: Path = PROJECT_ROOT / history_cfg.get("directory", "data/history")
        self.history_dir.mkdir(parents=True, exist_ok=True)
        self.logger = setup_logger("HISTORY")

    def _day_file(self, day: date | None = None) -> Path:
        target = day or date.today()
        return self.history_dir / f"{target.isoformat()}.json"

    def append(self, role: str, content: str, day: date | None = None) -> None:
        file_path = self._day_file(day)
        messages = self.load_day(day)
        messages.append(
            {
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "role": role,
                "content": content,
            }
        )
        file_path.write_text(
            json.dumps(messages, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def load_day(self, day: date | None = None) -> list[dict[str, str]]:
        file_path = self._day_file(day)
        if not file_path.exists():
            return []
        try:
            data = json.loads(file_path.read_text(encoding="utf-8-sig"))
            return data if isinstance(data, list) else []
        except json.JSONDecodeError as exc:
            self.logger.error("No se pudo leer %s: %s", file_path.name, exc)
            return []

    def get_expired_files(self) -> list[Path]:
        cutoff = date.today() - timedelta(days=self.max_days)
        expired: list[Path] = []
        for file_path in sorted(self.history_dir.glob("*.json")):
            try:
                file_date = date.fromisoformat(file_path.stem)
            except ValueError:
                continue
            if file_date < cutoff:
                expired.append(file_path)
        return expired

    def delete_file(self, file_path: Path) -> bool:
        if file_path.exists():
            file_path.unlink()
            self.logger.info("Historial eliminado: %s", file_path.name)
            return True
        return False
