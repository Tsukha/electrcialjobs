from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

from fastapi import Depends, FastAPI, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

from .database import Base, SessionLocal, engine, get_db
from .models import Job, JobSource, SourceState, UpdateRun
from .service import init_source_states, latest_run, purge_sample_jobs, reclassify_existing_jobs, start_update

ROOT = Path(__file__).resolve().parents[1]
templates = Jinja2Templates(directory=ROOT / "templates")


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        # Recover cleanly if the previous local process was closed mid-scan.
        stale_runs = db.scalars(select(UpdateRun).where(UpdateRun.status == "running")).all()
        for stale in stale_runs:
            stale.status = "interrupted"
            stale.finished_at = datetime.utcnow()
        db.commit()
        init_source_states(db)
        purge_sample_jobs(db)
        reclassify_existing_jobs(db)
    yield


app = FastAPI(title="Tbilisi MEP Electrical Jobs", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@app.get("/", response_class=HTMLResponse)
def index(
    request: Request,
    q: str = "",
    category: str = "",
    source: str = "",
    company: str = "",
    location: str = "Tbilisi",
    days: int = Query(28, ge=0, le=365),
    status: str = "active",
    min_score: int = Query(0, ge=0, le=100),
    sort: str = "relevance",
    db: Session = Depends(get_db),
):
    stmt = select(Job).options(selectinload(Job.sources))
    conditions = [Job.relevance_score >= min_score]
    if q:
        pattern = f"%{q}%"
        conditions.append(or_(Job.title.ilike(pattern), Job.company.ilike(pattern), Job.description.ilike(pattern)))
    if category:
        conditions.append(Job.category == category)
    if company:
        conditions.append(Job.company == company)
    if location == "Tbilisi":
        conditions.append(or_(Job.location.ilike("%Tbilisi%"), Job.location.ilike("%თბილისი%"), Job.location.ilike("%Remote%")))
    elif location == "Remote":
        conditions.append(or_(Job.location.ilike("%Remote%"), Job.location.ilike("%დისტანც%")))
    if status:
        conditions.append(Job.status == status)
    if days:
        conditions.append(Job.published_at >= date.today() - timedelta(days=days))
    if source:
        stmt = stmt.join(JobSource).where(JobSource.source_name == source)
    stmt = stmt.where(and_(*conditions))
    ordering = {
        "newest": (Job.published_at.desc().nullslast(), Job.relevance_score.desc()),
        "deadline": (Job.deadline.asc().nullslast(), Job.relevance_score.desc()),
        "company": (Job.company.asc(), Job.relevance_score.desc()),
        "source": (Job.id.desc(),),
    }.get(sort, (Job.relevance_score.desc(), Job.published_at.desc().nullslast()))
    jobs = db.scalars(stmt.order_by(*ordering)).unique().all()
    total = db.scalar(select(func.count(Job.id))) or 0
    new_count = db.scalar(select(func.count(Job.id)).where(Job.is_new.is_(True))) or 0
    run = latest_run(db)
    states = db.scalars(select(SourceState).order_by(SourceState.enabled.desc(), SourceState.source_name)).all()
    categories = db.scalars(select(Job.category).distinct().order_by(Job.category)).all()
    companies = db.scalars(select(Job.company).distinct().order_by(Job.company)).all()
    return templates.TemplateResponse(request=request, name="index.html", context={
        "jobs": jobs, "total": total, "new_count": new_count, "run": run, "states": states,
        "categories": categories, "companies": companies, "now": datetime.now(),
        "filters": {"q": q, "category": category, "source": source, "company": company,
                    "location": location, "days": days, "status": status, "min_score": min_score, "sort": sort},
    })


@app.post("/api/update")
def update_jobs():
    started, run_id = start_update()
    return {"started": started, "run_id": run_id, "message": "Update started" if started else "An update is already running"}


@app.get("/api/update/status")
def update_status(db: Session = Depends(get_db)):
    run = latest_run(db)
    states = db.scalars(select(SourceState).order_by(SourceState.source_name)).all()
    return {
        "run": None if not run else {k: getattr(run, k) for k in ("id", "status", "current_source", "progress", "new_count", "updated_count", "duplicate_count", "failed_count")},
        "sources": [{"name": s.source_name, "enabled": s.enabled, "status": s.status, "message": s.message, "found": s.found_count} for s in states],
    }


@app.get("/health")
def health():
    return {"status": "ok"}
