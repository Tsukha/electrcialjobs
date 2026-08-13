from datetime import datetime
import threading
import time

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from .classifier import classify
from .collectors import ENABLED_COLLECTORS
from .collectors.base import CollectedJob
from .database import SessionLocal
from .models import Job, JobSource, SourceState, UpdateRun
from .utils import job_fingerprint, normalize_url

SOURCE_CONFIG = {
    "Jobs.ge": (True, "Public server-rendered vacancy list and advertised RSS links; robots.txt allows it with Crawl-delay: 5."),
    "HR.ge": (True, "Public server-rendered listings and public API/sitemap; conservative request rate."),
    "CV.ge": (False, "Same HR platform; disabled to avoid duplicate traffic while HR.ge is enabled."),
    "MyJobs.ge": (False, "No stable public vacancy endpoint verified; robots.txt returns 404."),
    "Jobs.ss.ge": (False, "Crawling allowed, but the current listing structure needs a dedicated collector."),
    "Jobs.on.ge": (False, "Public pages exist, but no stable vacancy feed/collector verified."),
}

_thread_lock = threading.Lock()


def init_source_states(db):
    for name, (enabled, message) in SOURCE_CONFIG.items():
        state = db.scalar(select(SourceState).where(SourceState.source_name == name))
        if not state:
            db.add(SourceState(source_name=name, enabled=enabled, message=message))
        else:
            state.enabled = enabled
            if state.status == "idle" or not state.message:
                state.message = message
    db.commit()


def purge_sample_jobs(db):
    """Remove records created by early demo builds; production data is never touched."""
    sample_job_ids = db.scalars(
        select(JobSource.job_id).where(JobSource.source_name == "Sample data")
    ).all()
    for job_id in set(sample_job_ids):
        job = db.get(Job, job_id)
        if job:
            db.delete(job)
    db.commit()


def reclassify_existing_jobs(db):
    """Apply current relevance rules to retained real vacancies."""
    for job in db.scalars(select(Job)).all():
        category, score, _ = classify(job.title, job.description)
        if not category:
            db.delete(job)
        else:
            job.category = category
            job.relevance_score = score
    db.commit()


def save_collected(db, item: CollectedJob) -> str:
    category, score, _ = classify(item.title, item.description)
    if not category:
        return "ignored"
    fingerprint = job_fingerprint(item.title, item.company, item.location)
    url = normalize_url(item.original_url)
    existing_source = db.scalar(select(JobSource).where(JobSource.normalized_url == url))
    if existing_source:
        job = existing_source.job
        job.last_checked = datetime.utcnow()
        job.status = "active"
        return "duplicate"
    job = db.scalar(select(Job).options(selectinload(Job.sources)).where(Job.fingerprint == fingerprint))
    if job:
        job.sources.append(JobSource(source_name=item.source_name, original_url=item.original_url, normalized_url=url))
        job.last_checked = datetime.utcnow()
        if len(item.description or "") > len(job.description or ""):
            job.description = item.description
        job.relevance_score = max(job.relevance_score, score)
        return "duplicate"
    job = Job(
        fingerprint=fingerprint, title=item.title, company=item.company or "Not specified",
        location=item.location or "Tbilisi", published_at=item.published_at, deadline=item.deadline,
        salary=item.salary, description=item.description or "", category=category,
        relevance_score=score, status="active", is_new=True,
    )
    job.sources.append(JobSource(source_name=item.source_name, original_url=item.original_url, normalized_url=url))
    db.add(job)
    # Make the fingerprint visible to subsequent lookups in this same batch.
    db.flush()
    return "new"


def latest_run(db):
    return db.scalar(select(UpdateRun).order_by(UpdateRun.id.desc()).limit(1))


def start_update() -> tuple[bool, int | None]:
    if not _thread_lock.acquire(blocking=False):
        return False, None
    db = SessionLocal()
    running = db.scalar(select(UpdateRun).where(UpdateRun.status == "running"))
    if running:
        db.close()
        _thread_lock.release()
        return False, running.id
    for job in db.scalars(select(Job)).all():
        job.is_new = False
    run = UpdateRun(status="running")
    db.add(run)
    db.commit()
    run_id = run.id
    db.close()
    thread = threading.Thread(target=_run_update, args=(run_id,), daemon=True)
    thread.start()
    return True, run_id


def _run_update(run_id: int):
    db = SessionLocal()
    try:
        run = db.get(UpdateRun, run_id)
        total = len(ENABLED_COLLECTORS)
        for index, collector in enumerate(ENABLED_COLLECTORS):
            run.current_source = collector.name
            run.progress = int(index / total * 100)
            state = db.scalar(select(SourceState).where(SourceState.source_name == collector.name))
            state.status = "running"
            db.commit()
            try:
                items = collector.fetch()
                state.found_count = len(items)
                for item in items:
                    outcome = save_collected(db, item)
                    if outcome == "new":
                        run.new_count += 1
                    elif outcome == "duplicate":
                        run.duplicate_count += 1
                state.status = "success"
                state.message = f"Checked {len(items)} public listings."
            except Exception as exc:
                db.rollback()
                run = db.get(UpdateRun, run_id)
                state = db.scalar(select(SourceState).where(SourceState.source_name == collector.name))
                run.failed_count += 1
                state.status = "error"
                state.message = f"{type(exc).__name__}: {str(exc)[:300]}"
            state.checked_at = datetime.utcnow()
            run.progress = int((index + 1) / total * 100)
            db.commit()
            if index < total - 1:
                time.sleep(1)
        run.status = "complete"
        run.current_source = ""
        run.progress = 100
        run.finished_at = datetime.utcnow()
        db.commit()
    except Exception:
        db.rollback()
        run = db.get(UpdateRun, run_id)
        if run:
            run.status = "failed"
            run.current_source = ""
            run.finished_at = datetime.utcnow()
            db.commit()
    finally:
        db.close()
        _thread_lock.release()
