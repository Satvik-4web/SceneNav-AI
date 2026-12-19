"""Private beta request limits and authentication at the proxy boundary."""
from __future__ import annotations

import asyncio
import logging
import time
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.config import settings
from app.services.job_storage import prune_expired_jobs

logger = logging.getLogger(__name__)


async def prune_periodically() -> None:
    while True:
        try:
            await asyncio.to_thread(prune_expired_jobs)
        except OSError:
            logger.exception('Failed to prune expired match jobs')
        await asyncio.sleep(900)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not settings.private_beta:
        yield
        return
    cleanup = asyncio.create_task(prune_periodically())
    try:
        yield
    finally:
        cleanup.cancel()
        with suppress(asyncio.CancelledError):
            await cleanup


def install_beta_middleware(app: FastAPI) -> None:
    active_matches = 0
    window = -1
    attempts: dict[str, int] = {}

    @app.middleware('http')
    async def guard(request: Request, call_next):
        nonlocal active_matches, window
        request.state.job_owner = None
        if not settings.private_beta or request.url.path == '/health':
            return await call_next(request)

        # The gateway overwrites this header after authenticating the user.
        owner = request.headers.get('X-SceneNav-User')
        if not owner:
            return JSONResponse({'detail': 'Sign-in required.'}, status_code=401)
        request.state.job_owner = owner

        if request.method == 'POST':
            origin = request.headers.get('Origin')
            if (origin and origin not in settings.cors_origins) or request.headers.get('Sec-Fetch-Site') == 'cross-site':
                return JSONResponse({'detail': 'Cross-origin submissions are disabled.'}, status_code=403)

        if request.method == 'POST' and request.url.path.rstrip('/') == '/api/v1/match':
            minute = int(time.monotonic() // 60)
            if minute != window:
                attempts.clear()
                window = minute
            count = attempts.get(owner, 0)
            if count >= settings.matches_per_minute:
                return JSONResponse(
                    {'detail': 'Match rate limit reached. Try again in a minute.'},
                    status_code=429,
                    headers={'Retry-After': '60'},
                )
            if active_matches >= settings.max_concurrent_matches:
                return JSONResponse(
                    {'detail': 'Matching is busy. Try again shortly.'},
                    status_code=429,
                    headers={'Retry-After': '5'},
                )
            attempts[owner] = count + 1
            active_matches += 1
            try:
                response = await call_next(request)
            finally:
                active_matches -= 1
        else:
            response = await call_next(request)

        response.headers['Cache-Control'] = 'no-store'
        return response
