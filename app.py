"""Точка входа ivc_track_main (FastAPI + uvicorn).

Перевод страницы ivc_track на программный стек как в ivc_pay.
"""

from __future__ import annotations

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from config import HOST, PORT

app = FastAPI(title="ivc_track_main", docs_url="/api/docs")

app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


if __name__ == "__main__":
    uvicorn.run(app, host=HOST, port=PORT)
