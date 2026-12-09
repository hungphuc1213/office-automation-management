#!/usr/bin/env bash
# AI Office — chạy demo trên macOS / Linux.  Dùng:  ./start-demo.sh   (Ctrl+C để tắt)
set -e
cd "$(dirname "$0")"
ROOT="$(pwd)"

PY=$(command -v python3 || command -v python || true)
if [ -z "$PY" ]; then echo "[AI Office] Cần Python 3.10+ — tải tại https://www.python.org/downloads/"; exit 1; fi
"$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' || { echo "[AI Office] Cần Python 3.10 trở lên"; exit 1; }
command -v npm >/dev/null || { echo "[AI Office] Cần Node.js 18.18+ — tải tại https://nodejs.org"; exit 1; }

eval "$("$PY" scripts/pick_ports.py | sed 's/^/export /')"
echo "[AI Office] Địa chỉ app: http://127.0.0.1:$WEB_PORT   (API nội bộ: $API_PORT)"

# --- API (Python)
cd "$ROOT/apps/api"
[ -d .venv ] || { echo "[AI Office] Tạo môi trường Python..."; "$PY" -m venv .venv; }
.venv/bin/python -m pip install -q -r requirements.txt
PORT=$API_PORT .venv/bin/python -m aioffice.main &
API_PID=$!

# --- Web (Next.js)
cd "$ROOT/apps/web"
[ -d node_modules ] || { echo "[AI Office] Cài thư viện web (lần đầu mất 1–2 phút)..."; npm install --no-audit --no-fund; }
API_URL="http://127.0.0.1:$API_PORT" npm run dev -- -H 127.0.0.1 -p "$WEB_PORT" &
WEB_PID=$!

cleanup() { echo; echo "[AI Office] Đang tắt..."; kill $API_PID $WEB_PID 2>/dev/null || true; }
trap cleanup INT TERM EXIT

URL="http://127.0.0.1:$WEB_PORT"
( sleep 15; (command -v open >/dev/null && open "$URL") || (command -v xdg-open >/dev/null && xdg-open "$URL") || true ) &
echo "[AI Office] Trình duyệt sẽ mở sau ~15 giây. Nhấn Ctrl+C để tắt."
wait
