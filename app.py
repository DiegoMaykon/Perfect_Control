import csv
import ctypes
import hashlib
import math
import os
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


APP_NAME = "PerfectControl"
COMPANY_NAME = "PerfectLisa Pintura Eletrostatica"
APP_VERSION = "1.0.0"
RECOVERY_PASSWORD = "gabrielli"
WINDOW_WIDTH = 1360
WINDOW_HEIGHT = 768
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
    ASSET_DIR = Path(getattr(sys, "_MEIPASS", BASE_DIR))
else:
    BASE_DIR = Path(__file__).resolve().parent
    ASSET_DIR = BASE_DIR
DATA_DIR = BASE_DIR / "data"
BACKUP_DIR = BASE_DIR / "backups"
DB_PATH = DATA_DIR / "perfectcontrol.db"
SPLASH_IMAGE = ASSET_DIR / "splash.png"
ICON_IMAGE = ASSET_DIR / "icone.ico"

PAYMENT_METHODS = ["Pix", "Credito", "Debito", "Boleto", "Dinheiro", "Cheque", "Duplicata"]
FIELD_DEFS = [
    ("date", "Data"),
    ("value", "Valor"),
    ("color", "Cor"),
    ("quantity", "Quantidade"),
    ("weight", "Peso"),
    ("cubic_meter", "Metro cubico"),
    ("kwh", "kWh"),
    ("provider", "Nome do prestador"),
    ("description", "Descricao"),
]
OPTIONAL_EXPENSE_FIELDS = ["color", "quantity", "weight", "cubic_meter", "kwh", "provider", "description"]

COLORS = {
    "bg": "#08111f",
    "panel": "#101b2d",
    "sidebar": "#050914",
    "sidebar_hover": "#17243a",
    "panel2": "#121f33",
    "card": "#16263d",
    "card_alt": "#1a2c46",
    "auth_panel": "#0d1828",
    "auth_panel_alt": "#132238",
    "line": "#2b3b55",
    "text": "#f7f9fc",
    "input_bg": "#f8fafc",
    "input_text": "#0f172a",
    "muted": "#b6c2d6",
    "purple": "#9b5cf6",
    "purple2": "#6d3cc6",
    "blue": "#38a3ff",
    "green": "#42d982",
    "orange": "#f7b731",
    "red": "#ff5c5c",
}


def br_money(value):
    try:
        number = float(value or 0)
    except ValueError:
        number = 0
    text = f"{number:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {text}"


def today():
    return datetime.now().strftime("%d/%m/%Y")


def month_now():
    return datetime.now().strftime("%m")


def year_now():
    return datetime.now().strftime("%Y")


def date_to_iso(date_text):
    date_text = (date_text or "").strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(date_text, fmt).strftime("%Y-%m-%d")
        except ValueError:
            pass
    return datetime.now().strftime("%Y-%m-%d")


def iso_to_br(date_text):
    if not date_text:
        return ""
    try:
        return datetime.strptime(date_text, "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return date_text


def parse_money(text):
    text = str(text or "0").replace("R$", "").strip().replace(".", "").replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return 0.0


def parse_optional_number(text):
    if text is None or str(text).strip() == "":
        return None
    return parse_money(text)


def expense_total(row):
    quantity = row["quantity"] if "quantity" in row.keys() else None
    multiplier = 1 if quantity is None else quantity
    return (row["value"] or 0) * multiplier


def expense_total_sql(alias="e"):
    return f"({alias}.value * CASE WHEN {alias}.quantity IS NULL THEN 1 ELSE {alias}.quantity END)"


def hash_password(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def safe_filename(text):
    allowed = []
    for char in str(text or "").strip():
        if char.isalnum():
            allowed.append(char)
        elif char in (" ", "-", "_"):
            allowed.append("_")
    cleaned = "".join(allowed).strip("_")
    while "__" in cleaned:
        cleaned = cleaned.replace("__", "_")
    return cleaned or "relatorio"


class Database:
    def __init__(self):
        DATA_DIR.mkdir(exist_ok=True)
        BACKUP_DIR.mkdir(exist_ok=True)
        self.conn = sqlite3.connect(DB_PATH)
        self.conn.row_factory = sqlite3.Row
        self.init_schema()

    def init_schema(self):
        cur = self.conn.cursor()
        cur.executescript(
            """
            PRAGMA foreign_keys = ON;
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                fields TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS clients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE
            );
            CREATE TABLE IF NOT EXISTS employees (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                pix TEXT
            );
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                value REAL DEFAULT 0,
                payment TEXT,
                color TEXT,
                quantity REAL,
                weight REAL,
                cubic_meter REAL,
                kwh REAL,
                provider TEXT,
                description TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY(category_id) REFERENCES categories(id)
            );
            CREATE TABLE IF NOT EXISTS entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                value REAL DEFAULT 0,
                payment TEXT,
                description TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY(client_id) REFERENCES clients(id)
            );
            CREATE TABLE IF NOT EXISTS vales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                employee_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                value REAL DEFAULT 0,
                movement TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(employee_id) REFERENCES employees(id)
            );
            """
        )
        self.ensure_column("expenses", "quantity", "REAL")
        self.conn.commit()

    def ensure_column(self, table, column, definition):
        columns = [row["name"] for row in self.conn.execute(f"PRAGMA table_info({table})").fetchall()]
        if column not in columns:
            self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

    def get_setting(self, key, default=""):
        row = self.conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key, value):
        self.conn.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, str(value)),
        )
        self.conn.commit()

    def rows(self, sql, params=()):
        return self.conn.execute(sql, params).fetchall()

    def row(self, sql, params=()):
        return self.conn.execute(sql, params).fetchone()

    def execute(self, sql, params=()):
        cur = self.conn.execute(sql, params)
        self.conn.commit()
        return cur


class SimplePdf:
    PAGE_WIDTH = 595
    PAGE_HEIGHT = 842
    MARGIN = 42

    @staticmethod
    def _escape(text):
        return str(text).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    @staticmethod
    def _wrap(text, limit):
        text = str(text or "").strip()
        if not text:
            return [""]
        words = text.split()
        lines = []
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if len(candidate) <= limit:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = word[:limit]
        if current:
            lines.append(current)
        return lines

    @staticmethod
    def _text(x, y, text, size=10, font="F1", color=(0.08, 0.10, 0.15)):
        r, g, b = color
        return f"{r} {g} {b} rg\nBT\n/{font} {size} Tf\n{x} {y} Td\n({SimplePdf._escape(text)}) Tj\nET"

    @staticmethod
    def _rect(x, y, w, h, color):
        r, g, b = color
        return f"{r} {g} {b} rg\n{x} {y} {w} {h} re\nf"

    @staticmethod
    def export(path, title, lines, subtitle=""):
        safe_lines = lines or ["Sem registros."]
        wrapped_rows = []
        for line in safe_lines:
            parts = [part.strip() for part in str(line).split(" | ")]
            row = []
            for part in parts:
                row.extend(SimplePdf._wrap(part, 94))
            wrapped_rows.append(row)

        pages = []
        page = []
        used = 0
        for row in wrapped_rows:
            row_height = 18 + (len(row) - 1) * 11
            if page and used + row_height > 610:
                pages.append(page)
                page = []
                used = 0
            page.append(row)
            used += row_height
        if page:
            pages.append(page)

        objects = []

        def add(obj):
            objects.append(obj)
            return len(objects)

        font_id = add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
        bold_id = add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
        page_ids = []
        total_pages = len(pages)
        issued_at = datetime.now().strftime("%d/%m/%Y %H:%M")
        for page_number, page in enumerate(pages, start=1):
            content = []
            content.append(SimplePdf._rect(0, 0, SimplePdf.PAGE_WIDTH, SimplePdf.PAGE_HEIGHT, (0.97, 0.98, 1.0)))
            content.append(SimplePdf._rect(0, 774, SimplePdf.PAGE_WIDTH, 68, (0.03, 0.07, 0.13)))
            content.append(SimplePdf._rect(0, 770, SimplePdf.PAGE_WIDTH, 4, (0.55, 0.29, 0.90)))
            content.append(SimplePdf._text(42, 807, APP_NAME, 19, "F2", (1, 1, 1)))
            content.append(SimplePdf._text(42, 789, COMPANY_NAME, 9, "F1", (0.77, 0.82, 0.90)))
            content.append(SimplePdf._text(420, 807, "Relatório", 10, "F2", (1, 1, 1)))
            content.append(SimplePdf._text(420, 790, f"Emitido em {issued_at}", 8, "F1", (0.77, 0.82, 0.90)))
            content.append(SimplePdf._text(42, 733, title, 17, "F2", (0.08, 0.10, 0.15)))
            description = subtitle or "Registros exportados pelo PerfectControl"
            content.append(SimplePdf._text(42, 715, description[:110], 9, "F1", (0.40, 0.45, 0.54)))
            content.append(SimplePdf._rect(42, 684, 511, 24, (0.07, 0.11, 0.18)))
            content.append(SimplePdf._text(56, 692, "Dados do relatório", 9, "F2", (1, 1, 1)))

            y = 659
            for idx, row in enumerate(page):
                row_height = 18 + (len(row) - 1) * 11
                fill = (1, 1, 1) if idx % 2 == 0 else (0.93, 0.95, 0.99)
                content.append(SimplePdf._rect(42, y - row_height + 10, 511, row_height + 8, fill))
                content.append(SimplePdf._rect(42, y - row_height + 10, 2, row_height + 8, (0.55, 0.29, 0.90)))
                text_y = y
                for piece in row:
                    content.append(SimplePdf._text(56, text_y, piece[:118], 8.5, "F1", (0.10, 0.13, 0.20)))
                    text_y -= 11
                y -= row_height + 8

            content.append(SimplePdf._rect(42, 54, 511, 1, (0.83, 0.86, 0.91)))
            content.append(SimplePdf._text(42, 35, f"{APP_NAME} - Versão {APP_VERSION}", 8, "F1", (0.42, 0.47, 0.55)))
            content.append(SimplePdf._text(470, 35, f"Página {page_number} de {total_pages}", 8, "F1", (0.42, 0.47, 0.55)))
            stream = "\n".join(content)
            content_id = add(f"<< /Length {len(stream.encode('cp1252', errors='replace'))} >>\nstream\n{stream}\nendstream")
            page_id = add(
                f"<< /Type /Page /Parent 0 0 R /MediaBox [0 0 595 842] "
                f"/Resources << /Font << /F1 {font_id} 0 R /F2 {bold_id} 0 R >> >> /Contents {content_id} 0 R >>"
            )
            page_ids.append(page_id)

        pages_id = len(objects) + 1
        for page_id in page_ids:
            objects[page_id - 1] = objects[page_id - 1].replace("/Parent 0 0 R", f"/Parent {pages_id} 0 R")
        kids = " ".join(f"{pid} 0 R" for pid in page_ids)
        add(f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>")
        catalog_id = add(f"<< /Type /Catalog /Pages {pages_id} 0 R >>")

        output = ["%PDF-1.4\n"]
        offsets = [0]
        for idx, obj in enumerate(objects, start=1):
            offsets.append(sum(len(part.encode("cp1252", errors="replace")) for part in output))
            output.append(f"{idx} 0 obj\n{obj}\nendobj\n")
        xref_offset = sum(len(part.encode("cp1252", errors="replace")) for part in output)
        output.append(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n")
        for offset in offsets[1:]:
            output.append(f"{offset:010d} 00000 n \n")
        output.append(f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\nstartxref\n{xref_offset}\n%%EOF")
        Path(path).write_bytes("".join(output).encode("cp1252", errors="replace"))


class Dialogs:
    @staticmethod
    def info(title, text):
        messagebox.showinfo(title, text)

    @staticmethod
    def error(title, text):
        messagebox.showerror(title, text)

    @staticmethod
    def confirm(text):
        return messagebox.askyesno("Confirmar", text)


class ScrollFrame(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, bg=COLORS["bg"], highlightthickness=0)
        self.scroll = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas)
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scroll.pack(side="right", fill="y")


class PerfectControlApp:
    def __init__(self):
        self.db = Database()
        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.configure(bg=COLORS["bg"])
        self.apply_app_icon()
        self.current_view = None
        self.expense_field_vars = {}
        self.expense_inputs = {}
        self.selected_ids = {}
        self.setup_style()
        self.show_splash()
        self.root.after(3000, self.start_auth)

    def apply_app_icon(self):
        if not ICON_IMAGE.exists():
            return
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"{APP_NAME}.{APP_VERSION}")
        except (AttributeError, OSError):
            pass
        try:
            self.root.iconbitmap(default=str(ICON_IMAGE))
        except tk.TclError:
            pass

    def center_window(self, width=WINDOW_WIDTH, height=WINDOW_HEIGHT):
        self.root.update_idletasks()
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = max(0, (screen_width - width) // 2)
        y = max(0, (screen_height - height) // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def open_fullscreen(self):
        self.root.update_idletasks()
        try:
            self.root.attributes("-fullscreen", True)
        except tk.TclError:
            self.root.state("zoomed")

    def setup_style(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(".", background=COLORS["bg"], foreground=COLORS["text"], fieldbackground=COLORS["panel2"], font=("Segoe UI", 10))
        style.configure("TFrame", background=COLORS["bg"])
        style.configure("Panel.TFrame", background=COLORS["panel"])
        style.configure("Card.TFrame", background=COLORS["panel2"], relief="flat")
        style.configure("TLabel", background=COLORS["bg"], foreground=COLORS["text"], font=("Segoe UI", 10))
        style.configure("Muted.TLabel", background=COLORS["bg"], foreground=COLORS["muted"])
        style.configure("Title.TLabel", background=COLORS["bg"], foreground=COLORS["text"], font=("Segoe UI", 20, "bold"))
        style.configure("Card.TLabel", background=COLORS["card"], foreground=COLORS["text"])
        style.configure("TButton", background=COLORS["card"], foreground=COLORS["text"], borderwidth=0, padding=(14, 10), font=("Segoe UI", 10, "bold"))
        style.map("TButton", background=[("active", COLORS["sidebar_hover"])], foreground=[("active", "white")])
        style.configure("Primary.TButton", background=COLORS["purple"], foreground="white")
        style.map("Primary.TButton", background=[("active", COLORS["purple2"])], foreground=[("active", "white")])
        style.configure("Danger.TButton", background=COLORS["red"], foreground="white")
        style.configure("Success.TButton", background=COLORS["green"], foreground="#07111f")
        style.configure("TEntry", fieldbackground=COLORS["input_bg"], foreground=COLORS["input_text"], insertcolor=COLORS["input_text"], padding=(8, 6), borderwidth=0)
        style.map("TEntry", fieldbackground=[("readonly", COLORS["input_bg"]), ("disabled", "#e5e7eb")])
        style.configure("TCombobox", fieldbackground=COLORS["input_bg"], background=COLORS["input_bg"], foreground=COLORS["input_text"], arrowcolor=COLORS["purple"], padding=(8, 6), borderwidth=0)
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", COLORS["input_bg"]), ("disabled", "#e5e7eb")],
            foreground=[("readonly", COLORS["input_text"])],
        )
        style.configure("Treeview", background=COLORS["panel"], fieldbackground=COLORS["panel"], foreground=COLORS["text"], rowheight=31, borderwidth=0, font=("Segoe UI", 10))
        style.map("Treeview", background=[("selected", COLORS["purple"])], foreground=[("selected", "white")])
        style.configure("Treeview.Heading", background=COLORS["card_alt"], foreground=COLORS["text"], font=("Segoe UI", 10, "bold"), padding=(8, 8))
        style.configure("TNotebook", background=COLORS["bg"], borderwidth=0)
        style.configure("TNotebook.Tab", background=COLORS["panel2"], foreground=COLORS["muted"], padding=(20, 10), font=("Segoe UI", 10, "bold"))
        style.map("TNotebook.Tab", background=[("selected", COLORS["purple"])], foreground=[("selected", "white")])

    def show_splash(self):
        self.splash = self.root
        self.splash.overrideredirect(True)
        self.splash.attributes("-topmost", True)
        self.splash.configure(bg=COLORS["bg"])
        self.splash_image = None
        if SPLASH_IMAGE.exists():
            try:
                original = tk.PhotoImage(file=SPLASH_IMAGE)
                factor = max(1, math.ceil(max(original.width() / 900, original.height() / 560)))
                self.splash_image = original.subsample(factor, factor)
            except tk.TclError:
                self.splash_image = None

        if self.splash_image:
            w = self.splash_image.width()
            h = self.splash_image.height() + 46
        else:
            w, h = 560, 320

        x = (self.root.winfo_screenwidth() - w) // 2
        y = (self.root.winfo_screenheight() - h) // 2
        self.splash.geometry(f"{w}x{h}+{x}+{y}")

        if self.splash_image:
            tk.Label(self.splash, image=self.splash_image, bg=COLORS["bg"], borderwidth=0).pack(fill="both", expand=True)
            tk.Label(
                self.splash,
                text="Carregando o Software...",
                bg=COLORS["bg"],
                fg=COLORS["muted"],
                font=("Segoe UI", 11, "bold"),
            ).pack(pady=(0, 16))
        else:
            tk.Label(self.splash, text="P", fg=COLORS["purple"], bg=COLORS["bg"], font=("Segoe UI", 58, "bold")).pack(pady=(45, 0))
            tk.Label(self.splash, text=APP_NAME, fg=COLORS["text"], bg=COLORS["bg"], font=("Segoe UI", 28, "bold")).pack()
            tk.Label(self.splash, text=COMPANY_NAME, fg=COLORS["muted"], bg=COLORS["bg"], font=("Segoe UI", 11)).pack(pady=(5, 25))
            tk.Label(
                self.splash,
                text="Loading... Carregando o Software...",
                bg=COLORS["bg"],
                fg=COLORS["muted"],
                font=("Segoe UI", 11, "bold"),
            ).pack()
        self.splash.deiconify()
        self.splash.update_idletasks()
        self.splash.lift()
        self.splash.focus_force()

    def start_auth(self):
        self.root.attributes("-topmost", False)
        self.root.overrideredirect(False)
        self.root.minsize(WINDOW_WIDTH, WINDOW_HEIGHT)
        self.open_fullscreen()
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        if not self.db.get_setting("password_hash"):
            self.show_create_password(first=True)
        else:
            self.show_login()

    def clear_root(self):
        for child in self.root.winfo_children():
            child.destroy()

    def show_auth_background(self):
        self.auth_background_image = None
        if SPLASH_IMAGE.exists():
            try:
                self.auth_background_image = tk.PhotoImage(file=SPLASH_IMAGE)
            except tk.TclError:
                self.auth_background_image = None
        if self.auth_background_image:
            bg = tk.Label(self.root, image=self.auth_background_image, bg=COLORS["bg"], borderwidth=0)
            bg.place(relx=0.5, rely=0.5, anchor="center")

    def centered_panel(self, title):
        self.clear_root()
        self.show_auth_background()
        panel = tk.Frame(
            self.root,
            bg=COLORS["auth_panel"],
            highlightbackground=COLORS["purple"],
            highlightcolor=COLORS["purple"],
            highlightthickness=1,
        )
        panel.place(relx=0.5, rely=0.5, anchor="center", width=480)
        tk.Frame(panel, bg=COLORS["purple"], height=4).pack(fill="x")
        frame = tk.Frame(panel, bg=COLORS["auth_panel"], padx=38, pady=34)
        frame.pack(fill="both", expand=True)
        tk.Label(frame, text=APP_NAME, bg=COLORS["auth_panel"], fg=COLORS["text"], font=("Segoe UI", 24, "bold")).pack(anchor="w")
        tk.Label(frame, text=COMPANY_NAME, bg=COLORS["auth_panel"], fg=COLORS["muted"], font=("Segoe UI", 10)).pack(anchor="w", pady=(2, 20))
        tk.Label(frame, text=title, bg=COLORS["auth_panel"], fg=COLORS["text"], font=("Segoe UI", 16, "bold")).pack(anchor="w", pady=(0, 16))
        return frame

    def show_create_password(self, first=False):
        frame = self.centered_panel("Criar senha" if first else "Nova senha")
        tk.Label(frame, text="Digite uma senha numerica com no minimo 4 digitos.", bg=COLORS["auth_panel"], fg=COLORS["muted"], font=("Segoe UI", 10)).pack(anchor="w")
        password = ttk.Entry(frame, show="*")
        password.pack(fill="x", pady=(8, 12), ipady=3)
        tk.Label(frame, text="Confirme a senha", bg=COLORS["auth_panel"], fg=COLORS["muted"], font=("Segoe UI", 10)).pack(anchor="w")
        confirm = ttk.Entry(frame, show="*")
        confirm.pack(fill="x", pady=(8, 18), ipady=3)
        confirm.insert(0, "")

        def save():
            pwd = password.get().strip()
            if not pwd.isdigit() or len(pwd) < 4:
                Dialogs.error("Aviso", "A senha deve ser numerica e ter no minimo 4 digitos.")
                return
            if pwd != confirm.get().strip():
                Dialogs.error("Aviso", "As senhas nao conferem.")
                return
            self.db.set_setting("password_hash", hash_password(pwd))
            Dialogs.info("Sucesso", "Senha cadastrada com sucesso")
            self.show_login()

        ttk.Button(frame, text="Salvar senha", style="Primary.TButton", command=save).pack(fill="x", ipady=3)

    def show_login(self):
        frame = self.centered_panel("Acessar sistema")
        attempts = {"count": 0}
        tk.Label(frame, text="Senha de acesso", bg=COLORS["auth_panel"], fg=COLORS["muted"], font=("Segoe UI", 10)).pack(anchor="w")
        password = ttk.Entry(frame, show="*")
        password.pack(fill="x", pady=(8, 18), ipady=3)
        password.focus()

        def login():
            if hash_password(password.get().strip()) == self.db.get_setting("password_hash"):
                self.build_main()
                return
            attempts["count"] += 1
            if attempts["count"] >= 3:
                Dialogs.error("Senha incorreta", "Tres tentativas incorretas. Redefina a senha.")
                self.show_recovery()
            else:
                Dialogs.error("Senha incorreta", "Senha incorreta.")
                password.delete(0, "end")

        password.bind("<Return>", lambda _e: login())
        ttk.Button(frame, text="Entrar", style="Primary.TButton", command=login).pack(fill="x", ipady=3)

    def show_recovery(self):
        frame = self.centered_panel("Recuperar senha")
        tk.Label(frame, text="Informe a senha de recuperacao.", bg=COLORS["auth_panel"], fg=COLORS["muted"], font=("Segoe UI", 10)).pack(anchor="w")
        recovery = ttk.Entry(frame, show="*")
        recovery.pack(fill="x", pady=(8, 18), ipady=3)

        def check():
            if recovery.get().strip() == RECOVERY_PASSWORD:
                self.show_create_password(first=False)
            else:
                Dialogs.error("Aviso", "Senha de recuperacao incorreta.")

        ttk.Button(frame, text="Continuar", style="Primary.TButton", command=check).pack(fill="x", ipady=3)

    def build_main(self):
        self.clear_root()
        self.root.deiconify()
        self.root.minsize(WINDOW_WIDTH, WINDOW_HEIGHT)
        self.open_fullscreen()
        self.root.lift()
        self.root.focus_force()
        self.sidebar = tk.Frame(self.root, bg=COLORS["sidebar"], width=245)
        self.sidebar.pack(side="left", fill="y")
        self.topbar = tk.Frame(self.root, bg=COLORS["bg"], height=64)
        self.topbar.pack(side="top", fill="x")
        self.content = tk.Frame(self.root, bg=COLORS["bg"])
        self.content.pack(side="left", fill="both", expand=True)
        self.build_sidebar()
        self.show_dashboard()

    def build_sidebar(self):
        for child in self.sidebar.winfo_children():
            child.destroy()
        tk.Label(self.sidebar, text="PerfectControl", bg=COLORS["sidebar"], fg=COLORS["text"], font=("Segoe UI", 19, "bold")).pack(pady=(26, 6))
        tk.Label(self.sidebar, text="Controle financeiro", bg=COLORS["sidebar"], fg=COLORS["muted"], font=("Segoe UI", 9)).pack(pady=(0, 20))
        menu = [
            ("Dashboard", self.show_dashboard),
            ("Cadastrar Categorias", self.show_categories),
            ("Cadastrar Clientes", self.show_clients),
            ("Lançar Entradas", self.show_entries),
            ("Lançar Gastos", self.show_expenses),
            ("Relatórios", self.show_reports),
            ("Funcionários", self.show_employees),
            ("Backup", self.show_backup),
            ("Configuracões", self.show_settings),
            ("Sobre", self.show_about),
        ]
        for label, cmd in menu:
            button = tk.Button(
                self.sidebar,
                text=label,
                command=cmd,
                bg=COLORS["sidebar"],
                fg=COLORS["text"],
                activebackground=COLORS["sidebar_hover"],
                activeforeground="white",
                relief="flat",
                anchor="w",
                padx=26,
                pady=13,
                font=("Segoe UI", 11, "bold"),
                cursor="hand2",
            )
            button.bind("<Enter>", lambda _e, b=button: b.config(bg=COLORS["sidebar_hover"], fg="white", padx=32))
            button.bind("<Leave>", lambda _e, b=button: b.config(bg=COLORS["sidebar"], fg=COLORS["text"], padx=26))
            button.pack(fill="x", padx=12, pady=2)
        tk.Frame(self.sidebar, bg=COLORS["line"], height=1).pack(fill="x", pady=20)
        exit_button = tk.Button(self.sidebar, text="Sair", command=self.root.destroy, bg=COLORS["sidebar"], fg=COLORS["red"], activebackground=COLORS["red"], activeforeground="white", relief="flat", anchor="w", padx=26, pady=13, font=("Segoe UI", 11, "bold"), cursor="hand2")
        exit_button.bind("<Enter>", lambda _e: exit_button.config(bg=COLORS["red"], fg="white", padx=32))
        exit_button.bind("<Leave>", lambda _e: exit_button.config(bg=COLORS["sidebar"], fg=COLORS["red"], padx=26))
        exit_button.pack(fill="x", padx=12)
        tk.Label(self.sidebar, text=f"{COMPANY_NAME}\nVersao {APP_VERSION}", bg=COLORS["sidebar"], fg=COLORS["muted"], justify="left", font=("Segoe UI", 9)).pack(side="bottom", anchor="w", padx=24, pady=28)

    def set_title(self, title):
        for child in self.topbar.winfo_children():
            child.destroy()
        tk.Label(self.topbar, text=title, bg=COLORS["bg"], fg=COLORS["text"], font=("Segoe UI", 21, "bold")).pack(side="left", padx=24)
        last = self.db.get_setting("last_backup", "Nenhum backup")
        tk.Label(self.topbar, text=f"Backup: {last}", bg=COLORS["card"], fg=COLORS["text"], padx=16, pady=9, font=("Segoe UI", 9, "bold")).pack(side="right", padx=(8, 20), pady=12)
        ttk.Button(self.topbar, text="Recuperar Backup", style="Primary.TButton", command=self.restore_backup).pack(side="right", pady=12)

    def clear_content(self, title):
        self.set_title(title)
        for child in self.content.winfo_children():
            child.destroy()

    def card(self, parent, title, value, subtitle, color):
        frame = tk.Frame(parent, bg=COLORS["card"], highlightbackground=COLORS["line"], highlightthickness=1)
        tk.Frame(frame, bg=color, height=3).pack(fill="x")
        tk.Label(frame, text=title, bg=COLORS["card"], fg=COLORS["muted"], font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=18, pady=(14, 4))
        tk.Label(frame, text=value, bg=COLORS["card"], fg=color, font=("Segoe UI", 22, "bold")).pack(anchor="w", padx=18)
        tk.Label(frame, text=subtitle, bg=COLORS["card"], fg=COLORS["text"], font=("Segoe UI", 9)).pack(anchor="w", padx=18, pady=(2, 15))
        return frame

    def show_dashboard(self):
        self.clear_content("Dashboard")
        tk.Label(
            self.content,
            text=f"Versao {APP_VERSION}",
            bg=COLORS["bg"],
            fg=COLORS["muted"],
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="e", padx=24, pady=(10, 0))
        month, year = month_now(), year_now()
        expense_month = self.sum_expenses(month=month, year=year)
        expense_year = self.sum_expenses(year=year)
        entry_month = self.sum_entries(month=month, year=year)
        employees = self.db.row("SELECT COUNT(*) AS n FROM employees")["n"]
        clients = self.db.row("SELECT COUNT(*) AS n FROM clients")["n"]
        cards = tk.Frame(self.content, bg=COLORS["bg"])
        cards.pack(fill="x", padx=20, pady=(16, 10))
        data = [
            ("Gastos do mês", br_money(expense_month), f"{month}/{year}", COLORS["purple"]),
            ("Gastos do Ano", br_money(expense_year), year, COLORS["green"]),
            ("Recebimentos do mês", br_money(entry_month), f"{month}/{year}", COLORS["blue"]),
            ("Clientes", str(clients), "Cadastrados", COLORS["blue"]),
            ("Funcionários", str(employees), "Cadastrados", COLORS["orange"]),
        ]
        for i, item in enumerate(data):
            cards.columnconfigure(i, weight=1)
            self.card(cards, *item).grid(row=0, column=i, sticky="ew", padx=6)

        middle = tk.Frame(self.content, bg=COLORS["bg"])
        middle.pack(fill="both", expand=True, padx=20, pady=8)
        left = tk.Frame(middle, bg=COLORS["card"], highlightbackground=COLORS["line"], highlightthickness=1)
        right = tk.Frame(middle, bg=COLORS["card"], highlightbackground=COLORS["line"], highlightthickness=1)
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))
        right.pack(side="left", fill="both", expand=True, padx=(8, 0))
        tk.Frame(left, bg=COLORS["purple"], height=3).pack(fill="x")
        tk.Frame(right, bg=COLORS["blue"], height=3).pack(fill="x")
        tk.Label(left, text="Gastos Totais por Categoria", bg=COLORS["card"], fg=COLORS["text"], font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=18, pady=14)
        self.draw_category_chart(left, month, year)
        tk.Label(right, text="Recebimentos por Cliente (Ano)", bg=COLORS["card"], fg=COLORS["text"], font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=18, pady=14)
        self.draw_client_chart(right, year)

        bottom = tk.Frame(self.content, bg=COLORS["card"], highlightbackground=COLORS["line"], highlightthickness=1)
        bottom.pack(fill="both", expand=True, padx=20, pady=(8, 20))
        tk.Frame(bottom, bg=COLORS["green"], height=3).pack(fill="x")
        tk.Label(bottom, text="Últimos Lançamentos", bg=COLORS["card"], fg=COLORS["text"], font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=18, pady=12)
        tree = self.tree(
            bottom,
            ("tipo", "nome", "data", "quantity", "provider", "value", "payment", "description"),
            ("Tipo", "Categoria/Cliente", "Data", "QT", "Prestador", "Valor", "Forma", "Descricao"),
        )
        tree.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        for row in self.db.rows(
            f"""
            SELECT 'Gasto' AS tipo, c.name AS name, e.date, e.quantity, e.provider, e.payment,
                   COALESCE(e.description, '') AS description, {expense_total_sql("e")} AS value, e.created_at
            FROM expenses e JOIN categories c ON c.id = e.category_id
            UNION ALL
            SELECT 'Entrada' AS tipo, cl.name AS name, en.date, NULL AS quantity, '' AS provider, en.payment,
                   COALESCE(en.description, '') AS description, en.value, en.created_at
            FROM entries en JOIN clients cl ON cl.id = en.client_id
            ORDER BY created_at DESC LIMIT 8
            """
        ):
            quantity = "" if row["quantity"] is None else f"{row['quantity']:g}"
            tree.insert(
                "",
                "end",
                values=(
                    row["tipo"],
                    row["name"],
                    iso_to_br(row["date"]),
                    quantity,
                    row["provider"] or "",
                    br_money(row["value"]),
                    row["payment"] or "",
                    row["description"] or "",
                ),
            )

    def draw_category_chart(self, parent, month, year):
        rows = self.db.rows(
            f"""
            SELECT c.name, SUM({expense_total_sql("e")}) AS total FROM expenses e
            JOIN categories c ON c.id = e.category_id
            WHERE strftime('%m', e.date) = ? AND strftime('%Y', e.date) = ?
            GROUP BY c.id ORDER BY total DESC
            """,
            (month, year),
        )
        self.draw_pie(parent, [(r["name"], r["total"] or 0) for r in rows])

    def draw_client_chart(self, parent, year):
        rows = self.db.rows(
            """
            SELECT c.name, SUM(e.value) AS total FROM entries e
            JOIN clients c ON c.id = e.client_id
            WHERE strftime('%Y', e.date) = ?
            GROUP BY c.id ORDER BY total DESC LIMIT 6
            """,
            (year,),
        )
        self.draw_bars(parent, [(r["name"], r["total"] or 0) for r in rows])

    def draw_pie(self, parent, data):
        canvas = tk.Canvas(parent, height=280, bg=COLORS["card"], highlightthickness=0)
        canvas.pack(fill="x", padx=18, pady=10)
        total = sum(v for _, v in data)
        if total <= 0:
            canvas.create_oval(78, 42, 238, 202, outline=COLORS["line"], width=18)
            canvas.create_text(158, 122, text="Sem dados", fill=COLORS["muted"], font=("Segoe UI", 12, "bold"))
            canvas.create_text(350, 122, text="Sem dados para exibir", fill=COLORS["muted"], font=("Segoe UI", 12))
            return
        palette = [COLORS["purple"], COLORS["blue"], COLORS["green"], COLORS["orange"], COLORS["red"], "#14b8a6"]
        start = 90
        x1, y1, x2, y2 = 58, 28, 258, 228
        for i, (name, value) in enumerate(data[:5]):
            extent = value / total * 360
            percent = value / total * 100
            color = palette[i % len(palette)]
            canvas.create_arc(x1, y1, x2, y2, start=start, extent=extent, fill=color, outline=COLORS["card"], width=2)
            y = 48 + i * 40
            canvas.create_oval(300, y, 314, y + 14, fill=color, outline="")
            canvas.create_text(324, y + 2, text=name[:22], fill=COLORS["text"], anchor="nw", font=("Segoe UI", 10, "bold"))
            canvas.create_text(324, y + 20, text=f"{br_money(value)} - {percent:.1f}%", fill=COLORS["muted"], anchor="nw", font=("Segoe UI", 9))
            start += extent
        canvas.create_oval(102, 72, 214, 184, fill=COLORS["card"], outline=COLORS["card"])
        canvas.create_text(158, 112, text="Total", fill=COLORS["muted"], font=("Segoe UI", 10, "bold"))
        canvas.create_text(158, 132, text=br_money(total), fill=COLORS["text"], font=("Segoe UI", 14, "bold"))
        canvas.create_text(158, 152, text="no mes", fill=COLORS["muted"], font=("Segoe UI", 9))

    def draw_bars(self, parent, data):
        canvas = tk.Canvas(parent, height=260, bg=COLORS["card"], highlightthickness=0)
        canvas.pack(fill="x", padx=18, pady=10)
        if not data:
            canvas.create_text(300, 120, text="Sem dados para exibir", fill=COLORS["muted"], font=("Segoe UI", 12))
            return
        max_value = max(v for _, v in data) or 1
        total = sum(v for _, v in data) or 1
        width = 70
        gap = 28
        x = 45
        for name, value in data:
            h = int((value / max_value) * 150)
            percent = value / total * 100
            canvas.create_rectangle(x, 190 - h, x + width, 190, fill=COLORS["purple"], outline="")
            canvas.create_text(x + width / 2, 205, text=name[:12], fill=COLORS["text"], font=("Segoe UI", 9))
            canvas.create_text(x + width / 2, 180 - h, text=f"{percent:.1f}%", fill=COLORS["text"], font=("Segoe UI", 9))
            x += width + gap

    def tree(self, parent, columns, headings):
        tree = ttk.Treeview(parent, columns=columns, show="headings")
        for col, heading in zip(columns, headings):
            tree.heading(col, text=heading)
            tree.column(col, width=130, anchor="w")
        return tree

    def form_row(self, parent, label, widget):
        ttk.Label(parent, text=label).pack(anchor="w", pady=(8, 2))
        widget.pack(fill="x")

    def attach_autocomplete(self, combo, values_func):
        def refresh_values(event=None):
            if event and event.keysym in ("Up", "Down", "Left", "Right", "Return", "Escape", "Tab"):
                return
            values = values_func()
            text = combo.get().strip().casefold()
            if text:
                values = [value for value in values if value.casefold().startswith(text)]
            combo["values"] = values
            if text and values:
                try:
                    combo.tk.call("ttk::combobox::Post", combo)
                except tk.TclError:
                    combo.event_generate("<Down>")

        combo.bind("<KeyRelease>", refresh_values)
        combo.bind("<FocusIn>", lambda _e: combo.configure(values=values_func()))
        combo.bind("<Button-1>", lambda _e: combo.configure(values=values_func()))

    def show_categories(self):
        self.clear_content("Categorias")
        wrap = tk.Frame(self.content, bg=COLORS["bg"])
        wrap.pack(fill="both", expand=True, padx=20, pady=20)
        form = tk.Frame(wrap, bg=COLORS["panel2"], padx=18, pady=18)
        form.pack(side="left", fill="y", padx=(0, 12))
        table = tk.Frame(wrap, bg=COLORS["panel2"], padx=18, pady=18)
        table.pack(side="left", fill="both", expand=True)
        name = ttk.Entry(form, width=34)
        self.form_row(form, "Nome da categoria", name)
        checks = {}
        ttk.Label(form, text="Campos usados na tela de gastos").pack(anchor="w", pady=(14, 4))
        for key, label in FIELD_DEFS:
            var = tk.IntVar(value=1 if key in ("date", "value", "description") else 0)
            checks[key] = var
            tk.Checkbutton(form, text=label, variable=var, bg=COLORS["panel2"], fg=COLORS["text"], selectcolor=COLORS["panel"], activebackground=COLORS["panel2"]).pack(anchor="w")
        selected = {"id": None}

        tree = self.tree(table, ("id", "name", "fields"), ("ID", "Categoria", "Campos"))
        tree.pack(fill="both", expand=True)
        tree.column("id", width=50)

        def refresh(filter_text=""):
            tree.delete(*tree.get_children())
            if filter_text:
                search_text = filter_text.strip().casefold()
                rows = [
                    r for r in self.db.rows("SELECT * FROM categories ORDER BY name")
                    if str(r["name"] or "").casefold().startswith(search_text)
                ]
            else:
                rows = self.db.rows("SELECT * FROM categories ORDER BY name")
            for r in rows:
                labels = [dict(FIELD_DEFS).get(k, k) for k in r["fields"].split(",") if k]
                tree.insert("", "end", values=(r["id"], r["name"], ", ".join(labels)))

        def clear():
            selected["id"] = None
            name.delete(0, "end")
            for key, var in checks.items():
                var.set(1 if key in ("date", "value", "description") else 0)

        def save():
            fields = [key for key, var in checks.items() if var.get()]
            if not name.get().strip():
                Dialogs.error("Aviso", "Informe o nome da categoria.")
                return
            if not fields:
                Dialogs.error("Aviso", "Selecione ao menos um campo.")
                return
            try:
                if selected["id"]:
                    self.db.execute("UPDATE categories SET name=?, fields=? WHERE id=?", (name.get().strip(), ",".join(fields), selected["id"]))
                    Dialogs.info("Sucesso", "Registro editado com sucesso")
                else:
                    self.db.execute("INSERT INTO categories(name, fields) VALUES(?, ?)", (name.get().strip(), ",".join(fields)))
                    Dialogs.info("Sucesso", "Registro salvo com sucesso")
                clear()
                refresh()
            except sqlite3.IntegrityError:
                Dialogs.error("Aviso", "Categoria ja cadastrada.")

        def delete():
            if not selected["id"]:
                return
            count = self.db.row("SELECT COUNT(*) AS n FROM expenses WHERE category_id=?", (selected["id"],))["n"]
            if count:
                Dialogs.error("Aviso", "Existem gastos relacionados a esta categoria.")
                return
            if Dialogs.confirm("Deseja realmente excluir este registro?"):
                self.db.execute("DELETE FROM categories WHERE id=?", (selected["id"],))
                Dialogs.info("Sucesso", "Registro excluido com sucesso")
                clear()
                refresh()

        def load(_e=None):
            item = tree.focus()
            if not item:
                return
            values = tree.item(item, "values")
            row = self.db.row("SELECT * FROM categories WHERE id=?", (values[0],))
            selected["id"] = row["id"]
            name.delete(0, "end")
            name.insert(0, row["name"])
            active = set(row["fields"].split(","))
            for key, var in checks.items():
                var.set(1 if key in active else 0)

        tree.bind("<<TreeviewSelect>>", load)
        buttons = tk.Frame(form, bg=COLORS["panel2"])
        buttons.pack(fill="x", pady=16)
        ttk.Button(buttons, text="Salvar", style="Primary.TButton", command=save).pack(fill="x", pady=3)
        ttk.Button(buttons, text="Limpar", command=clear).pack(fill="x", pady=3)
        ttk.Button(buttons, text="Excluir", style="Danger.TButton", command=delete).pack(fill="x", pady=3)
        search = ttk.Entry(table)
        search.pack(fill="x", pady=(0, 10))
        search.bind("<KeyRelease>", lambda _e: refresh(search.get()))
        refresh()

    def basic_crud(self, title, table_name, fields, delete_guard=None):
        self.clear_content(title)
        wrap = tk.Frame(self.content, bg=COLORS["bg"])
        wrap.pack(fill="both", expand=True, padx=20, pady=20)
        form = tk.Frame(wrap, bg=COLORS["panel2"], padx=18, pady=18)
        form.pack(side="left", fill="y", padx=(0, 12))
        table = tk.Frame(wrap, bg=COLORS["panel2"], padx=18, pady=18)
        table.pack(side="left", fill="both", expand=True)
        inputs = {}
        for key, label in fields:
            entry = ttk.Entry(form, width=34)
            self.form_row(form, label, entry)
            inputs[key] = entry
        selected = {"id": None}
        cols = ("id", *[f[0] for f in fields])
        heads = ("ID", *[f[1] for f in fields])
        tree = self.tree(table, cols, heads)
        tree.pack(fill="both", expand=True)
        tree.column("id", width=50)

        def refresh(filter_text=""):
            tree.delete(*tree.get_children())
            if table_name == "clients" and filter_text:
                search_text = filter_text.strip().casefold()
                rows = [
                    r for r in self.db.rows(f"SELECT * FROM {table_name} ORDER BY {fields[0][0]}")
                    if str(r[fields[0][0]] or "").casefold().startswith(search_text)
                ]
                for r in rows:
                    tree.insert("", "end", values=[r["id"], *[r[f[0]] or "" for f in fields]])
                return
            where = f"WHERE {fields[0][0]} LIKE ?" if filter_text else ""
            params = (f"%{filter_text}%",) if filter_text else ()
            for r in self.db.rows(f"SELECT * FROM {table_name} {where} ORDER BY {fields[0][0]}", params):
                tree.insert("", "end", values=[r["id"], *[r[f[0]] or "" for f in fields]])

        def clear():
            selected["id"] = None
            for entry in inputs.values():
                entry.delete(0, "end")

        def save():
            values = [inputs[k].get().strip() for k, _ in fields]
            if not values[0]:
                Dialogs.error("Aviso", "Preencha o campo principal.")
                return
            try:
                if selected["id"]:
                    assigns = ", ".join(f"{k}=?" for k, _ in fields)
                    self.db.execute(f"UPDATE {table_name} SET {assigns} WHERE id=?", (*values, selected["id"]))
                    Dialogs.info("Sucesso", "Registro editado com sucesso")
                else:
                    keys = ", ".join(k for k, _ in fields)
                    qs = ", ".join("?" for _ in fields)
                    self.db.execute(f"INSERT INTO {table_name}({keys}) VALUES({qs})", values)
                    Dialogs.info("Sucesso", "Registro salvo com sucesso")
                clear()
                refresh()
            except sqlite3.IntegrityError:
                Dialogs.error("Aviso", "Registro ja cadastrado.")

        def delete():
            if not selected["id"]:
                return
            if delete_guard:
                message = delete_guard(selected["id"])
                if message:
                    Dialogs.error("Aviso", message)
                    return
            if Dialogs.confirm("Deseja realmente excluir este registro?"):
                self.db.execute(f"DELETE FROM {table_name} WHERE id=?", (selected["id"],))
                Dialogs.info("Sucesso", "Registro excluido com sucesso")
                clear()
                refresh()

        def load(_e=None):
            item = tree.focus()
            if not item:
                return
            values = tree.item(item, "values")
            selected["id"] = values[0]
            for idx, (key, _label) in enumerate(fields, start=1):
                inputs[key].delete(0, "end")
                inputs[key].insert(0, values[idx])

        tree.bind("<<TreeviewSelect>>", load)
        ttk.Button(form, text="Salvar", style="Primary.TButton", command=save).pack(fill="x", pady=(16, 3))
        ttk.Button(form, text="Limpar", command=clear).pack(fill="x", pady=3)
        ttk.Button(form, text="Excluir", style="Danger.TButton", command=delete).pack(fill="x", pady=3)
        search = ttk.Entry(table)
        search.pack(fill="x", pady=(0, 10))
        search.bind("<KeyRelease>", lambda _e: refresh(search.get()))
        refresh()

    def show_clients(self):
        def guard(client_id):
            count = self.db.row("SELECT COUNT(*) AS n FROM entries WHERE client_id=?", (client_id,))["n"]
            return "Existem registros financeiros vinculados ao cliente." if count else ""
        self.basic_crud("Clientes", "clients", [("name", "Nome do cliente ou empresa")], guard)

    def show_employees(self):
        self.clear_content("Funcionários")
        tabs = ttk.Notebook(self.content)
        tabs.pack(fill="both", expand=True, padx=20, pady=20)
        tab1 = ttk.Frame(tabs)
        tab2 = ttk.Frame(tabs)
        tabs.add(tab1, text="Cadastrar Funcionário")
        tabs.add(tab2, text="Empréstimo")
        self.employee_crud(tab1)
        self.vale_tab(tab2)

    def employee_crud(self, parent):
        old_content = self.content
        self.content = parent
        self.basic_crud("Funcionários", "employees", [("name", "Nome do Funcionário"), ("pix", "Pix do Funcionário")])
        self.content = old_content

    def vale_tab(self, parent):
        parent.configure(style="TFrame")
        form = tk.Frame(parent, bg=COLORS["panel2"], padx=18, pady=18)
        form.pack(side="left", fill="y", padx=12, pady=12)
        table = tk.Frame(parent, bg=COLORS["panel2"], padx=18, pady=18)
        table.pack(side="left", fill="both", expand=True, padx=12, pady=12)
        employee = ttk.Combobox(form, values=self.employee_names())
        date = ttk.Entry(form)
        date.insert(0, today())
        value = ttk.Entry(form)
        self.form_row(form, "Funcionário", employee)
        self.form_row(form, "Data", date)
        self.form_row(form, "Valor", value)

        def refresh_employees(_e=None):
            employee["values"] = self.employee_names()

        employee.bind("<FocusIn>", refresh_employees)
        employee.bind("<Button-1>", refresh_employees)
        selected = {"id": None}
        tree = self.tree(table, ("id", "employee", "date", "movement", "value"), ("ID", "Funcionário", "Data", "Tipo", "Valor"))
        tree.pack(fill="both", expand=True)
        balance_label = tk.Label(table, text="Dívida atual: R$ 0,00", bg=COLORS["panel2"], fg=COLORS["green"], font=("Segoe UI", 12, "bold"))
        balance_label.pack(anchor="e", pady=(8, 0))

        def emp_id():
            row = self.db.row("SELECT id FROM employees WHERE name=?", (employee.get().strip(),))
            return row["id"] if row else None

        def current_balance():
            eid = emp_id()
            if not eid:
                return 0
            row = self.db.row(
                """
                SELECT SUM(CASE WHEN movement = 'Incluir' THEN value ELSE -value END) AS balance
                FROM vales WHERE employee_id = ?
                """,
                (eid,),
            )
            return row["balance"] or 0

        def refresh():
            tree.delete(*tree.get_children())
            eid = emp_id()
            if eid:
                rows = self.db.rows(
                    "SELECT v.*, e.name FROM vales v JOIN employees e ON e.id=v.employee_id WHERE v.employee_id=? ORDER BY v.date DESC, v.id DESC",
                    (eid,),
                )
            else:
                rows = []
            for r in rows:
                tree.insert("", "end", values=(r["id"], r["name"], iso_to_br(r["date"]), r["movement"], br_money(r["value"])))
            update_balance()

        def update_balance(_e=None):
            eid = emp_id()
            if not eid:
                balance_label.config(text="Dívida atual: R$ 0,00")
                return
            row = self.db.row(
                """
                SELECT SUM(CASE WHEN movement = 'Incluir' THEN value ELSE -value END) AS balance
                FROM vales WHERE employee_id = ?
                """,
                (eid,),
            )
            balance = row["balance"] or 0
            balance_label.config(text=f"Dívida atual: {br_money(balance)}")

        def clear_form():
            selected["id"] = None
            employee.set("")
            date.delete(0, "end")
            date.insert(0, today())
            value.delete(0, "end")
            tree.selection_remove(tree.selection())
            update_balance()

        def add(movement):
            eid = emp_id()
            if not eid:
                Dialogs.error("Aviso", "Selecione um Funcionário Cadastrado.")
                return
            self.db.execute(
                "INSERT INTO vales(employee_id,date,value,movement,created_at) VALUES(?,?,?,?,?)",
                (eid, date_to_iso(date.get()), parse_money(value.get()), movement, datetime.now().isoformat()),
            )
            Dialogs.info("Sucesso", "Registro salvo com sucesso")
            refresh()
            clear_form()

        def delete():
            if selected["id"] and Dialogs.confirm("Deseja realmente excluir este registro?"):
                self.db.execute("DELETE FROM vales WHERE id=?", (selected["id"],))
                Dialogs.info("Sucesso", "Registro excluido com sucesso")
                refresh()
                clear_form()

        def load(_e=None):
            item = tree.focus()
            if item:
                selected["id"] = tree.item(item, "values")[0]

        def pdf():
            lines = []
            employee_file_name = safe_filename(employee.get().strip() or "Funcionario")
            self.next_pdf_filename_base = f"Relatorio_Emprestimos_{employee_file_name}"
            for item in tree.get_children():
                employee_name, vale_date, movement, vale_value = tree.item(item, "values")[1:]
                lines.append(
                    " | ".join(
                        (
                            f"Funcionario: {employee_name}",
                            f"Data: {vale_date}",
                            f"Tipo: {movement}",
                            f"Valor: {vale_value}",
                        )
                    )
                )
            lines.append(f"Dívida atual: {br_money(current_balance())}")
            self.export_pdf("Relatório de Empréstimos", lines, "Todos os campos de empréstimos/vales separados por registro")

        tree.bind("<<TreeviewSelect>>", load)
        employee.bind("<<ComboboxSelected>>", lambda _e: refresh())
        employee.bind("<KeyRelease>", lambda _e: refresh())
        ttk.Button(form, text="Incluir", style="Primary.TButton", command=lambda: add("Incluir")).pack(fill="x", pady=(16, 3))
        ttk.Button(form, text="Abater", style="Success.TButton", command=lambda: add("Abater")).pack(fill="x", pady=3)
        ttk.Button(form, text="Baixar em PDF", command=pdf).pack(fill="x", pady=3)
        ttk.Button(form, text="Excluir", style="Danger.TButton", command=delete).pack(fill="x", pady=3)
        refresh()

    def show_entries(self):
        self.money_screen(
            title="Entradas",
            mode="entry",
            source_label="Cliente",
            source_values=self.client_names,
            columns=("id", "client", "date", "value", "payment", "description"),
            headings=("ID", "Cliente", "Data", "Valor", "Forma", "Descricao"),
        )

    def show_expenses(self):
        self.money_screen(
            title="Gastos",
            mode="expense",
            source_label="Categoria",
            source_values=self.category_names,
            columns=("id", "category", "date", "quantity", "provider", "value", "payment", "description"),
            headings=("", "Categoria", "Data", "QT", "Prestador", "Valor", "Forma", "Descricao"),
        )

    def money_screen(self, title, mode, source_label, source_values, columns, headings):
        self.clear_content(title)
        wrap = tk.Frame(self.content, bg=COLORS["bg"])
        wrap.pack(fill="both", expand=True, padx=20, pady=20)
        form = tk.Frame(wrap, bg=COLORS["panel2"], padx=18, pady=18)
        form.pack(side="left", fill="y", padx=(0, 12))
        table = tk.Frame(wrap, bg=COLORS["panel2"], padx=18, pady=18)
        table.pack(side="left", fill="both", expand=True)
        source = ttk.Combobox(form, values=source_values())
        date = ttk.Entry(form)
        date.insert(0, today())
        value = ttk.Entry(form)
        payment = ttk.Combobox(form, values=PAYMENT_METHODS)
        description = ttk.Entry(form)
        self.form_row(form, source_label, source)
        if mode in ("entry", "expense"):
            self.attach_autocomplete(source, source_values)
        self.form_row(form, "Data", date)
        self.form_row(form, "Valor", value)
        self.form_row(form, "Forma de pagamento", payment)
        extra_frame = tk.Frame(form, bg=COLORS["panel2"])
        extra_frame.pack(fill="x")
        extra_inputs = {}

        def rebuild_extra(_e=None):
            for child in extra_frame.winfo_children():
                child.destroy()
            extra_inputs.clear()
            if mode != "expense":
                self.form_row(extra_frame, "Descricao", description)
                return
            row = self.db.row("SELECT fields FROM categories WHERE name=?", (source.get().strip(),))
            fields = set(row["fields"].split(",")) if row else {"description"}
            for key in OPTIONAL_EXPENSE_FIELDS:
                if key in fields:
                    entry = ttk.Entry(extra_frame)
                    self.form_row(extra_frame, dict(FIELD_DEFS)[key], entry)
                    extra_inputs[key] = entry
            if "description" not in extra_inputs:
                extra_inputs["description"] = description

        source.bind("<<ComboboxSelected>>", rebuild_extra)
        rebuild_extra()
        selected = {"id": None}
        tree = self.tree(table, columns, headings)
        tree.pack(fill="both", expand=True)
        if mode == "expense":
            tree.column("id", width=0, minwidth=0, stretch=False)
            tree.heading("id", text="")

        def source_id():
            tbl = "categories" if mode == "expense" else "clients"
            row = self.db.row(f"SELECT id FROM {tbl} WHERE name=?", (source.get().strip(),))
            return row["id"] if row else None

        def refresh(filter_text=""):
            tree.delete(*tree.get_children())
            if mode == "expense":
                sql = """
                    SELECT e.*, c.name AS source_name FROM expenses e
                    JOIN categories c ON c.id=e.category_id
                    WHERE c.name LIKE ? OR COALESCE(e.description,'') LIKE ?
                    ORDER BY e.date DESC, e.id DESC
                """
            else:
                sql = """
                    SELECT e.*, c.name AS source_name FROM entries e
                    JOIN clients c ON c.id=e.client_id
                    WHERE c.name LIKE ? OR COALESCE(e.description,'') LIKE ?
                    ORDER BY e.date DESC, e.id DESC
                """
            for r in self.db.rows(sql, (f"%{filter_text}%", f"%{filter_text}%")):
                if mode == "expense":
                    display_value = expense_total(r)
                    quantity = "" if r["quantity"] is None else f"{r['quantity']:g}"
                    values = (r["id"], r["source_name"], iso_to_br(r["date"]), quantity, r["provider"] or "", br_money(display_value), r["payment"] or "", r["description"] or "")
                else:
                    values = (r["id"], r["source_name"], iso_to_br(r["date"]), br_money(r["value"]), r["payment"] or "", r["description"] or "")
                tree.insert("", "end", values=values)

        def clear():
            selected["id"] = None
            source.set("")
            date.delete(0, "end")
            date.insert(0, today())
            value.delete(0, "end")
            payment.set("")
            description.delete(0, "end")
            rebuild_extra()

        def save():
            sid = source_id()
            if not sid:
                Dialogs.error("Aviso", f"Selecione um(a) {source_label.lower()} cadastrado(a).")
                return
            if mode == "expense":
                vals = {
                    "color": extra_inputs.get("color").get().strip() if extra_inputs.get("color") else "",
                    "quantity": parse_optional_number(extra_inputs.get("quantity").get()) if extra_inputs.get("quantity") else None,
                    "weight": parse_money(extra_inputs.get("weight").get()) if extra_inputs.get("weight") else None,
                    "cubic_meter": parse_money(extra_inputs.get("cubic_meter").get()) if extra_inputs.get("cubic_meter") else None,
                    "kwh": parse_money(extra_inputs.get("kwh").get()) if extra_inputs.get("kwh") else None,
                    "provider": extra_inputs.get("provider").get().strip() if extra_inputs.get("provider") else "",
                    "description": extra_inputs.get("description").get().strip() if extra_inputs.get("description") else description.get().strip(),
                }
                params = (
                    sid, date_to_iso(date.get()), parse_money(value.get()), payment.get().strip(), vals["color"], vals["quantity"],
                    vals["weight"], vals["cubic_meter"], vals["kwh"], vals["provider"], vals["description"], datetime.now().isoformat(),
                )
                if selected["id"]:
                    self.db.execute(
                        """
                        UPDATE expenses SET category_id=?,date=?,value=?,payment=?,color=?,quantity=?,weight=?,cubic_meter=?,kwh=?,provider=?,description=?
                        WHERE id=?
                        """,
                        (*params[:-1], selected["id"]),
                    )
                    Dialogs.info("Sucesso", "Registro editado com sucesso")
                else:
                    self.db.execute(
                        """
                        INSERT INTO expenses(category_id,date,value,payment,color,quantity,weight,cubic_meter,kwh,provider,description,created_at)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
                        """,
                        params,
                    )
                    Dialogs.info("Sucesso", "Registro salvo com sucesso")
            else:
                params = (sid, date_to_iso(date.get()), parse_money(value.get()), payment.get().strip(), description.get().strip(), datetime.now().isoformat())
                if selected["id"]:
                    self.db.execute("UPDATE entries SET client_id=?,date=?,value=?,payment=?,description=? WHERE id=?", (*params[:-1], selected["id"]))
                    Dialogs.info("Sucesso", "Registro editado com sucesso")
                else:
                    self.db.execute("INSERT INTO entries(client_id,date,value,payment,description,created_at) VALUES(?,?,?,?,?,?)", params)
                    Dialogs.info("Sucesso", "Registro salvo com sucesso")
            clear()
            refresh()

        def delete():
            if selected["id"] and Dialogs.confirm("Deseja realmente excluir este registro?"):
                tbl = "expenses" if mode == "expense" else "entries"
                self.db.execute(f"DELETE FROM {tbl} WHERE id=?", (selected["id"],))
                Dialogs.info("Sucesso", "Registro excluido com sucesso")
                clear()
                refresh()

        def load(_e=None):
            item = tree.focus()
            if not item:
                return
            vals = tree.item(item, "values")
            selected["id"] = vals[0]
            source.set(vals[1])
            date.delete(0, "end")
            date.insert(0, vals[2])
            value.delete(0, "end")
            value_index = 5 if mode == "expense" else 3
            payment_index = 6 if mode == "expense" else 4
            description_index = 7 if mode == "expense" else 5
            value.insert(0, vals[value_index])
            payment.set(vals[payment_index])
            description.delete(0, "end")
            description.insert(0, vals[description_index])
            rebuild_extra()
            tbl = "expenses" if mode == "expense" else "entries"
            row = self.db.row(f"SELECT * FROM {tbl} WHERE id=?", (selected["id"],))
            if mode == "expense" and row:
                value.delete(0, "end")
                value.insert(0, br_money(row["value"]))
                for key, entry in extra_inputs.items():
                    entry.delete(0, "end")
                    entry.insert(0, iso_to_br(row[key]) if key == "date" else (row[key] or ""))

        tree.bind("<<TreeviewSelect>>", load)
        ttk.Button(form, text="Salvar", style="Primary.TButton", command=save).pack(fill="x", pady=(16, 3))
        ttk.Button(form, text="Limpar", command=clear).pack(fill="x", pady=3)
        ttk.Button(form, text="Excluir", style="Danger.TButton", command=delete).pack(fill="x", pady=3)
        search = ttk.Entry(table)
        search.pack(fill="x", pady=(0, 10))
        search.bind("<KeyRelease>", lambda _e: refresh(search.get()))
        refresh()

    def show_reports(self):
        self.clear_content("Relatórios")
        tabs = ttk.Notebook(self.content)
        tabs.pack(fill="both", expand=True, padx=20, pady=20)
        for title, mode in [("Categorias", "categories"), ("Clientes", "clients")]:
            tab = ttk.Frame(tabs)
            tabs.add(tab, text=title)
            self.report_tab(tab, mode)

    def report_tab(self, parent, mode):
        filters = tk.Frame(parent, bg=COLORS["panel2"], padx=14, pady=14)
        filters.pack(fill="x", padx=10, pady=10)
        table_frame = tk.Frame(parent, bg=COLORS["panel2"], padx=14, pady=14)
        table_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        if mode == "categories":
            source_values = self.category_names()
        elif mode == "clients":
            source_values = self.client_names()
        else:
            source_values = []
        source = ttk.Combobox(filters, values=source_values)
        month = ttk.Entry(filters, width=8)
        month.insert(0, month_now())
        year = ttk.Entry(filters, width=8)
        year.insert(0, year_now())
        if mode != "all_expenses":
            ttk.Label(filters, text="Filtro").pack(side="left", padx=6)
            source.pack(side="left", padx=6)
        ttk.Label(filters, text="Mes").pack(side="left", padx=6)
        month.pack(side="left", padx=6)
        ttk.Label(filters, text="Ano").pack(side="left", padx=6)
        year.pack(side="left", padx=6)
        cols = ("data", "nome", "qt", "prestador", "valor", "forma", "descricao", "extras")
        tree = self.tree(table_frame, cols, ("Data", "Categoria/Cliente", "QT", "Prestador", "Valor", "Forma", "Descricao", "Extras"))
        tree.pack(fill="both", expand=True)
        total_label = tk.Label(table_frame, text="", bg=COLORS["panel2"], fg=COLORS["green"], font=("Segoe UI", 12, "bold"))
        total_label.pack(anchor="e", pady=8)
        state = {"lines": [], "period": f"Período do relatório: {month_now()}/{year_now()} | Categoria: Todas"}

        def report_context():
            month_text = month.get().strip()
            year_text = year.get().strip()
            if month_text and year_text:
                period = f"Período do relatório: {month_text.zfill(2)}/{year_text}"
            elif year_text:
                period = f"Período do relatório: ano de {year_text}"
            elif month_text:
                period = f"Período do relatório: mês {month_text.zfill(2)}"
            else:
                period = "Período do relatório: total geral"

            selected_source = source.get().strip()
            if mode == "categories":
                target = f"Categoria: {selected_source or 'Todas'}"
            elif mode == "clients":
                target = f"Cliente: {selected_source or 'Todos'}"
            else:
                target = "Categoria: Todas"
            return f"{period} | {target}"

        def search():
            tree.delete(*tree.get_children())
            params = []
            if mode == "categories":
                sql = """
                    SELECT e.*, c.name AS name FROM expenses e JOIN categories c ON c.id=e.category_id
                    WHERE 1=1
                """
                if source.get().strip():
                    sql += " AND c.name = ?"
                    params.append(source.get().strip())
            elif mode == "clients":
                sql = """
                    SELECT e.*, c.name AS name FROM entries e JOIN clients c ON c.id=e.client_id
                    WHERE 1=1
                """
                if source.get().strip():
                    sql += " AND c.name = ?"
                    params.append(source.get().strip())
            else:
                sql = """
                    SELECT e.*, c.name AS name FROM expenses e JOIN categories c ON c.id=e.category_id
                    WHERE 1=1
                """
            if month.get().strip():
                sql += " AND strftime('%m', e.date)=?"
                params.append(month.get().strip().zfill(2))
            if year.get().strip():
                sql += " AND strftime('%Y', e.date)=?"
                params.append(year.get().strip())
            sql += " ORDER BY e.date DESC"
            rows = self.db.rows(sql, params)
            total = 0
            state["lines"] = []
            state["period"] = report_context()
            numeric_totals = {"Quantidade": 0, "Peso": 0, "Metro cubico": 0, "kWh": 0}
            for r in rows:
                row_total = expense_total(r) if mode != "clients" else (r["value"] or 0)
                total += row_total
                extras = ""
                quantity = ""
                provider = ""
                if mode != "clients":
                    parts = []
                    quantity = "" if r["quantity"] is None else f"{r['quantity']:g}"
                    provider = r["provider"] or ""
                    if r["color"]:
                        parts.append(f"Cor: {r['color']}")
                    if r["quantity"]:
                        parts.append(f"Valor unitario: {br_money(r['value'])}")
                        numeric_totals["Quantidade"] += r["quantity"]
                    if r["weight"]:
                        parts.append(f"Peso: {r['weight']}")
                        numeric_totals["Peso"] += r["weight"]
                    if r["cubic_meter"]:
                        parts.append(f"Metro cubico: {r['cubic_meter']}")
                        numeric_totals["Metro cubico"] += r["cubic_meter"]
                    if r["kwh"]:
                        parts.append(f"kWh: {r['kwh']}")
                        numeric_totals["kWh"] += r["kwh"]
                    extras = "; ".join(parts)
                values = (iso_to_br(r["date"]), r["name"], quantity, provider, br_money(row_total), r["payment"] or "", r["description"] or "", extras)
                tree.insert("", "end", values=values)
                if mode == "clients":
                    state["lines"].append(
                        " | ".join(
                            (
                                f"Data: {iso_to_br(r['date'])}",
                                f"Cliente: {r['name']}",
                                f"Valor: {br_money(row_total)}",
                                f"Forma de pagamento: {r['payment'] or '-'}",
                                f"Descrição: {r['description'] or '-'}",
                            )
                        )
                    )
                else:
                    pdf_fields = [
                        f"Data: {iso_to_br(r['date'])}",
                        f"Categoria: {r['name']}",
                        f"Valor total: {br_money(row_total)}",
                    ]
                    if r["quantity"]:
                        pdf_fields.append(f"Quantidade: {quantity}")
                        pdf_fields.append(f"Valor unitario: {br_money(r['value'])}")
                    if r["payment"]:
                        pdf_fields.append(f"Forma de pagamento: {r['payment']}")
                    if r["description"]:
                        pdf_fields.append(f"Descrição: {r['description']}")
                    if r["color"]:
                        pdf_fields.append(f"Cor: {r['color']}")
                    if provider:
                        pdf_fields.append(f"Prestador: {provider}")
                    if r["weight"]:
                        pdf_fields.append(f"Peso: {r['weight']}")
                    if r["cubic_meter"]:
                        pdf_fields.append(f"Metro cubico: {r['cubic_meter']}")
                    if r["kwh"]:
                        pdf_fields.append(f"kWh: {r['kwh']}")
                    state["lines"].append(" | ".join(pdf_fields))
            extra_total = ""
            if mode == "all_expenses":
                extra_total = " | " + " | ".join(f"{k}: {v:g}" for k, v in numeric_totals.items() if v)
            total_label.config(text=f"Soma dos registros: {br_money(total)}{extra_total}")
            state["lines"].append(f"TOTAL DO RELATORIO: {br_money(total)}")

        def pdf():
            if not state["lines"]:
                search()
            report_titles = {
                "categories": "Categorias",
                "clients": "Clientes",
                "all_expenses": "Gastos Totais",
            }
            self.export_pdf("Relatório - " + report_titles.get(mode, mode), state["lines"], state["period"])

        ttk.Button(filters, text="Buscar", style="Primary.TButton", command=search).pack(side="left", padx=8)
        ttk.Button(filters, text="Baixar em PDF", command=pdf).pack(side="left", padx=8)

    def export_pdf(self, title, lines, subtitle=""):
        initial = self.db.get_setting("last_pdf_dir", str(BASE_DIR))
        folder = filedialog.askdirectory(initialdir=initial, title="Escolha a pasta para salvar o PDF")
        if not folder:
            return
        self.db.set_setting("last_pdf_dir", folder)
        filename_base = getattr(self, "next_pdf_filename_base", "")
        if filename_base:
            self.next_pdf_filename_base = ""
        else:
            filename_base = safe_filename(title.replace("-", ""))
        filename = f"{filename_base}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        path = Path(folder) / filename
        SimplePdf.export(path, title, lines or ["Sem registros."], subtitle)
        Dialogs.info("Sucesso", f"PDF salvo em:\n{path}")

    def show_backup(self):
        self.clear_content("Backup e Recuperacao")
        frame = tk.Frame(self.content, bg=COLORS["panel2"], padx=22, pady=22)
        frame.pack(fill="x", padx=20, pady=20)
        tk.Label(frame, text="Backup local", bg=COLORS["panel2"], fg=COLORS["text"], font=("Segoe UI", 15, "bold")).pack(anchor="w")
        tk.Label(frame, text=f"Pasta de backups: {BACKUP_DIR}", bg=COLORS["panel2"], fg=COLORS["muted"]).pack(anchor="w", pady=8)
        ttk.Button(frame, text="Fazer Backup Agora", style="Primary.TButton", command=self.make_backup).pack(anchor="w", pady=6)
        ttk.Button(frame, text="Recuperar Backup", command=self.restore_backup).pack(anchor="w", pady=6)

    def make_backup(self):
        BACKUP_DIR.mkdir(exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        target = BACKUP_DIR / f"perfectcontrol_backup_{stamp}.db"
        self.db.conn.commit()
        shutil.copy2(DB_PATH, target)
        self.db.set_setting("last_backup", datetime.now().strftime("%d/%m/%Y %H:%M"))
        Dialogs.info("Sucesso", f"Backup criado com sucesso:\n{target}")
        self.set_title("Backup e Recuperacao")

    def restore_backup(self):
        path = filedialog.askopenfilename(title="Selecionar backup", filetypes=[("Banco SQLite", "*.db"), ("Todos", "*.*")])
        if not path:
            return
        if not Dialogs.confirm("Restaurar este backup? Os dados atuais serao substituidos."):
            return
        self.db.conn.close()
        DATA_DIR.mkdir(exist_ok=True)
        shutil.copy2(path, DB_PATH)
        self.db = Database()
        Dialogs.info("Sucesso", "Backup recuperado com sucesso")
        self.build_main()

    def show_settings(self):
        self.clear_content("Configuracoes")
        frame = tk.Frame(self.content, bg=COLORS["panel2"], padx=22, pady=22)
        frame.pack(fill="x", padx=20, pady=20)
        ttk.Button(frame, text="Alterar senha", style="Primary.TButton", command=lambda: self.show_create_password(False)).pack(anchor="w")

    def show_about(self):
        self.clear_content("Sobre o Sistema")
        frame = tk.Frame(self.content, bg=COLORS["panel2"], padx=22, pady=22)
        frame.pack(fill="x", padx=20, pady=20)
        tk.Label(frame, text=APP_NAME, bg=COLORS["panel2"], fg=COLORS["text"], font=("Segoe UI", 22, "bold")).pack(anchor="w")
        tk.Label(frame, text=COMPANY_NAME, bg=COLORS["panel2"], fg=COLORS["muted"], font=("Segoe UI", 12)).pack(anchor="w", pady=6)
        tk.Label(frame, text="Controle local de gastos, recebimentos, Funcionários, vales e backups.", bg=COLORS["panel2"], fg=COLORS["text"]).pack(anchor="w", pady=10)

    def category_names(self):
        return [r["name"] for r in self.db.rows("SELECT name FROM categories ORDER BY name")]

    def client_names(self):
        return [r["name"] for r in self.db.rows("SELECT name FROM clients ORDER BY name")]

    def employee_names(self):
        return [r["name"] for r in self.db.rows("SELECT name FROM employees ORDER BY name")]

    def sum_expenses(self, month=None, year=None):
        sql = f"SELECT SUM({expense_total_sql('expenses')}) AS total FROM expenses WHERE 1=1"
        params = []
        if month:
            sql += " AND strftime('%m', date)=?"
            params.append(month)
        if year:
            sql += " AND strftime('%Y', date)=?"
            params.append(year)
        return self.db.row(sql, params)["total"] or 0

    def sum_entries(self, month=None, year=None):
        sql = "SELECT SUM(value) AS total FROM entries WHERE 1=1"
        params = []
        if month:
            sql += " AND strftime('%m', date)=?"
            params.append(month)
        if year:
            sql += " AND strftime('%Y', date)=?"
            params.append(year)
        return self.db.row(sql, params)["total"] or 0

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    PerfectControlApp().run()
