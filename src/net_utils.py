"""网络服务工具"""
import socket

from .config import WEB_HOST, WEB_PORT


def find_available_port(host: str = WEB_HOST, start: int = WEB_PORT, count: int = 20) -> int:
    """查找可用端口，避免重复启动时端口被占用"""
    for port in range(start, start + count):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind((host, port))
                return port
            except OSError:
                continue
    raise OSError(
        f"端口 {start}-{start + count - 1} 均已被占用，"
        "请关闭其他实例或设置环境变量 GRADIO_SERVER_PORT。"
    )
