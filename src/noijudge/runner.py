"""编译与运行：独立临时目录、标准输入输出重定向、时限/内存/输出限制、杀进程组。"""
from __future__ import annotations

import ctypes
import os
import signal
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from .util import decode_bytes

IS_WINDOWS = os.name == "nt"
CREATE_NO_WINDOW = 0x08000000 if IS_WINDOWS else 0
CREATE_NEW_PROCESS_GROUP = 0x00000200 if IS_WINDOWS else 0
STDERR_CAPTURE_LIMIT = 256 * 1024

# Windows 常见崩溃 NTSTATUS
NTSTATUS_NAMES = {
    0xC0000005: "ACCESS_VIOLATION",
    0xC00000FD: "STACK_OVERFLOW",
    0xC0000409: "STACK_BUFFER_OVERRUN",
    0xC0000374: "HEAP_CORRUPTION",
    0xC0000135: "DLL_NOT_FOUND",
    0xC000013A: "CONTROL_C_EXIT",
    0x80000003: "BREAKPOINT",
}


@dataclass
class CompileResult:
    ok: bool
    log: str
    command: List[str]
    duration_ms: int
    executable: Optional[Path] = None
    timed_out: bool = False


@dataclass
class RunOutcome:
    status: str = ""                 # "" 表示正常结束，需要比较输出
    time_ms: int = 0
    memory_kb: int = 0
    exit_code: Optional[int] = None
    signal: Optional[int] = None
    stdout_bytes: int = 0
    stderr_text: str = ""
    killed_reason: str = ""
    note: str = ""


if IS_WINDOWS:
    class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_ulong),
            ("PageFaultCount", ctypes.c_ulong),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    class _MemoryMonitor:
        def __init__(self, pid: int):
            self.handle = None
            self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            self.psapi = ctypes.WinDLL("psapi", use_last_error=True)
            self.kernel32.OpenProcess.restype = ctypes.c_void_p
            self.kernel32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
            self.kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
            self.psapi.GetProcessMemoryInfo.argtypes = [
                ctypes.c_void_p, ctypes.POINTER(_PROCESS_MEMORY_COUNTERS), ctypes.c_uint32]
            self.psapi.GetProcessMemoryInfo.restype = ctypes.c_int
            PROCESS_QUERY_INFORMATION = 0x0400
            PROCESS_VM_READ = 0x0010
            try:
                self.handle = self.kernel32.OpenProcess(
                    PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, 0, pid)
            except Exception:
                self.handle = None

        def peak_kb(self) -> int:
            if not self.handle:
                return 0
            counters = _PROCESS_MEMORY_COUNTERS()
            counters.cb = ctypes.sizeof(counters)
            if self.psapi.GetProcessMemoryInfo(self.handle, ctypes.byref(counters), counters.cb):
                return int(counters.PeakWorkingSetSize // 1024)
            return 0

        def close(self):
            if self.handle:
                try:
                    self.kernel32.CloseHandle(self.handle)
                except Exception:
                    pass
                self.handle = None
else:
    class _MemoryMonitor:  # type: ignore
        def __init__(self, pid: int):
            self.status_path = "/proc/%d/status" % pid

        def peak_kb(self) -> int:
            try:
                with open(self.status_path, "r", encoding="utf-8", errors="replace") as fh:
                    for line in fh:
                        if line.startswith("VmHWM:"):
                            return int(line.split()[1])
            except (OSError, ValueError, IndexError):
                return 0
            return 0

        def close(self):
            pass


def _popen_kwargs() -> dict:
    kwargs = {"creationflags": CREATE_NO_WINDOW}
    if not IS_WINDOWS:
        kwargs["start_new_session"] = True
    return kwargs


def _kill_tree(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    if IS_WINDOWS:
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           creationflags=CREATE_NO_WINDOW, timeout=15)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
    else:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            try:
                proc.kill()
            except Exception:
                pass
    try:
        proc.wait(timeout=15)
    except Exception:
        pass


def compile_cpp(compiler_argv: List[str],
                flags: List[str],
                std: str,
                source: Path,
                workdir: Path,
                timeout_ms: int) -> CompileResult:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    exe = workdir / ("prog.exe" if IS_WINDOWS else "prog")
    argv = list(compiler_argv) + list(flags)
    if std and not any(f.startswith("-std=") for f in flags):
        argv.append("-std=" + std)
    argv += [str(source), "-o", str(exe)]
    start = time.perf_counter()
    try:
        proc = subprocess.run(
            argv,
            cwd=str(workdir),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=max(1.0, timeout_ms / 1000.0),
            **_popen_kwargs(),
        )
    except FileNotFoundError:
        return CompileResult(False, "未找到编译器命令: %s" % " ".join(argv), argv,
                             int((time.perf_counter() - start) * 1000))
    except subprocess.TimeoutExpired:
        return CompileResult(False, "编译超时（>%d ms）" % timeout_ms, argv,
                             int((time.perf_counter() - start) * 1000), timed_out=True)
    except OSError as exc:
        return CompileResult(False, "启动编译器失败: %s" % exc, argv,
                             int((time.perf_counter() - start) * 1000))

    duration = int((time.perf_counter() - start) * 1000)
    log = decode_bytes(proc.stderr)
    stdout_text = decode_bytes(proc.stdout)
    if stdout_text:
        log = (log + "\n" + stdout_text) if log else stdout_text
    ok = proc.returncode == 0 and exe.is_file()
    if proc.returncode == 0 and not exe.is_file():
        log += "\n编译器返回 0 但未生成可执行文件: %s" % exe
    return CompileResult(ok, log, argv, duration, exe if exe.is_file() else None)


def check_python_syntax(python_argv: List[str], source: Path, timeout_ms: int = 30000) -> CompileResult:
    code = "import sys; compile(open(sys.argv[1], 'rb').read(), sys.argv[1], 'exec')"
    argv = list(python_argv) + ["-I", "-c", code, str(source)]
    start = time.perf_counter()
    try:
        proc = subprocess.run(
            argv,
            cwd=tempfile.gettempdir(),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=max(1.0, timeout_ms / 1000.0),
            **_popen_kwargs(),
        )
    except FileNotFoundError:
        return CompileResult(False, "未找到 Python 解释器: %s" % python_argv[0], argv,
                             int((time.perf_counter() - start) * 1000))
    except subprocess.TimeoutExpired:
        return CompileResult(False, "Python 语法检查超时", argv,
                             int((time.perf_counter() - start) * 1000), timed_out=True)
    except OSError as exc:
        return CompileResult(False, "启动 Python 解释器失败: %s" % exc, argv,
                             int((time.perf_counter() - start) * 1000))
    duration = int((time.perf_counter() - start) * 1000)
    log = decode_bytes(proc.stderr) or decode_bytes(proc.stdout)
    return CompileResult(proc.returncode == 0, log, argv, duration)


def run_program(argv: List[str],
                cwd: Path,
                stdin_path: Path,
                out_path: Path,
                err_path: Path,
                time_limit_ms: int,
                memory_limit_mb: int,
                output_limit_bytes: int) -> RunOutcome:
    cwd = Path(cwd)
    cwd.mkdir(parents=True, exist_ok=True)
    out_path = Path(out_path)
    err_path = Path(err_path)
    start = time.perf_counter()
    try:
        fin = open(stdin_path, "rb")
        fout = open(out_path, "wb")
        ferr = open(err_path, "wb")
    except OSError as exc:
        return RunOutcome(status="RE", note="无法准备标准输入输出: %s" % exc,
                          time_ms=int((time.perf_counter() - start) * 1000))

    proc = None
    killed_reason = ""
    elapsed = 0
    peak_kb = 0
    monitor = None
    out_state = {"bytes": 0, "limit_hit": False}
    err_buffer = bytearray()
    threads: List[threading.Thread] = []

    def read_stdout():
        try:
            while True:
                chunk = proc.stdout.read(65536)
                if not chunk:
                    break
                if output_limit_bytes:
                    remaining = output_limit_bytes - out_state["bytes"]
                else:
                    remaining = len(chunk)
                if remaining > 0:
                    part = chunk[:remaining]
                    fout.write(part)
                    out_state["bytes"] += len(part)
                if output_limit_bytes and len(chunk) > max(remaining, 0):
                    out_state["limit_hit"] = True
                    # 停止读取，子进程会因管道写满而阻塞，由主线程终止
                    break
        except (ValueError, OSError):
            pass
        finally:
            try:
                proc.stdout.close()
            except Exception:
                pass

    def read_stderr():
        try:
            while True:
                chunk = proc.stderr.read(65536)
                if not chunk:
                    break
                room = STDERR_CAPTURE_LIMIT - len(err_buffer)
                if room > 0:
                    part = chunk[:room]
                    err_buffer.extend(part)
                    ferr.write(part)
        except (ValueError, OSError):
            pass
        finally:
            try:
                proc.stderr.close()
            except Exception:
                pass

    try:
        try:
            kwargs = _popen_kwargs()
            if IS_WINDOWS:
                kwargs["creationflags"] = CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
            proc = subprocess.Popen(
                argv,
                cwd=str(cwd),
                stdin=fin,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=dict(os.environ),
                **kwargs,
            )
        except FileNotFoundError:
            elapsed = int((time.perf_counter() - start) * 1000)
            return RunOutcome(status="RE", time_ms=elapsed,
                              note="无法启动程序，命令不存在: %s" % " ".join(argv))
        except OSError as exc:
            elapsed = int((time.perf_counter() - start) * 1000)
            return RunOutcome(status="RE", time_ms=elapsed,
                              note="无法启动程序: %s" % exc)

        monitor = _MemoryMonitor(proc.pid) if proc.pid else None
        for target in (read_stdout, read_stderr):
            thread = threading.Thread(target=target, daemon=True)
            thread.start()
            threads.append(thread)

        while True:
            rc = proc.poll()
            elapsed = int((time.perf_counter() - start) * 1000)
            if monitor is not None:
                peak_kb = max(peak_kb, monitor.peak_kb())
            if rc is not None:
                break
            if out_state["limit_hit"]:
                killed_reason = "OLE"
                break
            if elapsed > time_limit_ms:
                killed_reason = "TLE"
                break
            if memory_limit_mb and peak_kb > memory_limit_mb * 1024:
                killed_reason = "MLE"
                break
            time.sleep(0.003)

        if killed_reason:
            time_ms = elapsed
            _kill_tree(proc)
        else:
            time_ms = int((time.perf_counter() - start) * 1000)

        if monitor is not None:
            peak_kb = max(peak_kb, monitor.peak_kb())
    finally:
        if monitor is not None:
            monitor.close()
        for thread in threads:
            thread.join(timeout=10)
        for stream in (getattr(proc, "stdout", None), getattr(proc, "stderr", None), fin):
            if stream is not None:
                try:
                    stream.close()
                except Exception:
                    pass
        try:
            fout.close()
        except Exception:
            pass
        try:
            ferr.close()
        except Exception:
            pass

    stdout_bytes = out_state["bytes"]
    stderr_text = decode_bytes(bytes(err_buffer)) if err_buffer else ""

    exit_code = proc.returncode if proc is not None else None
    sig = None
    if exit_code is not None and exit_code < 0 and not IS_WINDOWS:
        sig = -exit_code
    crash_name = ""
    if IS_WINDOWS and exit_code is not None and exit_code in NTSTATUS_NAMES:
        crash_name = NTSTATUS_NAMES[exit_code]

    status = killed_reason
    note = ""
    if killed_reason == "TLE":
        note = "超过时间限制 %d ms，已强制终止" % time_limit_ms
    elif killed_reason == "MLE":
        note = "峰值内存 %d KB 超过限制 %d KB，已强制终止" % (
            peak_kb, memory_limit_mb * 1024)
    elif killed_reason == "OLE":
        note = "输出超过限制 %d 字节，已强制终止" % output_limit_bytes
    if not status and out_state["limit_hit"]:
        status = "OLE"
        note = "程序结束时输出超过限制 %d 字节" % output_limit_bytes
    if not status and exit_code not in (0, None):
        status = "RE"
        if crash_name:
            note = "进程崩溃: %s (0x%08X)" % (crash_name, exit_code)
        elif sig is not None:
            note = "进程被信号 %d 终止" % sig
        else:
            note = "非 0 退出码: %s" % exit_code
    return RunOutcome(
        status=status,
        time_ms=time_ms,
        memory_kb=peak_kb,
        exit_code=exit_code,
        signal=sig,
        stdout_bytes=stdout_bytes,
        stderr_text=stderr_text,
        killed_reason=killed_reason,
        note=note,
    )
