"""阶段5：启动体检。拉起生成系统 → 健康探测 → 受限自动修复（≤3 次，可审计）。"""
import json
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path


class HealthCheckError(RuntimeError):
    pass


def _free_port(base: int) -> int:
    for port in range(base, base + 60):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise HealthCheckError("无可用端口")


def _probe(port: int, timeout: float = 25.0) -> bool:
    """轮询 /health 与登录页。"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=3) as resp:
                if resp.status == 200 and b"ok" in resp.read():
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/login", timeout=3) as r2:
                        if r2.status == 200:
                            return True
        except Exception:
            pass
        time.sleep(0.6)
    return False


def start_app(project_dir: Path, seed: int, repair_log: list) -> tuple:
    """启动并体检；失败时受限修复（换端口 / 重建数据库）最多 3 轮。
    返回 (proc, port)。"""
    from . import config

    proc = None
    # system 目录是全新装配的，旧 app.db 对应旧 schema/旧种子，统一删掉重建
    (project_dir / "data" / "app.db").unlink(missing_ok=True)
    for attempt in range(1, config.MAX_REPAIR_ATTEMPTS + 1):
        if proc:
            proc.terminate()
            proc.wait(timeout=5)
        port = _free_port(config.APP_PORT_BASE + seed % 160 + attempt * 7)
        log_file = project_dir / "server.log"
        log = open(log_file, "ab")
        proc = subprocess.Popen(
            [sys.executable, "run_server.py", "--port", str(port)],
            cwd=str(project_dir), stdout=log, stderr=subprocess.STDOUT,
        )
        if _probe(port):
            repair_log.append({"attempt": attempt, "action": "none", "ok": True, "port": port})
            return proc, port
        # 修复1：换端口重试（已含在循环）；修复2：重建数据库
        repair_log.append({
            "attempt": attempt, "action": "restart_with_new_port",
            "ok": False, "port": port,
            "stderr_tail": _tail(log_file),
        })
        db_file = project_dir / "data" / "app.db"
        if db_file.exists() and attempt >= 2:
            db_file.unlink()
            subprocess.run([sys.executable, "seed.py", "--reset"], cwd=str(project_dir),
                           capture_output=True, timeout=60)
            repair_log.append({"attempt": attempt, "action": "rebuild_db", "ok": True})
    proc and proc.terminate()
    raise HealthCheckError(
        f"启动体检失败（{config.MAX_REPAIR_ATTEMPTS} 次修复后仍不健康），详见 {project_dir}/server.log")


def _tail(path: Path, n: int = 15) -> str:
    try:
        return "\n".join(path.read_text(encoding="utf-8", errors="ignore").splitlines()[-n:])
    except OSError:
        return ""


def stop_app(proc):
    if proc:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
