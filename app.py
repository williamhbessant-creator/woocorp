"""Render-compatible entry point for the Woocorp chat service."""

from chat.server import app, socketio

__all__ = ["app", "socketio"]
