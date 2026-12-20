"""The web API (FastAPI). Vercel runs this file. On your computer:

    uvicorn api.index:app --reload        then open http://127.0.0.1:8000
"""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi import FastAPI, Request  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402

from khanaplan.ilp import SolverTimeout  # noqa: E402
from khanaplan.remote import current_catalog  # noqa: E402
from khanaplan.service import meta, plan_request, swap_request  # noqa: E402
from khanaplan.targets import ProfileError  # noqa: E402
from khanaplan.weekly_check import weekly_check  # noqa: E402

MAX_BODY = 50_000  # bytes

app = FastAPI(title="KhanaPlan API")
# The Android app calls this API from its own address. The API holds no private data.
app.add_middleware(CORSMiddleware, allow_origins=["https://localhost", "http://localhost"],
                   allow_methods=["GET", "POST"], allow_headers=["content-type"])


def error(status: int, message: str) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status)


@app.exception_handler(ProfileError)
async def bad_input(_: Request, problem: ProfileError):
    return error(422, str(problem))


@app.exception_handler(SolverTimeout)
async def too_slow(_: Request, problem: SolverTimeout):
    return error(503, str(problem))


@app.exception_handler(Exception)
async def unexpected(_: Request, problem: Exception):
    logging.error("Unexpected error", exc_info=problem)
    return error(500, "Something went wrong on our side. Please try again.")


async def read_body(request: Request) -> dict:
    raw = await request.body()
    if len(raw) > MAX_BODY:
        raise ProfileError("That request is too big.")
    try:
        body = await request.json()
    except (ValueError, RecursionError):
        raise ProfileError("The request is not valid JSON.") from None
    if not isinstance(body, dict):
        raise ProfileError("The request is not valid.")
    return body


@app.get("/api/meta")
def get_meta():
    catalog, source = current_catalog()
    return {**meta(catalog), "source": source}


@app.post("/api/plan")
async def post_plan(request: Request):
    return plan_request(await read_body(request), current_catalog()[0])


@app.post("/api/swap")
async def post_swap(request: Request):
    return swap_request(await read_body(request), current_catalog()[0])


@app.post("/api/checkin")
async def post_checkin(request: Request):
    body = await read_body(request)
    return weekly_check(body.get("goal"), body.get("last_weight"), body.get("new_weight"), body.get("meals_out", 0))


# Vercel serves the public folder itself. Locally this app does it.
if not os.getenv("VERCEL") and (ROOT / "public").is_dir():
    from fastapi.staticfiles import StaticFiles  # noqa: E402

    app.mount("/", StaticFiles(directory=ROOT / "public", html=True), name="public")
