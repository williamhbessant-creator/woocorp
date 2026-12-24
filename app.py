"""Woocorp website entry point."""

from pathlib import Path
import importlib.util
import json
import os
import re

import stripe
from flask import Flask, Response, jsonify, redirect, request, send_from_directory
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
    missing = []
    for name in (
        "STRIPE_SECRET_KEY",
        "SUPABASE_URL",
        "SUPABASE_PUBLISHABLE_KEY",
        "SUPABASE_SECRET_KEY",
        "STRIPE_DONATION_WEBHOOK_SECRET",
    ):
        if not os.environ.get(name, "").strip():
            missing.append(name)
    return jsonify(
        {
            "status": "ok" if not missing else "degraded",
            "missing_donation_settings": missing,
        }
    )


@app.get("/general.css")
def general_stylesheet():
    return send_from_directory(ROOT, "general.css", mimetype="text/css")


@app.get("/styles.css")
def homepage_stylesheet():
    return send_from_directory(ROOT, "styles.css", mimetype="text/css")


@app.get("/donate")
@app.get("/donate/")
def donate():
    return send_from_directory(ROOT / "donate", "index.html")


@app.get("/donate/merch")
@app.get("/donate/merch/")
def donate_merch():
    return send_from_directory(ROOT / "donate" / "merch", "index.html")


@app.get("/donate/<path:filename>")
def donate_assets(filename):
    asset = (ROOT / "donate" / filename).resolve()
    donate_dir = (ROOT / "donate").resolve()
    if donate_dir not in asset.parents and asset != donate_dir:
        return {"error": "Not found."}, 404
    if asset.is_file():
        return send_from_directory(donate_dir, filename)
    return {"error": "Not found."}, 404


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


@app.get("/api/patrons")
def patrons_api():
    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    publishable_key = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "").strip()
    if not project_url or not publishable_key:
        return jsonify(patrons=[]), 200
    try:
        from urllib.request import Request, urlopen

        request_url = (
            f"{project_url}/rest/v1/woocorp_patrons"
            "?select=name,monthly_amount,status,created_at"
            "&status=eq.active&order=created_at.desc&limit=200"
        )
        upstream = Request(
            request_url,
            headers={
                "apikey": publishable_key,
                "Authorization": f"Bearer {publishable_key}",
            },
        )
        with urlopen(upstream, timeout=8) as response:
            rows = json.loads(response.read().decode("utf-8"))
        return jsonify(patrons=rows if isinstance(rows, list) else [])
    except Exception as error:
        app.logger.error("Could not load patrons: %s", error)
        return jsonify(patrons=[]), 200


@app.post("/api/donations/checkout")
def donations_checkout():
    payload = request.get_json(silent=True) or {}
    name = re.sub(r"\s+", " ", str(payload.get("name", "")).strip())[:60]
    try:
        amount_pence = int(payload.get("amount_pence"))
    except (TypeError, ValueError):
        return jsonify(error="Enter a valid monthly amount."), 400

    if not name:
        return jsonify(error="Enter the name to display as a patron."), 400
    if amount_pence < 100 or amount_pence > 10000:
        return jsonify(error="Monthly donations must be between GBP 1 and GBP 100."), 400

    stripe_secret = os.environ.get("STRIPE_SECRET_KEY", "").strip()
    if not stripe_secret:
        return jsonify(error="Recurring donations are not configured yet."), 503

    stripe.api_key = stripe_secret
    try:
        session = stripe.checkout.Session.create(
            mode="subscription",
            line_items=[{
                "price_data": {
                    "currency": "gbp",
                    "unit_amount": amount_pence,
                    "recurring": {"interval": "month"},
                    "product_data": {"name": "Woocorp Monthly Patron"},
                },
                "quantity": 1,
            }],
            metadata={
                "patron_name": name,
                "monthly_amount_pence": str(amount_pence),
            },
            subscription_data={
                "metadata": {
                    "patron_name": name,
                    "monthly_amount_pence": str(amount_pence),
                },
            },
            success_url=request.host_url.rstrip("/") + "/patrons/?refresh=patron",
            cancel_url=request.host_url.rstrip("/") + "/donate/?donation=cancelled",
        )
        return jsonify(url=session.url)
    except stripe.StripeError as error:
        app.logger.error("Stripe patron subscription creation failed: %s", error)
        return jsonify(error="Could not start recurring checkout."), 502


@app.post("/api/donations/webhook")
def donations_webhook():
    stripe_secret = os.environ.get("STRIPE_SECRET_KEY", "").strip()
    webhook_secret = (
        os.environ.get("STRIPE_DONATION_WEBHOOK_SECRET", "").strip()
        or os.environ.get("STRIPE_WEBHOOK_SECRET", "").strip()
    )
    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = (
        os.environ.get("SUPABASE_SECRET_KEY", "").strip()
        or os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    )
    missing = []
    if not stripe_secret:
        missing.append("STRIPE_SECRET_KEY")
    if not webhook_secret:
        missing.append("STRIPE_DONATION_WEBHOOK_SECRET or STRIPE_WEBHOOK_SECRET")
    if not project_url:
        missing.append("SUPABASE_URL")
    if not secret_key:
        missing.append("SUPABASE_SECRET_KEY or SUPABASE_SERVICE_ROLE_KEY")
    if missing:
        app.logger.error("Patron webhook configuration missing: %s", ", ".join(missing))
        return jsonify(
            error="Patron webhook is not configured.",
            missing=missing,
        ), 503

    stripe.api_key = stripe_secret
    signature = request.headers.get("Stripe-Signature", "")
    try:
        event = stripe.Webhook.construct_event(request.get_data(), signature, webhook_secret)
    except ValueError:
        return jsonify(error="Invalid webhook payload."), 400
    except stripe.error.SignatureVerificationError:
        return jsonify(error="Invalid Stripe signature."), 400

    if event["type"] not in {
        "checkout.session.completed",
        "invoice.paid",
        "customer.subscription.deleted",
    }:
        return jsonify(received=True)

    from urllib.request import Request, urlopen

    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]
        metadata = session.get("metadata") or {}
        name = re.sub(r"\s+", " ", str(metadata.get("patron_name", "")).strip())[:60]
        try:
            amount_pence = int(metadata.get("monthly_amount_pence", "0"))
        except (TypeError, ValueError):
            amount_pence = 0
        subscription_id = session.get("subscription")
        customer_id = session.get("customer")
        if not name or amount_pence < 100 or not subscription_id:
            return jsonify(received=True)

        patron = {
            "name": name,
            "monthly_amount": amount_pence,
            "stripe_subscription_id": str(subscription_id),
            "stripe_customer_id": str(customer_id or ""),
            "status": "active",
        }
        patron_request = Request(
            f"{project_url}/rest/v1/woocorp_patrons?on_conflict=stripe_subscription_id",
            data=json.dumps(patron).encode("utf-8"),
            headers={
                "apikey": secret_key,
                "Authorization": f"Bearer {secret_key}",
                "Content-Type": "application/json",
                "Prefer": "resolution=merge-duplicates,return=minimal",
            },
            method="POST",
        )
        try:
            with urlopen(patron_request, timeout=10):
                pass
        except Exception as error:
            app.logger.error("Could not save patron: %s", error)
            return jsonify(error="Could not save patron."), 500

    if event["type"] == "invoice.paid":
        invoice = event["data"]["object"]
        subscription_id = str(invoice.get("subscription") or "").strip()
        if subscription_id:
            try:
                subscription = stripe.Subscription.retrieve(subscription_id)
                subscription_metadata = subscription.get("metadata") or {}
                name = re.sub(
                    r"\s+",
                    " ",
                    str(subscription_metadata.get("patron_name", "")).strip(),
                )[:60]
                amount_pence = int(subscription_metadata.get("monthly_amount_pence", "0") or 0)
                if name and amount_pence >= 100:
                    patron = {
                        "name": name,
                        "monthly_amount": amount_pence,
                        "stripe_subscription_id": subscription_id,
                        "stripe_customer_id": str(invoice.get("customer") or ""),
                        "status": "active",
                    }
                    patron_request = Request(
                        f"{project_url}/rest/v1/woocorp_patrons?on_conflict=stripe_subscription_id",
                        data=json.dumps(patron).encode("utf-8"),
                        headers={
                            "apikey": secret_key,
                            "Authorization": f"Bearer {secret_key}",
                            "Content-Type": "application/json",
                            "Prefer": "resolution=merge-duplicates,return=minimal",
                        },
                        method="POST",
                    )
                    with urlopen(patron_request, timeout=10):
                        pass
            except Exception as error:
                app.logger.error("Could not save paid invoice patron: %s", error)

    if event["type"] == "customer.subscription.deleted":
        subscription = event["data"]["object"]
        subscription_id = str(subscription.get("id", "")).strip()
        if subscription_id:
            patron_request = Request(
                f"{project_url}/rest/v1/woocorp_patrons?stripe_subscription_id=eq.{subscription_id}",
                data=json.dumps({"status": "cancelled"}).encode("utf-8"),
                headers={
                    "apikey": secret_key,
                    "Authorization": f"Bearer {secret_key}",
                    "Content-Type": "application/json",
                },
                method="PATCH",
            )
            try:
                with urlopen(patron_request, timeout=10):
                    pass
            except Exception as error:
                app.logger.error("Could not update cancelled patron: %s", error)

    return jsonify(received=True)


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


@app.get("/shop/3d")
@app.get("/shop/3d/")
def woo_prints_lowercase():
    return redirect("/shop/3D/", code=308)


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
def woosh_redirect():
    return redirect("/shop/woosh/", code=308)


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


@app.get("/chat")
@app.get("/chat/")
def chat_redirect():
    return redirect("/chat/", code=308)


mounted_apps = {"/chat": chat_app}
if shop_app is not None:
    mounted_apps["/shop/3D"] = shop_app
app.wsgi_app = DispatcherMiddleware(app.wsgi_app, mounted_apps)

__all__ = ["app", "socketio"]
