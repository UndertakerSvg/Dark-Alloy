import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
import sys
import threading
import json
from pathlib import Path
from typing import Any, List, Dict, Optional, Tuple

try:
    # noinspection PyProtectedMember
    _MEIPASS = sys._MEIPASS
except AttributeError:
    _MEIPASS = None

vlc_ext_path: str = ""
vlc_plugins_path: Optional[str] = None

if getattr(sys, 'frozen', False) and _MEIPASS:
    base_dir = _MEIPASS
    possible_path_1 = os.path.join(base_dir, "_internal")
    if os.path.exists(os.path.join(possible_path_1, "libvlc.dll")):
        vlc_ext_path = possible_path_1
else:
    vlc_ext_path = r"C:\Program Files\VideoLAN\VLC"

if not vlc_ext_path or not os.path.exists(os.path.join(vlc_ext_path, "libvlc.dll")):
    system_vlc = r"C:\Program Files\VideoLAN\VLC"
    if os.path.exists(system_vlc):
        vlc_ext_path = system_vlc

if os.name == 'nt' and vlc_ext_path and os.path.exists(vlc_ext_path):
    try:
        # noinspection PyUnresolvedReferences
        os.add_dll_directory(vlc_ext_path)
    except AttributeError:
        os.environ['PATH'] = vlc_ext_path + os.path.pathsep + os.environ['PATH']
    except Exception:
        pass

    potential_plugins = os.path.join(vlc_ext_path, "plugins")
    if os.path.exists(potential_plugins):
        vlc_plugins_path = f"--plugin-path={potential_plugins}"

import vlc  # type: ignore


class VideoPlayer:
    def __init__(self, root: tk.Tk) -> None:
        self.root: tk.Tk = root
        self.root.title("Dark Alloy Pro")
        self.root.geometry("1200x800")

        self.bg_color: str = "#0a0a0a"
        self.panel_color: str = "#141414"
        self.accent_color: str = "#2a2a2a"
        self.active_color: str = "#3a3a3a"
        self.text_color: str = "#ffffff"

        self.root.configure(bg=self.bg_color)
        self.setup_styles()

        self.video_path: str = ""
        self.playing: bool = False
        self.is_fullscreen: bool = False
        self.video_files: List[str] = []
        self.current_index: int = -1
        self.last_volume: int = 50
        self.history_file: str = os.path.join(os.path.expanduser("~"), "dark_alloy_history.json")
        self.video_history: Dict[str, int] = self.load_history()

        self.fullscreen_control_visible: bool = False
        self.mouse_hide_timer: Optional[str] = None
        self.saved_sidebar_width: int = 320

        self.search_paths: List[str] = [
            os.path.join(Path.home(), "Videos"),
            os.path.join(Path.home(), "Видео"),
            os.path.join(Path.home(), "Desktop"),
        ]

        self.search_var: tk.StringVar = tk.StringVar()

        # Объявление элементов интерфейса
        self.top_frame: Optional[ttk.Frame] = None
        self.paned_window: Optional[tk.PanedWindow] = None
        self.left_frame: Optional[ttk.Frame] = None
        self.right_frame: Optional[ttk.Frame] = None
        self.control_frame: Optional[ttk.Frame] = None
        self.open_buttons_frame: Optional[ttk.Frame] = None
        self.fullscreen_btn: Optional[ttk.Button] = None

        self.video_listbox: tk.Listbox = tk.Listbox()
        self.video_frame: tk.Frame = tk.Frame()
        self.play_button: ttk.Button = ttk.Button()
        self.progress_var: tk.DoubleVar = tk.DoubleVar()
        self.progress_bar: ttk.Scale = ttk.Scale()
        self.time_label: ttk.Label = ttk.Label()
        self.volume_var: tk.IntVar = tk.IntVar(value=50)
        self.volume_scale: ttk.Scale = ttk.Scale()

        self.create_widgets()
        self.scan_videos()

        vlc_args: List[str] = []
        if vlc_plugins_path:
            vlc_args.append(vlc_plugins_path)

        self.instance: vlc.Instance = vlc.Instance(*vlc_args)
        self.player: vlc.MediaPlayer = self.instance.media_player_new()

        self.setup_bindings()
        self.root.focus_set()

    def setup_styles(self) -> None:
        style = ttk.Style()
        style.theme_use("default")

        style.configure("TFrame", background=self.bg_color)
        style.configure("Left.TFrame", background=self.panel_color)
        style.configure("Control.TFrame", background=self.panel_color)
        style.configure("Top.TFrame", background=self.panel_color)

        style.configure("TLabel", background=self.panel_color, foreground=self.text_color, font=("Segoe UI", 10))
        style.configure("Time.TLabel", background=self.panel_color, foreground="#aaaaaa",
                        font=("Segoe UI Semibold", 10))

        style.configure("TButton", background=self.accent_color, foreground=self.text_color,
                        borderwidth=0, focuscolor="none", font=("Segoe UI", 10, "bold"), padding=6)

        style.configure("Compact.TButton", background=self.accent_color, foreground=self.text_color,
                        borderwidth=0, focuscolor="none", font=("Segoe UI", 8), padding=(4, 2))

        style.configure("Menu.TButton", background=self.accent_color, foreground=self.text_color,
                        borderwidth=0, focuscolor="none", font=("Segoe UI", 9, "bold"), padding=(6, 3))

        style.configure("Top.TButton", background=self.accent_color, foreground=self.text_color,
                        borderwidth=0, focuscolor="none", font=("Segoe UI", 9), padding=(10, 4))

        style.configure("Fullscreen.TButton", background=self.accent_color, foreground=self.text_color,
                        borderwidth=0, focuscolor="none", font=("Segoe UI", 10), padding=(6, 3))

        style.map("TButton", background=[("active", self.active_color), ("pressed", self.active_color)])
        style.map("Compact.TButton", background=[("active", self.active_color), ("pressed", self.active_color)])
        style.map("Menu.TButton", background=[("active", self.active_color), ("pressed", self.active_color)])
        style.map("Top.TButton", background=[("active", self.active_color), ("pressed", self.active_color)])
        style.map("Fullscreen.TButton", background=[("active", self.active_color), ("pressed", self.active_color)])

        style.configure("TEntry", fieldbackground=self.accent_color, foreground=self.text_color,
                        insertcolor="white", borderwidth=0, font=("Segoe UI", 10))

        style.configure("Horizontal.TScale", background=self.panel_color, troughcolor=self.accent_color,
                        sliderthickness=12)
        style.map("Horizontal.TScale", background=[("active", self.active_color)])

        style.configure("Vertical.TScrollbar", background=self.accent_color, troughcolor=self.panel_color,
                        arrowcolor="white", borderwidth=0, relief="flat")

    def setup_bindings(self) -> None:
        self.root.bind("<F11>", lambda event: self.toggle_fullscreen())
        self.root.bind("<Escape>", lambda event: self.exit_fullscreen())
        self.video_frame.bind("<Double-1>", lambda event: self.toggle_fullscreen())
        self.root.bind("<Motion>", self.on_mouse_move)

        self.root.bind("<space>", lambda event: self.play_pause())
        self.root.bind("<Left>", lambda event: self.rewind())
        self.root.bind("<Right>", lambda event: self.forward())
        self.root.bind("<Up>", lambda event: self.change_volume_step(5))
        self.root.bind("<Down>", lambda event: self.change_volume_step(-5))
        self.root.bind("<m>", lambda event: self.toggle_mute())
        self.root.bind("<M>", lambda event: self.toggle_mute())

    def create_widgets(self) -> None:
        # Верхнее меню с кнопками
        self.top_frame = ttk.Frame(self.root, style="Top.TFrame")
        self.top_frame.pack(fill="x", side="top", padx=10, pady=(10, 0))

        ttk.Button(self.top_frame, text="📺 Войти в полноэкранный режим (F11)",
                   command=self.toggle_fullscreen, style="Top.TButton").pack(side="left", padx=(5, 5), pady=4)
        ttk.Button(self.top_frame, text="❌ Выход (Esc)",
                   command=self.handle_exit_button, style="Top.TButton").pack(side="left", padx=5, pady=4)

        # Главный сплиттер
        self.paned_window = tk.PanedWindow(
            self.root, orient=tk.HORIZONTAL, bd=0,
            bg=self.bg_color, sashwidth=6, sashpad=2, relief="flat"
        )
        self.paned_window.pack(fill="both", expand=True, padx=10, pady=10)

        # Сайдбар (Левая панель)
        self.left_frame = ttk.Frame(self.paned_window, style="Left.TFrame")
        self.paned_window.add(self.left_frame, width=self.saved_sidebar_width, minsize=0)

        self.open_buttons_frame = ttk.Frame(self.left_frame, style="Left.TFrame")
        self.open_buttons_frame.pack(fill="x", pady=(5, 10), padx=5)

        ttk.Button(self.open_buttons_frame, text="📁 Файл", command=self.open_file).pack(side="left", expand=True,
                                                                                        fill="x", padx=(0, 4))
        ttk.Button(self.open_buttons_frame, text="📂 Папка", command=self.open_folder).pack(side="right", expand=True,
                                                                                           fill="x", padx=(4, 0))

        search_frame = ttk.Frame(self.left_frame, style="Left.TFrame")
        search_frame.pack(fill="x", pady=(0, 10), padx=5)

        self.search_var.trace_add("write", self.filter_videos)
        search_entry = ttk.Entry(search_frame, textvariable=self.search_var)
        search_entry.pack(side="left", fill="x", expand=True, padx=(0, 6), ipady=4)

        ttk.Button(search_frame, text="Поиск", command=self.scan_videos).pack(side="right")

        list_frame = ttk.Frame(self.left_frame, style="Left.TFrame")
        list_frame.pack(fill="both", expand=True, pady=(0, 5), padx=5)

        scrollbar = ttk.Scrollbar(list_frame, orient="vertical")
        scrollbar.pack(side="right", fill="y")

        self.video_listbox = tk.Listbox(
            list_frame, yscrollcommand=scrollbar.set, bg=self.panel_color, fg="#cccccc",
            selectbackground=self.accent_color, selectforeground=self.text_color,
            highlightbackground=self.panel_color, activestyle="none", bd=0,
            font=("Segoe UI Semibold", 10)
        )
        self.video_listbox.pack(fill="both", expand=True)
        scrollbar.config(command=self.video_listbox.yview)
        self.video_listbox.bind('<<ListboxSelect>>', lambda event: self.on_video_select())

        # Правая часть (Плеер)
        self.right_frame = ttk.Frame(self.paned_window, style="TFrame")
        self.paned_window.add(self.right_frame, minsize=200)

        self.video_frame = tk.Frame(self.right_frame, bg="#000000", bd=0, highlightthickness=0)
        self.video_frame.pack(fill="both", expand=True)

        self.control_frame = ttk.Frame(self.right_frame, style="Control.TFrame")
        self.control_frame.pack(fill="x", pady=(10, 0), ipady=8)

        # Контроллеры воспроизведения
        ttk.Button(self.control_frame, text="⏮", command=self.prev_video, style="Compact.TButton").pack(side="left",
                                                                                                        padx=2)
        ttk.Button(self.control_frame, text="⏪", command=self.rewind, style="Compact.TButton").pack(side="left", padx=2)
        self.play_button = ttk.Button(self.control_frame, text="▶", command=self.play_pause, style="Compact.TButton")
        self.play_button.pack(side="left", padx=2)
        ttk.Button(self.control_frame, text="⏩", command=self.forward, style="Compact.TButton").pack(side="left",
                                                                                                     padx=2)
        ttk.Button(self.control_frame, text="⏭", command=self.next_video, style="Compact.TButton").pack(side="left",
                                                                                                        padx=2)

        ttk.Button(self.control_frame, text="⚡ Скорость", command=self.show_speed_menu, style="Menu.TButton").pack(
            side="left", padx=3)
        ttk.Button(self.control_frame, text="🔊 Дорожка", command=self.show_audio_menu, style="Menu.TButton").pack(
            side="left", padx=3)
        ttk.Button(self.control_frame, text="📝 Субтитры", command=self.show_subtitle_menu, style="Menu.TButton").pack(
            side="left", padx=3)

        # Таймлайн
        self.progress_bar = ttk.Scale(self.control_frame, from_=0, to=100, variable=self.progress_var,
                                      command=self.on_progress_change, style="Horizontal.TScale")
        self.progress_bar.pack(side="left", fill="x", expand=True, padx=8)

        # Время
        self.time_label = ttk.Label(self.control_frame, text="00:00 / 00:00", style="Time.TLabel")
        self.time_label.pack(side="right", padx=8)

        # Громкость
        ttk.Label(self.control_frame, text="🔊", style="Time.TLabel").pack(side="right", padx=(4, 0))
        self.volume_scale = ttk.Scale(self.control_frame, from_=0, to=100, variable=self.volume_var,
                                      command=self.on_volume_change, orient="horizontal", length=70,
                                      style="Horizontal.TScale")
        self.volume_scale.pack(side="right", padx=(0, 4))

        self.fullscreen_btn = ttk.Button(self.control_frame, text="📺", command=self.toggle_fullscreen,
                                         style="Fullscreen.TButton")
        self.fullscreen_btn.pack(side="right", padx=(8, 4))

    def handle_exit_button(self) -> None:
        if self.is_fullscreen:
            self.exit_fullscreen()
        else:
            self.close_application()

    def on_mouse_move(self, event: tk.Event) -> None:
        if self.is_fullscreen and self.control_frame and self.fullscreen_btn:
            self.root.config(cursor="")
            screen_height = self.root.winfo_height()

            if event.y >= (screen_height - 80):
                if not self.fullscreen_control_visible:
                    self.fullscreen_btn.pack_forget()
                    self.control_frame.place(relx=0.0, rely=1.0, anchor="sw", relwidth=1.0, height=45)
                    self.control_frame.lift()
                    self.fullscreen_control_visible = True

                if self.mouse_hide_timer:
                    self.root.after_cancel(self.mouse_hide_timer)
                    self.mouse_hide_timer = None
            else:
                if not self.mouse_hide_timer:
                    self.mouse_hide_timer = self.root.after(2000, self.hide_controls_and_cursor)

    def hide_controls_and_cursor(self) -> None:
        if self.is_fullscreen:
            if self.fullscreen_control_visible and self.control_frame:
                self.control_frame.place_forget()
                self.fullscreen_control_visible = False
            if self.playing:
                self.root.config(cursor="none")
            self.mouse_hide_timer = None

    def toggle_fullscreen(self) -> None:
        if not self.is_fullscreen and self.left_frame and self.top_frame and self.paned_window and self.control_frame:
            self.saved_sidebar_width = self.left_frame.winfo_width()

            self.top_frame.pack_forget()
            self.root.attributes("-fullscreen", True)
            self.is_fullscreen = True

            self.paned_window.sash_place(0, 0, 0)
            self.paned_window.paneconfigure(self.left_frame, width=0)

            self.control_frame.pack_forget()
            self.hide_controls_and_cursor()
        else:
            self.exit_fullscreen()

    def exit_fullscreen(self) -> None:
        if self.is_fullscreen and self.top_frame and self.paned_window and self.control_frame and self.fullscreen_btn:
            self.root.attributes("-fullscreen", False)
            self.is_fullscreen = False
            self.root.config(cursor="")

            if self.mouse_hide_timer:
                self.root.after_cancel(self.mouse_hide_timer)
                self.mouse_hide_timer = None

            self.control_frame.place_forget()
            self.fullscreen_control_visible = False

            self.top_frame.pack(fill="x", side="top", padx=10, pady=(10, 0))

            self.paned_window.paneconfigure(self.left_frame, width=self.saved_sidebar_width)
            self.paned_window.sash_place(0, self.saved_sidebar_width, 0)

            self.control_frame.pack(fill="x", pady=(10, 0), ipady=8)
            self.fullscreen_btn.pack(side="right", padx=(8, 4))

            self.root.focus_set()

    def show_speed_menu(self) -> None:
        menu = tk.Menu(self.root, tearoff=0, bg=self.panel_color, fg=self.text_color,
                       activebackground=self.accent_color)
        speeds = [0.5, 1.0, 1.25, 1.5, 2.0]
        for s in speeds:
            menu.add_command(label=f"x{s}", command=lambda speed=s: self.player.set_rate(speed))
        menu.post(self.root.winfo_pointerx(), self.root.winfo_pointery())

    def show_audio_menu(self) -> None:
        menu = tk.Menu(self.root, tearoff=0, bg=self.panel_color, fg=self.text_color,
                       activebackground=self.accent_color)
        tracks = self.player.audio_get_track_description()
        current_track = self.player.audio_get_track()
        if tracks:
            for track_id, track_name in tracks:
                name_str = track_name.decode('utf-8', errors='ignore') if isinstance(track_name, bytes) else track_name
                mark = " ✓ " if track_id == current_track else "   "
                menu.add_command(label=f"{mark}{name_str}",
                                 command=lambda t_id=track_id: self.player.audio_set_track(t_id))
        else:
            menu.add_command(label="Дорожки не найдены", state="disabled")
        menu.post(self.root.winfo_pointerx(), self.root.winfo_pointery())

    def show_subtitle_menu(self) -> None:
        menu = tk.Menu(self.root, tearoff=0, bg=self.panel_color, fg=self.text_color,
                       activebackground=self.accent_color)
        menu.add_command(label="📁 Загрузить внешние (.srt)", command=self.load_external_subtitles)
        menu.add_separator()

        tracks = self.player.video_get_spu_description()
        current_track = self.player.video_get_spu()
        if tracks:
            for track_id, track_name in tracks:
                name_str = track_name.decode('utf-8', errors='ignore') if isinstance(track_name, bytes) else track_name
                mark = " ✓ " if track_id == current_track else "   "
                menu.add_command(label=f"{mark}{name_str}",
                                 command=lambda t_id=track_id: self.player.video_set_spu(t_id))
        else:
            menu.add_command(label="Встроенных субтитров нет", state="disabled")
        menu.post(self.root.winfo_pointerx(), self.root.winfo_pointery())

    def load_external_subtitles(self) -> None:
        sub_file = filedialog.askopenfilename(title="Выберите субтитры", filetypes=[("Subtitles", "*.srt *.ass")])
        if sub_file and self.player:
            self.player.video_set_subtitle_file(sub_file)

    def change_volume_step(self, step: int) -> None:
        new_vol = max(0, min(100, self.volume_var.get() + step))
        self.volume_var.set(new_vol)
        self.on_volume_change(str(new_vol))

    def toggle_mute(self) -> None:
        if self.volume_var.get() > 0:
            self.last_volume = self.volume_var.get()
            self.volume_var.set(0)
            self.on_volume_change("0")
        else:
            self.volume_var.set(self.last_volume)
            self.on_volume_change(str(self.last_volume))

    def load_history(self) -> Dict[str, int]:
        if os.path.exists(self.history_file):
            try:
                with open(self.history_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except (OSError, json.JSONDecodeError):
                return {}
        return {}

    def save_history(self) -> None:
        if self.video_path:
            try:
                self.video_history[self.video_path] = self.player.get_time()
                with open(self.history_file, 'w', encoding='utf-8') as f:
                    json.dump(self.video_history, f, ensure_ascii=False, indent=4)
            except OSError:
                pass

    def scan_videos(self) -> None:
        self.video_files = []
        video_extensions = {'.mp4', '.avi', '.mkv', '.mov', '.wmv', '.flv', '.webm', '.m4v', '.mpg', '.mpeg'}

        def scan_thread() -> None:
            self.video_listbox.delete(0, tk.END)
            self.video_listbox.insert(tk.END, "🔍 Сканирование папок...")
            for search_path in self.search_paths:
                if not os.path.exists(search_path):
                    continue
                try:
                    for root, dirs, files in os.walk(search_path):
                        dirs[:] = [d for d in dirs if not d.startswith('.')]
                        for file in files:
                            if os.path.splitext(file)[1].lower() in video_extensions:
                                full_path = os.path.join(root, file)
                                if full_path not in self.video_files:
                                    self.video_files.append(full_path)
                except (PermissionError, OSError):
                    continue
            self.root.after(0, self.update_list_after_scan)

        threading.Thread(target=scan_thread, daemon=True).start()

    def update_list_after_scan(self) -> None:
        self.video_listbox.delete(0, tk.END)
        for file_path in self.video_files:
            self.video_listbox.insert(tk.END, os.path.basename(file_path))
        if not self.video_files:
            self.video_listbox.insert(tk.END, "Видеофайлы не найдены")

    def filter_videos(self, *args: Any) -> None:
        _ = args
        search_term = self.search_var.get().lower()
        self.video_listbox.delete(0, tk.END)
        filtered = [f for f in self.video_files if search_term in os.path.basename(f).lower()]
        for file_path in filtered:
            self.video_listbox.insert(tk.END, os.path.basename(file_path))

    def on_video_select(self) -> None:
        selection = self.video_listbox.curselection()
        if selection:
            index = int(selection[0])
            selected_name = self.video_listbox.get(index)
            for i, file_path in enumerate(self.video_files):
                if os.path.basename(file_path) == selected_name:
                    if self.video_path and self.playing:
                        self.save_history()
                    self.current_index = i
                    self.video_path = file_path
                    self.play_video()
                    break

    def play_video(self) -> None:
        if not self.video_path:
            return
        media = self.instance.media_new(str(self.video_path))
        self.player.set_media(media)

        if os.name == 'nt':
            self.player.set_hwnd(self.video_frame.winfo_id())
        else:
            self.player.set_xwindow(self.video_frame.winfo_id())

        self.player.play()
        self.playing = True
        self.play_button.config(text="⏸")

        self.root.after(500, self.check_saved_position)
        self.update_progress()

    def check_saved_position(self) -> None:
        if self.video_path in self.video_history:
            saved_time = self.video_history[self.video_path]
            if saved_time > 5000:
                ans = messagebox.askyesno("Dark Alloy", "Продолжить просмотр с места остановки?")
                if ans:
                    self.player.set_time(saved_time)

    def play_pause(self) -> None:
        if self.playing:
            self.player.pause()
            self.playing = False
            self.play_button.config(text="▶")
            self.save_history()
        else:
            if self.video_path:
                self.player.play()
                self.playing = True
                self.play_button.config(text="⏸")

    def stop_video(self) -> None:
        if self.video_path:
            self.save_history()
        self.player.stop()
        self.playing = False
        self.play_button.config(text="▶")

    def prev_video(self) -> None:
        if self.video_files:
            self.stop_video()
            self.current_index = (self.current_index - 1) % len(self.video_files)
            self.video_path = self.video_files[self.current_index]
            self.video_listbox.selection_clear(0, tk.END)
            self.video_listbox.selection_set(self.current_index)
            self.play_video()

    def next_video(self) -> None:
        if self.video_files:
            self.stop_video()
            self.current_index = (self.current_index + 1) % len(self.video_files)
            self.video_path = self.video_files[self.current_index]
            self.video_listbox.selection_clear(0, tk.END)
            self.video_listbox.selection_set(self.current_index)
            self.play_video()

    def rewind(self) -> None:
        if self.player:
            current_time = self.player.get_time()
            self.player.set_time(max(0, current_time - 10000))

    def forward(self) -> None:
        if self.player:
            current_time = self.player.get_time()
            length = self.player.get_length()
            self.player.set_time(min(length, current_time + 10000))

    def update_progress(self) -> None:
        if self.playing and self.player:
            try:
                current_time = self.player.get_time()
                length = self.player.get_length()
                if length > 0:
                    progress = (current_time / length) * 100
                    self.progress_var.set(progress)
                    current_str = self.format_time(current_time)
                    length_str = self.format_time(length)
                    self.time_label.config(text=f"{current_str} / {length_str}")
                self.root.after(1000, self.update_progress)
            except (OSError, ValueError):
                pass

    def on_progress_change(self, value: str) -> None:
        if self.player:
            length = self.player.get_length()
            if length > 0:
                new_time = int((float(value) / 100) * length)
                self.player.set_time(new_time)

    def on_volume_change(self, value: str) -> None:
        if self.player:
            volume = int(float(value))
            self.player.audio_set_volume(volume)

    @staticmethod
    def format_time(milliseconds: int) -> str:
        seconds = milliseconds // 1000
        minutes = seconds // 60
        seconds = seconds % 60
        hours = minutes // 60
        minutes = minutes % 60
        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        else:
            return f"{minutes:02d}:{seconds:02d}"

    def open_file(self) -> None:
        filename = filedialog.askopenfilename(
            title="Выберите видеофайл",
            filetypes=[
                ("Видеофайлы", "*.mp4 *.avi *.mkv *.mov *.wmv *.flv *.webm *.m4v *.mpg *.mpeg"),
                ("Все файлы", "*.*")
            ]
        )
        if filename:
            if self.video_path and self.playing:
                self.save_history()
            self.video_path = filename
            if filename not in self.video_files:
                self.video_files.append(filename)
            self.update_list_after_scan()
            self.current_index = self.video_files.index(filename)
            self.play_video()

    def open_folder(self) -> None:
        folder_selected = filedialog.askdirectory(title="Выберите папку с video-файлами")
        if folder_selected:
            if folder_selected not in self.search_paths:
                self.search_paths.append(folder_selected)
            self.scan_videos()

    def close_application(self) -> None:
        if self.player:
            self.save_history()
            self.player.stop()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    app = VideoPlayer(root)

    root.protocol("WM_DELETE_WINDOW", app.close_application)
    root.mainloop()


if __name__ == "__main__":
    main()