"""Woocorp website entry point."""

from pathlib import Path

from flask import Flask, send_from_directory
from werkzeug.middleware.dispatcher import DispatcherMiddleware

from server import app as chat_app
from server import socketio

ROOT = Path(__file__).resolve().parent
app = Flask(__name__)


@app.get("/")
def homepage():
    return send_from_directory(ROOT, "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/donate")
@app.get("/donate/")
def donate():
    return send_from_directory(ROOT / "donate", "index.html")


@app.get("/donate/merch")
@app.get("/donate/merch/")
def donate_merch():
    return send_from_directory(ROOT / "donate" / "merch", "index.html")


@app.get("/shop/3D")
@app.get("/shop/3D/")
def woo_prints():
    return send_from_directory(ROOT / "shop" / "3D", "index.html")


@app.get("/shop/3D/builder")
@app.get("/shop/3D/builder/")
def woo_prints_builder():
    return send_from_directory(ROOT / "shop" / "3D" / "builder", "index.html")


@app.get("/chat")
@app.get("/chat/")
def chat_redirect():
    from flask import redirect

    return redirect("/chat/", code=308)


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def website_files(path):
    file_path = (ROOT / path).resolve()
    if ROOT.resolve() not in file_path.parents and file_path != ROOT.resolve():
        return {"error": "Not found."}, 404
    if file_path.is_file():
        return send_from_directory(ROOT, path)
    return {"error": "Not found."}, 404


app.wsgi_app = DispatcherMiddleware(app.wsgi_app, {
    "/chat": chat_app,
})


__all__ = ["app", "socketio"]
