"""图形界面：选择目录、运行测评、查看成绩与环境信息。"""
from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
import traceback
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText
from typing import List, Optional

from .cli import check_environment, parse_filters, write_env_json
from .config import default_data_dir, load_config, resolve_data_paths
from .discover import discover
from .engine import JudgeRun, ProblemResult, run_judge
from .envcheck import Environment, detect_environment
from .report import LANG_DISPLAY, write_reports
from .util import ConfigError, fmt_score

APP_TITLE = "Wuyi-judge 编程题测评机"
LANG_OPTIONS = ["全部", "C++", "Python"]
LANG_TOKENS = {"C++": ["cpp"], "Python": ["python"], "全部": []}
STATUS_COLORS = {
    "AC": "#1a7f37",
    "WA": "#b26a00",
    "TLE": "#c62828",
    "MLE": "#c62828",
    "RE": "#c62828",
    "CE": "#c62828",
    "OLE": "#c62828",
    "Missing": "#7b1fa2",
    "InvalidFile": "#7b1fa2",
    "NoInterpreter": "#7b1fa2",
    "Skipped": "#555555",
}


def _set_dpi_awareness() -> None:
    if os.name != "nt":
        return
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


class JudgeGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1000x720")
        self.minsize(960, 640)
        self.worker: Optional[threading.Thread] = None
        self.queue: "queue.Queue" = queue.Queue()
        self.last_run: Optional[JudgeRun] = None
        self.result_map = {}
        self.action_buttons: List[ttk.Button] = []

        self._configure_style()
        self._build_vars()
        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(100, self._poll_queue)

    # ---------- 界面构建 ----------
    def _configure_style(self):
        style = ttk.Style(self)
        for theme in ("vista", "clam", "default"):
            try:
                style.theme_use(theme)
                break
            except tk.TclError:
                continue
        family = "Microsoft YaHei UI"
        style.configure(".", font=(family, 10))
        style.configure("TLabel", font=(family, 10))
        style.configure("TButton", font=(family, 10))
        style.configure("TLabelframe.Label", font=(family, 10, "bold"))
        style.configure("Treeview", rowheight=24, font=(family, 9))
        style.configure("Treeview.Heading", font=(family, 9, "bold"))
        style.configure("Accent.TButton", font=(family, 10, "bold"))

    def _build_vars(self):
        base = Path(__file__).resolve().parents[1]
        demo = base / "examples"
        self.config_var = tk.StringVar(value=str(demo / "config.yaml") if (demo / "config.yaml").is_file() else "")
        self.submissions_var = tk.StringVar(value=str(demo / "submissions") if (demo / "submissions").is_dir() else "")
        self.data_var = tk.StringVar(value=str(demo / "data") if (demo / "data").is_dir() else "")
        self.output_var = tk.StringVar(value=str(base / "output"))
        self.language_var = tk.StringVar(value="全部")
        self.contestant_var = tk.StringVar(value="")
        self.problem_var = tk.StringVar(value="")
        self.python_var = tk.StringVar(value="")
        self.workers_var = tk.StringVar(value="4")
        self.allow_mismatch_var = tk.BooleanVar(value=True)

    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        main = ttk.Frame(self, padding=10)
        main.grid(row=0, column=0, sticky="nsew")
        main.columnconfigure(0, weight=1)
        main.rowconfigure(3, weight=1)

        paths = ttk.LabelFrame(main, text="① 目录与配置", padding=10)
        paths.grid(row=0, column=0, sticky="ew")
        paths.columnconfigure(1, weight=1)
        self._path_row(paths, 0, "配置文件", self.config_var, "file")
        self._path_row(paths, 1, "提交目录", self.submissions_var, "dir")
        self._path_row(paths, 2, "数据目录", self.data_var, "dir")
        self._path_row(paths, 3, "输出目录", self.output_var, "dir")

        options = ttk.LabelFrame(main, text="② 过滤与运行选项", padding=10)
        options.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        for col in (1, 3, 5):
            options.columnconfigure(col, weight=1)

        ttk.Label(options, text="语言").grid(row=0, column=0, sticky="e", padx=(0, 6), pady=4)
        ttk.Combobox(options, textvariable=self.language_var, values=LANG_OPTIONS,
                     state="readonly", width=10).grid(row=0, column=1, sticky="w", pady=4)
        ttk.Label(options, text="准考证号").grid(row=0, column=2, sticky="e", padx=(12, 6), pady=4)
        ttk.Entry(options, textvariable=self.contestant_var).grid(row=0, column=3, sticky="ew", pady=4)
        ttk.Label(options, text="题目").grid(row=0, column=4, sticky="e", padx=(12, 6), pady=4)
        ttk.Entry(options, textvariable=self.problem_var).grid(row=0, column=5, sticky="ew", pady=4)
        ttk.Label(options, text="并行数").grid(row=0, column=6, sticky="e", padx=(12, 6), pady=4)
        ttk.Spinbox(options, from_=1, to=64, textvariable=self.workers_var,
                    width=6).grid(row=0, column=7, sticky="w", pady=4)

        ttk.Label(options, text="Python 解释器").grid(row=1, column=0, sticky="e", padx=(0, 6), pady=4)
        ttk.Entry(options, textvariable=self.python_var).grid(row=1, column=1, columnspan=4, sticky="ew", pady=4)
        ttk.Button(options, text="浏览...", command=lambda: self._browse(self.python_var, "file")).grid(
            row=1, column=5, sticky="w", padx=(6, 0), pady=4)
        ttk.Checkbutton(options, text="允许 Python 版本回退", variable=self.allow_mismatch_var).grid(
            row=1, column=6, columnspan=2, sticky="w", padx=(12, 0), pady=4)

        actions = ttk.Frame(main)
        actions.grid(row=2, column=0, sticky="ew", pady=(8, 6))
        self._add_action(actions, "开始测评", lambda: self._start("run"), style="Accent.TButton")
        self._add_action(actions, "环境自检", lambda: self._start("env"))
        self._add_action(actions, "仅校验配置", lambda: self._start("dry"))
        self._add_action(actions, "使用说明", self._show_help)
        self._add_action(actions, "打开输出目录", self._open_output)

        self.notebook = ttk.Notebook(main)
        self.notebook.grid(row=3, column=0, sticky="nsew")

        self.log_text = self._make_text_tab("运行日志", "Consolas", 9)
        self._build_summary_tab()
        self._build_result_tab()
        self.env_text = self._make_text_tab("环境信息", "Consolas", 9)
        self._append_env_placeholder()

        status = ttk.Frame(main)
        status.grid(row=4, column=0, sticky="ew", pady=(6, 0))
        status.columnconfigure(0, weight=1)
        self.status_var = tk.StringVar(value="就绪：选择目录后点击「开始测评」")
        self.status_label = ttk.Label(status, textvariable=self.status_var)
        self.status_label.grid(row=0, column=0, sticky="w")
        self.progress = ttk.Progressbar(status, mode="indeterminate", length=220)
        self.progress.grid(row=0, column=1, sticky="e")

        self._log("欢迎使用 Wuyi-judge 编程题测评机。")
        self._log("示例目录已自动填入，可直接点击「环境自检」或「开始测评」。")
        self._log("如需评测正式比赛，请把四个目录改为评卷组整理后的实际路径。")

    def _path_row(self, parent, row, label, var, kind, hint=""):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="e", padx=(0, 8), pady=4)
        ttk.Entry(parent, textvariable=var).grid(row=row, column=1, sticky="ew", pady=4)
        ttk.Button(parent, text="浏览...", command=lambda: self._browse(var, kind)).grid(
            row=row, column=2, sticky="w", padx=(6, 0), pady=4)
        if hint:
            ttk.Label(parent, text=hint, foreground="#666666").grid(
                row=row, column=3, sticky="w", padx=(10, 0), pady=4)

    def _add_action(self, parent, text, command, style=None):
        button = ttk.Button(parent, text=text, command=command, style=style)
        button.pack(side="left", padx=(0, 8))
        self.action_buttons.append(button)

    def _make_text_tab(self, title, family, size):
        frame = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(frame, text=title)
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        text = ScrolledText(frame, wrap="word", font=(family, size), height=12, state="disabled")
        text.grid(row=0, column=0, sticky="nsew")
        return text

    def _build_summary_tab(self):
        frame = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(frame, text="成绩总览")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        columns = ("rank", "contestant", "language", "score", "time",
                   "ac", "nonac", "ce", "re", "notes")
        headers = ("排名", "准考证号", "语言", "总分", "总用时ms",
                   "AC题数", "非AC题数", "CE题数", "RE题数", "备注")
        widths = (55, 100, 60, 70, 80, 60, 70, 60, 60, 240)
        self.summary_tree = self._make_tree(frame, columns, headers, widths)

    def _build_result_tab(self):
        frame = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(frame, text="逐题结果")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        columns = ("contestant", "language", "pid", "problem", "score", "full", "status",
                   "ac", "wa", "tle", "mle", "re", "ce", "ole", "missing",
                   "invalid", "nointerp", "time", "maxtime", "error")
        headers = ("准考证号", "语言", "题号", "题目", "得分", "满分", "状态",
                   "AC", "WA", "TLE", "MLE", "RE", "CE", "OLE", "Missing",
                   "Invalid", "NoInterp", "总用时ms", "最大用时ms", "错误摘要")
        widths = (90, 60, 36, 75, 45, 45, 65, 34, 34, 36, 36, 32, 32, 36,
                  45, 50, 55, 65, 70, 110)
        self.result_tree = self._make_tree(frame, columns, headers, widths)
        self.result_tree.bind("<Double-1>", self._on_result_double)
        ttk.Label(frame, text="提示：双击某一行可查看该题每个测试点的状态、用时、内存和 stderr 摘要。",
                  foreground="#666666").grid(row=1, column=0, sticky="w", pady=(4, 0))

    def _make_tree(self, parent, columns, headers, widths):
        container = ttk.Frame(parent, width=940, height=240)
        container.grid_propagate(False)
        container.rowconfigure(0, weight=1)
        container.columnconfigure(0, weight=1)
        tree = ttk.Treeview(container, columns=columns, show="headings", selectmode="browse")
        for col, head, width in zip(columns, headers, widths):
            tree.heading(col, text=head)
            tree.column(col, width=width, minwidth=min(width, 50), anchor="center" if width < 120 else "w",
                        stretch=False)
        vbar = ttk.Scrollbar(container, orient="vertical", command=tree.yview)
        hbar = ttk.Scrollbar(container, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vbar.set, xscrollcommand=hbar.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vbar.grid(row=0, column=1, sticky="ns")
        hbar.grid(row=1, column=0, sticky="ew")
        container.grid(row=0, column=0, sticky="nsew")
        for status, color in STATUS_COLORS.items():
            tree.tag_configure(status, foreground=color)
        return tree

    # ---------- 交互 ----------
    def _browse(self, var, kind):
        if kind == "dir":
            path = filedialog.askdirectory(title="选择目录")
        else:
            path = filedialog.askopenfilename(
                title="选择文件",
                filetypes=[("配置文件", "*.yaml *.yml *.json"), ("可执行文件", "*.exe"),
                           ("所有文件", "*.*")])
        if path:
            var.set(path)

    def _show_help(self):
        messagebox.showinfo(
            "使用说明",
            "1. 配置文件：题目、测试点、分值、时限与内存配置（YAML/JSON）。\n"
            "2. 提交目录：评卷组按「语言/准考证号/题目文件」整理好的目录。\n"
            "3. 数据目录：测试点 .in/.out 所在目录；留空时使用配置同级 data。\n"
            "4. 输出目录：生成 result.csv、summary.csv、detail.json、report.md、env.json。\n\n"
            "不同语言可在题目或测试点的 limits 中分别设置时限与内存，例如 limits.python.time_limit_ms。\n\n"
            "点击「开始测评」执行全量评测；「环境自检」只检查编译器、Python 版本、目录与磁盘；\n"
            "「仅校验配置」不运行选手程序。\n\n"
            "语言/准考证号/题目可留空表示不过滤；多个值用逗号分隔。\n"
            "Python 解释器可留空自动探测，也可手动指定绝对路径。",
            parent=self)

    def _open_output(self):
        path = Path(self.output_var.get().strip() or "output")
        if not path.exists():
            messagebox.showwarning("提示", "输出目录还不存在，请先运行一次测评。", parent=self)
            return
        self._open_path(path)

    def _open_path(self, path: Path):
        path = Path(path)
        if not path.exists():
            messagebox.showwarning("提示", "文件或目录不存在：\n%s" % path, parent=self)
            return
        try:
            if os.name == "nt":
                os.startfile(str(path))  # type: ignore[attr-defined]
            elif sys_platform_is_mac():
                subprocess.Popen(["open", str(path)])
            else:
                subprocess.Popen(["xdg-open", str(path)])
        except Exception as exc:
            messagebox.showerror("打开失败", str(exc), parent=self)

    def _collect_params(self, mode: str):
        config = self.config_var.get().strip()
        if not config or not Path(config).is_file():
            messagebox.showerror("参数错误", "请选择存在的配置文件。", parent=self)
            return None
        submissions = self.submissions_var.get().strip()
        if not submissions:
            messagebox.showerror("参数错误", "请选择提交目录。", parent=self)
            return None
        if mode != "env" and not Path(submissions).is_dir():
            messagebox.showerror("参数错误", "提交目录不存在：\n%s" % submissions, parent=self)
            return None
        data = self.data_var.get().strip()
        if data and not Path(data).is_dir():
            messagebox.showerror("参数错误", "数据目录不存在：\n%s" % data, parent=self)
            return None
        output = self.output_var.get().strip()
        if not output:
            messagebox.showerror("参数错误", "请填写输出目录。", parent=self)
            return None
        if Path(output).exists() and not Path(output).is_dir():
            messagebox.showerror("参数错误", "输出路径已存在且不是目录：\n%s" % output, parent=self)
            return None
        try:
            workers = int(self.workers_var.get())
            if workers < 1 or workers > 64:
                raise ValueError
        except ValueError:
            messagebox.showerror("参数错误", "并行数必须是 1~64 的整数。", parent=self)
            return None
        python_path = self.python_var.get().strip()
        if python_path and not Path(python_path).is_file():
            messagebox.showerror("参数错误", "Python 解释器路径不存在：\n%s" % python_path, parent=self)
            return None
        return {
            "config": config,
            "submissions": submissions,
            "data": data,
            "output": output,
            "languages": LANG_TOKENS.get(self.language_var.get(), []),
            "contestants": [self.contestant_var.get().strip()] if self.contestant_var.get().strip() else [],
            "problems": [self.problem_var.get().strip()] if self.problem_var.get().strip() else [],
            "python": python_path,
            "workers": workers,
            "allow_mismatch": bool(self.allow_mismatch_var.get()),
        }

    def _start(self, mode: str):
        if self.worker is not None and self.worker.is_alive():
            messagebox.showinfo("提示", "测评正在进行，请等待完成。", parent=self)
            return
        params = self._collect_params(mode)
        if params is None:
            return
        if mode == "run":
            self._clear_results()
        self._set_busy(True, {"run": "正在测评…", "env": "正在探测环境…", "dry": "正在校验配置…"}[mode])
        self._log("")
        self._log("=" * 72)
        self._log({"run": "开始全量测评", "env": "开始环境自检", "dry": "开始配置校验"}[mode])
        self.worker = threading.Thread(target=self._worker, args=(mode, params), daemon=True)
        self.worker.start()

    def _worker(self, mode: str, p: dict):
        try:
            cfg = load_config(Path(p["config"]))
            languages, contestants, problems = parse_filters(
                cfg, p["languages"], p["contestants"], p["problems"])
            data_dir = default_data_dir(cfg, p["data"] or None)
            resolve_data_paths(cfg, data_dir)
            submissions = Path(p["submissions"]).resolve()
            output = Path(p["output"]).resolve()
            cfg.workers = p["workers"]
            cfg.python.allow_version_mismatch = p["allow_mismatch"]

            self._emit("log", "配置：%s" % cfg.path)
            self._emit("log", "提交：%s" % submissions)
            self._emit("log", "数据：%s" % data_dir)
            self._emit("log", "输出：%s" % output)

            if mode == "dry":
                if not submissions.is_dir():
                    raise ConfigError("提交目录不存在或不是目录：%s" % submissions)
                units, warnings = discover(cfg, submissions, languages, contestants, problems)
                self._emit("dry", (cfg, units, warnings, languages, contestants, problems))
                return

            env = detect_environment(cfg, p["python"] or None)
            checks = check_environment(cfg, env, submissions, data_dir, output, languages, problems)
            self._emit("env", (env, checks))

            if mode == "env":
                if checks.get("output_writable"):
                    try:
                        write_env_json(cfg, env, output, checks, submissions, data_dir)
                    except OSError as exc:
                        self._emit("log", "警告：写入 env.json 失败：%s" % exc)
                self._emit("done_env", (env, checks))
                return

            if not submissions.is_dir():
                raise ConfigError("提交目录不存在或不是目录：%s" % submissions)

            units, warnings = discover(cfg, submissions, languages, contestants, problems)

            self._emit("log", "参评单元：%d 个；并行数：%d" % (len(units), cfg.workers))
            for warning in warnings[:50]:
                self._emit("log", "警告：%s" % warning)
            if len(warnings) > 50:
                self._emit("log", "……其余 %d 条警告已省略" % (len(warnings) - 50))

            def progress(done: int, total: int, unit):
                self._emit("progress", (done, total, unit))

            run = run_judge(
                cfg, env, units, submissions, data_dir, output,
                workers=cfg.workers,
                filters={
                    "languages": languages or [],
                    "contestants": contestants,
                    "problems": [x.name for x in problems] if p["problems"] else [],
                },
                discovery_warnings=warnings,
                progress=progress,
            )
            write_reports(run)
            self._emit("done_run", run)
        except ConfigError as exc:
            self._emit("error_config", exc.errors)
        except Exception:
            self._emit("error", traceback.format_exc())

    def _emit(self, kind, payload=None):
        self.queue.put((kind, payload))

    # ---------- 队列处理 ----------
    def _poll_queue(self):
        try:
            while True:
                kind, payload = self.queue.get_nowait()
                try:
                    self._handle(kind, payload)
                except Exception:
                    self._log("界面更新异常：\n" + traceback.format_exc())
        except queue.Empty:
            pass
        self.after(100, self._poll_queue)

    def _handle(self, kind, payload):
        if kind == "log":
            self._log(payload)
        elif kind == "progress":
            done, total, unit = payload
            self.status_var.set("正在测评 %d/%d：%s %s %s" % (
                done, total, unit.contestant,
                LANG_DISPLAY.get(unit.language, unit.language), unit.problem.name))
            self._log("[%d/%d] %s %s %s" % (
                done, total, unit.contestant,
                LANG_DISPLAY.get(unit.language, unit.language), unit.problem.name))
        elif kind == "env":
            env, checks = payload
            self._set_env_text(env, checks)
            self._log("环境探测完成：C++ %s；Python 目标 %s / 实际 %s，%s" % (
                "可用" if env.cpp.available else "不可用",
                env.python.target_version, env.python.actual_version or "未找到",
                "精确匹配" if env.python.exact_match else ("版本不匹配" if env.python.available else "不可用")))
        elif kind == "done_env":
            env, checks = payload
            self._set_busy(False)
            self.notebook.select(3)
            if checks.get("ok"):
                self.status_var.set("环境自检通过")
                self._log("环境自检通过。")
            else:
                self.status_var.set("环境自检未通过，请查看「环境信息」")
                self._log("环境自检未通过：")
                for failure in checks.get("failures", []):
                    self._log("  - %s" % failure)
                messagebox.showwarning(
                    "环境自检未通过",
                    "\n".join(checks.get("failures", [])) or "请查看环境信息。",
                    parent=self)
        elif kind == "dry":
            cfg, units, warnings, languages, contestants, problems = payload
            self._set_busy(False)
            self._log("题目配置：")
            for p in cfg.problems:
                self._log("  %s %s %s：%d 个测试点，满分 %s，默认 %s" % (
                    p.id, p.name, p.title, len(p.testcases), fmt_score(p.full_score),
                    p.limits_summary()))
            by_lang = {}
            issues = {}
            for unit in units:
                by_lang[unit.language] = by_lang.get(unit.language, 0) + 1
                if unit.issue:
                    issues[unit.issue] = issues.get(unit.issue, 0) + 1
            self._log("预计评测单元：%d（%s）" % (
                len(units), "，".join("%s=%d" % (LANG_DISPLAY.get(k, k), v)
                                      for k, v in sorted(by_lang.items()))))
            if issues:
                self._log("收集阶段问题：%s" % "，".join("%s=%d" % (k, v) for k, v in sorted(issues.items())))
            for warning in warnings[:30]:
                self._log("警告：%s" % warning)
            self.status_var.set("配置校验通过：%d 个评测单元" % len(units))
            self._log("配置校验完成，未运行任何选手程序。")
        elif kind == "done_run":
            run = payload
            self._set_busy(False)
            self.last_run = run
            self._fill_tables(run)
            self.notebook.select(1)
            elapsed = run.duration_ms / 1000.0
            message = "测评完成：%d 个评测单元，用时 %.1f 秒" % (len(run.results), elapsed)
            if run.system_failures:
                message += "；存在 %d 项系统级失败" % len(run.system_failures)
            self.status_var.set(message)
            self._log(message)
            for failure in run.system_failures:
                self._log("系统级失败：%s" % failure)
            self._log("报告已写入：%s" % run.output_dir)
            self._log("可在「成绩总览」「逐题结果」中查看；双击逐题结果行可看测试点详情。")
        elif kind == "error_config":
            self._set_busy(False)
            self.status_var.set("配置或数据校验失败")
            self._log("配置或数据校验失败：")
            for message in payload:
                self._log("  - %s" % message)
            messagebox.showerror("配置错误", "\n".join(payload), parent=self)
        elif kind == "error":
            self._set_busy(False)
            self.status_var.set("发生内部错误")
            self._log("内部错误：\n%s" % payload)
            messagebox.showerror("内部错误", payload.strip().splitlines()[-1], parent=self)

    # ---------- 状态与结果 ----------
    def _set_busy(self, busy: bool, message: str = ""):
        state = "disabled" if busy else "normal"
        for button in self.action_buttons:
            button.configure(state=state)
        if busy:
            self.progress.start(12)
            if message:
                self.status_var.set(message)
        else:
            self.progress.stop()

    def _log(self, text: str):
        self.log_text.configure(state="normal")
        self.log_text.insert("end", str(text) + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _clear_results(self):
        self.summary_tree.delete(*self.summary_tree.get_children())
        self.result_tree.delete(*self.result_tree.get_children())
        self.result_map.clear()
        self.last_run = None

    def _fill_tables(self, run: JudgeRun):
        self.summary_tree.delete(*self.summary_tree.get_children())
        for entry in sorted(run.ranking, key=lambda e: (e["rank"], e["language"], e["contestant"])):
            self.summary_tree.insert("", "end", values=(
                entry["rank"], entry["contestant"],
                LANG_DISPLAY.get(entry["language"], entry["language"]),
                fmt_score(entry["total_score"]), entry["total_time_ms"],
                entry["ac_problems"], entry["non_ac_problems"],
                entry["ce_problems"], entry["re_problems"], entry["notes"],
            ))

        self.result_tree.delete(*self.result_tree.get_children())
        self.result_map.clear()
        lang_order = {"cpp": 0, "python": 1}
        problem_index = {p.name: i for i, p in enumerate(run.config.problems)}
        rows = sorted(run.results, key=lambda r: (
            r.contestant, lang_order.get(r.language, 9), problem_index.get(r.problem_name, 999)))
        for r in rows:
            c = r.counts
            item = self.result_tree.insert("", "end", values=(
                r.contestant, LANG_DISPLAY.get(r.language, r.language),
                r.problem_id, r.problem_name, fmt_score(r.score), fmt_score(r.full_score),
                r.status, c.get("AC", 0), c.get("WA", 0), c.get("TLE", 0), c.get("MLE", 0),
                c.get("RE", 0), c.get("CE", 0), c.get("OLE", 0), c.get("Missing", 0),
                c.get("InvalidFile", 0), c.get("NoInterpreter", 0),
                r.total_time_ms, r.max_time_ms, r.error_summary,
            ), tags=(r.status,))
            self.result_map[item] = r

    def _on_result_double(self, event):
        item = self.result_tree.identify_row(event.y)
        if not item or item not in self.result_map:
            return
        self._show_detail(self.result_map[item])

    def _show_detail(self, result: ProblemResult):
        win = tk.Toplevel(self)
        win.title("%s %s %s 测试点详情" % (
            result.contestant, LANG_DISPLAY.get(result.language, result.language), result.problem_name))
        win.geometry("980x620")
        win.transient(self)
        win.rowconfigure(1, weight=1)
        win.columnconfigure(0, weight=1)

        info = ("题目：%s %s\n得分：%s / %s    题目状态：%s    编译信息：%s\n"
                "错误摘要：%s\n源文件：%s\n编译日志：%s") % (
            result.problem_id, result.problem_title, fmt_score(result.score),
            fmt_score(result.full_score), result.status, result.compile_info,
            result.error_summary or "无", result.source or "-", result.compile_log or "-")
        ttk.Label(win, text=info, justify="left", padding=10,
                  wraplength=940).grid(row=0, column=0, sticky="ew")

        frame = ttk.Frame(win, padding=(10, 0, 10, 6))
        frame.grid(row=1, column=0, sticky="nsew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        columns = ("id", "status", "score", "time", "memory", "exit", "signal",
                   "stdout", "compare", "note")
        headers = ("测试点", "状态", "得分", "用时ms", "内存KB", "退出码", "信号",
                   "stdout字节", "比较结果", "备注")
        widths = (80, 80, 70, 80, 80, 80, 60, 100, 100, 280)
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=9)
        for col, head, width in zip(columns, headers, widths):
            tree.heading(col, text=head)
            tree.column(col, width=width, anchor="center" if width < 150 else "w", stretch=False)
        vbar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        hbar = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vbar.set, xscrollcommand=hbar.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vbar.grid(row=0, column=1, sticky="ns")
        hbar.grid(row=1, column=0, sticky="ew")
        for status, color in STATUS_COLORS.items():
            tree.tag_configure(status, foreground=color)
        for tc in result.testcases:
            tree.insert("", "end", values=(
                tc.id, tc.status, fmt_score(tc.score), tc.time_ms, tc.memory_kb,
                tc.exit_code if tc.exit_code is not None else "-",
                tc.signal if tc.signal is not None else "-",
                tc.stdout_bytes, tc.compare_result or "-", tc.note or "",
            ), tags=(tc.status,))

        detail = ScrolledText(frame, height=9, font=("Consolas", 9), wrap="word", state="disabled")
        detail.grid(row=2, column=0, columnspan=2, sticky="nsew", pady=(6, 0))
        frame.rowconfigure(2, weight=1)

        def on_select(_event=None):
            selection = tree.selection()
            if not selection:
                return
            tc = result.testcases[tree.index(selection[0])]
            payload = tc.to_dict()
            payload["stderr_excerpt"] = tc.stderr_excerpt
            detail.configure(state="normal")
            detail.delete("1.0", "end")
            detail.insert("end", json.dumps(payload, ensure_ascii=False, indent=2))
            detail.configure(state="disabled")

        tree.bind("<<TreeviewSelect>>", on_select)
        if result.testcases:
            first = tree.get_children()[0]
            tree.selection_set(first)
            tree.focus(first)
            on_select()

        buttons = ttk.Frame(win, padding=(10, 0, 10, 10))
        buttons.grid(row=2, column=0, sticky="ew")
        compile_log = self.last_run.output_dir / result.compile_log if (self.last_run and result.compile_log) else None

        def open_compile_log():
            if compile_log is None:
                messagebox.showinfo("提示", "该题没有编译日志。", parent=win)
            else:
                self._open_path(compile_log)

        ttk.Button(buttons, text="打开编译日志", command=open_compile_log).pack(side="left")
        ttk.Button(buttons, text="关闭", command=win.destroy).pack(side="right")

    # ---------- 环境信息 ----------
    def _append_env_placeholder(self):
        self.env_text.configure(state="normal")
        self.env_text.insert("end", "尚未探测环境。\n点击「环境自检」或「开始测评」后显示。\n")
        self.env_text.configure(state="disabled")

    def _set_env_text(self, env: Environment, checks: dict):
        py = env.python
        cpp = env.cpp
        lines = []
        lines.append("== C++ 编译器 ==")
        lines.append("状态：%s" % ("可用" if cpp.available else "不可用"))
        lines.append("命令：%s" % cpp.command)
        lines.append("版本：%s" % (cpp.version or "-"))
        lines.append("路径：%s" % (cpp.path or "-"))
        if cpp.error:
            lines.append("错误：%s" % cpp.error)
        lines.append("")
        lines.append("== Python 解释器 ==")
        lines.append("目标版本：%s" % py.target_version)
        lines.append("实际版本：%s" % (py.actual_version or "未找到"))
        lines.append("解释器路径：%s" % (py.executable or "-"))
        lines.append("精确匹配：%s" % ("是" if py.exact_match else "否"))
        lines.append("版本回退：%s" % ("是" if py.fallback else "否"))
        lines.append("手动指定：%s" % ("是" if py.manual_override else "否"))
        lines.append("要求精确版本：%s" % ("是" if py.require_exact_version else "否"))
        lines.append("允许版本回退：%s" % ("是" if py.allow_version_mismatch else "否"))
        lines.append("")
        lines.append("候选解释器：")
        for cand in py.candidates:
            if cand.found:
                lines.append("  [OK] %-14s %s  (%s)" % (cand.spec, cand.version, cand.executable))
            else:
                lines.append("  [--] %-14s %s" % (cand.spec, cand.error or "未找到"))
        if py.risk_notes:
            lines.append("")
            lines.append("风险提示：")
            for note in py.risk_notes:
                lines.append("  - %s" % note)
        lines.append("")
        lines.append("== 目录与磁盘 ==")
        lines.append("提交目录：%s" % ("OK" if checks.get("submissions_dir") else "不可用"))
        lines.append("数据目录：%s" % ("OK" if checks.get("data_dir") else "不可用"))
        disk = checks.get("disk_free_mb")
        lines.append("输出目录：%s；剩余空间：%s MB" % (
            "可写" if checks.get("output_writable") else "不可写",
            ("%.1f" % disk) if isinstance(disk, (int, float)) and disk >= 0 else "-"))
        for warning in checks.get("warnings", []):
            lines.append("提示：%s" % warning)
        lines.append("")
        lines.append("== 自检结论 ==")
        if checks.get("ok"):
            lines.append("通过")
        else:
            lines.append("未通过：")
            for failure in checks.get("failures", []):
                lines.append("  - %s" % failure)
        self.env_text.configure(state="normal")
        self.env_text.delete("1.0", "end")
        self.env_text.insert("end", "\n".join(lines) + "\n")
        self.env_text.configure(state="disabled")

    def _on_close(self):
        if self.worker is not None and self.worker.is_alive():
            if not messagebox.askyesno("确认退出", "测评仍在进行，确定退出吗？", parent=self):
                return
        self.destroy()


def sys_platform_is_mac() -> bool:
    import sys
    return sys.platform == "darwin"


def main() -> int:
    _set_dpi_awareness()
    app = JudgeGUI()
    app.mainloop()
    return 0
