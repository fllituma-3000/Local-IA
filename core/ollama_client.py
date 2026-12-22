from typing import Any
import requests

from core.config_loader import setup_logger


SYSTEM_PROMPT = (
    "Eres LEO, un asistente personal local de escritorio en Windows. "
    "Tu tono es formal, amigable, claro y directo. "
    "Responde siempre en español. "
    "Si se te entrega contexto factual de Wikipedia, úsalo como fuente principal y no inventes datos."
)


class OllamaClient:
    def __init__(self, config: dict[str, Any]) -> None:
        ollama_cfg = config.get("ollama", {})
        self.base_url: str = str(ollama_cfg.get("base_url", "http://localhost:11434")).rstrip("/")
        self.model: str = str(ollama_cfg.get("model", "qwen2.5:7b"))
        self.keep_alive: str = str(ollama_cfg.get("keep_alive", "3m"))
        self.timeout: int = int(ollama_cfg.get("timeout_seconds", 60))
        self.logger = setup_logger("OLLAMA")

    def chat(
        self,
        prompt: str,
        context: str | None = None,
        history: list[dict[str, str]] | None = None,
    ) -> str:
        messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]

        if history:
            for item in history[-6:]:
                role = item.get("role", "user")
                content = item.get("content", "")
                if role in ("user", "assistant") and content:
                    messages.append({"role": role, "content": content})

        user_content = prompt.strip()
        if context:
            user_content = (
                f"Contexto factual verificado:\n{context}\n\n"
                f"Pregunta o solicitud del usuario:\n{user_content}"
            )

        messages.append({"role": "user", "content": user_content})

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "keep_alive": self.keep_alive,
        }

        try:
            resp = requests.post(
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=self.timeout,
            )
            resp.raise_for_status()
            data = resp.json()
            reply = (data.get("message") or {}).get("content", "").strip()
            return reply or "No recibí contenido en la respuesta del modelo."
        except requests.ConnectionError:
            self.logger.error("No se pudo conectar con Ollama en %s", self.base_url)
            return "No puedo conectarme con Ollama en este momento. Verifique que el servicio esté activo."
        except requests.RequestException as exc:
            self.logger.error("Error en petición a Ollama: %s", exc)
            return "Ocurrió un error al consultar el modelo local."
