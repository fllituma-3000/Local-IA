import queue
import threading
import numpy as np
import sounddevice as sd
from typing import Any
from core.config_loader import setup_logger


class STT:
    def __init__(self, config: dict[str, Any]) -> None:
        audio_cfg = config.get("audio", {})
        stt_cfg = config.get("stt", {})

        self.sample_rate: int = int(audio_cfg.get("sample_rate", 16000))
        self.input_device = audio_cfg.get("input_device", None)

        self.model_size: str = str(stt_cfg.get("model", "small"))
        self.device: str = str(stt_cfg.get("device", "cuda"))
        self.compute_type: str = str(stt_cfg.get("compute_type", "float16"))
        self.language: str = str(stt_cfg.get("language", "es"))

        self.logger = setup_logger("STT")
        self.model = None
        self._is_recording = False
        self._audio_queue: queue.Queue[np.ndarray] = queue.Queue()
        self._stream = None

    def _ensure_model(self) -> bool:
        if self.model is not None:
            return True
        try:
            from faster_whisper import WhisperModel
            self.logger.info("Cargando faster-whisper (%s en %s)...", self.model_size, self.device)
            self.model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
            )
            return True
        except Exception as exc:
            self.logger.warning("No se pudo cargar en %s (%s). Intentando en CPU...", self.device, exc)
            try:
                from faster_whisper import WhisperModel
                self.model = WhisperModel(self.model_size, device="cpu", compute_type="int8")
                self.device = "cpu"
                return True
            except Exception as cpu_exc:
                self.logger.error("Error cargando faster-whisper en CPU: %s", cpu_exc)
                return False

    def _callback(self, indata: np.ndarray, frames: int, time_info: Any, status: Any) -> None:
        if status:
            self.logger.warning("Estado de audio: %s", status)
        if self._is_recording:
            self._audio_queue.put(indata.copy())

    def start_recording(self) -> None:
        if self._is_recording:
            return
        self._audio_queue = queue.Queue()
        self._is_recording = True
        self._stream = sd.InputStream(
            samplerate=self.sample_rate,
            channels=1,
            dtype="float32",
            device=self.input_device,
            callback=self._callback,
        )
        self._stream.start()
        self.logger.info("Grabación iniciada...")

    def stop_and_transcribe(self) -> str:
        if not self._is_recording:
            return ""
        self._is_recording = False
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None

        chunks: list[np.ndarray] = []
        while not self._audio_queue.empty():
            chunks.append(self._audio_queue.get())

        if not chunks:
            return ""

        audio = np.concatenate(chunks, axis=0).flatten()
        if len(audio) < int(self.sample_rate * 0.3):
            return ""

        if not self._ensure_model():
            return ""

        try:
            segments, _ = self.model.transcribe(
                audio,
                language=self.language,
                beam_size=5,
                vad_filter=True,
            )
            text = " ".join(seg.text.strip() for seg in segments).strip()
            self.logger.info("Transcripción: %s", text)
            return text
        except Exception as exc:
            self.logger.error("Error transcribiendo audio: %s", exc)
            return ""

    def record_until_silence(
        self,
        silence_seconds: float = 3.0,
        max_seconds: float = 30.0,
        threshold: float = 0.015,
    ) -> str:
        """Graba hasta detectar `silence_seconds` continuos de silencio y transcribe."""
        import time

        if self._is_recording:
            return ""

        self._audio_queue = queue.Queue()
        self._is_recording = True
        self._stream = sd.InputStream(
            samplerate=self.sample_rate,
            channels=1,
            dtype="float32",
            device=self.input_device,
            callback=self._callback,
        )
        self._stream.start()
        self.logger.info("Escuchando (auto-stop en %.1fs de silencio)...", silence_seconds)

        chunks: list[np.ndarray] = []
        start_time = time.monotonic()
        last_voice_time = start_time
        heard_voice = False

        try:
            while self._is_recording:
                now = time.monotonic()
                if now - start_time >= max_seconds:
                    break

                try:
                    data = self._audio_queue.get(timeout=0.1)
                except queue.Empty:
                    if now - last_voice_time >= silence_seconds:
                        break
                    continue

                chunks.append(data)
                rms = float(np.sqrt(np.mean(np.square(data))))
                if rms >= threshold:
                    heard_voice = True
                    last_voice_time = now
                elif now - last_voice_time >= silence_seconds:
                    break
        finally:
            self._is_recording = False
            if self._stream is not None:
                self._stream.stop()
                self._stream.close()
                self._stream = None

        if not chunks or not heard_voice:
            self.logger.info("No se detect? voz (silencio).")
            return ""

        audio = np.concatenate(chunks, axis=0).flatten()
        if len(audio) < int(self.sample_rate * 0.3):
            return ""

        if not self._ensure_model():
            return ""

        try:
            segments, _ = self.model.transcribe(
                audio,
                language=self.language,
                beam_size=5,
                vad_filter=True,
            )
            text = " ".join(seg.text.strip() for seg in segments).strip()
            self.logger.info("Transcripci?n: %s", text)
            return text
        except Exception as exc:
            self.logger.error("Error transcribiendo audio: %s", exc)
            return ""
