"""Render entry point for the Woocorp chat service."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server import app, socketio

__all__ = ["app", "socketio"]

__all__ = ["app", "socketio"]
