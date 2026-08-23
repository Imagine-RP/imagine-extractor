from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import threading
import traceback
from pathlib import Path
from tkinter import BooleanVar, StringVar, filedialog, messagebox, ttk
import tkinter as tk

from tkinterdnd2 import DND_FILES, TkinterDnD

from extract_rpf import RpfReader


APP_NAME = "Imagine Extractor"
BG = "#07111f"
PANEL = "#0d1b2d"
PANEL_2 = "#10243a"
CYAN = "#19d3ff"
CYAN_DARK = "#0aa4c8"
TEXT = "#edf8ff"
MUTED = "#8aa4b8"
GREEN = "#48e29a"
RED = "#ff6577"

DATA_TYPES = {
    "vehicles.meta": "VEHICLE_METADATA_FILE",
    "carvariations.meta": "VEHICLE_VARIATION_FILE",
    "carcols.meta": "CARCOLS_FILE",
    "handling.meta": "HANDLING_FILE",
    "vehiclelayouts.meta": "VEHICLE_LAYOUTS_FILE",
    "dlctext.meta": "TEXTFILE_METAFILE",
    "contentunlocks.meta": "CONTENT_UNLOCKING_META_FILE",
    "shop_vehicle.meta": "VEHICLE_SHOP_DLC_FILE",
    "explosion.meta": "EXPLOSION_INFO_FILE",
    "weaponarchetypes.meta": "WEAPON_METADATA_FILE",
}


def data_type_for(name: str) -> str | None:
    lowered = name.lower()
    if lowered.startswith("vehicleweapons_") and lowered.endswith(".meta"):
        return "WEAPONINFO_FILE"
    return DATA_TYPES.get(lowered)


def safe_resource_name(value: str) -> str:
    value = re.sub(r"[^a-z0-9_]", "_", value.lower())
    value = re.sub(r"_+", "_", value).strip("_")
    if not value:
        raise ValueError("Não foi possível determinar um nome válido para o resource.")
    return value


def detect_model(files: list[Path], override: str = "") -> str:
    if override.strip():
        return safe_resource_name(override.strip())
    yfts = [p for p in files if p.suffix.lower() == ".yft"]
    bases = [p for p in yfts if not re.search(r"(_hi|_lod\d*|_children)$", p.stem, re.I)]
    ytd_stems = {p.stem.lower() for p in files if p.suffix.lower() == ".ytd"}
    matched = [p for p in bases if p.stem.lower() in ytd_stems]
    choices = matched if len(matched) == 1 else bases
    if len(choices) != 1:
        names = ", ".join(sorted({p.stem for p in bases})) or "nenhum"
        raise ValueError(f"Foram encontrados vários modelos base ({names}). Preencha o nome manualmente.")
    return safe_resource_name(choices[0].stem)


def write_fxmanifest(resource: Path, meta_files: list[Path]) -> tuple[Path, list[str]]:
    lines = [
        "fx_version 'cerulean'",
        "game 'gta5'",
        "",
        "author 'Imagine RP'",
        f"description 'Vehicle resource: {resource.name}'",
        "version '1.0.0'",
    ]
    if meta_files:
        lines += ["", "files {", "    '**/*.meta'", "}"]

    unknown = []
    for meta in sorted(meta_files, key=lambda p: p.as_posix().lower()):
        kind = data_type_for(meta.name)
        relative = meta.relative_to(resource).as_posix()
        if kind:
            lines += ["", f"data_file '{kind}' '{relative}'"]
        else:
            unknown.append(relative)

    manifest = resource / "fxmanifest.lua"
    manifest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return manifest, unknown


def generate_fxmanifest(resource: Path) -> tuple[Path, int, list[str]]:
    if not resource.is_dir():
        raise ValueError("Selecione uma pasta de resource válida.")
    meta_files = [p for p in resource.rglob("*.meta") if p.is_file()]
    stream_files = [p for p in resource.rglob("*") if p.is_file() and p.suffix.lower() in {".yft", ".ytd"}]
    if not meta_files and not stream_files:
        raise ValueError("A pasta não contém arquivos .meta, .yft ou .ytd.")
    manifest, unknown = write_fxmanifest(resource, meta_files)
    return manifest, len(meta_files), unknown


def convert_vehicle(source: Path, output: Path, override: str, progress, log) -> Path:
    progress(8, "Abrindo o DLC...")
    with tempfile.TemporaryDirectory(prefix="imagine-extractor-") as temp:
        extracted = Path(temp)
        reader = RpfReader(source, extracted)
        try:
            reader.parse(archive_path=source.name)
        finally:
            reader.close()

        progress(55, f"{reader.archives} RPFs analisados")
        files = [p for p in extracted.iterdir() if p.is_file()]
        stream_files = [p for p in files if p.suffix.lower() in {".yft", ".ytd"}]
        meta_files = [p for p in files if p.suffix.lower() == ".meta"]
        if not stream_files:
            raise ValueError("Nenhum arquivo .yft ou .ytd foi encontrado no DLC.")

        model = detect_model(stream_files, override)
        resource = output / model
        stream = resource / "stream"
        data = resource / "data"
        stream.mkdir(parents=True, exist_ok=True)
        data.mkdir(parents=True, exist_ok=True)

        progress(72, f"Montando {model}...")
        for item in stream_files:
            shutil.copy2(item, stream / item.name)
        for item in meta_files:
            shutil.copy2(item, data / item.name)

        copied_metas = [data / item.name for item in meta_files]
        _manifest, unknown = write_fxmanifest(resource, copied_metas)

        progress(94, "Validando o resource...")
        for item in stream_files:
            if not (stream / item.name).is_file():
                raise RuntimeError(f"Falha ao copiar {item.name}")
        if unknown:
            log("Metas copiados sem mounter conhecido: " + ", ".join(unknown), "warn")
        log(f"Modelo: {model}")
        log(f"Stream: {len(stream_files)} arquivo(s) | Metas: {len(meta_files)}")
        progress(100, "Extraído.")
        return resource


class ImagineExtractor(TkinterDnD.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} — Imagine RP")
        self.geometry("920x760")
        self.minsize(780, 680)
        self.configure(bg=BG)
        self.source_var = StringVar()
        self.output_var = StringVar(value=str(Path.home() / "Desktop" / "convertidos"))
        self.name_var = StringVar()
        self.status_var = StringVar(value="Pronto para extrair")
        self.progress_var = tk.DoubleVar(value=0)
        self.busy = False
        self.last_output: Path | None = None
        self._configure_style()
        self._build_ui()

    def _configure_style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Imagine.Horizontal.TProgressbar", troughcolor=PANEL_2, background=CYAN, borderwidth=0)
        style.configure("Imagine.TCheckbutton", background=PANEL, foreground=MUTED, font=("Segoe UI", 9))
        style.map("Imagine.TCheckbutton", background=[("active", PANEL)])

    def _build_ui(self):
        header = tk.Frame(self, bg=BG, padx=36, pady=25)
        header.pack(fill="x")
        brand = tk.Frame(header, bg=BG)
        brand.pack(anchor="w")
        tk.Label(
            brand, text="IMAGINE", bg=BG, fg=CYAN,
            font=("Segoe UI Black", 30), padx=2,
        ).pack(side="left")
        tk.Label(
            brand, text="EXTRACTOR", bg=BG, fg=TEXT,
            font=("Segoe UI Semibold", 15), padx=12, pady=7,
        ).pack(side="left", anchor="s")
        tk.Label(
            header,
            text="by Imagine RP (https://imaginerp.gg) — Lukas e iJhefe.",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(2, 0))

        body = tk.Frame(self, bg=PANEL, padx=28, pady=24, highlightthickness=1, highlightbackground="#163653")
        body.pack(fill="both", expand=True, padx=34, pady=(0, 30))

        tk.Label(body, text="ARQUIVO DO VEÍCULO", bg=PANEL, fg=MUTED, font=("Segoe UI Semibold", 9)).pack(anchor="w")
        self.drop = tk.Frame(body, bg=PANEL_2, height=105, highlightthickness=1, highlightbackground="#245273")
        self.drop.pack(fill="x", pady=(7, 18))
        self.drop.pack_propagate(False)
        drop_text = tk.Label(
            self.drop,
            text="Arraste o dlc.rpf aqui\nou clique para selecionar",
            bg=PANEL_2,
            fg=TEXT,
            font=("Segoe UI Semibold", 12),
            cursor="hand2",
        )
        drop_text.pack(expand=True)
        for widget in (self.drop, drop_text):
            widget.drop_target_register(DND_FILES)
            widget.dnd_bind("<<Drop>>", self._on_drop)
            widget.bind("<Button-1>", lambda _event: self.choose_source())

        self.source_label = tk.Label(body, textvariable=self.source_var, bg=PANEL, fg=CYAN, font=("Consolas", 9), anchor="w")
        self.source_label.pack(fill="x", pady=(0, 15))

        row = tk.Frame(body, bg=PANEL)
        row.pack(fill="x")
        left = tk.Frame(row, bg=PANEL)
        left.pack(side="left", fill="x", expand=True, padx=(0, 12))
        right = tk.Frame(row, bg=PANEL)
        right.pack(side="left", fill="x", expand=True)
        self._field(left, "PASTA DE SAÍDA", self.output_var, self.choose_output)
        self._field(right, "NOME DO RESOURCE (OPCIONAL)", self.name_var)

        manifest_hint = tk.Frame(
            body, bg="#0a2031", padx=14, pady=10,
            highlightthickness=1, highlightbackground="#1b4965",
        )
        manifest_hint.pack(fill="x", pady=(16, 0))
        tk.Label(
            manifest_hint,
            text="JÁ POSSUI UMA PASTA EXTRAÍDA SEM FXMANIFEST?",
            bg="#0a2031", fg=CYAN, font=("Segoe UI Semibold", 9),
        ).pack(anchor="w")
        tk.Label(
            manifest_hint,
            text="Use o botão “FXMANIFEST DE PASTA EXTRAÍDA” abaixo e selecione a pasta pronta do veículo.",
            bg="#0a2031", fg=MUTED, font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(2, 0))

        progress_box = tk.Frame(body, bg=PANEL, pady=19)
        progress_box.pack(fill="x")
        tk.Label(progress_box, textvariable=self.status_var, bg=PANEL, fg=TEXT, font=("Segoe UI Semibold", 10)).pack(anchor="w", pady=(0, 7))
        ttk.Progressbar(progress_box, variable=self.progress_var, maximum=100, style="Imagine.Horizontal.TProgressbar").pack(fill="x", ipady=5)

        # Reserve o rodape antes da area expansivel para o Windows/DPI nunca
        # empurrar os botoes para fora da janela.
        buttons = tk.Frame(body, bg=PANEL)
        buttons.pack(side="bottom", fill="x", pady=(17, 0))
        self.open_button = self._button(buttons, "Abrir convertidos", self.open_output, secondary=True)
        self.open_button.pack(side="left")
        self.convert_button = self._button(buttons, "EXTRAIR", self.start_conversion)
        self.convert_button.pack(side="right")
        self.manifest_button = self._button(buttons, "FXMANIFEST DE PASTA EXTRAÍDA", self.choose_manifest_folder, secondary=True)
        self.manifest_button.pack(side="right", padx=(0, 12))

        self.log_box = tk.Text(
            body, height=7, bg="#071521", fg=MUTED, insertbackground=TEXT, relief="flat",
            font=("Consolas", 9), padx=12, pady=10, state="disabled"
        )
        self.log_box.pack(fill="both", expand=True)
        self.log_box.tag_configure("ok", foreground=GREEN)
        self.log_box.tag_configure("error", foreground=RED)
        self.log_box.tag_configure("warn", foreground="#ffc85a")

    def _field(self, parent, label, variable, browse=None):
        tk.Label(parent, text=label, bg=PANEL, fg=MUTED, font=("Segoe UI Semibold", 9)).pack(anchor="w")
        box = tk.Frame(parent, bg="#071521", highlightthickness=1, highlightbackground="#245273")
        box.pack(fill="x", pady=(7, 0))
        entry = tk.Entry(box, textvariable=variable, bg="#071521", fg=TEXT, insertbackground=TEXT, relief="flat", font=("Segoe UI", 10))
        entry.pack(side="left", fill="x", expand=True, padx=10, pady=10)
        if browse:
            tk.Button(box, text="...", command=browse, bg=PANEL_2, fg=CYAN, activebackground="#183650", activeforeground=TEXT, relief="flat", cursor="hand2").pack(side="right", fill="y", ipadx=8)

    def _button(self, parent, text, command, secondary=False):
        return tk.Button(
            parent, text=text, command=command,
            bg=PANEL_2 if secondary else CYAN_DARK,
            fg=TEXT, activebackground="#147d99" if not secondary else "#183650",
            activeforeground="white", relief="flat", cursor="hand2",
            font=("Segoe UI Semibold", 10), padx=22, pady=10,
        )

    def choose_source(self):
        path = filedialog.askopenfilename(title="Selecione o dlc.rpf", filetypes=[("Rockstar Package File", "*.rpf")])
        if path:
            self.source_var.set(path)

    def choose_output(self):
        path = filedialog.askdirectory(title="Selecione a pasta de saída")
        if path:
            self.output_var.set(path)

    def _on_drop(self, event):
        paths = self.tk.splitlist(event.data)
        if paths:
            self.source_var.set(paths[0])

    def log(self, message: str, tag: str = "ok"):
        def append():
            self.log_box.configure(state="normal")
            self.log_box.insert("end", f"> {message}\n", tag)
            self.log_box.see("end")
            self.log_box.configure(state="disabled")
        self.after(0, append)

    def set_progress(self, value: int, status: str):
        self.after(0, lambda: (self.progress_var.set(value), self.status_var.set(status)))

    def start_conversion(self):
        if self.busy:
            return
        source = Path(self.source_var.get().strip().strip("{}"))
        output_text = self.output_var.get().strip()
        if not source.is_file() or source.suffix.lower() != ".rpf":
            messagebox.showwarning(APP_NAME, "Selecione um arquivo dlc.rpf válido.")
            return
        if not output_text:
            messagebox.showwarning(APP_NAME, "Selecione a pasta de saída.")
            return
        output = Path(output_text)
        self.busy = True
        self.convert_button.configure(state="disabled", text="EXTRAINDO...")
        self.progress_var.set(0)
        self.status_var.set("Preparando...")
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")
        self.log(f"Entrada: {source}")
        threading.Thread(target=self._worker, args=(source, output, self.name_var.get()), daemon=True).start()

    def choose_manifest_folder(self):
        if self.busy:
            return
        selected = filedialog.askdirectory(title="Selecione a pasta do veículo já extraído")
        if not selected:
            return
        resource = Path(selected)
        manifest = resource / "fxmanifest.lua"
        if manifest.exists() and not messagebox.askyesno(
            APP_NAME,
            "Esta pasta já possui um fxmanifest.lua. Deseja substituí-lo?",
        ):
            return

        try:
            self.status_var.set("Analisando a pasta extraída...")
            self.progress_var.set(35)
            manifest, meta_count, unknown = generate_fxmanifest(resource)
            self.progress_var.set(100)
            self.status_var.set("FXMANIFEST gerado.")
            self.log(f"FXMANIFEST criado: {manifest}")
            self.log(f"Metas declarados: {meta_count}")
            if unknown:
                self.log("Metas sem mounter conhecido: " + ", ".join(unknown), "warn")
            messagebox.showinfo(APP_NAME, f"FXMANIFEST gerado com sucesso!\n\n{manifest}")
        except Exception as exc:
            self.progress_var.set(0)
            self.status_var.set("Falha ao gerar FXMANIFEST")
            self.log(str(exc), "error")
            messagebox.showerror(APP_NAME, f"Não foi possível gerar o FXMANIFEST:\n\n{exc}")

    def _worker(self, source: Path, output: Path, name: str):
        try:
            resource = convert_vehicle(source, output, name, self.set_progress, self.log)
            self.last_output = resource
            self.log(f"Resource criado em: {resource}")
            self.after(0, lambda: messagebox.showinfo(APP_NAME, f"Extraído com sucesso!\n\n{resource}"))
        except Exception as exc:
            self.set_progress(0, "Falha na conversão")
            self.log(str(exc), "error")
            self.log(traceback.format_exc(), "error")
            self.after(0, lambda: messagebox.showerror(APP_NAME, f"Não foi possível extrair:\n\n{exc}"))
        finally:
            self.busy = False
            self.after(0, lambda: self.convert_button.configure(state="normal", text="EXTRAIR"))

    def open_output(self):
        target = self.last_output or Path(self.output_var.get().strip())
        if target and Path(target).exists():
            os.startfile(str(target))
        else:
            messagebox.showwarning(APP_NAME, "A pasta de saída ainda não existe.")


if __name__ == "__main__":
    app = ImagineExtractor()
    app.mainloop()
