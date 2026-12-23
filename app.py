"""Render-compatible entry point for the Woocorp chat service."""

import importlib.util
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
CHAT_DIRS = [
    ROOT / "chat",
    ROOT / "woocorpchatserver",
    ROOT.parent / "chat",
    ROOT.parent / "woocorpchatserver",
]

server_path = next(
    (directory / "server.py" for directory in CHAT_DIRS if (directory / "server.py").is_file()),
    None,
)

if server_path is None:
    candidates = [
        path for path in ROOT.rglob("server.py")
        if path.is_file()
        and (path.parent / "enhancements.py").is_file()
        and (path.parent / "templates").is_dir()
    ]
    server_path = candidates[0] if candidates else None

if server_path is None:
    raise RuntimeError(
        "Could not find the Woocorp chat server. "
        f"Deployment root: {ROOT}"
    )

CHAT_DIR = server_path.parent
if str(CHAT_DIR) not in sys.path:
    sys.path.insert(0, str(CHAT_DIR))

try:
    package_name = CHAT_DIR.name
    chat_server = __import__(f"{package_name}.server", fromlist=["app", "socketio"])
except (ImportError, ModuleNotFoundError):
    spec = importlib.util.spec_from_file_location("woocorp_chat_server", server_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load chat server from {server_path}")
    chat_server = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = chat_server
    spec.loader.exec_module(chat_server)

app = chat_server.app
socketio = chat_server.socketio

__all__ = ["app", "socketio"]

__all__ = ["app", "socketio"]
