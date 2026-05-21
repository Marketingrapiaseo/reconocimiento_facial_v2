# src/gui_app.py
"""
Interfaz gráfica para el sistema de reconocimiento facial de empleados.
Usa CustomTkinter con diseño glassmorphism y paleta #2e64b0 / #ffffff.
"""

import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox, ttk, filedialog
import cv2
import time
from datetime import datetime
import warnings
import re

from src.system_manager import FacialRecognitionSystem
from src.config import (
    WINDOW_TITLE,
    WINDOW_SIZE,
    THEME,
    RECOGNITION_THRESHOLD,
    CAMERA_INDEX,
    CAMERA_SCAN_FAIL_STREAK_LIMIT,
    CAMERA_SCAN_MAX_INDEX,
    CAMERA_WIDTH,
    CAMERA_HEIGHT,
    ACCESS_BLOCK_HOURS,
    ACCESS_MIN_REENTRY_SECONDS,
    UNKNOWN_LOG_INTERVAL,
    COLOR_SUCCESS,
    COLOR_DANGER,
    COLOR_WARNING,
    get_last_camera_index,
    set_last_camera_index,
    get_closing_time,
    set_closing_time,
)

warnings.filterwarnings(
    "ignore",
    category=FutureWarning,
    module="insightface.utils.transform",
)

# ─── Paleta glassmorphism ───────────────────────────────────────────────────
GLASS_BG        = "#0d1b35"   # fondo profundo azul noche
GLASS_CARD      = "#162547"   # tarjeta base
GLASS_ACCENT    = "#2e64b0"   # azul principal
GLASS_ACCENT2   = "#4a8fd4"   # azul claro para hover / bordes
GLASS_WHITE     = "#ffffff"
GLASS_WHITE_DIM = "#c8d8f0"   # blanco tenue para textos secundarios
GLASS_SUCCESS   = "#27ae60"
GLASS_DANGER    = "#e74c3c"
GLASS_WARNING   = "#f39c12"
GLASS_TEXT_MUT  = "#7fa8d4"   # texto muted


def _style_treeview():
    """Aplica estilos personalizados al Treeview nativo de tkinter."""
    style = ttk.Style()
    style.theme_use("clam")

    style.configure(
        "Glass.Treeview",
        background=GLASS_CARD,
        foreground=GLASS_WHITE,
        fieldbackground=GLASS_CARD,
        borderwidth=0,
        rowheight=32,
        font=("Segoe UI", 10),
    )
    style.configure(
        "Glass.Treeview.Heading",
        background=GLASS_ACCENT,
        foreground=GLASS_WHITE,
        relief="flat",
        font=("Segoe UI", 10, "bold"),
        borderwidth=0,
    )
    style.map(
        "Glass.Treeview",
        background=[("selected", GLASS_ACCENT)],
        foreground=[("selected", GLASS_WHITE)],
    )
    style.map(
        "Glass.Treeview.Heading",
        background=[("active", GLASS_ACCENT2)],
    )

    style.configure(
        "Glass.Vertical.TScrollbar",
        background=GLASS_ACCENT,
        troughcolor=GLASS_CARD,
        borderwidth=0,
        arrowcolor=GLASS_WHITE,
        relief="flat",
    )


class GlassCard(ctk.CTkFrame):
    """Tarjeta con apariencia glassmorphism."""
    def __init__(self, master, **kwargs):
        kwargs.setdefault("fg_color", GLASS_CARD)
        kwargs.setdefault("corner_radius", 16)
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("border_color", GLASS_ACCENT2)
        super().__init__(master, **kwargs)


class SectionTitle(ctk.CTkLabel):
    def __init__(self, master, text, **kwargs):
        kwargs.setdefault("font", ctk.CTkFont(family="Segoe UI", size=13, weight="bold"))
        kwargs.setdefault("text_color", GLASS_WHITE_DIM)
        kwargs.setdefault("text", text)
        super().__init__(master, **kwargs)


class PrimaryButton(ctk.CTkButton):
    def __init__(self, master, **kwargs):
        kwargs.setdefault("fg_color", GLASS_ACCENT)
        kwargs.setdefault("hover_color", GLASS_ACCENT2)
        kwargs.setdefault("text_color", GLASS_WHITE)
        kwargs.setdefault("corner_radius", 10)
        kwargs.setdefault("font", ctk.CTkFont(family="Segoe UI", size=12, weight="bold"))
        kwargs.setdefault("height", 38)
        super().__init__(master, **kwargs)


class DangerButton(ctk.CTkButton):
    def __init__(self, master, **kwargs):
        kwargs.setdefault("fg_color", GLASS_DANGER)
        kwargs.setdefault("hover_color", "#c0392b")
        kwargs.setdefault("text_color", GLASS_WHITE)
        kwargs.setdefault("corner_radius", 10)
        kwargs.setdefault("font", ctk.CTkFont(family="Segoe UI", size=12, weight="bold"))
        kwargs.setdefault("height", 38)
        super().__init__(master, **kwargs)


class GlassEntry(ctk.CTkEntry):
    def __init__(self, master, **kwargs):
        kwargs.setdefault("fg_color", "#1e3358")
        kwargs.setdefault("border_color", GLASS_ACCENT)
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("text_color", GLASS_WHITE)
        kwargs.setdefault("placeholder_text_color", GLASS_TEXT_MUT)
        kwargs.setdefault("corner_radius", 8)
        kwargs.setdefault("font", ctk.CTkFont(family="Segoe UI", size=12))
        kwargs.setdefault("height", 38)
        super().__init__(master, **kwargs)


# ═══════════════════════════════════════════════════════════════════════════════
class MainApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme(THEME)
        self.title(WINDOW_TITLE)
        self.geometry("1280x820")
        self.configure(fg_color=GLASS_BG)
        self.minsize(1100, 700)

        _style_treeview()

        self.system = FacialRecognitionSystem()
        self.db = self.system.db

        self.nombre_entry        = None
        self.apellido_entry      = None
        self.cargo_entry         = None
        self.edad_entry          = None
        self.employees_tree      = None
        self.log_text            = None
        self.access_status_label = None
        self.stats_label         = None
        self.camera_combo        = None

        self.access_status_after_id = None
        self.last_unknown_log_ts    = 0.0
        self.selected_camera_index  = get_last_camera_index(default=CAMERA_INDEX)
        self._camera_label_to_index = {}
        self.closing_time_var       = tk.StringVar(value=get_closing_time())

        self._build_ui()
        self.refresh_employees()
        self._refresh_access_stats()

    # ──────────────────────────────────────────────────────────────────────────
    # UI builder
    # ──────────────────────────────────────────────────────────────────────────
    def _build_ui(self):
        # 3 columnas: [sidebar | tabla central | panel de actividad]
        self.grid_columnconfigure(0, weight=0, minsize=260)
        self.grid_columnconfigure(1, weight=3)
        self.grid_columnconfigure(2, weight=0, minsize=280)
        self.grid_rowconfigure(0, weight=0, minsize=64)   # header
        self.grid_rowconfigure(1, weight=1)               # contenido
        self.grid_rowconfigure(2, weight=0, minsize=52)   # stats bar

        self._build_header()
        self._build_sidebar()
        self._build_main_panel()
        self._build_activity_panel()
        self._build_stats_bar()

        self._refresh_camera_combo()

    # ── Header ────────────────────────────────────────────────────────────────
    def _build_header(self):
        header = ctk.CTkFrame(self, fg_color=GLASS_CARD, corner_radius=0, height=64)
        header.grid(row=0, column=0, columnspan=3, sticky="ew")
        header.grid_propagate(False)
        header.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            header,
            text="  \U0001F512  FaceGuard Pro",
            font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
            text_color=GLASS_WHITE,
        ).grid(row=0, column=0, padx=20, sticky="w")

        ctk.CTkLabel(
            header,
            text="Sistema de Control de Acceso Facial",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=GLASS_TEXT_MUT,
        ).grid(row=0, column=1, padx=10, sticky="w")

        self.access_status_label = ctk.CTkLabel(
            header,
            text="\u25cf Sin eventos",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color=GLASS_TEXT_MUT,
        )
        self.access_status_label.grid(row=0, column=2, padx=20, sticky="e")

    # ── Sidebar ───────────────────────────────────────────────────────────────
    def _build_sidebar(self):
        sidebar = ctk.CTkFrame(self, fg_color="#111d33", corner_radius=0)
        sidebar.grid(row=1, column=0, rowspan=2, sticky="nsew")
        sidebar.grid_columnconfigure(0, weight=1)
        sidebar.grid_rowconfigure(10, weight=1)

        SectionTitle(sidebar, text="\u2795  NUEVO EMPLEADO").grid(
            row=0, column=0, padx=20, pady=(28, 8), sticky="w")

        ctk.CTkFrame(sidebar, height=1, fg_color=GLASS_ACCENT, corner_radius=0).grid(
            row=1, column=0, padx=20, sticky="ew")

        self.nombre_entry = GlassEntry(sidebar, placeholder_text="Nombre")
        self.nombre_entry.grid(row=2, column=0, padx=20, pady=(14, 6), sticky="ew")

        self.apellido_entry = GlassEntry(sidebar, placeholder_text="Apellido")
        self.apellido_entry.grid(row=3, column=0, padx=20, pady=6, sticky="ew")

        self.cargo_entry = GlassEntry(sidebar, placeholder_text="Cargo")
        self.cargo_entry.grid(row=4, column=0, padx=20, pady=6, sticky="ew")

        self.edad_entry = GlassEntry(sidebar, placeholder_text="Edad")
        self.edad_entry.grid(row=5, column=0, padx=20, pady=(6, 14), sticky="ew")

        PrimaryButton(
            sidebar,
            text="\U0001F4F8  Registrar y Entrenar",
            command=self.on_register_employee,
        ).grid(row=6, column=0, padx=20, pady=(0, 8), sticky="ew")

        ctk.CTkFrame(sidebar, height=1, fg_color=GLASS_ACCENT, corner_radius=0).grid(
            row=7, column=0, padx=20, pady=12, sticky="ew")

        SectionTitle(sidebar, text="\U0001F3A5  RECONOCIMIENTO").grid(
            row=8, column=0, padx=20, pady=(0, 8), sticky="w")

        ctk.CTkButton(
            sidebar,
            text="\u25b6  Iniciar en Vivo",
            fg_color="transparent",
            hover_color=GLASS_ACCENT,
            text_color=GLASS_ACCENT2,
            border_color=GLASS_ACCENT2,
            border_width=1,
            corner_radius=10,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            height=38,
            command=self.on_live_recognition,
        ).grid(row=9, column=0, padx=20, pady=(0, 12), sticky="ew")

        ctk.CTkFrame(sidebar, height=1, fg_color=GLASS_ACCENT, corner_radius=0).grid(
            row=10, column=0, padx=20, pady=(4, 12), sticky="ew")

        SectionTitle(sidebar, text="\U0001F4F7  CAMARA").grid(
            row=11, column=0, padx=20, pady=(0, 6), sticky="w")

        self.camera_combo = ctk.CTkComboBox(
            sidebar,
            values=[],
            fg_color="#1e3358",
            border_color=GLASS_ACCENT,
            border_width=1,
            button_color=GLASS_ACCENT,
            button_hover_color=GLASS_ACCENT2,
            text_color=GLASS_WHITE,
            dropdown_fg_color=GLASS_CARD,
            dropdown_text_color=GLASS_WHITE,
            dropdown_hover_color=GLASS_ACCENT,
            corner_radius=8,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            command=self._on_camera_selected,
        )
        self.camera_combo.grid(row=12, column=0, padx=20, pady=(0, 8), sticky="ew")

        ctk.CTkButton(
            sidebar,
            text="\U0001F50D  Detectar Camaras",
            fg_color="transparent",
            hover_color="#1e3358",
            text_color=GLASS_TEXT_MUT,
            border_color="#2e4a72",
            border_width=1,
            corner_radius=8,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            height=32,
            command=self._refresh_camera_combo,
        ).grid(row=13, column=0, padx=20, pady=(0, 20), sticky="ew")

    # ── Panel central ─────────────────────────────────────────────────────────
    def _build_main_panel(self):
        main = GlassCard(self, fg_color=GLASS_CARD, corner_radius=12)
        main.grid(row=1, column=1, sticky="nsew", padx=10, pady=10)
        main.grid_rowconfigure(1, weight=1)
        main.grid_columnconfigure(0, weight=1)

        header_row = ctk.CTkFrame(main, fg_color="transparent")
        header_row.grid(row=0, column=0, columnspan=2, sticky="ew", padx=18, pady=(18, 6))
        header_row.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            header_row,
            text="\U0001F465  Panel de Gestion",
            font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"),
            text_color=GLASS_WHITE,
        ).grid(row=0, column=0, sticky="w")

        actions = ctk.CTkFrame(header_row, fg_color="transparent")
        actions.grid(row=0, column=1, sticky="e")

        PrimaryButton(actions, text="\u21bb  Actualizar", width=110,
                      command=self.refresh_employees).grid(row=0, column=0, padx=(0, 6))

        for col, (text, cmd) in enumerate([
            ("\U0001F4CB  Ver Accesos",   self.on_show_access_logs),
            ("\U0001F501  Re-entrenar",   self.on_retrain_employee),
        ], start=1):
            ctk.CTkButton(
                actions, text=text, width=120,
                fg_color="#1a3a6b", hover_color=GLASS_ACCENT,
                text_color=GLASS_WHITE, corner_radius=10,
                font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
                height=38, command=cmd,
            ).grid(row=0, column=col, padx=(0, 6))

        DangerButton(actions, text="\U0001F5D1  Eliminar", width=100,
                     command=self.on_delete_employee).grid(row=0, column=3)

        ctk.CTkFrame(main, height=1, fg_color=GLASS_ACCENT, corner_radius=0).grid(
            row=0, column=0, columnspan=2, sticky="ew", padx=18, pady=(56, 0))

        tree_frame = ctk.CTkFrame(main, fg_color="transparent")
        tree_frame.grid(row=1, column=0, sticky="nsew", padx=18, pady=(8, 18))
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)

        cols = ("id", "nombre", "apellido", "cargo", "edad", "activo", "fotos")
        self.employees_tree = ttk.Treeview(
            tree_frame, columns=cols, show="headings", style="Glass.Treeview")

        col_cfg = {
            "id":       ("ID",        60,  "center"),
            "nombre":   ("Nombre",   140,  "w"),
            "apellido": ("Apellido", 140,  "w"),
            "cargo":    ("Cargo",    140,  "center"),
            "edad":     ("Edad",      70,  "center"),
            "activo":   ("Activo",    70,  "center"),
            "fotos":    ("Fotos",     70,  "center"),
        }
        for col, (heading, width, anchor) in col_cfg.items():
            self.employees_tree.heading(col, text=heading)
            self.employees_tree.column(col, width=width, anchor=anchor,
                                       minwidth=50, stretch=(col == "cargo"))

        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical",
                                  command=self.employees_tree.yview,
                                  style="Glass.Vertical.TScrollbar")
        self.employees_tree.configure(yscrollcommand=scrollbar.set)
        self.employees_tree.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

    # ── Panel de actividad ────────────────────────────────────────────────────
    def _build_activity_panel(self):
        panel = GlassCard(self, fg_color="#0f1e38", corner_radius=12)
        panel.grid(row=1, column=2, sticky="nsew", padx=(0, 10), pady=10)
        panel.grid_rowconfigure(1, weight=1)
        panel.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            panel,
            text="\U0001F4E1  Actividad Reciente",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color=GLASS_WHITE,
        ).grid(row=0, column=0, sticky="w", padx=18, pady=(18, 8))

        ctk.CTkFrame(panel, height=1, fg_color=GLASS_ACCENT, corner_radius=0).grid(
            row=0, column=0, sticky="ew", padx=18, pady=(46, 0))

        self.log_text = ctk.CTkTextbox(
            panel,
            fg_color="transparent",
            text_color=GLASS_WHITE_DIM,
            font=ctk.CTkFont(family="Consolas", size=11),
            corner_radius=0,
            border_width=0,
            scrollbar_button_color=GLASS_ACCENT,
            scrollbar_button_hover_color=GLASS_ACCENT2,
            wrap="word",
        )
        self.log_text.grid(row=1, column=0, sticky="nsew", padx=10, pady=(4, 10))
        self.log_text.configure(state="disabled")

    # ── Barra de estadísticas ─────────────────────────────────────────────────
    def _build_stats_bar(self):
        bar = ctk.CTkFrame(self, fg_color=GLASS_CARD, corner_radius=0, height=52)
        bar.grid(row=2, column=1, columnspan=2, sticky="ew",
                 padx=(10, 10), pady=(0, 10))
        bar.grid_propagate(False)
        bar.grid_columnconfigure(0, weight=1)

        self.stats_label = ctk.CTkLabel(
            bar,
            text="Cargando estadisticas...",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=GLASS_TEXT_MUT,
        )
        self.stats_label.grid(row=0, column=0, padx=20, sticky="w")

    # ──────────────────────────────────────────────────────────────────────────
    # Cámaras
    # ──────────────────────────────────────────────────────────────────────────
    def _on_save_closing_time(self):
        value = self.closing_time_var.get().strip()
        if not re.match(r"^\d{2}:\d{2}$", value):
            messagebox.showerror("Hora invalida",
                "Ingresa la hora en formato HH:MM, por ejemplo 18:30.")
            return
        try:
            hh, mm = map(int, value.split(":"))
            if not (0 <= hh <= 23 and 0 <= mm <= 59):
                raise ValueError
        except ValueError:
            messagebox.showerror("Hora invalida",
                "La hora debe estar entre 00:00 y 23:59.")
            return
        set_closing_time(value)
        messagebox.showinfo("Hora de cierre guardada",
            f"La hora de cierre ha sido establecida en {value}.")

    def _format_camera_label(self, index, width, height):
        size = f"{width}x{height}" if width and height else "Resolucion desconocida"
        return f"{index} - {size}"

    def _enumerate_cameras(self, max_index=CAMERA_SCAN_MAX_INDEX,
                           fail_streak_limit=CAMERA_SCAN_FAIL_STREAK_LIMIT):
        cameras = []
        consecutive_failures = 0
        for idx in range(max_index):
            cap = cv2.VideoCapture(idx)
            if not cap.isOpened():
                cap.release()
                consecutive_failures += 1
                if cameras and consecutive_failures >= fail_streak_limit:
                    break
                continue
            consecutive_failures = 0
            width  = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
            height = cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
            cap.release()
            if width > 0 and height > 0:
                cameras.append((idx, int(width), int(height)))
        return cameras

    def _refresh_camera_combo(self):
        cameras = self._enumerate_cameras()
        if not cameras:
            cameras = [(self.selected_camera_index, None, None)]
        self._camera_label_to_index = {}
        values = []
        for idx, w, h in cameras:
            label = self._format_camera_label(idx, w, h)
            self._camera_label_to_index[label] = idx
            values.append(label)
        self.camera_combo.configure(values=values)
        selected_label = next(
            (l for l, i in self._camera_label_to_index.items()
             if i == self.selected_camera_index),
            values[0],
        )
        self.selected_camera_index = self._camera_label_to_index.get(
            selected_label, self.selected_camera_index)
        self.camera_combo.set(selected_label)
        set_last_camera_index(self.selected_camera_index)

    def _on_camera_selected(self, choice):
        if not choice:
            return
        idx = self._camera_label_to_index.get(choice)
        if idx is None:
            try:
                idx = int(choice.split("-", 1)[0].strip())
            except (ValueError, AttributeError):
                return
        self.selected_camera_index = idx
        set_last_camera_index(idx)

    # ──────────────────────────────────────────────────────────────────────────
    # Log, estadísticas y cartel de acceso
    # ──────────────────────────────────────────────────────────────────────────
    def _append_log(self, text: str):
        self.log_text.configure(state="normal")
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert("end", f"[{ts}]  {text}\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _refresh_access_stats(self):
        try:
            stats = self.db.get_statistics()
        except Exception as e:
            self.stats_label.configure(text=f"Error obteniendo estadisticas: {e}")
            return
        total_emp    = stats.get("total_empleados",     0)
        accesos_hoy  = stats.get("accesos_hoy",          0)
        permitidos   = stats.get("accesos_permitidos",   0)
        denegados    = stats.get("accesos_denegados",    0)
        desconocidos = stats.get("accesos_desconocidos", 0)
        text = (
            f"\U0001F464  Empleados activos: {total_emp}    "
            f"\U0001F4C5  Accesos hoy: {accesos_hoy}    "
            f"\u2705  Permitidos: {permitidos}    "
            f"\u274C  Denegados: {denegados}    "
            f"\u2753  Desconocidos: {desconocidos}"
        )
        self.stats_label.configure(text=text)

    def _show_access_status(self, status: str, emp_data=None):
        if self.access_status_after_id is not None:
            try:
                self.after_cancel(self.access_status_after_id)
            except Exception:
                pass
            self.access_status_after_id = None

        nombre = (f"{emp_data['nombre']} {emp_data['apellido']}"
                  if emp_data else "")

        if status in ("permitido", "entrada", "salida"):
            prefix = {"entrada": "\u25cf ENTRADA",
                      "salida":  "\u25cf SALIDA"}.get(status, "\u25cf ACCESO PERMITIDO")
            text  = f"{prefix}  {nombre}".strip()
            color = COLOR_SUCCESS
        elif status == "denegado":
            text  = f"\u25cf ACCESO DENEGADO  {nombre}".strip()
            color = COLOR_DANGER
        elif status == "desconocido":
            text  = "\u25cf DESCONOCIDO"
            color = COLOR_WARNING
        else:
            text  = status
            color = GLASS_WHITE

        self.access_status_label.configure(text=text, text_color=color)
        self.access_status_after_id = self.after(
            5000,
            lambda: self.access_status_label.configure(
                text="\u25cf Sin eventos", text_color=GLASS_TEXT_MUT),
        )

    # ──────────────────────────────────────────────────────────────────────────
    # Lógica de empleados
    # ──────────────────────────────────────────────────────────────────────────
    def refresh_employees(self):
        for item in self.employees_tree.get_children():
            self.employees_tree.delete(item)
        employees = self.db.get_all_employees(active_only=False)
        for emp in employees:
            self.employees_tree.insert(
                "", "end",
                values=(
                    emp["id"],
                    emp["nombre"],
                    emp["apellido"],
                    emp["cargo"],
                    emp["edad"],
                    "Si" if emp["activo"] else "No",
                    emp.get("num_fotos", 0),
                ),
            )
        self._append_log(f"\u2713 Empleados cargados: {len(employees)}")

    def _get_selected_employee_id(self):
        sel = self.employees_tree.selection()
        if not sel:
            messagebox.showwarning("Atencion",
                "Selecciona un empleado en la tabla.")
            return None
        return int(self.employees_tree.item(sel[0], "values")[0])

    def on_register_employee(self):
        nombre   = self.nombre_entry.get().strip()
        apellido = self.apellido_entry.get().strip()
        cargo    = self.cargo_entry.get().strip()
        edad_str = self.edad_entry.get().strip()

        if not all([nombre, apellido, cargo, edad_str]):
            messagebox.showerror("Error", "Todos los campos son obligatorios.")
            return
        try:
            edad = int(edad_str)
        except ValueError:
            messagebox.showerror("Error", "La edad debe ser un numero entero.")
            return

        self._append_log(f"\u25b6 Registrando y entrenando a {nombre} {apellido}...")
        success = self.system.register_and_train_employee(
            nombre=nombre, apellido=apellido, cargo=cargo, edad=edad,
            num_photos=None, camera_index=self.selected_camera_index,
        )
        if success:
            messagebox.showinfo("Exito",
                "Empleado registrado y entrenado correctamente.")
            self._append_log(
                f"\u2713 Empleado {nombre} {apellido} listo para reconocimiento.")
            self.refresh_employees()
            self._refresh_access_stats()
            for entry in (self.nombre_entry, self.apellido_entry,
                          self.cargo_entry, self.edad_entry):
                entry.delete(0, "end")
        else:
            messagebox.showerror("Error", "Hubo un problema en el proceso.")
            self._append_log("\u2717 Error al registrar/entrenar empleado.")

    def on_retrain_employee(self):
        emp_id = self._get_selected_employee_id()
        if emp_id is None:
            return
        self._append_log(f"\u25b6 Re-entrenando empleado ID {emp_id}...")
        success = self.system.retrain_employee(
            emp_id, camera_index=self.selected_camera_index)
        if success:
            messagebox.showinfo("Exito", "Empleado re-entrenado correctamente.")
            self._append_log(
                f"\u2713 Re-entrenamiento completado para ID {emp_id}.")
        else:
            messagebox.showerror("Error", "No se pudo re-entrenar el empleado.")
            self._append_log(f"\u2717 Error al re-entrenar empleado ID {emp_id}.")

    def on_delete_employee(self):
        emp_id = self._get_selected_employee_id()
        if emp_id is None:
            return
        if not messagebox.askyesno("Confirmar eliminacion",
                f"Eliminar por completo al empleado ID {emp_id}?"):
            return
        self._append_log(f"\u25b6 Eliminando empleado ID {emp_id}...")
        success = self.system.delete_employee_gui(emp_id)
        if success:
            messagebox.showinfo("Exito", "Empleado eliminado.")
            self._append_log(f"\u2713 Empleado ID {emp_id} eliminado.")
            self.refresh_employees()
            self._refresh_access_stats()
        else:
            messagebox.showerror("Error", "No se pudo eliminar el empleado.")
            self._append_log(f"\u2717 Error al eliminar empleado ID {emp_id}.")

    # ──────────────────────────────────────────────────────────────────────────
    # Ventana de accesos
    # ──────────────────────────────────────────────────────────────────────────
    def on_show_access_logs(self):
        logs = self.db.get_recent_access_logs(limit=200)

        win = ctk.CTkToplevel(self)
        win.title("Registros de Acceso")
        win.geometry("960x560")
        win.configure(fg_color=GLASS_BG)
        win.grab_set()
        win.grid_columnconfigure(0, weight=1)
        win.grid_rowconfigure(1, weight=1)

        # Filtros
        filter_card = GlassCard(win)
        filter_card.grid(row=0, column=0, sticky="ew", padx=14, pady=(14, 6))
        filter_card.grid_columnconfigure((1, 3), weight=1)

        def flbl(text):
            return ctk.CTkLabel(filter_card, text=text,
                                font=ctk.CTkFont(family="Segoe UI", size=11),
                                text_color=GLASS_TEXT_MUT)

        flbl("Nombre / Apellido:").grid(row=0, column=0, padx=(14, 4), pady=10, sticky="e")
        name_entry = GlassEntry(filter_card, placeholder_text="Buscar...",
                                width=160, height=32)
        name_entry.grid(row=0, column=1, padx=(0, 14), pady=10, sticky="w")

        flbl("Tipo acceso:").grid(row=0, column=2, padx=(14, 4), pady=10, sticky="e")
        tipo_combo = ctk.CTkComboBox(
            filter_card,
            values=["Todos", "entrada", "salida", "desconocido"],
            width=140,
            fg_color="#1e3358",
            border_color=GLASS_ACCENT,
            button_color=GLASS_ACCENT,
            button_hover_color=GLASS_ACCENT2,
            text_color=GLASS_WHITE,
            dropdown_fg_color=GLASS_CARD,
            dropdown_text_color=GLASS_WHITE,
            dropdown_hover_color=GLASS_ACCENT,
            corner_radius=8,
            font=ctk.CTkFont(family="Segoe UI", size=11),
        )
        tipo_combo.set("Todos")
        tipo_combo.grid(row=0, column=3, padx=(0, 14), pady=10, sticky="w")

        flbl("Desde (YYYY-MM-DD):").grid(row=1, column=0, padx=(14, 4), pady=10, sticky="e")
        desde_entry = GlassEntry(filter_card, placeholder_text="2025-01-01",
                                 width=160, height=32)
        desde_entry.grid(row=1, column=1, padx=(0, 14), pady=10, sticky="w")

        flbl("Hasta (YYYY-MM-DD):").grid(row=1, column=2, padx=(14, 4), pady=10, sticky="e")
        hasta_entry = GlassEntry(filter_card, placeholder_text="2025-12-31",
                                 width=160, height=32)
        hasta_entry.grid(row=1, column=3, padx=(0, 14), pady=10, sticky="w")

        flbl("Hora de cierre (HH:MM):").grid(row=2, column=0,
                                             padx=(14, 4), pady=10, sticky="e")
        GlassEntry(filter_card, width=80, height=32,
                   textvariable=self.closing_time_var).grid(
            row=2, column=1, padx=(0, 6), pady=10, sticky="w")
        PrimaryButton(filter_card, text="Guardar hora", width=110, height=32,
                      command=self._on_save_closing_time).grid(
            row=2, column=2, padx=6, pady=10, sticky="w")

        # Botones de acción
        btn_row = ctk.CTkFrame(win, fg_color="transparent")
        btn_row.grid(row=0, column=0, sticky="se", padx=14, pady=6)

        def apply_filters():
            nombre_filtro = name_entry.get().strip().lower()
            tipo_filtro   = tipo_combo.get()
            desde = desde_entry.get().strip() or None
            hasta = hasta_entry.get().strip() or None
            if desde and len(desde) != 10:
                messagebox.showerror("Error",
                    "La fecha 'Desde' debe tener formato YYYY-MM-DD.")
                return
            if hasta and len(hasta) != 10:
                messagebox.showerror("Error",
                    "La fecha 'Hasta' debe tener formato YYYY-MM-DD.")
                return
            base_logs = self.db.get_access_logs(employee_id=None,
                                                start_date=desde, end_date=hasta)
            filtered = []
            for log in base_logs:
                nom = ((log.get("nombre") or "") + " " +
                       (log.get("apellido") or "")).strip().lower()
                if nombre_filtro and nombre_filtro not in nom:
                    continue
                if (tipo_filtro != "Todos" and
                        log.get("tipo_acceso") != tipo_filtro):
                    continue
                filtered.append(log)
            reload_tree(filtered)

        def export_csv():
            rows = [tree.item(i, "values") for i in tree.get_children()]
            if not rows:
                messagebox.showinfo("Exportar CSV",
                    "No hay registros para exportar.")
                return
            file_path = filedialog.asksaveasfilename(
                defaultextension=".csv",
                filetypes=[("CSV", "*.csv"), ("Todos los archivos", "*.*")],
                title="Guardar registros como CSV",
            )
            if not file_path:
                return
            import csv
            with open(file_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f, delimiter=";")
                writer.writerow(["fecha_hora", "empleado",
                                 "tipo_acceso", "confianza"])
                for row in rows:
                    writer.writerow(row)
            messagebox.showinfo("Exportar CSV",
                f"Registros exportados a:\n{file_path}")

        PrimaryButton(btn_row, text="\U0001F50D  Aplicar Filtros", width=140,
                      command=apply_filters).grid(row=0, column=0, padx=6, pady=6)
        ctk.CTkButton(
            btn_row, text="\U0001F4E5  Exportar CSV", width=130,
            fg_color="#1a3a6b", hover_color=GLASS_ACCENT,
            text_color=GLASS_WHITE, corner_radius=10,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            height=38, command=export_csv,
        ).grid(row=0, column=1, padx=6, pady=6)

        # Tabla
        table_frame = GlassCard(win)
        table_frame.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))
        table_frame.grid_rowconfigure(0, weight=1)
        table_frame.grid_columnconfigure(0, weight=1)

        cols = ("fecha_hora", "empleado", "resultado", "confianza")
        tree = ttk.Treeview(table_frame, columns=cols, show="headings",
                            style="Glass.Treeview")
        tree.heading("fecha_hora", text="Fecha y Hora")
        tree.heading("empleado",   text="Empleado")
        tree.heading("resultado",  text="Resultado")
        tree.heading("confianza",  text="Confianza")
        tree.column("fecha_hora", width=190, anchor="center")
        tree.column("empleado",   width=280, anchor="w")
        tree.column("resultado",  width=120, anchor="center")
        tree.column("confianza",  width=110, anchor="center")

        sb = ttk.Scrollbar(table_frame, orient="vertical",
                           command=tree.yview,
                           style="Glass.Vertical.TScrollbar")
        tree.configure(yscrollcommand=sb.set)
        tree.grid(row=0, column=0, sticky="nsew", padx=(10, 0), pady=10)
        sb.grid(row=0, column=1, sticky="ns", pady=10, padx=(0, 6))

        def reload_tree(data_logs):
            for item in tree.get_children():
                tree.delete(item)
            for log in data_logs:
                empleado = (
                    f"{log['nombre']} {log['apellido']}"
                    if log.get("nombre") and log.get("apellido")
                    else "Desconocido"
                )
                conf_val = log.get("confianza")
                conf_txt = ""
                if conf_val is not None:
                    try:
                        conf_txt = f"{float(conf_val):.2%}"
                    except (TypeError, ValueError):
                        conf_txt = str(conf_val)
                tree.insert("", "end",
                            values=(log["fecha_hora"], empleado,
                                    log["tipo_acceso"], conf_txt))

        reload_tree(logs)

    # ──────────────────────────────────────────────────────────────────────────
    # Lógica de decisión de acceso
    # ──────────────────────────────────────────────────────────────────────────
    def _decide_access(self, emp_id: int, emp_data: dict, confidence: float):
        now  = datetime.now()
        last = self.db.get_last_access_for_employee(emp_id)

        if not last:
            next_event = "entrada"
        else:
            last_dt = None
            last_ts = last.get("fecha_hora")
            if isinstance(last_ts, datetime):
                last_dt = last_ts
            elif isinstance(last_ts, str):
                for fmt in (None, "%Y-%m-%d %H:%M:%S"):
                    try:
                        last_dt = (datetime.fromisoformat(last_ts)
                                   if fmt is None
                                   else datetime.strptime(last_ts, fmt))
                        break
                    except Exception:
                        continue

            if last_dt is None:
                next_event = "entrada"
            elif last_dt.date() < now.date():
                next_event = "entrada"
            else:
                delta_sec = (now - last_dt).total_seconds()
                if delta_sec < ACCESS_MIN_REENTRY_SECONDS:
                    self._append_log(
                        f"i Reconocido nuevamente (anti-rebote): "
                        f"{emp_data['nombre']} {emp_data['apellido']} "
                        f"(conf: {confidence:.2%})")
                    return
                next_event = ("entrada"
                              if last.get("tipo_acceso", "entrada") == "salida"
                              else "salida")

        self.db.log_access(emp_id, next_event, confidence)

        icon = "\u2713 ENTRADA" if next_event == "entrada" else "\u2713 SALIDA"
        self._append_log(
            f"{icon} registrada: "
            f"{emp_data['nombre']} {emp_data['apellido']} "
            f"(conf: {confidence:.2%})")
        self._show_access_status(next_event, emp_data)
        self._refresh_access_stats()

    # ──────────────────────────────────────────────────────────────────────────
    # Reconocimiento en vivo
    # ──────────────────────────────────────────────────────────────────────────
    def on_live_recognition(self):
        self._refresh_camera_combo()
        self._append_log(
            f"\u25b6 Iniciando reconocimiento en vivo "
            f"(camara {self.selected_camera_index})...")
        cap = cv2.VideoCapture(self.selected_camera_index)
        if not cap.isOpened():
            messagebox.showerror(
                "Error",
                "No se puede abrir la camara seleccionada. "
                "Verifica la conexion o el indice elegido.")
            self._append_log("\u2717 No se pudo abrir la camara.")
            return

        cap.set(cv2.CAP_PROP_FRAME_WIDTH,  CAMERA_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)

        recognition_counter = {}

        while True:
            ret, frame = cap.read()
            if not ret:
                self._append_log("\u2717 Error al leer frame de la camara.")
                break

            annotated_frame, results = \
                self.system.recognizer.recognize_faces_in_frame(frame)

            unknown_detected = False
            for result in results:
                emp_id   = result.get("employee_id")
                emp_data = result.get("employee_data")
                conf     = result.get("confidence", 0.0)
                if emp_data and conf >= RECOGNITION_THRESHOLD:
                    count = recognition_counter.get(emp_id, 0) + 1
                    recognition_counter[emp_id] = count
                    if count == 5:
                        self._decide_access(emp_id, emp_data, conf)
                else:
                    if emp_id in recognition_counter:
                        recognition_counter[emp_id] = 0
                    unknown_detected = True

            if unknown_detected and results:
                now_ts = time.time()
                if now_ts - self.last_unknown_log_ts > UNKNOWN_LOG_INTERVAL:
                    self.db.log_access(None, "desconocido", 0.0)
                    self._append_log("\u26a0 Rostro desconocido detectado.")
                    self._show_access_status("desconocido", None)
                    self.last_unknown_log_ts = now_ts

            cv2.imshow(
                "Reconocimiento en vivo - Presiona 'q' para salir",
                annotated_frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

        cap.release()
        cv2.destroyAllWindows()
        self._append_log("\u23f9 Reconocimiento en vivo detenido.")
        self._refresh_access_stats()


if __name__ == "__main__":
    app = MainApp()
    app.mainloop()
