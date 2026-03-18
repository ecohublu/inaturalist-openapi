from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from .config import load_settings
from .constants import DASHBOARD_REFRESH_SECONDS
from .db import create_session_factory, session_scope
from .reporting import build_dashboard_snapshot


app = FastAPI(title="iNaturalist Uploader Dashboard")
templates = Jinja2Templates(directory=str(Path(__file__).with_name("templates")))


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    settings = load_settings()
    with session_scope(create_session_factory(settings.database_url)) as session:
        snapshot = build_dashboard_snapshot(session)
        return templates.TemplateResponse(
            request,
            "dashboard.html",
            {
                "snapshot": snapshot,
                "refresh_seconds": DASHBOARD_REFRESH_SECONDS,
            },
        )
