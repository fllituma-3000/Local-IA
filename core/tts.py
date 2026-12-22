import asyncio
import tempfile
from pathlib import Path
from typing import Any
import pyttsx3
from core.config_loader import setup_logger


class TTS:
    def __init__(self, config: dict[str, Any]) -> None:
        tts_cfg = config.get("tts", {})
        self.engine_name: str = str(tts_cfg.get("engine", "pyttsx3")).lower()
        self.edge_voice: str = str(tts_cfg.get("voice", "es-MX-JorgeNeural"))
        self.rate: int = int(tts_cfg.get("rate", 175))
        self.voice_gender: str = str(tts_cfg.get("voice_gender", "male")).lower()
        self.logger = setup_logger("TTS")
        self.engine = None
        self._pygame_ready = False

        if self.engine_name == "edge-tts":
            self._init_pygame()
        self._init_pyttsx3()

    def _init_pygame(self) -> None:
        try:
            import pygame
            pygame.mixer.init()
            self._pygame_ready = True
        except Exception as exc:
            self.logger.warning("No se pudo inicializar pygame mixer: %s. Se usará pyttsx3.", exc)
            self._pygame_ready = False

    def _init_pyttsx3(self) -> None:
        try:
            self.engine = pyttsx3.init()
            self.engine.setProperty("rate", self.rate)
            voices = self.engine.getProperty("voices") or []
            selected = None
            for v in voices:
                info = f"{getattr(v, 'name', '')} {getattr(v, 'id', '')}".lower()
                is_spanish = any(tag in info for tag in ("spanish", "español", "es-es", "es-mx", "es_es", "es_mx"))
                is_male = any(tag in info for tag in ("pablo", "raul", "jorge", "david", "mark", "male", "masculino"))
                if is_spanish and (self.voice_gender != "male" or is_male):
                    selected = v.id
                    break
            if not selected:
                for v in voices:
                    info = f"{getattr(v, 'name', '')} {getattr(v, 'id', '')}".lower()
                    if any(tag in info for tag in ("spanish", "español", "es-es", "es-mx", "helena", "sabina", "pablo")):
                        selected = v.id
                        break
            if selected:
                self.engine.setProperty("voice", selected)
        except Exception as exc:
            self.logger.error("No se pudo inicializar pyttsx3: %s", exc)
            self.engine = None

    def _speak_edge(self, text: str) -> bool:
        try:
            import edge_tts
            import pygame

            with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp:
                tmp_path = Path(tmp.name)

            async def _generate() -> None:
                communicate = edge_tts.Communicate(text, self.edge_voice)
                await communicate.save(str(tmp_path))

            asyncio.run(_generate())

            pygame.mixer.music.load(str(tmp_path))
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                pygame.time.Clock().tick(10)
            pygame.mixer.music.unload()
            tmp_path.unlink(missing_ok=True)
            return True
        except Exception as exc:
            self.logger.warning("Fallo en edge-tts (%s); usando pyttsx3 como respaldo.", exc)
            return False

    def speak(self, text: str) -> None:
        text = (text or "").strip()
        if not text:
            return

        if self.engine_name == "edge-tts" and self._pygame_ready:
            if self._speak_edge(text):
                return

        if not self.engine:
            self.logger.warning("TTS no disponible. Texto: %s", text)
            return
        try:
            self.engine.say(text)
            self.engine.runAndWait()
        except Exception as exc:
            self.logger.error("Error al reproducir voz: %s", exc)