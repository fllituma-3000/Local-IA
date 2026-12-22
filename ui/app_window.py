import re
import threading
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk


ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    class _CTkDnD(ctk.CTk, TkinterDnD.DnDWrapper):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.TkdndVersion = TkinterDnD._require(self)
except Exception:
    DND_FILES = None
    _CTkDnD = ctk.CTk


ACCENT_PRESETS = {
    "Azul": ("#3b82f6", "#2563eb"),
    "Morado": ("#8b5cf6", "#7c3aed"),
    "Cian": ("#06b6d4", "#0891b2"),
    "Verde": ("#10b981", "#059669"),
}


class AppWindow:
    """Interfaz moderna de LEO con barra lateral, bienvenida, ajustes y bloques de código."""

    def __init__(
        self,
        title="LEO",
        on_send=None,
        on_speak=None,
        on_record_start=None,
        on_record_stop=None,
        logger=None,
    ) -> None:
        self.title_text = title
        self.on_send = on_send
        self.on_speak = on_speak
        self.on_record_start = on_record_start
        self.on_record_stop = on_record_stop
        self.logger = logger

        self.is_recording = False
        self.voice_enabled = False
        self.accent_name = "Morado"
        self.accent_color, self.accent_hover = ACCENT_PRESETS[self.accent_name]
        self.alpha_value = 0.94
        self.attached_files: list[str] = []
        self.recent_items: list[str] = []
        self.has_messages = False

        # Ventana principal
        self.root = _CTkDnD()
        self.root.title(self.title_text)
        try:
            import ctypes
            from pathlib import Path as _Path
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("leo.assistant.app")
            _icon = _Path(__file__).resolve().parent.parent / "assets" / "leo.ico"
            if _icon.exists():
                self.root.iconbitmap(str(_icon))
        except Exception:
            pass
        self.root.geometry("1040x680")
        self.root.minsize(780, 520)
        self.root.configure(fg_color="#0a0c12")
        try:
            self.root.attributes("-alpha", 0.96)
        except Exception:
            pass

        self._build_layout()
        self._show_welcome()
        self._load_daily_history()
        self._enable_drag_and_drop()

    # ------------------------------------------------------------------
    # Construcción de la interfaz
    # ------------------------------------------------------------------
    def _build_layout(self) -> None:
        # Contenedor principal horizontal
        self.main_grid = ctk.CTkFrame(self.root, fg_color="transparent")
        self.main_grid.pack(fill="both", expand=True)

        # ── BARRA LATERAL ─────────────────────────────────────────────
        self.sidebar = ctk.CTkFrame(
            self.main_grid,
            width=230,
            fg_color="#0f121b",
            border_color="#1f2536",
            border_width=1,
            corner_radius=0,
        )
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        brand_row = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand_row.pack(fill="x", padx=16, pady=(18, 14))

        self.logo_dot = ctk.CTkLabel(
            brand_row,
            text="●",
            font=ctk.CTkFont(size=20),
            text_color=self.accent_color,
        )
        self.logo_dot.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(
            brand_row,
            text=self.title_text,
            font=ctk.CTkFont(family="Segoe UI", size=19, weight="bold"),
            text_color="#f3f4f6",
        ).pack(side="left")

        self.new_chat_btn = ctk.CTkButton(
            self.sidebar,
            text="+  Nuevo chat",
            height=38,
            corner_radius=10,
            fg_color=self.accent_color,
            hover_color=self.accent_hover,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self._new_chat,
        )
        self.new_chat_btn.pack(fill="x", padx=14, pady=(0, 16))

        ctk.CTkLabel(
            self.sidebar,
            text="Recientes",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            text_color="#6b7280",
        ).pack(anchor="w", padx=18, pady=(4, 4))

        self.recent_frame = ctk.CTkScrollableFrame(
            self.sidebar,
            fg_color="transparent",
            corner_radius=0,
        )
        self.recent_frame.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        # Botones inferiores de la barra lateral
        self.settings_btn = ctk.CTkButton(
            self.sidebar,
            text="⚙  Configuración",
            height=36,
            corner_radius=8,
            anchor="w",
            fg_color="transparent",
            hover_color="#1a1f2e",
            text_color="#d1d5db",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            command=self._open_settings,
        )
        self.settings_btn.pack(fill="x", padx=12, pady=(4, 14), side="bottom")

        # ── ÁREA PRINCIPAL ────────────────────────────────────────────
        self.content = ctk.CTkFrame(self.main_grid, fg_color="#0b0d14", corner_radius=0)
        self.content.pack(side="right", fill="both", expand=True)

        # Cabecera superior limpia
        topbar = ctk.CTkFrame(self.content, fg_color="transparent", height=48)
        topbar.pack(fill="x", padx=20, pady=(10, 0))
        topbar.pack_propagate(False)

        self.model_badge = ctk.CTkLabel(
            topbar,
            text="  llama3.1:8b • local  ",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#c4b5fd",
            fg_color="#171b26",
            corner_radius=12,
            height=28,
        )
        self.model_badge.pack(side="left", pady=8)

        self.status_lbl = ctk.CTkLabel(
            topbar,
            text="Listo",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#6b7280",
        )
        self.status_lbl.pack(side="left", padx=12)

        self.voice_var = tk.BooleanVar(value=False)
        self.voice_switch = ctk.CTkSwitch(
            topbar,
            text="Voz",
            variable=self.voice_var,
            command=self._on_voice_toggle,
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#d1d5db",
            progress_color=self.accent_color,
        )
        self.voice_switch.pack(side="right", padx=6)

        # Zona central (bienvenida o mensajes)
        self.chat_container = ctk.CTkFrame(self.content, fg_color="transparent")
        self.chat_container.pack(fill="both", expand=True, padx=18, pady=(6, 6))

        self.chat_frame = ctk.CTkScrollableFrame(
            self.chat_container,
            fg_color="transparent",
            corner_radius=0,
        )
        self.chat_frame.pack(fill="both", expand=True)

        # ── BARRA DE ENTRADA TIPO CÁPSULA ─────────────────────────────
        self.input_card = ctk.CTkFrame(
            self.content,
            fg_color="#141824",
            border_color="#262c3f",
            border_width=1,
            corner_radius=18,
        )
        self.input_card.pack(fill="x", padx=28, pady=(4, 18))

        self.attachments_bar = ctk.CTkFrame(self.input_card, fg_color="transparent", height=0)
        self.attachments_bar.pack(fill="x", padx=12, pady=(8, 0))

        self.entry = ctk.CTkEntry(
            self.input_card,
            placeholder_text="Escribe un mensaje o comando para LEO...",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            fg_color="transparent",
            border_width=0,
            text_color="#f3f4f6",
            height=42,
        )
        self.entry.pack(fill="x", padx=16, pady=(8, 0))
        self.entry.bind("<Return>", lambda _e: self.send_message())

        btn_row = ctk.CTkFrame(self.input_card, fg_color="transparent")
        btn_row.pack(fill="x", padx=10, pady=(2, 8))

        self.attach_btn = ctk.CTkButton(
            btn_row,
            text="+",
            width=34,
            height=34,
            corner_radius=17,
            fg_color="#1e2433",
            hover_color="#2b3347",
            font=ctk.CTkFont(size=17),
            command=self._on_attach_placeholder,
        )
        self.attach_btn.pack(side="left", padx=(4, 6))

        self.mic_btn = ctk.CTkButton(
            btn_row,
            text="Hablar",
            width=78,
            height=32,
            corner_radius=16,
            fg_color="#1e2433",
            hover_color="#2b3347",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            command=self.toggle_recording,
        )
        self.mic_btn.pack(side="left", padx=4)

        self.send_btn = ctk.CTkButton(
            btn_row,
            text="Enviar",
            width=86,
            height=34,
            corner_radius=17,
            fg_color=self.accent_color,
            hover_color=self.accent_hover,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.send_message,
        )
        self.send_btn.pack(side="right", padx=4)

    # ------------------------------------------------------------------
    # Pantalla de bienvenida con tarjetas
    # ------------------------------------------------------------------
    def _clear_chat_area(self) -> None:
        for w in self.chat_frame.winfo_children():
            w.destroy()
        try:
            self.root.update_idletasks()
            canvas = self.chat_frame._parent_canvas
            canvas.configure(scrollregion=canvas.bbox("all"))
            canvas.yview_moveto(0.0)
        except Exception:
            pass

    def _show_welcome(self) -> None:
        self._clear_chat_area()
        self.has_messages = False

        wrap = ctk.CTkFrame(self.chat_frame, fg_color="transparent")
        wrap.pack(fill="both", expand=True, pady=(75, 20))

        orb = ctk.CTkLabel(
            wrap,
            text="✦",
            font=ctk.CTkFont(size=42),
            text_color=self.accent_color,
        )
        orb.pack(pady=(0, 8))

        ctk.CTkLabel(
            wrap,
            text=f"Hola, soy {self.title_text}",
            font=ctk.CTkFont(family="Segoe UI", size=28, weight="bold"),
            text_color="#f9fafb",
        ).pack(pady=(0, 6))

        ctk.CTkLabel(
            wrap,
            text="Tu asistente local en Windows 11. Pídeme abrir apps, ajustar volumen/brillo o escribir código.",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color="#9ca3af",
        ).pack(pady=(0, 26))

        cards_row = ctk.CTkFrame(wrap, fg_color="transparent")
        cards_row.pack()

        suggestions = [
            ("</>", "Generar código", "Pasame un dashboard HTML moderno", "Pasame un codigo html moderno de un dashboard"),
            ("♫", "Música en Brave", "Reproduce una canción en YouTube", "Reproduce la canción la gata bajo la lluvia"),
            ("⚙", "Control del PC", "Abre apps o ajusta el brillo/volumen", "Sube el brillo al 80"),
        ]
        for icon, heading, desc, prompt_text in suggestions:
            card = ctk.CTkFrame(
                cards_row,
                width=210,
                height=112,
                fg_color="#141824",
                border_color="#252c40",
                border_width=1,
                corner_radius=14,
            )
            card.pack(side="left", padx=8)
            card.pack_propagate(False)

            btn = ctk.CTkButton(
                card,
                text=f"{icon}  {heading}\n\n{desc}",
                anchor="nw",
                fg_color="transparent",
                hover_color="#1c2233",
                text_color="#e5e7eb",
                font=ctk.CTkFont(family="Segoe UI", size=12),
                corner_radius=12,
                command=lambda p=prompt_text: self._send_quick_prompt(p),
            )
            btn.pack(fill="both", expand=True, padx=4, pady=4)

    def _send_quick_prompt(self, prompt_text: str) -> None:
        self.entry.delete(0, "end")
        self.entry.insert(0, prompt_text)
        self.send_message()

    def _new_chat(self) -> None:
        self._show_welcome()
        self._set_status("Listo")


    def _load_daily_history(self) -> None:
        """Lee los archivos diarios de data/history y los lista en la barra lateral."""
        import json
        from datetime import datetime
        from pathlib import Path

        for w in self.recent_frame.winfo_children():
            w.destroy()

        hist_dir = Path("data/history")
        if not hist_dir.exists():
            return

        dias = ["Lunes", "Martes", "Mi?rcoles", "Jueves", "Viernes", "S?bado", "Domingo"]
        files = sorted(hist_dir.glob("*.json"), reverse=True)
        for fp in files[:14]:
            label = fp.stem
            try:
                dt = datetime.strptime(fp.stem[:10], "%Y-%m-%d")
                label = f"{dias[dt.weekday()]} {dt.strftime('%d/%m')}"
            except Exception:
                pass
            btn = ctk.CTkButton(
                self.recent_frame,
                text=f"  {label}",
                height=32,
                anchor="w",
                fg_color="transparent",
                hover_color="#1a1f2e",
                text_color="#d1d5db",
                font=ctk.CTkFont(family="Segoe UI", size=12),
                corner_radius=6,
                command=lambda path=fp, title=label: self._open_history_day(path, title),
            )
            btn.pack(fill="x", pady=2)

    def _open_history_day(self, filepath, title: str) -> None:
        """Muestra en el chat los mensajes guardados de un d?a espec?fico."""
        import json
        try:
            data = json.loads(filepath.read_text(encoding="utf-8"))
        except Exception as e:
            self._append_system(f"No se pudo leer el historial ({title}): {e}")
            return

        self._clear_chat_area()
        self.has_messages = True
        self._append_system(f"Historial del {title}")

        items = data if isinstance(data, list) else data.get("messages", [])
        for msg in items:
            if not isinstance(msg, dict):
                continue
            role = msg.get("role", "assistant")
            content = msg.get("content", "")
            if content:
                sender = "T?" if role == "user" else self.title_text
                self._append_message(sender, content)

    def _add_recent(self, text: str) -> None:
        short = (text[:24] + "...") if len(text) > 24 else text
        if short in self.recent_items:
            return
        self.recent_items.insert(0, short)
        item = ctk.CTkButton(
            self.recent_frame,
            text=short,
            height=30,
            anchor="w",
            fg_color="transparent",
            hover_color="#1a1f2e",
            text_color="#9ca3af",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            corner_radius=6,
            command=lambda t=text: self._send_quick_prompt(t),
        )
        item.pack(fill="x", pady=2)

    # ------------------------------------------------------------------
    # Botón adjuntar (se conectará completo en la Etapa 2)
    # ------------------------------------------------------------------
    def _on_attach_placeholder(self) -> None:
        paths = filedialog.askopenfilenames(
            title="Seleccionar archivos",
            filetypes=[
                ("Documentos y c?digo", "*.txt *.md *.py *.js *.html *.css *.json *.pdf *.docx"),
                ("Todos los archivos", "*.*"),
            ],
        )
        for path in paths:
            if path and path not in self.attached_files:
                self.attached_files.append(path)
        self._render_attachments()

    def _open_settings(self) -> None:
        win = ctk.CTkToplevel(self.root)
        win.title(f"Configuración de {self.title_text}")
        win.geometry("500x430")
        win.resizable(False, False)
        win.configure(fg_color="#0f121b")
        win.grab_set()

        ctk.CTkLabel(
            win,
            text="Apariencia",
            font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"),
            text_color="#f3f4f6",
        ).pack(anchor="w", padx=24, pady=(20, 12))

        ctk.CTkLabel(
            win,
            text="Tema de la aplicación",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color="#9ca3af",
        ).pack(anchor="w", padx=24, pady=(4, 6))

        theme_row = ctk.CTkFrame(win, fg_color="transparent")
        theme_row.pack(fill="x", padx=24, pady=(0, 16))

        ctk.CTkButton(
            theme_row,
            text="☾  Oscuro",
            height=48,
            corner_radius=10,
            fg_color="#1a2234",
            hover_color="#24304a",
            command=lambda: ctk.set_appearance_mode("dark"),
        ).pack(side="left", fill="x", expand=True, padx=(0, 8))

        ctk.CTkButton(
            theme_row,
            text="☀  Claro",
            height=48,
            corner_radius=10,
            fg_color="#e5e7eb",
            hover_color="#d1d5db",
            text_color="#111827",
            command=lambda: ctk.set_appearance_mode("light"),
        ).pack(side="right", fill="x", expand=True, padx=(8, 0))

        ctk.CTkLabel(
            win,
            text="Color de acento",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color="#9ca3af",
        ).pack(anchor="w", padx=24, pady=(4, 8))

        accent_row = ctk.CTkFrame(win, fg_color="transparent")
        accent_row.pack(anchor="w", padx=24)

        for name, (color, _hover) in ACCENT_PRESETS.items():
            ctk.CTkButton(
                accent_row,
                text="",
                width=36,
                height=36,
                corner_radius=18,
                fg_color=color,
                hover_color=color,
                command=lambda n=name: self._apply_accent(n),
            ).pack(side="left", padx=(0, 10))


        ctk.CTkLabel(
            win,
            text=f"Transparencia de la ventana ({int(self.alpha_value * 100)}%)",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color="#9ca3af",
        ).pack(anchor="w", padx=24, pady=(14, 4))

        alpha_lbl = ctk.CTkLabel(win, text="", font=ctk.CTkFont(size=1), text_color="#0f121b")
        alpha_lbl.pack()

        def _on_alpha(val: float) -> None:
            self.alpha_value = float(val)
            try:
                self.root.attributes("-alpha", self.alpha_value)
            except Exception:
                pass

        alpha_slider = ctk.CTkSlider(
            win,
            from_=0.55,
            to=1.0,
            number_of_steps=45,
            command=_on_alpha,
            progress_color=self.accent_color,
        )
        alpha_slider.set(self.alpha_value)
        alpha_slider.pack(fill="x", padx=24, pady=(0, 8))

        ctk.CTkButton(
            win,
            text="Listo",
            width=90,
            height=34,
            corner_radius=8,
            fg_color=self.accent_color,
            hover_color=self.accent_hover,
            command=win.destroy,
        ).pack(side="bottom", anchor="e", padx=24, pady=18)

    def _apply_accent(self, name: str) -> None:
        self.accent_name = name
        self.accent_color, self.accent_hover = ACCENT_PRESETS[name]
        self.logo_dot.configure(text_color=self.accent_color)
        self.new_chat_btn.configure(fg_color=self.accent_color, hover_color=self.accent_hover)
        self.send_btn.configure(fg_color=self.accent_color, hover_color=self.accent_hover)
        self.voice_switch.configure(progress_color=self.accent_color)

    # ------------------------------------------------------------------
    # Mensajes y bloques de código
    # ------------------------------------------------------------------
    def _on_voice_toggle(self) -> None:
        self.voice_enabled = bool(self.voice_var.get())

    def _set_status(self, text: str) -> None:
        self.root.after(0, lambda: self.status_lbl.configure(text=text))

    def _scroll_to_bottom(self) -> None:
        def _do_scroll() -> None:
            try:
                self.root.update_idletasks()
                canvas = self.chat_frame._parent_canvas
                bbox = canvas.bbox("all")
                if bbox:
                    canvas.configure(scrollregion=bbox)
                canvas.yview_moveto(1.0)
            except Exception:
                pass
        self.root.after(40, _do_scroll)

    def _append_system(self, text: str) -> None:
        def _write() -> None:
            if not self.has_messages:
                self._clear_chat_area()
                self.has_messages = True
            lbl = ctk.CTkLabel(
                self.chat_frame,
                text=text,
                font=ctk.CTkFont(family="Segoe UI", size=11, slant="italic"),
                text_color="#6b7280",
            )
            lbl.pack(anchor="center", pady=(4, 8))
            self._scroll_to_bottom()
        self.root.after(0, _write)


    def _save_code_to_file(self, code: str, lang: str) -> None:
        ext_map = {
            "python": ".py", "py": ".py",
            "html": ".html", "htm": ".html",
            "css": ".css",
            "javascript": ".js", "js": ".js",
            "json": ".json",
            "sql": ".sql",
            "md": ".md", "markdown": ".md",
            "txt": ".txt",
        }
        ext = ext_map.get(lang.lower().strip(), ".txt")
        path = filedialog.asksaveasfilename(
            title="Guardar fragmento de código",
            defaultextension=ext,
            initialfile=f"codigo{ext}",
            filetypes=[("Archivo", f"*{ext}"), ("Todos los archivos", "*.*")],
        )
        if path:
            try:
                Path(path).write_text(code, encoding="utf-8")
                self._append_system(f"Código guardado en: {path}")
            except Exception as e:
                self._append_system(f"Error al guardar archivo: {e}")

    def _copy_to_clipboard(self, code: str, btn: ctk.CTkButton) -> None:
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(code)
            self.root.update()
            btn.configure(text="Copiado ✓", fg_color="#16a34a")
            self.root.after(1600, lambda: btn.configure(text="Copiar", fg_color="#2a3142"))
        except Exception:
            pass

    def _append_message(self, sender: str, text: str) -> None:
        def _write() -> None:
            if not self.has_messages:
                self._clear_chat_area()
                self.has_messages = True

            is_user = sender.strip().lower() != self.title_text.strip().lower()

            row = ctk.CTkFrame(self.chat_frame, fg_color="transparent")
            row.pack(fill="x", pady=6, padx=8)

            bubble_color = self.accent_color if is_user else "#151926"
            border_color = self.accent_color if is_user else "#242b3d"
            anchor_side = "e" if is_user else "w"

            bubble = ctk.CTkFrame(
                row,
                fg_color=bubble_color,
                border_color=border_color,
                border_width=1,
                corner_radius=14,
            )
            bubble.pack(anchor=anchor_side, padx=(90, 6) if is_user else (6, 60))

            sender_lbl = ctk.CTkLabel(
                bubble,
                text=("T" + chr(250)) if is_user else self.title_text,
                font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
                text_color="#e0e7ff" if is_user else "#a78bfa",
            )
            sender_lbl.pack(anchor="w", padx=14, pady=(8, 2))

            pattern = r"```([a-zA-Z0-9_+-]*)\n?(.*?)```"
            parts = []
            last_idx = 0
            for m in re.finditer(pattern, text, flags=re.DOTALL):
                if m.start() > last_idx:
                    plain = text[last_idx:m.start()].strip()
                    if plain:
                        parts.append(("text", "", plain))
                lang = (m.group(1) or "código").strip()
                code = m.group(2).strip("\n")
                parts.append(("code", lang, code))
                last_idx = m.end()
            if last_idx < len(text):
                tail = text[last_idx:].strip()
                if tail:
                    parts.append(("text", "", tail))
            if not parts:
                parts.append(("text", "", text))

            for kind, lang, content in parts:
                if kind == "text":
                    lines = content.splitlines() or [""]
                    est_lines = sum(max(1, (len(l) // 72) + 1) for l in lines)
                    txt_box = ctk.CTkTextbox(
                        bubble,
                        font=ctk.CTkFont(family="Segoe UI", size=13),
                        fg_color=bubble_color,
                        text_color="#f9fafb",
                        border_width=0,
                        wrap="word",
                        width=540,
                        height=28,
                        activate_scrollbars=False,
                    )
                    txt_box.insert("1.0", content)
                    txt_box.configure(state="disabled")
                    txt_box.pack(anchor="w", padx=10, pady=(2, 6))
                    txt_box.update_idletasks()
                    try:
                        dl = txt_box._textbox.count("1.0", "end", "displaylines")
                        n_lines = dl[0] if isinstance(dl, (tuple, list)) and dl else int(dl or 1)
                        txt_box.configure(height=max(26, n_lines * 18 + 8))
                    except Exception:
                        pass
                else:
                    code_card = ctk.CTkFrame(
                        bubble,
                        fg_color="#0b0d14",
                        border_color="#2a3142",
                        border_width=1,
                        corner_radius=10,
                    )
                    code_card.pack(fill="x", padx=12, pady=(4, 12))

                    top = ctk.CTkFrame(code_card, fg_color="#121622", corner_radius=8, height=32)
                    top.pack(fill="x", padx=2, pady=2)

                    ctk.CTkLabel(
                        top,
                        text=lang,
                        font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
                        text_color="#9ca3af",
                    ).pack(side="left", padx=12, pady=4)

                    copy_btn = ctk.CTkButton(
                        top,
                        text="Copiar",
                        width=74,
                        height=24,
                        corner_radius=6,
                        fg_color="#2a3142",
                        hover_color="#3b4358",
                        font=ctk.CTkFont(family="Segoe UI", size=11),
                    )
                    copy_btn.configure(command=lambda c=content, b=copy_btn: self._copy_to_clipboard(c, b))
                    copy_btn.pack(side="right", padx=(2, 6), pady=4)

                    dl_btn = ctk.CTkButton(
                        top,
                        text="Descargar",
                        width=80,
                        height=24,
                        corner_radius=6,
                        fg_color="#1f2937",
                        hover_color="#374151",
                        font=ctk.CTkFont(family="Segoe UI", size=11),
                        command=lambda c=content, l=lang: self._save_code_to_file(c, l),
                    )
                    dl_btn.pack(side="right", padx=(6, 2), pady=4)

                    line_count = max(2, min(22, content.count("\n") + 1))
                    code_box = ctk.CTkTextbox(
                        code_card,
                        font=ctk.CTkFont(family="Consolas", size=12),
                        fg_color="#0b0d14",
                        text_color="#e5e7eb",
                        height=line_count * 19 + 14,
                        width=560,
                        wrap="none",
                        corner_radius=6,
                    )
                    code_box.insert("1.0", content)
                    code_box.configure(state="disabled")
                    code_box.pack(fill="x", padx=4, pady=(0, 4))

            self._scroll_to_bottom()

        self.root.after(0, _write)

    # ------------------------------------------------------------------
    # Métodos públicos compatibles con main.py
    # ------------------------------------------------------------------
    def confirm(self, message: str) -> bool:
        result = [False]
        done = threading.Event()

        def _ask() -> None:
            result[0] = messagebox.askyesno(self.title_text, message, parent=self.root)
            done.set()

        self.root.after(0, _ask)
        done.wait()
        return result[0]


    def _remove_attachment(self, path: str) -> None:
        if path in self.attached_files:
            self.attached_files.remove(path)
        self._render_attachments()


    def _enable_drag_and_drop(self) -> None:
        if DND_FILES is None:
            return
        try:
            self.root.drop_target_register(DND_FILES)
            self.root.dnd_bind("<<Drop>>", self._on_file_drop)
        except Exception:
            pass

    def _on_file_drop(self, event) -> None:
        raw = event.data or ""
        try:
            paths = list(self.root.tk.splitlist(raw))
        except Exception:
            paths = [raw.strip("{}")]
        for path in paths:
            clean = path.strip().strip("{}")
            if clean and clean not in self.attached_files:
                self.attached_files.append(clean)
        self._render_attachments()

    def _render_attachments(self) -> None:
        for w in self.attachments_bar.winfo_children():
            w.destroy()
        if not self.attached_files:
            self.attachments_bar.configure(height=0)
            return
        self.attachments_bar.configure(height=32)
        for path in self.attached_files:
            name = path.replace("\\", "/").split("/")[-1]
            chip = ctk.CTkFrame(
                self.attachments_bar,
                fg_color="#1f2536",
                border_color="#333d57",
                border_width=1,
                corner_radius=12,
            )
            chip.pack(side="left", padx=(0, 6), pady=(0, 4))
            ctk.CTkLabel(
                chip,
                text=f"  {name}",
                font=ctk.CTkFont(family="Segoe UI", size=11),
                text_color="#e5e7eb",
            ).pack(side="left", padx=(4, 2), pady=3)
            ctk.CTkButton(
                chip,
                text="?",
                width=22,
                height=20,
                corner_radius=10,
                fg_color="transparent",
                hover_color="#dc2626",
                text_color="#9ca3af",
                font=ctk.CTkFont(size=12, weight="bold"),
                command=lambda p=path: self._remove_attachment(p),
            ).pack(side="left", padx=(0, 4), pady=2)

    def send_message(self) -> None:
        text = self.entry.get().strip()
        if not text and not self.attached_files:
            return
        self.entry.delete(0, "end")

        files_to_send = list(self.attached_files)
        self.attached_files.clear()
        self._render_attachments()

        display_text = text or "Analiza los archivos adjuntos."
        if files_to_send:
            names = ", ".join(p.replace("\\", "/").split("/")[-1] for p in files_to_send)
            display_text = f"[Adjuntos: {names}]\n{display_text}"

        self._add_recent(text or "An?lisis de archivo")
        self._append_message("T?", display_text)
        self._set_status("Leyendo archivos..." if files_to_send else "Pensando...")

        def _worker() -> None:
            prompt = text or "Resume y analiza los archivos adjuntos."
            if files_to_send:
                from core.file_reader import read_document
                docs_blocks = []
                for fp in files_to_send:
                    fname = fp.replace("\\", "/").split("/")[-1]
                    content = read_document(fp)
                    docs_blocks.append(f"=== Archivo: {fname} ===\n{content}")
                prompt = (
                    "Analiza el siguiente contenido de los archivos adjuntos y responde a la petici?n del usuario.\n\n"
                    + "\n\n".join(docs_blocks)
                    + f"\n\nPetici?n del usuario: {prompt}"
                )
            try:
                reply = self.on_send(prompt) if self.on_send else ""
            except Exception as e:
                if self.logger:
                    self.logger.error("Error procesando mensaje: %s", e)
                reply = "Ocurri? un error al procesar la solicitud."
            self._append_message(self.title_text, reply)
            self._set_status("Listo")
            if self.voice_enabled and self.on_speak:
                try:
                    self.on_speak(reply)
                except Exception:
                    pass

        threading.Thread(target=_worker, daemon=True).start()

    def toggle_visibility(self) -> None:
        def _toggle() -> None:
            if self.root.state() == "withdrawn":
                self.root.deiconify()
                self.root.lift()
                self.root.focus_force()
            else:
                self.root.withdraw()
        self.root.after(0, _toggle)

    def toggle_recording(self) -> None:
        if not self.on_record_stop:
            self._append_system("El reconocimiento de voz no est? disponible.")
            return
        if self.is_recording:
            return
        self.is_recording = True
        self.mic_btn.configure(text="Escuchando...", state="disabled", fg_color="#2563eb", hover_color="#1d4ed8")
        self._set_status("Escuchando...")

        def _auto_listen_worker() -> None:
            try:
                text = self.on_record_stop()
                if text:
                    self.root.after(0, lambda: (self.entry.insert("end", text), self.send_message()))
            except Exception as exc:
                self.root.after(0, lambda: self._append_system(f"Error de voz: {exc}"))
            finally:
                def _reset_btn() -> None:
                    self.is_recording = False
                    self.mic_btn.configure(text="Hablar", state="normal", fg_color="#1e2433", hover_color="#2b3347")
                    self._set_status("Listo")
                self.root.after(0, _reset_btn)

        threading.Thread(target=_auto_listen_worker, daemon=True).start()


    def run(self) -> None:
        self.root.mainloop()
