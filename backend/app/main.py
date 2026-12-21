"""FastAPI application factory.

Run locally:
    uvicorn backend.app.main:create_app --factory --reload
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles

from . import api, export, lab
from .config import Settings, get_settings
from .db import Database
from .stimuli import load_stimulus_set

# WebGazer runs TensorFlow.js / MediaPipe (WASM, workers, blob URLs) and
# injects inline styles, which is why those sources are allowed. Everything
# is served from this origin; no third-party hosts are contacted.
CSP = "; ".join([
    "default-src 'self'",
    "script-src 'self' 'wasm-unsafe-eval' 'unsafe-eval' blob:",
    "worker-src 'self' blob:",
    "connect-src 'self' blob: data:",
    "img-src 'self' data: blob:",
    "media-src 'self' blob: mediastream:",
    "style-src 'self' 'unsafe-inline'",
    "frame-ancestors 'none'",
    "base-uri 'none'",
    "form-action 'self'",
])


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    # Uvicorn's access log prints every request with the client's IP address.
    # The study promises not to keep IPs, so it is switched off here, whatever
    # command starts the server. Errors are still logged.
    logging.getLogger("uvicorn.access").disabled = True
    app = FastAPI(title="FaceWag experiment platform", docs_url="/api/docs", redoc_url=None)
    app.state.settings = settings
    app.state.db = Database(settings.database_url)
    app.state.db.create_all()
    app.state.stimuli = load_stimulus_set(settings.stimuli_dir)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("Content-Security-Policy", CSP)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Permissions-Policy", "camera=(self), microphone=(), geolocation=()")
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    app.include_router(api.router)
    app.include_router(export.router)
    app.include_router(lab.router)
    # Only the image folders are public; stimuli.json (labels) is never served.
    app.mount("/stimuli/images", StaticFiles(directory=settings.stimuli_dir / "images"), name="stimuli")
    app.mount("/stimuli/practice", StaticFiles(directory=settings.stimuli_dir / "practice"), name="practice")
    app.mount("/", StaticFiles(directory=settings.frontend_dir, html=True), name="frontend")
    return app
