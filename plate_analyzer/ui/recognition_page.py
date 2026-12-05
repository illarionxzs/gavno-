"""Страница распознавания фотографий."""

from __future__ import annotations

import queue
import threading
import time
import tkinter as tk
import traceback
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from processing.analyzer import (
    STATUS_CANCELLED,
    STATUS_ERROR,
    STATUS_NO_PLATE,
    STATUS_RECOGNIZED,
    STATUS_UNRECOGNIZED,
    PlateAnalyzer,
)
from statistics.statistics import type_label

from .theme import COLORS, font
from .widgets import (
    Badge,
    Card,
    FlatButton,
    PageHeader,
    load_photo,
    short_path,
)


IMAGE_TYPES = [
    ("Изображения", "*.jpg *.jpeg *.png *.bmp *.tif *.tiff *.webp"),
    ("Все файлы", "*.*"),
]

STATUS_STYLE = {
    STATUS_RECOGNIZED: ("Распознан", COLORS["success"], COLORS["success_soft"]),
    STATUS_NO_PLATE: ("Номер не найден", COLORS["warning"], COLORS["warning_soft"]),
    STATUS_UNRECOGNIZED: ("Не распознан", COLORS["muted"], COLORS["surface_sunken"]),
    STATUS_CANCELLED: ("Остановлено", COLORS["muted"], COLORS["surface_sunken"]),
    STATUS_ERROR: ("Ошибка", COLORS["danger"], COLORS["danger_soft"]),
}


class RecognitionPage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=COLORS["bg"])
        self.app = app
        self.analyzer: PlateAnalyzer = app.analyzer
        self.files: list[Path] = []
        self.is_running = False
        self._stop_event = threading.Event()
        self._queue: queue.Queue = queue.Queue()
        self._preview_photo = None
        self._worker = None
        self._poll_job = None
        self._polling = False
        self._processed_ok = 0
        self._processed_total = 0
        self._recognized_session = 0
        self._saved_session = 0
        self._dep_error_shown = False

        self.columnconfigure(0, weight=3, minsize=420)
        self.columnconfigure(1, weight=5)
        self.rowconfigure(1, weight=1)

        self._build_header()
        self._build_queue()
        self._build_results()

    # =================================================================
    # ВЕРХНЯЯ ЧАСТЬ
    # =================================================================

    def _build_header(self):
        header = PageHeader(
            self,
            "Распознавание фотографий",
            "Загрузите снимки автомобилей — система найдёт номер, "
            "определит страну, тип и регион, а затем сохранит запись в базу.",
        )
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 18))

        FlatButton(
            header.actions, text="Добавить папку",
            command=self.add_folder, kind="secondary",
        ).pack(side="right", padx=(8, 0))

        FlatButton(
            header.actions, text="Добавить фото",
            command=self.add_files, kind="primary", icon="+",
        ).pack(side="right")

    # =================================================================
    # ОЧЕРЕДЬ
    # =================================================================

    def _build_queue(self):
        card = Card(self)
        card.grid(row=1, column=0, sticky="nsew", padx=(0, 16))

        head = tk.Frame(card.body, bg=COLORS["surface"])
        head.pack(fill="x")

        tk.Label(
            head, text="Очередь обработки", bg=COLORS["surface"],
            fg=COLORS["text"], font=font(12, "bold"),
        ).pack(side="left")

        self.queue_badge = Badge(head, "0 файлов")
        self.queue_badge.pack(side="right")

        # --- зона добавления ------------------------------------------
        self.drop_canvas = tk.Canvas(
            card.body, height=104, bg=COLORS["surface_alt"],
            highlightthickness=0, bd=0, cursor="hand2",
        )
        self.drop_canvas.pack(fill="x", pady=(14, 12))
        self.drop_canvas.bind("<Configure>", self._draw_drop_zone)
        self.drop_canvas.bind("<Button-1>", lambda _e: self.add_files())
        self.drop_canvas.bind(
            "<Enter>", lambda _e: self.drop_canvas.configure(bg=COLORS["accent_soft"])
        )
        self.drop_canvas.bind(
            "<Leave>", lambda _e: self.drop_canvas.configure(bg=COLORS["surface_alt"])
        )

        # --- таблица очереди -----------------------------------------
        table_box = tk.Frame(card.body, bg=COLORS["surface"])
        table_box.pack(fill="both", expand=True)

        columns = ("num", "file", "status")
        self.queue_tree = ttk.Treeview(
            table_box, columns=columns, show="headings",
            selectmode="browse", height=7,
        )
        self.queue_tree.heading("num", text="#")
        self.queue_tree.heading("file", text="Файл")
        self.queue_tree.heading("status", text="Статус")
        self.queue_tree.column("num", width=36, anchor="center", stretch=False)
        self.queue_tree.column("file", width=230, anchor="w")
        self.queue_tree.column("status", width=120, anchor="w")

        scroll = ttk.Scrollbar(
            table_box, orient="vertical", command=self.queue_tree.yview,
        )
        self.queue_tree.configure(yscrollcommand=scroll.set)
        self.queue_tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        self.queue_tree.tag_configure("queued", foreground=COLORS["text_soft"])
        self.queue_tree.tag_configure("done", foreground=COLORS["success"])
        self.queue_tree.tag_configure("error", foreground=COLORS["danger"])
        self.queue_tree.tag_configure("skip", foreground=COLORS["muted"])
        self.queue_tree.tag_configure("cancelled", foreground=COLORS["muted"])

        # --- настройки ------------------------------------------------
        options = tk.Frame(card.body, bg=COLORS["surface"])
        options.pack(fill="x", pady=(10, 0))

        self.skip_processed = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            options,
            text="Пропускать уже обработанные фото",
            variable=self.skip_processed,
            style="TCheckbutton",
        ).pack(side="left")

        # --- прогресс -------------------------------------------------
        self.stage_label = tk.Label(
            card.body, text="Файлы ещё не добавлены",
            bg=COLORS["surface"], fg=COLORS["muted"],
            font=font(8), anchor="w",
        )
        self.stage_label.pack(fill="x", pady=(12, 5))

        self.progress = ttk.Progressbar(
            card.body, style="Accent.Horizontal.TProgressbar",
            mode="determinate", maximum=100,
        )
        self.progress.pack(fill="x")

        self.progress_label = tk.Label(
            card.body, text="0 / 0",
            bg=COLORS["surface"], fg=COLORS["muted"],
            font=font(8), anchor="e",
        )
        self.progress_label.pack(fill="x", pady=(5, 0))

        # --- кнопки ---------------------------------------------------
        actions = tk.Frame(card.body, bg=COLORS["surface"])
        actions.pack(fill="x", pady=(14, 0))

        self.start_button = FlatButton(
            actions, text="Начать распознавание",
            command=self.start, kind="primary",
        )
        self.start_button.pack(side="left", fill="x", expand=True)

        self.stop_button = FlatButton(
            actions, text="Остановить",
            command=self.stop, kind="danger-soft",
        )
        self.stop_button.set_enabled(False)
        self.stop_button.pack(side="left", padx=(8, 0))

        self.clear_button = FlatButton(
            actions, text="Очистить",
            command=self.clear_files, kind="secondary",
        )
        self.clear_button.pack(side="left", padx=(8, 0))

    def _draw_drop_zone(self, _event=None):
        canvas = self.drop_canvas
        canvas.delete("all")
        width = max(canvas.winfo_width(), 100)
        height = max(canvas.winfo_height(), 100)

        canvas.create_rectangle(
            7, 7, width - 7, height - 7,
            outline=COLORS["border_strong"], dash=(5, 4), width=1,
        )
        canvas.create_text(
            width / 2, height / 2 - 13,
            text="＋  Добавить фотографии",
            fill=COLORS["accent"], font=font(11, "bold"),
        )
        canvas.create_text(
            width / 2, height / 2 + 12,
            text="JPG · PNG · WEBP · BMP    нажмите для выбора",
            fill=COLORS["muted"], font=font(8),
        )

    # =================================================================
    # РЕЗУЛЬТАТЫ
    # =================================================================

    def _build_results(self):
        wrapper = tk.Frame(self, bg=COLORS["bg"])
        wrapper.grid(row=1, column=1, sticky="nsew")
        wrapper.columnconfigure(0, weight=1)
        wrapper.rowconfigure(1, weight=1)

        # --- последний результат --------------------------------------
        result_card = Card(wrapper, padding=16)
        result_card.grid(row=0, column=0, sticky="ew", pady=(0, 16))

        preview_box = tk.Frame(
            result_card.body, bg="#0C1524", width=280, height=158,
        )
        preview_box.pack(side="left")
        preview_box.pack_propagate(False)

        self.preview_label = tk.Label(
            preview_box,
            text="Здесь появится\nраспознанный номер",
            bg="#0C1524",
            fg="#5E718C",
            font=font(9),
            justify="center",
        )
        self.preview_label.pack(fill="both", expand=True, padx=6, pady=6)

        info = tk.Frame(result_card.body, bg=COLORS["surface"])
        info.pack(side="left", fill="both", expand=True, padx=(18, 0))

        tk.Label(
            info, text="ПОСЛЕДНИЙ РЕЗУЛЬТАТ", bg=COLORS["surface"],
            fg=COLORS["muted"], font=font(8, "bold"), anchor="w",
        ).pack(anchor="w")

        self.result_number = tk.Label(
            info, text="—", bg=COLORS["surface"], fg=COLORS["text"],
            font=font(24, "bold"), anchor="w",
        )
        self.result_number.pack(anchor="w", pady=(4, 4))

        badges = tk.Frame(info, bg=COLORS["surface"])
        badges.pack(anchor="w")
        self.result_type_badge = Badge(
            badges, "тип не определён",
            fg=COLORS["muted"], bg=COLORS["surface_sunken"],
        )
        self.result_type_badge.pack(side="left")
        self.result_country_badge = Badge(
            badges, "—",
            fg=COLORS["accent"], bg=COLORS["accent_soft"],
        )
        self.result_country_badge.pack(side="left", padx=(6, 0))

        self.result_region = tk.Label(
            info, text="Регион: —", bg=COLORS["surface"],
            fg=COLORS["muted"], font=font(9), anchor="w",
        )
        self.result_region.pack(anchor="w", pady=(10, 0))

        self.result_meta = tk.Label(
            info, text="Уверенность OCR: —", bg=COLORS["surface"],
            fg=COLORS["muted"], font=font(9), anchor="w",
        )
        self.result_meta.pack(anchor="w", pady=(3, 0))

        self.result_saved = tk.Label(
            info, text="", bg=COLORS["surface"],
            fg=COLORS["success"], font=font(9, "bold"), anchor="w",
        )
        self.result_saved.pack(anchor="w", pady=(8, 0))

        # --- таблица результатов сессии -------------------------------
        table_card = Card(wrapper)
        table_card.grid(row=1, column=0, sticky="nsew")

        table_head = tk.Frame(table_card.body, bg=COLORS["surface"])
        table_head.pack(fill="x", pady=(0, 10))

        tk.Label(
            table_head, text="Результаты сессии", bg=COLORS["surface"],
            fg=COLORS["text"], font=font(12, "bold"),
        ).pack(side="left")

        self.session_stats = tk.Label(
            table_head, text="Распознано: 0   ·   Добавлено в базу: 0",
            bg=COLORS["surface"], fg=COLORS["muted"], font=font(9),
        )
        self.session_stats.pack(side="right")

        columns = ("file", "number", "type", "region", "status")
        self.results_tree = ttk.Treeview(
            table_card.body, columns=columns, show="headings",
            selectmode="browse", height=8,
        )
        headings = {
            "file": ("Файл", 150, "w"),
            "number": ("Номер", 110, "w"),
            "type": ("Тип", 130, "w"),
            "region": ("Регион", 150, "w"),
            "status": ("Статус", 120, "w"),
        }
        for key, (title, width, anchor) in headings.items():
            self.results_tree.heading(key, text=title)
            self.results_tree.column(key, width=width, anchor=anchor)

        scroll = ttk.Scrollbar(
            table_card.body, orient="vertical",
            command=self.results_tree.yview,
        )
        self.results_tree.configure(yscrollcommand=scroll.set)
        self.results_tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        self.results_tree.tag_configure("recognized", foreground=COLORS["success"])
        self.results_tree.tag_configure("no_plate", foreground=COLORS["warning"])
        self.results_tree.tag_configure("unrecognized", foreground=COLORS["muted"])
        self.results_tree.tag_configure("cancelled", foreground=COLORS["muted"])
        self.results_tree.tag_configure("error", foreground=COLORS["danger"])

    # =================================================================
    # ДОБАВЛЕНИЕ ФАЙЛОВ
    # =================================================================

    def add_files(self):
        if self.is_running:
            return
        paths = filedialog.askopenfilenames(
            parent=self, title="Выберите фотографии", filetypes=IMAGE_TYPES,
        )
        if paths:
            self._add_paths([Path(item) for item in paths])

    def add_folder(self):
        if self.is_running:
            return
        folder = filedialog.askdirectory(
            parent=self, title="Выберите папку с фотографиями",
        )
        if folder:
            self._add_paths([Path(folder)])

    def _add_paths(self, paths):
        new_files = PlateAnalyzer.collect_images(paths)
        existing = {str(item.resolve()).lower() for item in self.files}
        added = 0
        for item in new_files:
            key = str(item.resolve()).lower()
            if key in existing:
                continue
            existing.add(key)
            self.files.append(item)
            index = len(self.files) - 1
            self.queue_tree.insert(
                "", "end", iid=str(index),
                values=(index + 1, short_path(item.name, 40), "В очереди"),
                tags=("queued",),
            )
            added += 1

        self._update_queue_badge()
        if added:
            self.stage_label.configure(
                text=f"Добавлено файлов: {added}. Можно запускать распознавание."
            )
        elif new_files:
            self.stage_label.configure(text="Эти файлы уже есть в очереди.")

    def clear_files(self):
        if self.is_running:
            return
        self.files.clear()
        for item in self.queue_tree.get_children():
            self.queue_tree.delete(item)
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        self._update_queue_badge()
        self.progress["value"] = 0
        self.progress_label.configure(text="0 / 0")
        self.stage_label.configure(text="Файлы ещё не добавлены")
        self._reset_result_card()
        self._processed_ok = 0
        self.session_stats.configure(
            text="Распознано: 0   ·   Добавлено в базу: 0"
        )

    def _update_queue_badge(self):
        count = len(self.files)
        word = "файл" if count % 10 == 1 and count % 100 != 11 else (
            "файла" if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14)
            else "файлов"
        )
        self.queue_badge.configure(text=f"{count} {word}")

    # =================================================================
    # ЗАПУСК И ПОТОК ОБРАБОТКИ
    # =================================================================

    def start(self):
        if self.is_running:
            return
        if not self.files:
            messagebox.showinfo(
                "Нет фотографий",
                "Сначала добавьте фотографии или папку с ними.",
                parent=self,
            )
            return

        self.is_running = True
        self._stop_event.clear()
        self.app.set_busy(True)
        self.start_button.set_enabled(False)
        self.clear_button.set_enabled(False)
        self.stop_button.set_enabled(True)

        self.progress["value"] = 0
        self._processed_ok = 0
        self._processed_total = len(self.files)
        self.progress_label.configure(text=f"0 / {self._processed_total}")
        self.stage_label.configure(text="Подготовка моделей…")

        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        for index in range(len(self.files)):
            if self.queue_tree.exists(str(index)):
                self.queue_tree.item(
                    str(index),
                    values=(
                        index + 1,
                        short_path(self.files[index].name, 40),
                        "В очереди",
                    ),
                    tags=("queued",),
                )

        self._reset_result_card()
        self._recognized_session = 0
        self._saved_session = 0
        self.session_stats.configure(
            text="Распознано: 0   ·   Добавлено в базу: 0"
        )

        files = list(self.files)
        skip_processed = bool(self.skip_processed.get())
        self._polling = True
        self._worker = threading.Thread(
            target=self._worker_loop,
            args=(files, skip_processed),
            daemon=True,
        )
        self._worker.start()
        if self._poll_job is None:
            self._poll_job = self.after(60, self._poll_queue)

    def stop(self):
        if not self.is_running:
            return
        self._stop_event.set()
        self.stage_label.configure(
            text="Останавливаемся… завершаем текущий шаг распознавания."
        )
        self.stop_button.set_enabled(False)
        self.start_button.set_enabled(False)

    def _worker_loop(self, files, skip_processed):
        db = self.app.db
        try:
            self.analyzer.load()
        except Exception as exc:
            self._queue.put(("fatal", str(exc)))
            return

        recognized = 0
        saved = 0
        cancelled = 0
        last_log_time = 0.0

        def log(message):
            nonlocal last_log_time
            now = time.monotonic()
            # Не заваливаем Tk-поток сотнями сообщений: обновляем
            # строку состояния не чаще двух раз в секунду.
            if now - last_log_time < 0.5:
                return
            last_log_time = now
            self._queue.put(
                ("stage", short_path(str(message), 90))
            )

        for index, path in enumerate(files):
            if self._stop_event.is_set():
                break

            display_name = short_path(path.name, 40)
            self._queue.put(("stage", f"Обработка: {display_name}"))

            try:
                resolved = str(path.resolve())

                if skip_processed and db.is_file_processed(resolved):
                    self._queue.put((
                        "step", index, "Пропущен",
                        "Пропущен (уже был обработан)", "skip",
                    ))
                    continue

                result = self.analyzer.process(
                    path,
                    source_path=resolved,
                    log=log,
                    cancel_event=self._stop_event,
                )

                # После отмены не сохраняем текущий результат, чтобы
                # база не пополнялась «в фоне» после нажатия «Стоп».
                if self._stop_event.is_set() or result.status == STATUS_CANCELLED:
                    cancelled += 1
                    self._queue.put((
                        "step", index, "Остановлено", result,
                        "cancelled", None, False,
                    ))
                    break

                if result.status == STATUS_RECOGNIZED:
                    recognized += 1
                    vehicle_id = None
                    is_new = False
                    try:
                        saved_info = db.add_vehicle(result.result, resolved)
                        if saved_info:
                            vehicle_id, is_new = saved_info
                            saved += 1
                    except Exception as exc:  # noqa: BLE001
                        result.error = f"Ошибка записи в БД: {exc}"

                    db.mark_file_processed(resolved, status="done")
                    self._queue.put((
                        "step", index, "Распознан", result, "recognized",
                        vehicle_id, is_new,
                    ))
                elif result.status == STATUS_NO_PLATE:
                    db.mark_file_processed(resolved, status="done")
                    self._queue.put((
                        "step", index, "Номер не найден", result, "no_plate",
                        None, False,
                    ))
                elif result.status == STATUS_UNRECOGNIZED:
                    db.mark_file_processed(resolved, status="done")
                    self._queue.put((
                        "step", index, "Не распознан", result, "unrecognized",
                        None, False,
                    ))
                else:
                    db.mark_file_processed(
                        resolved, status="error", error=result.error,
                    )
                    self._queue.put((
                        "step", index, "Ошибка", result, "error", None, False,
                    ))

            except Exception as exc:  # noqa: BLE001
                try:
                    db.mark_file_processed(
                        str(path.resolve()), status="error", error=str(exc),
                    )
                except Exception:
                    pass
                self._queue.put((
                    "step", index, "Ошибка", None, "error", None, False,
                    str(exc),
                ))

        self._queue.put((
            "done",
            {
                "recognized": recognized,
                "saved": saved,
                "cancelled": cancelled,
                "stopped": self._stop_event.is_set(),
                "total": len(files),
            },
        ))

    # =================================================================
    # ОБРАБОТКА СОБЫТИЙ ИЗ ПОТОКА
    # =================================================================

    def _poll_queue(self):
        """
        Забирает события из очереди, но не блокирует интерфейс.

        Важно: цикл опроса перезапускается в finally даже при падении
        обработчика. Раньше одно исключение в Tk-колбэке навсегда
        останавливало опрос — рабочий поток продолжал писать в базу,
        а таблица результатов больше не обновлялась.
        """
        self._poll_job = None
        try:
            for _ in range(120):
                try:
                    event = self._queue.get_nowait()
                except queue.Empty:
                    break

                try:
                    self._handle_event(event)
                except Exception as exc:  # noqa: BLE001
                    traceback.print_exc()
                    try:
                        self.stage_label.configure(
                            text=f"Ошибка обновления интерфейса: {exc}"
                        )
                    except Exception:
                        pass
        finally:
            if self._polling or not self._queue.empty():
                self._poll_job = self.after(60, self._poll_queue)

    def _handle_event(self, event):
        kind = event[0]

        if kind == "log":
            _, _index, message = event
            self.stage_label.configure(text=short_path(message, 80))

        elif kind == "stage":
            self.stage_label.configure(text=short_path(event[1], 80))

        elif kind == "step":
            self._handle_step(event)

        elif kind == "fatal":
            self._polling = False
            self.is_running = False
            self._finish_ui()
            self.app.set_busy(False)
            self.stage_label.configure(text="Не удалось загрузить модели")
            messagebox.showerror(
                "Не хватает зависимостей",
                event[1],
                parent=self,
            )

        elif kind == "done":
            self._polling = False
            self.is_running = False
            self._finish_ui()
            info = event[1]
            cancelled = info.get("cancelled", 0)
            if info["stopped"]:
                self.stage_label.configure(
                    text=(
                        f"Остановлено: обработано {self._processed_ok} "
                        f"из {info['total']} файлов."
                    )
                )
                self.app.set_busy(False, "Обработка остановлена")
            else:
                self.stage_label.configure(
                    text=(
                        f"Готово: распознано {info['recognized']} из "
                        f"{info['total']}, сохранено в базе {info['saved']}."
                    )
                )
                self.app.set_busy(
                    False,
                    f"Обработано файлов: {info['total']}",
                )

            if cancelled:
                self.app.set_status_text(
                    "Обработка остановлена, текущий файл не сохранён"
                )
            self.app.refresh_global()

    def _handle_step(self, event):
        (_, index, status_text, payload, tag, vehicle_id, is_new) = event[:7]
        error = event[7] if len(event) > 7 else None

        if index < 0 or index >= len(self.files):
            return

        if self.queue_tree.exists(str(index)):
            self.queue_tree.item(
                str(index),
                values=(
                    index + 1,
                    short_path(self.files[index].name, 40),
                    status_text,
                ),
                tags=(tag,),
            )
            self.queue_tree.see(str(index))

        self._processed_ok += 1
        self.progress["value"] = (
            self._processed_ok / self._processed_total * 100
            if self._processed_total
            else 0
        )
        self.progress_label.configure(
            text=f"{self._processed_ok} / {self._processed_total}"
        )

        number = "—"
        type_text = "—"
        region = "—"
        file_name = short_path(self.files[index].name, 28)

        if payload is not None and hasattr(payload, "result") and payload.result:
            result = payload.result
            number = result.get("number") or "—"
            type_text = type_label(result.get("type"))
            region = result.get("region") or result.get("region_code") or "—"

        if payload is not None and getattr(payload, "result", None):
            self.results_tree.insert(
                "", "end",
                values=(file_name, number, type_text, region, status_text),
                tags=(tag,),
            )
        else:
            self.results_tree.insert(
                "", "end",
                values=(file_name, "—", "—", "—", status_text),
                tags=(tag,),
            )

        if tag == "recognized" and payload is not None and payload.result:
            self._show_result(
                payload, vehicle_id=vehicle_id, is_new=is_new,
            )

        if tag == "recognized":
            self._recognized_session += 1
            if vehicle_id is not None:
                self._saved_session += 1
            self.session_stats.configure(
                text=(
                    f"Распознано: {self._recognized_session}   ·   "
                    f"Добавлено в базу: {self._saved_session}"
                )
            )

    # =================================================================
    # КАРТОЧКА РЕЗУЛЬТАТА
    # =================================================================

    def _show_result(self, analysis, vehicle_id=None, is_new=False):
        result = analysis.result or {}
        self.result_number.configure(text=result.get("number") or "—")

        self.result_type_badge.configure(
            text=type_label(result.get("type")),
            fg=COLORS["purple"],
            bg=COLORS["purple_soft"],
        )
        self.result_country_badge.configure(
            text=result.get("country") or result.get("country_code") or "—",
        )

        region = result.get("region")
        region_code = result.get("region_code")
        if region and region_code:
            region_text = f"Регион: {region} · код {region_code}"
        elif region:
            region_text = f"Регион: {region}"
        elif region_code:
            region_text = f"Регион: код {region_code}"
        else:
            region_text = "Регион: не определён"
        self.result_region.configure(text=region_text)

        self.result_meta.configure(
            text=(
                f"Уверенность OCR: {analysis.confidence:.2f}   ·   "
                f"Тип: {result.get('type') or '—'}"
            )
        )

        if vehicle_id is not None:
            self.result_saved.configure(
                text=(
                    f"Сохранено в базе · ID {vehicle_id}"
                    if is_new
                    else f"Автомобиль уже в базе · ID {vehicle_id}"
                ),
                fg=COLORS["success"] if is_new else COLORS["muted"],
            )
        else:
            self.result_saved.configure(text="")

        photo = load_photo(analysis.crop_path, 268, 146)
        if photo is not None:
            self._preview_photo = photo
            self.preview_label.configure(image=photo, text="")
        else:
            self._reset_preview()

    def _reset_preview(self):
        self._preview_photo = None
        self.preview_label.configure(
            image="",
            text="Здесь появится\nраспознанный номер",
        )

    def _reset_result_card(self):
        self.result_number.configure(text="—")
        self.result_type_badge.configure(
            text="тип не определён",
            fg=COLORS["muted"], bg=COLORS["surface_sunken"],
        )
        self.result_country_badge.configure(text="—")
        self.result_region.configure(text="Регион: —")
        self.result_meta.configure(text="Уверенность OCR: —")
        self.result_saved.configure(text="")
        self._reset_preview()

    def _finish_ui(self):
        self.start_button.set_enabled(True)
        self.clear_button.set_enabled(True)
        self.stop_button.set_enabled(False)

    # =================================================================
    # ЖИЗНЕННЫЙ ЦИКЛ
    # =================================================================

    def on_show(self):
        self.app.refresh_global()
