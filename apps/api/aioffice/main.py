"""Chạy API: python -m aioffice.main  (trong thư mục apps/api)."""
import asyncio
import contextlib
import logging
import os

ENV_PATH = os.path.join(os.path.dirname(__file__), "..", ".env")


def load_env(path=ENV_PATH):
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_env()

from . import db, runtime, seed  # noqa: E402
from .api import create_app  # noqa: E402
from .clock import clock  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


_LOCK = None


def single_instance():
    """Chỉ cho 1 API chạy trên cùng database. 2 server cùng chạy sẽ tranh nhau xử lý việc → agent bị kẹt giả."""
    global _LOCK
    path = os.path.join(os.path.dirname(os.path.abspath(db.DB_PATH)), "api-v2.lock")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    _LOCK = open(path, "a+")
    try:
        if os.name == "nt":
            import msvcrt
            _LOCK.seek(0)
            msvcrt.locking(_LOCK.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(_LOCK.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("\n[AI Office] Đã có một API khác đang chạy trên cùng dữ liệu.")
        print("[AI Office] Hãy đóng cửa sổ 'AI Office API' cũ (hoặc chạy lại start-demo.bat, script sẽ tự đóng), rồi mở lại.\n")
        raise SystemExit(1)


@contextlib.asynccontextmanager
async def lifespan(app):
    seed.seed()
    runtime.claim_instance()
    db.set_setting("auto_acts", False)  # đã bỏ chế độ tự động theo giờ
    if db.get_setting("acts") is None:  # DB từ bản cũ → áp cài đặt mới cho quay video
        for k in ("time_scale", "sim_delay", "inject_loop"):
            db.set_setting(k, seed.DEFAULT_SETTINGS[k])
    for k, v in seed.DEFAULT_SETTINGS.items():
        if db.get_setting(k) is None:
            db.set_setting(k, v)
    db.set_setting("paused", False)
    if not db.get_setting("hybrid_local_v1"):  # theo yêu cầu: Hybrid + model chạy trên máy (Ollama)
        db.set_setting("provider", "ollama")
        db.set_setting("mode", "hybrid")
        db.set_setting("hybrid_local_v1", True)
    if db.get_setting("mode") not in ("sim", "hybrid", "live"):
        db.set_setting("mode", "hybrid")
    env_mode = os.environ.get("AIOFFICE_DEFAULT_MODE", "").strip()  # cloud: không có Ollama → mặc định Mô phỏng
    if env_mode in ("sim", "hybrid", "live") and not db.get_setting("env_mode_applied"):
        db.set_setting("mode", env_mode)
        db.set_setting("env_mode_applied", True)
    runtime.requeue_model_errors("Khởi động lại với cấu hình model mới")
    clock.reset(db.get_setting("time_scale", 20))
    # task đang chạy dở khi tắt server → cho chạy lại từ checkpoint
    db.ex("UPDATE tasks SET status = 'queued' WHERE status IN ('running','planning') AND parked = 0")
    jobs = [asyncio.create_task(runtime.worker()), asyncio.create_task(runtime.sweeper())]
    yield
    runtime.stop()
    for j in jobs:
        j.cancel()


app = create_app(lifespan)

if __name__ == "__main__":
    import uvicorn
    single_instance()
    cloud = bool(os.environ.get("RENDER") or os.environ.get("AIOFFICE_CLOUD"))
    uvicorn.run(app, host=os.environ.get("HOST", "0.0.0.0" if cloud else "127.0.0.1"), port=int(os.environ.get("PORT", "8000")),
                log_level="info", proxy_headers=cloud, forwarded_allow_ips="*" if cloud else None)
