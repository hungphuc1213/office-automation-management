"""Tắt mọi tiến trình AI Office cũ (API python, web Next.js) trước khi khởi động lại.

Lý do: nếu API cũ còn chạy, app sẽ dùng code cũ, đọc cấu hình cũ, và 2 API chạy song song làm agent bị "kẹt giả".
Cách làm (Windows): chỉ tắt tiến trình có dòng lệnh chứa "aioffice.main" hoặc Next.js chạy trong thư mục
ai-office này. Không tắt theo cổng để tránh tắt nhầm app khác của bạn.
"""
import os
import subprocess
import sys

PORTS = [8000, 8787, 18080, 28000, 38000, 48000, 3000, 3210, 5173, 13000, 23000, 33000, 43000]
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).lower()


def run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, shell=False, timeout=20).stdout or ""
    except Exception:
        return ""


def pids_on_ports():
    out = run(["netstat", "-ano", "-p", "TCP"])
    pids = set()
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[3].upper() == "LISTENING":
            addr = parts[1]
            try:
                port = int(addr.rsplit(":", 1)[1])
            except (ValueError, IndexError):
                continue
            if port in PORTS and addr.startswith(("127.0.0.1", "0.0.0.0", "[::1]", "[::]")):
                pids.add(parts[4])
    return pids


def pids_by_cmdline():
    ps = ("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and ($_.CommandLine -match 'aioffice' -or "
          "($_.CommandLine -match 'next' -and $_.CommandLine.ToLower().Contains('" + HERE.replace("'", "''") + "'))) } | "
          "ForEach-Object { $_.ProcessId }")
    out = run(["powershell", "-NoProfile", "-Command", ps])
    return {p.strip() for p in out.splitlines() if p.strip().isdigit()}


def pids_by_wmic():
    """Dự phòng khi PowerShell bị chặn: dùng wmic liệt kê python/node kèm dòng lệnh."""
    out = run(["wmic", "process", "where", "name='python.exe' or name='pythonw.exe' or name='node.exe'", "get", "ProcessId,CommandLine", "/format:csv"])
    pids = set()
    for line in out.splitlines():
        low = line.lower()
        parts = line.rsplit(",", 1)
        if len(parts) == 2 and parts[1].strip().isdigit() and ("aioffice" in low or ("next" in low and HERE in low)):
            pids.add(parts[1].strip())
    return pids


def main():
    if os.name != "nt":
        return
    me = str(os.getpid())
    pids = (pids_by_cmdline() | pids_by_wmic()) - {me, "0", "4"}
    for pid in sorted(pids):
        run(["taskkill", "/PID", pid, "/T", "/F"])
    print(f"[AI Office] Da tat {len(pids)} tien trinh cu." if pids else "[AI Office] Khong co tien trinh cu.")


if __name__ == "__main__":
    main()
    sys.exit(0)
