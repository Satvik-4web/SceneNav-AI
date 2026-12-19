"""Store live job results on the deployment's persistent volume."""
from __future__ import annotations

import shutil
import time
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, Request

from app.config import settings
from app.schemas import MatchResult


def save_job(result: MatchResult, owner: str | None) -> None:
    job_dir = settings.results_dir / result.job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    pending = job_dir / '.result.tmp'
    pending.write_text(result.model_dump_json(), encoding='utf-8')
    pending.replace(job_dir / 'result.json')
    if owner is not None:
        pending_owner = job_dir / '.owner.tmp'
        pending_owner.write_text(owner, encoding='utf-8')
        pending_owner.replace(job_dir / '.owner')


def job_directory(request: Request, job_id: str) -> Path:
    root = settings.results_dir.resolve()
    job_dir = (root / job_id).resolve()
    try:
        if job_dir.is_relative_to(root) and job_dir.is_dir():
            if not settings.private_beta:
                return job_dir
            owner = job_dir / '.owner'
            if owner.stat().st_mtime >= time.time() - settings.job_retention_hours * 3600:
                if owner.read_text(encoding='utf-8') == request.state.job_owner:
                    return job_dir
    except FileNotFoundError:
        pass
    raise HTTPException(status_code=404, detail='Job not found.')


def prune_expired_jobs() -> None:
    # Allow existing file responses to finish before removing expired results.
    cutoff = time.time() - (settings.job_retention_hours + 1) * 3600
    for job_dir in settings.results_dir.iterdir():
        if job_dir.is_symlink() or not job_dir.is_dir():
            continue
        try:
            if str(UUID(job_dir.name)) != job_dir.name:
                continue
        except ValueError:
            continue
        try:
            age_source = job_dir / '.owner'
            if not age_source.exists():
                age_source = job_dir
            if age_source.stat().st_mtime < cutoff:
                shutil.rmtree(job_dir)
        except FileNotFoundError:
            continue
