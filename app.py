"""Woocorp website entry point."""

from pathlib import Path
import importlib.util

from flask import Flask, Response, jsonify, redirect, send_from_directory
from werkzeug.middleware.dispatcher import DispatcherMiddleware

from server import app as chat_app
from server import socketio

ROOT = Path(__file__).resolve().parent
app = Flask(__name__)

SHOP_APP_PATH = next(
    (
        path
        for path in (
            ROOT / "shop" / "3D" / "app.py",
            ROOT / "3D" / "app.py",
        )
        if path.is_file()
    ),
    None,
)
SHOP_DIR = SHOP_APP_PATH.parent if SHOP_APP_PATH is not None else next(
    (
        directory
        for directory in (
            ROOT / "shop" / "3D",
            ROOT / "3D",
        )
        if (directory / "index.html").is_file()
    ),
    ROOT / "shop" / "3D",
)
shop_app = None
if SHOP_APP_PATH is not None:
    SHOP_SPEC = importlib.util.spec_from_file_location("woocorp_shop_3d", SHOP_APP_PATH)
    if SHOP_SPEC is not None and SHOP_SPEC.loader is not None:
        shop_app_module = importlib.util.module_from_spec(SHOP_SPEC)
        SHOP_SPEC.loader.exec_module(shop_app_module)
        shop_app = shop_app_module.app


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


@app.get("/patrons")
@app.get("/patrons/")
def patrons():
    page = ROOT / "patrons" / "index.html"
    if not page.is_file():
        return {"error": "Patrons page is missing."}, 404
    return send_from_directory(ROOT / "patrons", "index.html")


@app.get("/patrons/<path:filename>")
def patrons_assets(filename):
    asset = (ROOT / "patrons" / filename).resolve()
    patrons_dir = (ROOT / "patrons").resolve()
    if patrons_dir not in asset.parents and asset != patrons_dir:
        return {"error": "Not found."}, 404
    if asset.is_file():
        return send_from_directory(patrons_dir, filename)
    return {"error": "Not found."}, 404


@app.get("/shop/3D")
@app.get("/shop/3D/")
def woo_prints():
    page = SHOP_DIR / "index.html"
    if not page.is_file():
        return {"error": "Woo Prints storefront files are missing from this deployment."}, 404
    return send_from_directory(SHOP_DIR, "index.html")


@app.get("/shop/3D/builder")
@app.get("/shop/3D/builder/")
def woo_prints_builder():
    page = SHOP_DIR / "builder" / "index.html"
    if not page.is_file():
        return {"error": "Woo Prints builder files are missing from this deployment."}, 404
    return send_from_directory(SHOP_DIR / "builder", "index.html")


@app.get("/shop/3D/api/config.js")
def woo_prints_config():
    if shop_app is not None:
        return {"error": "Woo Prints API is mounted separately."}, 404
    return Response(
        "window.WOO_PRINTS_SUPABASE = null;",
        mimetype="text/javascript",
    )


@app.get("/shop/3D/api/health")
def woo_prints_health():
    if shop_app is not None:
        return {"error": "Woo Prints API is mounted separately."}, 404
    return jsonify(
        {"error": "Woo Prints backend is not included in this deployment."}
    ), 503


@app.get("/shop/3d")
@app.get("/shop/3d/")
def woo_prints_lowercase():
    return redirect("/shop/3D/", code=308)


@app.get("/shop/3d/builder")
@app.get("/shop/3d/builder/")
def woo_prints_builder_lowercase():
    return redirect("/shop/3D/builder/", code=308)


@app.get("/shop/3d/<path:filename>")
def woo_prints_lowercase_asset(filename):
    return redirect(f"/shop/3D/{filename}", code=308)


@app.get("/shop/3D/<path:filename>")
def woo_prints_assets(filename):
    asset = (SHOP_DIR / filename).resolve()
    shop_dir = SHOP_DIR.resolve()
    if shop_dir not in asset.parents and asset != shop_dir:
        return {"error": "Not found."}, 404
    if asset.is_file():
        return send_from_directory(SHOP_DIR, filename)
    return {"error": "Not found."}, 404


@app.get("/woosh")
@app.get("/woosh/")
def woosh():
    return redirect("/shop/woosh/", code=308)


@app.get("/woosh/nature")
@app.get("/woosh/nature/")
def woosh_nature():
    return redirect("/shop/woosh/nature/", code=308)


@app.get("/woosh/focus")
@app.get("/woosh/focus/")
def woosh_focus():
    return redirect("/shop/woosh/focus/", code=308)


@app.get("/shop/woosh")
@app.get("/shop/woosh/")
def shop_woosh():
    return send_from_directory(ROOT / "shop" / "woosh", "index.html")


@app.get("/shop/woosh/nature")
@app.get("/shop/woosh/nature/")
def shop_woosh_nature():
    return send_from_directory(ROOT / "shop" / "woosh" / "nature", "index.html")


@app.get("/shop/woosh/focus")
@app.get("/shop/woosh/focus/")
def shop_woosh_focus():
    return send_from_directory(ROOT / "shop" / "woosh" / "focus", "index.html")


@app.get("/shop/woosh/<path:filename>")
def shop_woosh_assets(filename):
    if "/" not in filename:
        return send_from_directory(ROOT / "shop" / "woosh", filename)
    return {"error": "Not found."}, 404


@app.get("/shop/woosh/nature/<path:filename>")
def shop_woosh_nature_assets(filename):
    return send_from_directory(ROOT / "shop" / "woosh" / "nature", filename)


@app.get("/shop/woosh/focus/<path:filename>")
def shop_woosh_focus_assets(filename):
    return send_from_directory(ROOT / "shop" / "woosh" / "focus", filename)


@app.get("/woosh/<path:filename>")
def woosh_assets(filename):
    if "/" not in filename:
        return send_from_directory(ROOT / "shop" / "woosh", filename)
    return {"error": "Not found."}, 404


@app.get("/woosh/nature/<path:filename>")
def woosh_nature_assets(filename):
    return send_from_directory(ROOT / "shop" / "woosh" / "nature", filename)


@app.get("/woosh/focus/<path:filename>")
def woosh_focus_assets(filename):
    return send_from_directory(ROOT / "shop" / "woosh" / "focus", filename)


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


mounted_apps = {
    "/chat": chat_app,
}
if shop_app is not None:
    mounted_apps["/shop/3D"] = shop_app
app.wsgi_app = DispatcherMiddleware(app.wsgi_app, mounted_apps)


__all__ = ["app", "socketio"]
