"""Tìm cổng trống cho API và Web trên 127.0.0.1.

Windows có thể giữ trước một số dải cổng (Hyper-V/Docker) → lỗi EACCES. Script thử lần lượt từng cổng.
In ra dạng KEY=VALUE để start-demo.bat đọc.
"""
import socket

API_CANDIDATES = [8000, 8787, 18080, 28000, 38000, 48000]
WEB_CANDIDATES = [3000, 3210, 5173, 13000, 23000, 33000, 43000]


def free(port: int) -> bool:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def pick(cands, avoid=()):
    for p in cands:
        if p not in avoid and free(p):
            return p
    s = socket.socket()
    s.bind(("127.0.0.1", 0))  # để hệ điều hành chọn
    p = s.getsockname()[1]
    s.close()
    return p


api = pick(API_CANDIDATES)
web = pick(WEB_CANDIDATES, avoid=(api,))
print(f"API_PORT={api}")
print(f"WEB_PORT={web}")
