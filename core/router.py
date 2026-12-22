import difflib
import ast
import operator
import re
from typing import Any
from actions.system_actions import SystemActions
from actions.system_info import SystemInfo
from core.config_loader import setup_logger
from core.history_manager import HistoryManager
from core.ollama_client import OllamaClient
from core.web_search import WebSearch


_SAFE_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


class Router:
    def __init__(
        self,
        config: dict[str, Any],
        actions: SystemActions,
        history: HistoryManager,
        ollama: OllamaClient,
        search: WebSearch,
        sys_info: SystemInfo | None = None,
    ) -> None:
        self.config = config
        self.actions = actions
        self.history = history
        self.ollama = ollama
        self.search = search
        self.sys_info = sys_info or SystemInfo()
        self.logger = setup_logger("ROUTER")

    def _eval_node(self, node: ast.AST) -> float | int:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _SAFE_OPS:
            left = self._eval_node(node.left)
            right = self._eval_node(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 1000:
                raise ValueError("Exponente demasiado grande")
            return _SAFE_OPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_OPS:
            return _SAFE_OPS[type(node.op)](self._eval_node(node.operand))
        raise ValueError("Expresión no permitida")

    def _try_math(self, text: str) -> str | None:
        t = text.lower().strip()
        cleaned = re.sub(
            r"^(?:cu[aá]nto\s+(?:es|son|da|ser[ií]a)?|calcula|resuelve|cu[aá]l\s+es\s+el\s+resultado\s+de)\s*",
            "",
            t,
        ).strip(" ¿?¡!=")
        cleaned = cleaned.replace("x", "*").replace("×", "*").replace("÷", "/").replace("^", "**")
        if not cleaned or not re.fullmatch(r"[\d\s+\-*/().]+", cleaned):
            return None
        if not re.search(r"[+\-*/]", cleaned):
            return None
        try:
            tree = ast.parse(cleaned, mode="eval")
            result = self._eval_node(tree.body)
            if isinstance(result, float) and result.is_integer():
                result = int(result)
            elif isinstance(result, float):
                result = round(result, 6)
            self.logger.info("Ruta matemática: %s = %s", cleaned, result)
            return f"El resultado de {cleaned} es {result}."
        except ZeroDivisionError:
            return "No es posible dividir entre cero."
        except Exception:
            return None

    def _try_local_command(self, text: str) -> str | None:
        t = text.lower().strip()

        # Multimedia y volumen
        if any(k in t for k in ("sube el volumen", "subir volumen", "sube volumen")):
            return self.actions.media_key("volume_up")
        if any(k in t for k in ("baja el volumen", "bajar volumen", "baja volumen")):
            return self.actions.media_key("volume_down")
        if any(k in t for k in ("silencia", "silenciar", "mute")):
            return self.actions.media_key("mute")
        if any(k in t for k in ("siguiente canción", "siguiente cancion", "siguiente tema")):
            return self.actions.media_key("next")
        if any(k in t for k in ("pausa", "pausar", "reanuda", "play")):
            return self.actions.media_key("play_pause")

        # Captura y portapapeles
        if any(k in t for k in ("captura de pantalla", "toma captura", "haz captura")):
            return self.actions.take_screenshot()
        if any(k in t for k in ("lee el portapapeles", "leer portapapeles", "qué hay en el portapapeles", "que hay en el portapapeles")):
            return self.actions.read_clipboard()

        # Diagnóstico del PC y red
        if any(k in t for k in ("qué consume más ram", "que consume mas ram", "procesos", "consumo de ram", "top ram")):
            return self.sys_info.get_top_processes()
        if any(k in t for k in ("cómo está mi pc", "como esta mi pc", "estado de mi pc", "estado del equipo", "diagnostico", "diagnóstico")):
            return self.sys_info.get_summary()
        if any(k in t for k in ("prueba de red", "probar internet", "hay internet", "ping")):
            return self.actions.ping_host()

        # Limpieza y energía (con confirmación)
        if any(k in t for k in ("vaciar papelera", "vaciar la papelera", "borra la papelera", "limpiar papelera")):
            return self.actions.empty_recycle_bin()
        if any(k in t for k in ("limpiar temporales", "limpia temporales", "borrar temporales")):
            return self.actions.clean_temp()
        if "reiniciar" in t and ("pc" in t or "equipo" in t or "computadora" in t or "laptop" in t):
            return self.actions.restart_pc()
        if "apagar" in t and ("pc" in t or "equipo" in t or "computadora" in t or "laptop" in t):
            return self.actions.shutdown_pc()
        if "suspender" in t and ("pc" in t or "equipo" in t or "computadora" in t or "laptop" in t):
            return self.actions.sleep_pc()
        if "bloquear" in t and ("pc" in t or "equipo" in t or "computadora" in t or "laptop" in t):
            return self.actions.lock_pc()

        # Carpetas y ajustes de Windows
        m_folder = re.match(r"^(?:abre|abrir)\s+(?:la\s+carpeta\s+(?:de\s+)?)?(descargas|documentos|escritorio|capturas|notas)$", t)
        if m_folder:
            return self.actions.open_folder(m_folder.group(1))
        if any(k in t for k in ("abre almacenamiento", "abrir almacenamiento", "configuracion de almacenamiento")):
            return self.actions.open_setting("almacenamiento")
        if any(k in t for k in ("abre windows update", "abrir windows update", "actualizaciones de windows")):
            return self.actions.open_setting("update")

        # Notas rápidas
        if any(k in t for k in ("lista las notas", "listar notas", "mis notas", "ver notas")):
            return self.actions.list_notes()
        m_read_note = re.match(r"^(?:lee|leer)\s+(?:la\s+)?nota\s+(.+)$", t)
        if m_read_note:
            return self.actions.read_note(m_read_note.group(1))
        m_create_note = re.match(r"^(?:crea|crear)\s+(?:una\s+)?nota\s+(?:llamada\s+)?([^:]+?)\s+(?:con|diciendo)\s+(.+)$", text.strip(), re.IGNORECASE)
        if m_create_note:
            return self.actions.create_note(m_create_note.group(1), m_create_note.group(2))

        # Abrir / cerrar apps
        m_open = re.match(r"^(abre|abrir|lanza)\s+(.+)$", t)
        if m_open:
            target = m_open.group(2).strip()
            return self.actions.open_app(target)
        m_close = re.match(r"^(cierra|cerrar)\s+(.+)$", t)
        if m_close:
            target = m_close.group(2).strip()
            return self.actions.close_app(target)

        return None

    def _is_factual_query(self, text: str) -> bool:
        t = text.lower().strip(" ???!.")
        prefixes = (
            "qu? es", "que es",
            "qui?n es", "quien es",
            "d?nde queda", "donde queda",
            "d?nde est?", "donde esta",
            "d?nde se encuentra", "donde se encuentra",
            "d?nde se ubica", "donde se ubica",
            "ubicaci?n de", "ubicacion de",
            "capital de",
            "definici?n de", "definicion de",
            "cu?ndo fue", "cuando fue",
        )
        if any(t.startswith(pref + " ") for pref in prefixes):
            return True

        words = t.split()
        for pref in prefixes:
            pref_words = pref.split()
            n = len(pref_words)
            if len(words) > n:
                candidate = " ".join(words[:n])
                if difflib.SequenceMatcher(None, candidate, pref).ratio() >= 0.80:
                    return True
        return False

    def _classify_intent(self, text: str) -> tuple[str, str]:
        import re as _re
        low = (text or "").lower().strip()
        if any(k in low for k in ("cancelar reinicio", "cancela el reinicio", "cancelar apagado", "cancela el apagado")):
            return "power_action", "cancel"
        if any(k in low for k in ("reinicia la pc", "reiniciar la pc", "reinicia el pc", "reinicia la computadora", "reiniciar computadora")):
            return "power_action", "restart"
        if any(k in low for k in ("apaga la pc", "apagar la pc", "apaga el pc", "apaga la computadora", "apagar computadora")):
            return "power_action", "shutdown"
        low_clean = _re.sub(r"[^a-z0-9???????\s._-]", " ", low)
        low_clean = _re.sub(r"\s+", " ", low_clean).strip()
        for wrong, right in (("habre ", "abre "), ("habr? ", "abre "), ("abr? ", "abre "), ("abre la aplicacion", "ignorar")):
            if low_clean.startswith(wrong) and right != "ignorar":
                low_clean = right + low_clean[len(wrong):]
        if low_clean.startswith("abre ") and "la aplicacion" not in low_clean and "la aplicaci?n" not in low_clean:
            app_name = low_clean[5:].strip()
            if app_name:
                return "open_app", app_name
        import re as _re
        if any(k in low for k in ("dame un word", "crea un word", "hazme un word", "genera un word", "archivo word", "un docx", "dame un txt", "crea un txt", "hazme un txt", "genera un txt", "un markdown", "un .md", "crea un md", "dame un md", "crea un html", "genera un html", "dame un html", "hazme un html")):
            if "html" in low:
                fmt = "html"
            elif "txt" in low:
                fmt = "txt"
            elif ".md" in low or "markdown" in low or " md" in low:
                fmt = "md"
            else:
                fmt = "docx"
            m_name = _re.search(r"(?:llamad[oa]|nombre)\s+([a-zA-Z0-9_\-]+)", low)
            fname = m_name.group(1) if m_name else "documento_leo"
            return "create_doc_file", f"{fmt}|{fname}|{text}"
        last_ctx = getattr(self, "last_intent_context", "")
        """Pide al LLM local que decida qu? acci?n ejecutar o si debe buscar en internet."""
        prompt = f"""Eres un clasificador de intenciones para un asistente de Windows 11.
Dada la petici?n del usuario, responde UNICAMENTE con UNA de estas opciones en una sola l?nea, sin explicaciones:
1) Si pide abrir una aplicaci?n o programa (Brave, Word, Excel, Explorador de archivos, Calculadora, Bloc de notas, VS Code, Terminal, etc.):
ABRIR: <nombre de la app>
2) Si pide cambiar el volumen a un n?mero o porcentaje (ej: "baja el volumen a 10", "volumen al 50"):
VOLUMEN: <numero del 0 al 100>
3) Si pide cambiar el brillo de la pantalla a un n?mero o porcentaje (ej: "baja el brillo a 50", "brillo al 80"):
BRILLO: <numero del 0 al 100>
4) Si pide crear una carpeta o proyecto web (con index.html, css, js) en el escritorio y/o abrirlo en Visual Studio Code:
PROYECTO_WEB|<nombre_de_la_carpeta>
5) Si pide crear, generar o guardar un archivo de documento o p?gina (word/docx, txt, md, html) sobre un tema:
CREAR_ARCHIVO|<formato: docx|txt|md|html>|<nombre_sin_extension>|<tema_o_instruccion>
6) Si pregunta c?mo est? su PC, uso de CPU, RAM, memoria, disco, bater?a o qu? programas/procesos est?n consumiendo m?s recursos:
ESTADO_PC
5) Si pide tomar una captura de pantalla (screenshot):
CAPTURA
3) Si pide abrir la carpeta donde est?n las capturas de pantalla:
CARPETA_CAPTURAS
4) Si pide reproducir, poner o buscar una canci?n o video en YouTube:
YOUTUBE: <nombre de la canci?n o video>
5) Si pide buscar im?genes o fotos en Google:
IMAGEN: <lo que quiere buscar>
6) Si pregunta por un hecho real, persona, personaje (anime, juegos, libros), lugar, fecha, noticia, precio o dato espec?fico que conviene verificar en internet:
BUSCAR: <consulta corta y bien escrita>
7) Si es un saludo, charla casual, redacci?n creativa, c?digo, opini?n o explicaci?n general:
DIRECTO

?ltima acci?n realizada (?salas si el usuario dice 'ahora s?bele', 'b?jalo', 'el brillo', etc. sin repetir la palabra): {last_ctx}
Petici?n del usuario: {text}"""
        try:
            decision = self.ollama.chat(prompt).strip()
            first_line = decision.splitlines()[0].strip()
            upper = first_line.upper()

            for prefix, intent in [
                ("ABRIR:", "open_app"),
                ("VOLUMEN:", "volume"),
                ("BRILLO:", "brightness"),
                ("YOUTUBE:", "youtube"),
                ("IMAGEN:", "google_images"),
                ("BUSCAR:", "search"),
            ]:
                if upper.startswith(prefix):
                    arg = first_line.split(":", 1)[1].strip(" \"'.")
                    if arg:
                        return intent, arg

            if upper.startswith("CREAR_ARCHIVO"):
                parts = first_line.split("|", 3)
                fmt = parts[1].strip().lower() if len(parts) > 1 else "docx"
                fname = parts[2].strip() if len(parts) > 2 else "documento"
                topic = parts[3].strip() if len(parts) > 3 else user_text
                return "create_doc_file", f"{fmt}|{fname}|{topic}"
            if upper.startswith("PROYECTO_WEB"):
                folder = first_line.split("|", 1)[1].strip() if "|" in first_line else "mi_proyecto_web"
                return "create_web_project", folder
            if upper.startswith("ESTADO_PC"):
                return "system_status", ""
            if upper.startswith("CAPTURA"):
                return "screenshot", ""
            if upper.startswith("CARPETA_CAPTURAS"):
                return "open_screenshots", ""

            return "direct", text
        except Exception as e:
            self.logger.warning("Error clasificando intencion: %s", e)
            return "direct", text

    def handle(self, user_text: str) -> str:
        if "=== Archivo:" in user_text:
            return self.ollama.chat(user_text)
        clean_text = (user_text or "").strip()
        if not clean_text:
            return "No recibí ninguna instrucción."
        self.history.append("user", clean_text)

        local_result = self._try_local_command(clean_text)
        if local_result is not None:
            self.history.append("assistant", local_result)
            return local_result

        math_result = self._try_math(clean_text)
        if math_result is not None:
            self.history.append("assistant", math_result)
            return math_result

        recent_history = self.history.load_day()
        context: str | None = None
        intent, arg = self._classify_intent(clean_text)
        if intent in ("open_app", "screenshot", "open_screenshots", "youtube", "google_images", "volume", "brightness", "system_status", "create_web_project", "create_doc_file", "power_action"):
            if not hasattr(self, "system_actions"):
                self.system_actions = SystemActions()
            self.logger.info("Ruta accion (%s): %s", intent, arg)
            if intent == "open_app":
                reply = self.system_actions.open_app(arg)
            elif intent == "screenshot":
                reply, _ = self.system_actions.take_screenshot()
            elif intent == "open_screenshots":
                reply = self.system_actions.open_screenshots_folder()
            elif intent == "volume":
                import re
                m = re.search(r"\d+", arg)
                self.last_intent_context = "volumen"
                reply = self.system_actions.set_volume(int(m.group()) if m else 50)
            elif intent == "brightness":
                import re
                m = re.search(r"\d+", arg)
                self.last_intent_context = "brillo"
                reply = self.system_actions.set_brightness(int(m.group()) if m else 50)
            elif intent == "power_action":
                if arg == "restart":
                    reply = self.system_actions.restart_pc()
                elif arg == "shutdown":
                    reply = self.system_actions.shutdown_pc()
                else:
                    reply = self.system_actions.cancel_shutdown()
            elif intent == "create_doc_file":
                parts = arg.split("|", 2)
                fmt = parts[0].strip().lower() if len(parts) > 0 else "docx"
                fname = parts[1].strip() if len(parts) > 1 else "documento"
                topic = parts[2].strip() if len(parts) > 2 else user_text
                if fmt == "html":
                    gen_prompt = f"Genera ?nicamente el c?digo HTML completo (con CSS interno) sobre: {topic}. No agregues explicaciones fuera del c?digo."
                else:
                    gen_prompt = f"Redacta un documento bien estructurado sobre: {topic}. Usa t?tulos con # y ##, p?rrafos claros y listas con - cuando convenga."
                content = self.ollama.chat(gen_prompt)
                reply = self.system_actions.create_document_file(fname, fmt, content)
            elif intent == "create_web_project":
                reply = self.system_actions.create_web_project(arg)
            elif intent == "system_status":
                reply = self.system_actions.get_system_status()
            elif intent == "youtube":
                reply = self.system_actions.play_youtube(arg)
            else:
                reply = self.system_actions.search_google_images(arg)
            self.history.append("assistant", reply)
            return reply

        if intent == "search":
            self.logger.info("Ruta inteligente (BUSCAR): %s", arg)
            wiki = self.search.search_wikipedia(arg)
            if wiki:
                context = f"{wiki['title']}: {wiki['summary']}"
            elif hasattr(self.search, "search_web"):
                web_ctx = self.search.search_web(arg)
                if web_ctx:
                    context = web_ctx

        self.logger.info("Ruta LLM: consultando Ollama.")
        reply = self.ollama.chat(clean_text, context=context, history=recent_history)
        self.history.append("assistant", reply)
        return reply