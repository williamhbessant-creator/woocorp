"""Render-compatible entry point for the Woocorp chat service."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
CHAT_DIR = ROOT / "chat"
if str(CHAT_DIR) not in sys.path:
    sys.path.insert(0, str(CHAT_DIR))

try:
    from chat.server import app, socketio
except ModuleNotFoundError:
    import server as chat_server

    app = chat_server.app
    socketio = chat_server.socketio

__all__ = ["app", "socketio"]
