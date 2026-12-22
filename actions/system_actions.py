import os
import re
import shutil
import subprocess
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

from PIL import ImageGrab


class SystemActions:
    """Acciones reales del sistema operativo para Windows 11."""

    def __init__(self, config=None, confirm_callback=None) -> None:
        self.config = config
        self.confirm_callback = confirm_callback
        self.screenshots_dir = Path.home() / "Pictures" / "Capturas_LEO"
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)
        self.brave_path = self._find_brave()

        # Mapeo de nombres comunes a ejecutables / comandos de Windows
        self.app_map = {
            "brave": self.brave_path or "brave",
            "navegador": self.brave_path or "brave",
            "explorador": "explorer.exe",
            "explorador de archivos": "explorer.exe",
            "archivos": "explorer.exe",
            "word": "winword",
            "microsoft word": "winword",
            "excel": "excel",
            "microsoft excel": "excel",
            "powerpoint": "powerpnt",
            "bloc de notas": "notepad.exe",
            "notepad": "notepad.exe",
            "calculadora": "calc.exe",
            "vscode": "code",
            "vs code": "code",
            "visual studio code": "code",
            "configuracion": "ms-settings:",
            "configuración": "ms-settings:",
            "administrador de tareas": "taskmgr.exe",
            "terminal": "wt.exe",
            "cmd": "cmd.exe",
            "davinci": r"C:\Program Files\Blackmagic Design\DaVinci Resolve\Resolve.exe",
            "davinci resolve": r"C:\Program Files\Blackmagic Design\DaVinci Resolve\Resolve.exe",
        }

    def _find_brave(self) -> str | None:
        candidates = [
            shutil.which("brave"),
            r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
            r"C:\Program Files (x86)\BraveSoftware\Brave-Browser\Application\brave.exe",
            str(Path.home() / r"AppData\Local\BraveSoftware\Brave-Browser\Application\brave.exe"),
        ]
        for path in candidates:
            if path and Path(path).exists():
                return path
        return None

    def open_url_in_brave(self, url: str) -> str:
        """Abre una URL en Brave (o en el navegador predeterminado si no se encuentra)."""
        try:
            if self.brave_path:
                subprocess.Popen([self.brave_path, url], shell=False)
            else:
                os.startfile(url)
            return f"Abriendo en Brave: {url}"
        except Exception as e:
            return f"No pude abrir el enlace en Brave: {e}"

    def _find_installed_app_shortcut(self, app_name: str) -> tuple[str, Path] | None:
        """Busca un acceso directo .lnk en el Men? Inicio de Windows."""
        import difflib
        import os

        dirs = [
            Path(os.environ.get("ProgramData", r"C:\ProgramData")) / r"Microsoft\Windows\Start Menu\Programs",
            Path(os.environ.get("APPDATA", "")) / r"Microsoft\Windows\Start Menu\Programs",
        ]
        shortcuts: dict[str, Path] = {}
        for d in dirs:
            if d.exists():
                for lnk in d.rglob("*.lnk"):
                    clean = lnk.stem.lower().strip()
                    if clean and "uninstall" not in clean and "desinstalar" not in clean:
                        shortcuts[clean] = lnk

        query = app_name.lower().strip(" .!??")
        # 1) Coincidencia por subcadena (ej. "davinci" -> "davinci resolve")
        for name, path in shortcuts.items():
            if query in name:
                return path.stem, path
        # 2) Coincidencia aproximada (tolera errores de tipeo)
        matches = difflib.get_close_matches(query, list(shortcuts.keys()), n=1, cutoff=0.55)
        if matches:
            path = shortcuts[matches[0]]
            return path.stem, path
        return None

    def open_app(self, app_name: str) -> str:
        if "fortnite" in (app_name or "").lower():
            import os
            try:
                os.startfile("com.epicgames.launcher://apps/fn%3A4fe75bbc5a674f4f9b356b5c90567da5%3AFortnite?action=launch&silent=true")
                return "Abriendo Fortnite desde Epic Games..."
            except Exception as e:
                return f"No pude abrir Fortnite: {e}"
        """Abre cualquier aplicaci?n instalada (primero alias conocidos, luego Men? Inicio)."""
        key = app_name.lower().strip(" .!??")
        if "captura" in key:
            return self.open_screenshots_folder()

        # 1) Alias directos r?pidos
        for alias, cmd in self.app_map.items():
            if alias in key:
                try:
                    if cmd.startswith("ms-"):
                        os.startfile(cmd)
                    elif Path(cmd).exists():
                        subprocess.Popen([cmd], shell=False)
                    else:
                        subprocess.Popen(f'start "" "{cmd}"', shell=True)
                    return f"Abierto correctamente: {app_name}."
                except Exception as e:
                    return f"No pude abrir {app_name}: {e}"

        # 2) B?squeda autom?tica en el Men? Inicio de Windows
        found = self._find_installed_app_shortcut(key)
        if found:
            real_name, lnk_path = found
            try:
                os.startfile(str(lnk_path))
                return f"Abierto correctamente: {real_name}."
            except Exception as e:
                return f"No pude abrir {real_name}: {e}"

        # 3) ?ltimo intento directo por comando
        try:
            subprocess.Popen(f'start "" "{key}"', shell=True)
            return f"Intentando abrir: {app_name}."
        except Exception as e:
            return f"No encontr? ni pude abrir '{app_name}': {e}"

    def take_screenshot(self) -> tuple[str, Path | None]:
        """Toma una captura de pantalla real y la guarda con fecha y hora."""
        try:
            timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            filepath = self.screenshots_dir / f"captura_{timestamp}.png"
            img = ImageGrab.grab()
            img.save(filepath, "PNG")
            return f"Captura guardada en: {filepath}", filepath
        except Exception as e:
            return f"No pude tomar la captura de pantalla: {e}", None

    def open_screenshots_folder(self) -> str:
        """Abre la carpeta donde LEO guarda las capturas."""
        try:
            self.screenshots_dir.mkdir(parents=True, exist_ok=True)
            subprocess.Popen(["explorer.exe", str(self.screenshots_dir)], shell=False)
            return f"Abriendo la carpeta de capturas: {self.screenshots_dir}"
        except Exception as e:
            return f"No pude abrir la carpeta de capturas: {e}"

    def play_youtube(self, query: str) -> str:
        """Busca un video en YouTube y abre el primer resultado en Brave."""
        encoded = urllib.parse.quote_plus(query.strip())
        search_url = f"https://www.youtube.com/results?search_query={encoded}"
        video_url = search_url

        try:
            req = urllib.request.Request(
                search_url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
            )
            with urllib.request.urlopen(req, timeout=6) as resp:
                html = resp.read().decode("utf-8", errors="ignore")
            match = re.search(r'"videoId":"([a-zA-Z0-9_-]{11})"', html)
            if match:
                video_id = match.group(1)
                video_url = f"https://www.youtube.com/watch?v={video_id}&autoplay=1"
        except Exception:
            pass

        self.open_url_in_brave(video_url)
        return f"Reproduciendo '{query}' en YouTube (Brave)."

    def search_google_images(self, query: str) -> str:
        """Abre Google Imágenes en Brave buscando el término indicado."""
        encoded = urllib.parse.quote_plus(query.strip())
        url = f"https://www.google.com/search?tbm=isch&q={encoded}"
        self.open_url_in_brave(url)
        return f"Buscando imágenes de '{query}' en Google (Brave)."

    def open_folder(self, folder_name: str = "") -> str:
        """Alias compatible con llamadas antiguas del router para abrir carpetas."""
        key = folder_name.lower()
        if "captura" in key or "screenshot" in key or not key:
            return self.open_screenshots_folder()
        return self.open_app(folder_name)

    def media_key(self, action: str = "", steps: int = 5) -> str:
        """Controla teclas multimedia / volumen (compatible con llamadas antiguas del router)."""
        import ctypes
        key = (action or "").lower()
        VK_VOLUME_MUTE = 0xAD
        VK_VOLUME_DOWN = 0xAE
        VK_VOLUME_UP = 0xAF
        VK_MEDIA_NEXT = 0xB0
        VK_MEDIA_PREV = 0xB1
        VK_MEDIA_PLAY_PAUSE = 0xB3

        if "mute" in key or "silenc" in key:
            ctypes.windll.user32.keybd_event(VK_VOLUME_MUTE, 0, 0, 0)
            return "Silencio alternado."
        if "up" in key or "sub" in key:
            for _ in range(max(1, steps)):
                ctypes.windll.user32.keybd_event(VK_VOLUME_UP, 0, 0, 0)
            return "Subiendo el volumen."
        if "down" in key or "baj" in key:
            for _ in range(max(1, steps)):
                ctypes.windll.user32.keybd_event(VK_VOLUME_DOWN, 0, 0, 0)
            return "Bajando el volumen."
        if "next" in key or "siguiente" in key:
            ctypes.windll.user32.keybd_event(VK_MEDIA_NEXT, 0, 0, 0)
            return "Siguiente pista."
        if "prev" in key or "anterior" in key:
            ctypes.windll.user32.keybd_event(VK_MEDIA_PREV, 0, 0, 0)
            return "Pista anterior."
        if "play" in key or "pause" in key or "pausa" in key:
            ctypes.windll.user32.keybd_event(VK_MEDIA_PLAY_PAUSE, 0, 0, 0)
            return "Reproducci?n pausada/reanudada."
        return "Acci?n multimedia no reconocida."

    def set_volume(self, level: int) -> str:
        """Ajusta el volumen maestro de Windows a un porcentaje exacto (0-100)."""
        level = max(0, min(100, int(level)))
        try:
            from pycaw.pycaw import AudioUtilities
            devices = AudioUtilities.GetSpeakers()
            if hasattr(devices, "EndpointVolume"):
                volume = devices.EndpointVolume
            else:
                from ctypes import cast, POINTER
                from comtypes import CLSCTX_ALL
                from pycaw.pycaw import IAudioEndpointVolume
                interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                volume = cast(interface, POINTER(IAudioEndpointVolume))
            volume.SetMasterVolumeLevelScalar(level / 100.0, None)
            return f"Volumen ajustado correctamente al {level}%."
        except Exception as e:
            return f"No pude ajustar el volumen: {e}"

    def set_brightness(self, level: int) -> str:
        """Ajusta el brillo real de la pantalla en Windows (0-100)."""
        level = max(0, min(100, int(level)))
        try:
            import screen_brightness_control as sbc
            sbc.set_brightness(level)
            return f"Brillo ajustado correctamente al {level}%."
        except Exception as e:
            return f"No pude ajustar el brillo: {e}"

    def get_system_status(self) -> str:
        """Obtiene el estado real de CPU, RAM, disco, bater?a y los procesos que más RAM consumen."""
        try:
            import psutil

            cpu = psutil.cpu_percent(interval=0.5)
            ram = psutil.virtual_memory()
            disk = psutil.disk_usage("C:/")
            battery = psutil.sensors_battery()

            lines = [
                "Estado actual de tu PC:",
                f"- CPU en uso: {cpu}%",
                f"- RAM: {ram.percent}% en uso ({ram.used / (1024**3):.1f} GB / {ram.total / (1024**3):.1f} GB)",
                f"- Disco C:: {disk.percent}% en uso ({disk.free / (1024**3):.1f} GB libres)",
            ]
            if battery:
                estado_bat = "cargando" if battery.power_plugged else "en batería"
                lines.append(f"- Batería: {battery.percent}% ({estado_bat})")

            procs = []
            for proc in psutil.process_iter(["name", "memory_info"]):
                try:
                    mem_mb = proc.info["memory_info"].rss / (1024 * 1024)
                    procs.append((proc.info["name"] or "Desconocido", mem_mb))
                except Exception:
                    continue

            procs.sort(key=lambda x: x[1], reverse=True)
            lines.append("")
            lines.append("Procesos que más RAM están usando:")
            for name, mem in procs[:5]:
                lines.append(f"- {name}: {mem:.0f} MB")

            return chr(10).join(lines)
        except Exception as e:
            return f"No pude leer el estado del sistema: {e}"

    def create_web_project(self, folder_name: str = "mi_proyecto_web") -> str:
        """Crea una carpeta en el Escritorio con index.html, style.css y app.js y la abre en VS Code."""
        import os
        import re
        import subprocess
        from pathlib import Path

        safe_name = re.sub(r'[<>:"/\\|?*]+', "_", (folder_name or "mi_proyecto_web").strip()).strip(" ._")
        if not safe_name:
            safe_name = "mi_proyecto_web"

        desktop = Path.home() / "Desktop"
        if not desktop.exists():
            desktop = Path.home() / "OneDrive" / "Desktop"
        project_dir = desktop / safe_name

        try:
            project_dir.mkdir(parents=True, exist_ok=True)
            nl = chr(10)

            index_lines = [
                "<!DOCTYPE html>",
                '<html lang="es">',
                "<head>",
                '  <meta charset="UTF-8">',
                '  <meta name="viewport" content="width=device-width, initial-scale=1.0">',
                f"  <title>{safe_name}</title>",
                '  <link rel="stylesheet" href="style.css">',
                "</head>",
                "<body>",
                '  <main class="container">',
                f"    <h1>Proyecto: {safe_name}</h1>",
                "    <p>Creado autom" + chr(225) + "ticamente por LEO.</p>",
                '    <button id="btn">Probar JavaScript</button>',
                "  </main>",
                '  <script src="app.js"></script>',
                "</body>",
                "</html>",
            ]

            css_lines = [
                "* {",
                "  box-sizing: border-box;",
                "  margin: 0;",
                "  padding: 0;",
                "}",
                "",
                "body {",
                "  font-family: system-ui, -apple-system, sans-serif;",
                "  background: #0f172a;",
                "  color: #f8fafc;",
                "  min-height: 100vh;",
                "  display: grid;",
                "  place-items: center;",
                "}",
                "",
                ".container {",
                "  background: #1e293b;",
                "  padding: 2rem;",
                "  border-radius: 12px;",
                "  text-align: center;",
                "  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35);",
                "}",
                "",
                "button {",
                "  margin-top: 1rem;",
                "  padding: 0.6rem 1.2rem;",
                "  border: none;",
                "  border-radius: 8px;",
                "  background: #8b5cf6;",
                "  color: white;",
                "  cursor: pointer;",
                "}",
            ]

            js_lines = [
                "const btn = document.getElementById('btn');",
                "if (btn) {",
                "  btn.addEventListener('click', () => {",
                "    alert('JavaScript funcionando correctamente.');",
                "  });",
                "}",
            ]

            (project_dir / "index.html").write_text(nl.join(index_lines) + nl, encoding="utf-8")
            (project_dir / "style.css").write_text(nl.join(css_lines) + nl, encoding="utf-8")
            (project_dir / "app.js").write_text(nl.join(js_lines) + nl, encoding="utf-8")

            opened = False
            try:
                subprocess.Popen(["code", str(project_dir)], shell=True)
                opened = True
            except Exception:
                try:
                    os.startfile(str(project_dir))
                except Exception:
                    pass

            if opened:
                return f"Proyecto '{safe_name}' creado en el Escritorio con index.html, style.css y app.js, y abierto en VS Code."
            return f"Proyecto '{safe_name}' creado en: {project_dir} (no pude abrir VS Code autom" + chr(225) + "ticamente)."
        except Exception as e:
            return f"No pude crear el proyecto '{safe_name}': {e}"

    def create_document_file(self, filename: str, fmt: str, content: str) -> str:
        """Crea un archivo .docx, .txt, .md o .html en el Escritorio."""
        import re
        from pathlib import Path

        ext = (fmt or "txt").lower().strip().lstrip(".")
        if ext not in ("docx", "txt", "md", "html"):
            ext = "txt"

        safe_name = re.sub(r'[<>:"/\\|?*]+', "_", (filename or "documento").strip()).strip(" ._")
        if safe_name.lower().endswith(f".{ext}"):
            safe_name = safe_name[: -(len(ext) + 1)]
        if not safe_name:
            safe_name = "documento"

        desktop = Path.home() / "Desktop"
        if not desktop.exists():
            desktop = Path.home() / "OneDrive" / "Desktop"
        out_path = desktop / f"{safe_name}.{ext}"

        try:
            if ext == "docx":
                from docx import Document
                doc = Document()
                for line in (content or "").splitlines():
                    s = line.strip()
                    if not s:
                        doc.add_paragraph("")
                    elif s.startswith("### "):
                        doc.add_heading(s[4:].strip(), level=3)
                    elif s.startswith("## "):
                        doc.add_heading(s[3:].strip(), level=2)
                    elif s.startswith("# "):
                        doc.add_heading(s[2:].strip(), level=1)
                    elif s.startswith(("- ", "* ")):
                        doc.add_paragraph(s[2:].strip(), style="List Bullet")
                    else:
                        doc.add_paragraph(s)
                doc.save(str(out_path))
            else:
                out_path.write_text(content or "", encoding="utf-8")

            return f"Archivo creado en el Escritorio: {out_path.name}"
        except Exception as e:
            return f"No pude crear el archivo {safe_name}.{ext}: {e}"

    def restart_pc(self) -> str:
        import subprocess
        try:
            subprocess.Popen(["shutdown", "/r", "/t", "10"])
            return "Reiniciando la PC en 10 segundos. Di 'cancelar reinicio' si quieres detenerlo."
        except Exception as e:
            return f"No pude reiniciar la PC: {e}"

    def shutdown_pc(self) -> str:
        import subprocess
        try:
            subprocess.Popen(["shutdown", "/s", "/t", "10"])
            return "Apagando la PC en 10 segundos. Di 'cancelar apagado' si quieres detenerlo."
        except Exception as e:
            return f"No pude apagar la PC: {e}"

    def cancel_shutdown(self) -> str:
        import subprocess
        try:
            subprocess.Popen(["shutdown", "/a"])
            return "Reinicio o apagado cancelado."
        except Exception as e:
            return f"No pude cancelar: {e}"
