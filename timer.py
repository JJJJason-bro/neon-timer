import tkinter as tk
from tkinter import ttk
import time
import random
import math


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------

def _blend_hex(hex_a: str, hex_b: str, t: float) -> str:
    """混合两个十六进制颜色。t=0 → a 色，t=1 → b 色。"""
    ra, ga, ba = int(hex_a[1:3], 16), int(hex_a[3:5], 16), int(hex_a[5:7], 16)
    rb, gb, bb = int(hex_b[1:3], 16), int(hex_b[3:5], 16), int(hex_b[5:7], 16)
    r = int(ra + (rb - ra) * t)
    g = int(ga + (gb - ga) * t)
    b = int(ba + (bb - ba) * t)
    return f"#{r:02x}{g:02x}{b:02x}"


# ---------------------------------------------------------------------------
# 主应用
# ---------------------------------------------------------------------------

class TimerApp:
    """炫酷计时器 —— 霓虹发光、雨滴粒子、圆环进度、呼吸脉冲、
       倒计时/正计时、计次分圈、迷你浮窗、无框拖拽、透明度、多主题。"""

    # ==================================================================
    # 主题配色
    # ==================================================================
    THEMES = {
        "浅色": {
            "bg": "#F5F5F5",
            "fg": "#1A1A1A",
            "accent": "#D5D5D5",
            "btn_text": "#1A1A1A",
            "status_fg": "#999999",
            "hover": "#C8C8C8",
            "ring": "#BBBBBB",
        },
        "深色": {
            "bg": "#2D2D2D",
            "fg": "#E8E8E8",
            "accent": "#3F3F3F",
            "btn_text": "#E8E8E8",
            "status_fg": "#888888",
            "hover": "#505050",
            "ring": "#555555",
        },
        "琥珀": {
            "bg": "#0D0D0D",
            "fg": "#FFB000",
            "accent": "#1F1F1F",
            "btn_text": "#FFB000",
            "status_fg": "#996600",
            "hover": "#303030",
            "ring": "#332200",
        },
        "海洋": {
            "bg": "#1C2833",
            "fg": "#85C1E9",
            "accent": "#2C3E50",
            "btn_text": "#85C1E9",
            "status_fg": "#5499C7",
            "hover": "#3D5064",
            "ring": "#1A3A4A",
        },
    }

    # ==================================================================
    # 初始化
    # ==================================================================

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("计时器")
        self.root.geometry("480x580")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # ----- 计时状态 -----
        self._running = False
        self._start_time = 0.0
        self._accumulated = 0.0
        self._render_job: str | None = None

        # ----- 模式标志 -----
        self._mode = "stopwatch"   # "stopwatch" | "countdown"
        self._mini_mode = False
        self._borderless = False
        self._topmost = False
        self._cd_total = 0.0       # 倒计时总秒数
        self._cd_remaining = 0.0   # 倒计时剩余秒数

        # ----- 计次 -----
        self._laps: list[tuple[int, str]] = []  # [(序号, 时间串), ...]

        # ----- 主题 -----
        self._theme_names = list(self.THEMES.keys())
        self._current_theme = self._theme_names[0]

        # ----- 粒子 -----
        self._particles: list[dict] = []

        # ----- 脉冲 -----
        self._pulse_tick = 0

        # ----- 倒计时结束闪烁 -----
        self._flash_remaining = 0

        # ----- 无框拖拽 -----
        self._drag_x = 0
        self._drag_y = 0

        # ----- ttk 样式 -----
        self._style = ttk.Style()
        self._style.theme_use("clam")

        # ----- 构建界面 -----
        self._build_canvas()
        self._build_controls()
        self._setup_bindings()

        # ----- 启动 -----
        self._apply_theme(self._current_theme)
        self._spawn_initial_particles()
        self._render_frame()

    # ==================================================================
    # Canvas 构建
    # ==================================================================

    def _build_canvas(self):
        """创建主画布（霓虹时间 + 粒子 + 圆环）。"""
        self.canvas = tk.Canvas(
            self.root, width=460, height=245, highlightthickness=0,
        )
        self.canvas.pack(pady=(10, 0))

    # ==================================================================
    # 控件构建
    # ==================================================================

    def _build_controls(self):
        """构建画布下方的全部控件。"""
        self.ctrl = ttk.Frame(self.root, padding=(25, 12))
        self.ctrl.pack(fill=tk.BOTH, expand=True)

        # --- 倒计时设置行 ---
        self.cd_frame = ttk.Frame(self.ctrl, style="TFrame")

        ttk.Label(self.cd_frame, text="⏱ 倒计时：", font=("Microsoft YaHei UI", 10),
                  style="CtrlLabel.TLabel").pack(side=tk.LEFT, padx=(0, 4))

        self.cd_min = tk.Spinbox(
            self.cd_frame, from_=0, to=99, increment=1, width=3,
            font=("Cascadia Code", 12), justify=tk.CENTER,
        )
        self.cd_min.pack(side=tk.LEFT)
        self.cd_min.delete(0, tk.END)
        self.cd_min.insert(0, "0")

        ttk.Label(self.cd_frame, text="分", font=("Microsoft YaHei UI", 9),
                  style="CtrlLabel.TLabel").pack(side=tk.LEFT, padx=2)

        self.cd_sec = tk.Spinbox(
            self.cd_frame, from_=0, to=59, increment=1, width=3,
            font=("Cascadia Code", 12), justify=tk.CENTER,
        )
        self.cd_sec.pack(side=tk.LEFT)
        self.cd_sec.delete(0, tk.END)
        self.cd_sec.insert(0, "0")

        ttk.Label(self.cd_frame, text="秒", font=("Microsoft YaHei UI", 9),
                  style="CtrlLabel.TLabel").pack(side=tk.LEFT, padx=(2, 6))

        for label, mins in [("1分", 1), ("3分", 3), ("5分", 5), ("10分", 10)]:
            btn = ttk.Button(
                self.cd_frame, text=label, width=3,
                command=lambda m=mins: self._preset_countdown(m),
            )
            btn.pack(side=tk.LEFT, padx=2)

        self.cd_apply_btn = ttk.Button(
            self.cd_frame, text="设 定", command=self._apply_countdown,
        )
        self.cd_apply_btn.pack(side=tk.LEFT, padx=(6, 0))

        # 倒计时行默认隐藏（正计时模式）
        # 初始不 pack，由 _set_mode 控制

        # --- 状态信息行 ---
        self.info_frame = ttk.Frame(self.ctrl, style="TFrame")
        self.info_frame.pack(pady=(10, 8))

        self.status_var = tk.StringVar(value="就绪")
        self.status_label = ttk.Label(
            self.info_frame, textvariable=self.status_var,
            font=("Microsoft YaHei UI", 10), style="Info.TLabel",
        )
        self.status_label.pack(side=tk.LEFT)

        sep = ttk.Label(self.info_frame, text="  |  ",
                        font=("Microsoft YaHei UI", 10), style="Info.TLabel")
        sep.pack(side=tk.LEFT)

        self.mode_var = tk.StringVar(value="正计时")
        self.mode_label = ttk.Label(
            self.info_frame, textvariable=self.mode_var,
            font=("Microsoft YaHei UI", 10), style="Info.TLabel",
        )
        self.mode_label.pack(side=tk.LEFT)

        sep2 = ttk.Label(self.info_frame, text="  |  ",
                         font=("Microsoft YaHei UI", 10), style="Info.TLabel")
        sep2.pack(side=tk.LEFT)

        self.theme_var = tk.StringVar(value=f"当前：{self._current_theme}")
        self.theme_hint = ttk.Label(
            self.info_frame, textvariable=self.theme_var,
            font=("Microsoft YaHei UI", 10), style="Info.TLabel",
        )
        self.theme_hint.pack(side=tk.LEFT)

        # --- 透明度滑条 ---
        opacity_frame = ttk.Frame(self.ctrl, style="TFrame")
        opacity_frame.pack(pady=(0, 8))

        ttk.Label(opacity_frame, text="🔅", font=("Segoe UI", 11),
                  style="Info.TLabel").pack(side=tk.LEFT, padx=(0, 4))

        self.opacity_var = tk.DoubleVar(value=1.0)
        self.opacity_scale = ttk.Scale(
            opacity_frame, from_=0.25, to=1.0, variable=self.opacity_var,
            orient=tk.HORIZONTAL, length=220, command=self._on_opacity_change,
        )
        self.opacity_scale.pack(side=tk.LEFT, padx=(0, 6))

        self.opacity_pct = ttk.Label(
            opacity_frame, text="100%", font=("Cascadia Code", 9),
            width=4, anchor=tk.E, style="Info.TLabel",
        )
        self.opacity_pct.pack(side=tk.LEFT)

        # --- 按钮行 1：计时操作 ---
        btn1 = ttk.Frame(self.ctrl, style="TFrame")
        btn1.pack(pady=(0, 5))

        self.start_pause_btn = ttk.Button(btn1, text="▶  开始", command=self._toggle)
        self.start_pause_btn.pack(side=tk.LEFT, padx=3)

        self.reset_btn = ttk.Button(btn1, text="↺  重置", command=self._reset)
        self.reset_btn.pack(side=tk.LEFT, padx=3)

        self.lap_btn = ttk.Button(btn1, text="🏁  计次", command=self._record_lap)
        self.lap_btn.pack(side=tk.LEFT, padx=3)

        self.theme_btn = ttk.Button(btn1, text="🎨  风格", command=self._next_theme)
        self.theme_btn.pack(side=tk.LEFT, padx=3)

        # --- 按钮行 2：模式切换 ---
        btn2 = ttk.Frame(self.ctrl, style="TFrame")
        btn2.pack(pady=(0, 6))

        self.cd_mode_btn = ttk.Button(
            btn2, text="⏱  倒计时模式", command=self._toggle_mode,
        )
        self.cd_mode_btn.pack(side=tk.LEFT, padx=3)

        self.topmost_btn = ttk.Button(
            btn2, text="📌  置顶", command=self._toggle_topmost,
        )
        self.topmost_btn.pack(side=tk.LEFT, padx=3)

        self.borderless_btn = ttk.Button(
            btn2, text="🪟  无框", command=self._toggle_borderless,
        )
        self.borderless_btn.pack(side=tk.LEFT, padx=3)

        self.mini_btn = ttk.Button(
            btn2, text="📏  迷你", command=self._toggle_mini,
        )
        self.mini_btn.pack(side=tk.LEFT, padx=3)

        # --- 计次列表 ---
        self.lap_list = tk.Listbox(
            self.ctrl, height=6, font=("Cascadia Code", 10),
            relief=tk.FLAT, highlightthickness=0, selectmode=tk.NONE,
        )
        # 初始不显示，有计次数据时才 pack

    # ==================================================================
    # 键盘快捷键
    # ==================================================================

    def _setup_bindings(self):
        """绑定全局键盘快捷键。"""
        self.root.bind("<space>", lambda e: self._toggle())
        self.root.bind("r", lambda e: self._reset())
        self.root.bind("t", lambda e: self._next_theme())
        self.root.bind("l", lambda e: self._record_lap())
        self.root.bind("m", lambda e: self._toggle_mini())
        self.root.bind("b", lambda e: self._toggle_borderless())
        self.root.bind("p", lambda e: self._toggle_topmost())
        self.root.bind("c", lambda e: self._toggle_mode())
        self.root.bind("<Escape>", self._on_escape)

        # 无框模式：鼠标拖拽
        self.canvas.bind("<Button-1>", self._on_drag_start)
        self.canvas.bind("<B1-Motion>", self._on_drag_move)
        self.canvas.bind("<Double-Button-1>", lambda e: self._toggle_mini())

    def _on_drag_start(self, event):
        """记录拖拽起点。"""
        if self._borderless:
            self._drag_x = event.x_root - self.root.winfo_x()
            self._drag_y = event.y_root - self.root.winfo_y()

    def _on_drag_move(self, event):
        """拖拽移动窗口。"""
        if self._borderless:
            x = event.x_root - self._drag_x
            y = event.y_root - self._drag_y
            self.root.geometry(f"+{x}+{y}")

    def _on_escape(self, _event):
        """ESC 键：同时退出无框 + 迷你模式。"""
        # 先恢复迷你（按钮全隐藏了用户回不来），再恢复无框
        if self._mini_mode:
            self._toggle_mini()
        if self._borderless:
            self._toggle_borderless()

    # ==================================================================
    # 主题
    # ==================================================================

    def _apply_theme(self, name: str):
        """将指定主题配色应用到全部控件和画布。"""
        t = self.THEMES[name]
        bg, fg = t["bg"], t["fg"]
        accent, btn_text = t["accent"], t["btn_text"]
        status_fg, hover = t["status_fg"], t["hover"]

        self.root.configure(bg=bg)

        self._style.configure("TFrame", background=bg)
        self._style.configure("TLabel", background=bg, foreground=fg)
        self._style.configure("Info.TLabel", background=bg, foreground=status_fg)
        self._style.configure("CtrlLabel.TLabel", background=bg, foreground=fg)

        self._style.configure(
            "TButton", background=accent, foreground=btn_text,
            borderwidth=0, focusthickness=0, padding=(10, 5),
        )
        self._style.map(
            "TButton",
            background=[("active", hover), ("pressed", accent)],
        )

        self._style.configure(
            "Horizontal.TScale", background=bg, troughcolor=accent,
        )

        self.canvas.configure(bg=bg)
        self.lap_list.configure(
            bg=accent, fg=fg, selectbackground=accent,
        )
        # Spinbox 是 tk 原生控件，需独立配色
        for spinbox in [self.cd_min, self.cd_sec]:
            spinbox.configure(
                bg=accent, fg=btn_text, buttonbackground=accent,
                selectbackground=fg, selectforeground=bg,
                relief=tk.FLAT,
            )

        self._current_theme = name
        self.theme_var.set(f"当前：{name}")

    def _next_theme(self):
        """循环切换到下一套主题。"""
        idx = self._theme_names.index(self._current_theme)
        nxt = (idx + 1) % len(self._theme_names)
        self._apply_theme(self._theme_names[nxt])

    # ==================================================================
    # 透明度
    # ==================================================================

    def _on_opacity_change(self, *args):
        v = self.opacity_var.get()
        self.root.attributes("-alpha", v)
        self.opacity_pct.configure(text=f"{int(v * 100)}%")

    # ==================================================================
    # 渲染循环
    # ==================================================================

    def _render_frame(self):
        """主渲染循环 —— 粒子、霓虹时间、圆环、脉冲。"""
        # 当前时间值
        if self._running:
            if self._mode == "stopwatch":
                t = self._accumulated + (time.monotonic() - self._start_time)
            else:
                elapsed = time.monotonic() - self._start_time
                t = max(0.0, self._cd_remaining - elapsed)
        else:
            if self._mode == "stopwatch":
                t = self._accumulated
            else:
                t = max(0.0, self._cd_remaining)

        # 倒计时到零检测
        if self._mode == "countdown" and self._running and t <= 0.0:
            t = 0.0
            self._running = False
            self._accumulated = 0.0
            self._start_time = 0.0
            self.start_pause_btn.configure(text="▶  开始")
            self.status_var.set("⏰ 时间到！")
            self._trigger_alert()

        # 格式化
        hours = int(t // 3600)
        minutes = int((t % 3600) // 60)
        seconds = int(t % 60)
        cs = int((t * 100) % 100)
        time_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}.{cs:02d}"

        # 圆环进度
        if self._mode == "stopwatch":
            progress = (t % 60) / 60.0  # 每 60 秒一圈
        else:
            progress = t / self._cd_total if self._cd_total > 0 else 1.0

        # 脉冲（仅运行时）
        if self._running:
            self._pulse_tick += 1
        pulse = (math.sin(self._pulse_tick * 0.15) + 1) / 2  # 0~1 浮动

        # 绘制
        self._draw_glow(time_str, pulse)
        if self._mini_mode:
            self.canvas.delete("ring")   # 迷你模式不画圆环，但需清除旧环
        else:
            self._draw_ring(progress)
        self._update_particles()
        self._draw_mini_hint()

        # 倒计时闪烁
        if self._flash_remaining > 0:
            self._do_flash()

        # 更新计次列表中的当前计时
        self.time_var = time_str  # 供计次使用

        self._render_job = self.root.after(33, self._render_frame)

    # ------------------------------------------------------------------
    # 霓虹发光时间
    # ------------------------------------------------------------------

    def _draw_glow(self, time_str: str, pulse: float):
        """在 Canvas 上绘制带多层光晕的时间文字。"""
        self.canvas.delete("glow")

        t = self.THEMES[self._current_theme]
        fg, bg = t["fg"], t["bg"]

        if self._mini_mode:
            canvas_w = self.canvas.winfo_width() or 280
            canvas_h = self.canvas.winfo_height() or 70
            cx, cy = canvas_w // 2, canvas_h // 2
        else:
            cx, cy = 230, 115

        font_size = 22 if self._mini_mode else 38
        font = ("Cascadia Code", font_size)

        # 4 层光晕：从远到近，颜色从 bg 渐变到 fg
        layers = [
            (0.08, 7, 2),
            (0.20, 4, 1),
            (0.45, 2, 0),
            (1.00, 0, 0),
        ]

        for alpha, dx, dy in layers:
            color = _blend_hex(bg, fg, alpha)
            # 脉冲影响亮度：运行时整体微微呼吸
            if self._running:
                bright = _blend_hex(bg, fg, min(1.0, alpha + pulse * 0.12))
            else:
                bright = color
            self.canvas.create_text(
                cx + dx, cy + dy, text=time_str, font=font,
                fill=bright, anchor=tk.CENTER, tags="glow",
            )

    # ------------------------------------------------------------------
    # 圆环进度
    # ------------------------------------------------------------------

    def _draw_ring(self, progress: float):
        """绘制围绕时间的圆弧进度条。"""
        self.canvas.delete("ring")
        t = self.THEMES[self._current_theme]
        ring_color = t.get("ring", _blend_hex(t["bg"], t["fg"], 0.25))
        fg = t["fg"]

        cx, cy, r = 230, 115, 88
        width = 4
        pad = 3  # 留一个小缺口

        # 底环
        self.canvas.create_arc(
            cx - r, cy - r, cx + r, cy + r,
            start=90 + pad, extent=360 - 2 * pad,
            style=tk.ARC, outline=ring_color, width=width, tags="ring",
        )

        # 进度弧
        if progress > 0:
            extent = -(360 - 2 * pad) * progress
            self.canvas.create_arc(
                cx - r, cy - r, cx + r, cy + r,
                start=90 + pad, extent=extent,
                style=tk.ARC, outline=fg, width=width, tags="ring",
            )

    # ------------------------------------------------------------------
    # 迷你模式提示
    # ------------------------------------------------------------------

    def _draw_mini_hint(self):
        """迷你模式下在 Canvas 底部显示操作提示。"""
        self.canvas.delete("hint")
        if self._mini_mode:
            h = self.canvas.winfo_height() or 70
            w = self.canvas.winfo_width() or 280
            t = self.THEMES[self._current_theme]
            self.canvas.create_text(
                w // 2, h - 6, text="双击 / M键 / ESC 恢复",
                font=("Microsoft YaHei UI", 8), fill=t["status_fg"],
                anchor=tk.S, tags="hint",
            )

    # ------------------------------------------------------------------
    # 雨滴粒子
    # ------------------------------------------------------------------

    def _spawn_initial_particles(self):
        """创建初始粒子池。"""
        for _ in range(45):
            p = self._new_particle()
            p["y"] = random.uniform(0, self.canvas.winfo_height())
            self._particles.append(p)

    def _new_particle(self) -> dict:
        """生成一颗新粒子（从顶部开始）。"""
        t = self.THEMES[self._current_theme]
        w = self.canvas.winfo_width() or 460
        x = random.uniform(0, w)
        y = random.uniform(-20, 0)
        speed = random.uniform(1.0, 3.5)
        length = random.uniform(4, 14)
        alpha = random.uniform(0.12, 0.45)
        color = _blend_hex(t["bg"], t["fg"], alpha)

        cid = self.canvas.create_line(
            x, y, x, y + length, fill=color, width=1, tags="rain",
        )
        return {"id": cid, "x": x, "y": y, "speed": speed, "length": length, "color": color}

    def _update_particles(self):
        """移动所有粒子，超出底部则回收。"""
        h = self.canvas.winfo_height() or 245
        w = self.canvas.winfo_width() or 460

        for p in self._particles:
            p["y"] += p["speed"]
            if p["y"] > h + 10:
                # 回收到顶部
                p["x"] = random.uniform(0, w)
                p["y"] = random.uniform(-25, 0)
                p["speed"] = random.uniform(1.0, 3.5)
                p["length"] = random.uniform(4, 14)
            self.canvas.coords(p["id"], p["x"], p["y"], p["x"], p["y"] + p["length"])

    # ==================================================================
    # 计时核心逻辑
    # ==================================================================

    def _toggle(self):
        """开始 / 暂停。"""
        if self._running:
            if self._mode == "stopwatch":
                self._accumulated += time.monotonic() - self._start_time
            else:
                self._cd_remaining -= (time.monotonic() - self._start_time)
            self._running = False
            self._start_time = 0.0
            self.start_pause_btn.configure(text="▶  继续")
            self.status_var.set("已暂停")
        else:
            self._running = True
            self._start_time = time.monotonic()
            self.start_pause_btn.configure(text="⏸  暂停")
            self.status_var.set("计时中…")

    def _reset(self):
        """归零。"""
        self._running = False
        self._accumulated = 0.0
        self._start_time = 0.0
        self.start_pause_btn.configure(text="▶  开始")
        if self._mode == "countdown":
            self._cd_remaining = self._cd_total
        self.status_var.set("已重置")

    # ==================================================================
    # 倒计时
    # ==================================================================

    def _toggle_mode(self):
        """切换正计时 / 倒计时模式。"""
        if self._running:
            self._toggle()  # 先暂停

        if self._mode == "stopwatch":
            self._mode = "countdown"
            self.mode_var.set("倒计时")
            self.cd_mode_btn.configure(text="⏱  正计时模式")
            self.cd_frame.pack(pady=(0, 8), before=self.info_frame)
            self._apply_countdown()
        else:
            self._mode = "stopwatch"
            self.mode_var.set("正计时")
            self.cd_mode_btn.configure(text="⏱  倒计时模式")
            self.cd_frame.pack_forget()
            self._accumulated = 0.0

        self._reset()

    def _preset_countdown(self, minutes: int):
        """快捷设定倒计时。"""
        self.cd_min.delete(0, tk.END)
        self.cd_min.insert(0, str(minutes))
        self.cd_sec.delete(0, tk.END)
        self.cd_sec.insert(0, "0")
        self._apply_countdown()

    def _apply_countdown(self):
        """读取 spinbox 并应用倒计时设置。"""
        try:
            m = int(self.cd_min.get())
        except ValueError:
            m = 0
        try:
            s = int(self.cd_sec.get())
        except ValueError:
            s = 0
        self._cd_total = max(1, m * 60 + s)
        self._cd_remaining = float(self._cd_total)
        self._running = False
        self._start_time = 0.0
        self._accumulated = 0.0
        self.start_pause_btn.configure(text="▶  开始")
        self.status_var.set(f"倒计时 {m:02d}:{s:02d} 就绪")

    # ==================================================================
    # 计次
    # ==================================================================

    def _record_lap(self):
        """记录当前时间作为一圈。"""
        # 计算当前时间
        if self._running:
            if self._mode == "stopwatch":
                t = self._accumulated + (time.monotonic() - self._start_time)
            else:
                t = self._cd_remaining - (time.monotonic() - self._start_time)
        else:
            t = self._accumulated if self._mode == "stopwatch" else self._cd_remaining

        hours = int(t // 3600)
        minutes = int((t % 3600) // 60)
        seconds = int(t % 60)
        cs = int((t * 100) % 100)
        ts = f"{hours:02d}:{minutes:02d}:{seconds:02d}.{cs:02d}"

        n = len(self._laps) + 1
        self._laps.append((n, ts))
        self.lap_list.insert(tk.END, f"  #{n:02d}    {ts}  ")

        # 首次计次时显示列表
        if n == 1:
            self.lap_list.pack(pady=(4, 2), fill=tk.BOTH, expand=True)

        self.status_var.set(f"已计次 #{n}：{ts}")

    # ==================================================================
    # 迷你模式
    # ==================================================================

    def _toggle_mini(self):
        """切换迷你浮窗模式。"""
        if self._mini_mode:
            # 恢复正常
            self._mini_mode = False
            self.ctrl.pack(fill=tk.BOTH, expand=True)
            self.canvas.configure(width=460, height=245)
            self.root.geometry("480x580")
            self.mini_btn.configure(text="📏  迷你")
        else:
            # 进入迷你
            self._mini_mode = True
            self.ctrl.pack_forget()
            self.canvas.configure(width=280, height=70)
            self.root.geometry("300x100")
            self.mini_btn.configure(text="📏  展开")

    # ==================================================================
    # 无框模式
    # ==================================================================

    def _toggle_borderless(self):
        """切换无边框窗口。"""
        if self._borderless:
            self._borderless = False
            self.root.overrideredirect(False)
            self.borderless_btn.configure(text="🪟  无框")
        else:
            self._borderless = True
            self.root.overrideredirect(True)
            self.borderless_btn.configure(text="🪟  有框")
        # overrideredirect 会隐藏窗口，需要重新显示
        self.root.withdraw()
        self.root.deiconify()

    # ==================================================================
    # 置顶
    # ==================================================================

    def _toggle_topmost(self):
        """切换窗口置顶。"""
        self._topmost = not self._topmost
        self.root.attributes("-topmost", self._topmost)
        self.topmost_btn.configure(
            text="📌  置顶 ✓" if self._topmost else "📌  置顶",
        )

    # ==================================================================
    # 倒计时结束闪烁
    # ==================================================================

    def _trigger_alert(self):
        """倒计时结束：闪烁 + 响铃。"""
        self._flash_remaining = 8  # 闪烁 8 帧
        print("\a", end="", flush=True)  # 终端响铃

    def _do_flash(self):
        """执行一帧闪烁。"""
        self._flash_remaining -= 1
        t = self.THEMES[self._current_theme]
        flash_color = "#FFFFFF" if self._current_theme in ("琥珀", "深色", "海洋") else "#FF4444"
        if self._flash_remaining % 2 == 0:
            self.canvas.configure(bg=flash_color)
        else:
            self.canvas.configure(bg=t["bg"])

    # ==================================================================
    # 清理
    # ==================================================================

    def _on_close(self):
        """安全关闭窗口。"""
        if self._render_job is not None:
            self.root.after_cancel(self._render_job)
        self.root.destroy()


# ==================================================================
# 入口
# ==================================================================

if __name__ == "__main__":
    root = tk.Tk()
    app = TimerApp(root)
    root.mainloop()
