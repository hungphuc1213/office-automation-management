"""Đồng hồ mô phỏng.

- scale = số giây mô phỏng cho mỗi giây thật (mặc định 20).
- Đồng hồ CHỈ chạy khi có việc đang mở và không bị tạm dừng (sweeper bật/tắt mỗi giây),
  nên mở app để đó không bị "trôi" sang buổi tối.
- Mỗi lần đặt lại demo / chạy kịch bản mới: về Thứ Hai 08:30.
Mọi timestamp trong DB là epoch giây theo đồng hồ mô phỏng.
"""
import time
from datetime import datetime, timedelta, timezone

VN = timezone(timedelta(hours=7))
WEEKDAYS = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]


class Clock:
    def __init__(self, scale: float = 20.0):
        self.scale = float(scale)
        self.running = False
        self.reset()

    def reset(self, scale: float | None = None):
        if scale is not None:
            self.scale = float(scale)
        today = datetime.now(VN).replace(hour=8, minute=30, second=0, microsecond=0)
        monday = today - timedelta(days=today.weekday())
        self._sim = monday.timestamp()
        self._real = time.monotonic()

    def now(self) -> float:
        if not self.running:
            return self._sim
        return self._sim + (time.monotonic() - self._real) * self.scale

    def _freeze(self):
        self._sim = self.now()
        self._real = time.monotonic()

    def set_running(self, on: bool):
        if on != self.running:
            self._freeze()
            self.running = on

    def set_scale(self, scale: float):
        self._freeze()
        self.scale = float(scale)

    @staticmethod
    def fmt(ts: float | None) -> str:
        if ts is None:
            return ""
        return datetime.fromtimestamp(ts, VN).strftime("%H:%M")

    @staticmethod
    def label(ts: float) -> str:
        d = datetime.fromtimestamp(ts, VN)
        return f"{WEEKDAYS[d.weekday()]} {d.strftime('%H:%M')}"


clock = Clock()
