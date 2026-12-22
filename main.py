import keyboard
from core.config_loader import load_config, setup_logger
from core.history_manager import HistoryManager
from core.ollama_client import OllamaClient
from core.router import Router
from core.stt import STT
from core.tts import TTS
from core.web_search import WebSearch
from actions.system_actions import SystemActions
from actions.system_info import SystemInfo
from ui.app_window import AppWindow 


def main() -> None:
    logger = setup_logger("MAIN")
    config = load_config()

    title = str(config.get("assistant", {}).get("name", "LEO"))
    history = HistoryManager(config)
    search = WebSearch()
    ollama = OllamaClient(config)
    tts = TTS(config)
    stt = STT(config)
    sys_info = SystemInfo()

    app_holder: dict[str, AppWindow] = {}

    def confirm_action(message: str) -> bool:
        win = app_holder.get("win")
        if win is not None:
            return win.confirm(message)
        ans = input(f"[CONFIRMACION] {message} (s/n): ").strip().lower()
        return ans in ("s", "si", "sí", "y", "yes")

    actions = SystemActions(config, confirm_callback=confirm_action)
    router = Router(
        config=config,
        actions=actions,
        history=history,
        ollama=ollama,
        search=search,
        sys_info=sys_info,
    )

    win = AppWindow(
        title=title,
        on_send=router.handle,
        on_speak=tts.speak,
        on_record_start=stt.start_recording,
        on_record_stop=lambda: stt.record_until_silence(silence_seconds=3.0),
    )
    app_holder["win"] = win

    expired = history.get_expired_files()
    if expired:
        if history.ask_before_delete:
            names = ", ".join(p.name for p in expired)
            if win.confirm(f"Eliminar {len(expired)} historial(es) antiguos ({names})"):
                for path in expired:
                    history.delete_file(path)
        else:
            for path in expired:
                history.delete_file(path)


    hotkey = str(config.get("hotkey", {}).get("toggle_listen", "alt+space"))
    try:
        keyboard.add_hotkey(hotkey, win.toggle_visibility)
        logger.info("Atajo global activo: %s", hotkey)
    except Exception as exc:
        logger.warning("No se pudo registrar el atajo '%s': %s", hotkey, exc)

    logger.info("Iniciando %s...", title)
    win.run()


if __name__ == "__main__":
    main()
