"""
SMARTDEPT Backend - Main FastAPI Application Entry Point
"""
import asyncio
from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from config import get_settings
from database import AsyncSessionLocal, engine, verify_db_connection
from routers import activities, auth, dashboard, event_docs, insights, notifications, registrations, student_activities, users, workflow
from services.conflict_engine import run_conflict_scan

logger = logging.getLogger("smartdept.app")
settings = get_settings()


async def _periodic_conflict_scanner(interval_seconds: int):
    """Single background loop that periodically scans PostgreSQL for conflicts."""
    sleep_for = max(30, interval_seconds)
    while True:
        await asyncio.sleep(sleep_for)
        try:
            async with AsyncSessionLocal() as db:
                res = await run_conflict_scan(db, source="Scheduled Background Scan")
                await db.commit()
                logger.info("Scheduled conflict scan finished: %s", res)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Scheduled conflict scan skipped due to error: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Verify PostgreSQL connectivity on startup, run initial conflict scan, and dispose cleanly on shutdown."""
    ok = await verify_db_connection()
    if ok:
        logger.info("PostgreSQL connection verified on startup.")
        try:
            async with AsyncSessionLocal() as db:
                res = await run_conflict_scan(db, source="Startup Scan")
                await db.commit()
                logger.info("Startup conflict scan completed: %s", res)
        except Exception as exc:
            logger.warning("Startup conflict scan failed: %s", exc)
    else:
        logger.warning("PostgreSQL connection check failed on startup!")

    existing_task = getattr(app.state, "conflict_scanner_task", None)
    if existing_task is None or existing_task.done():
        app.state.conflict_scanner_task = asyncio.create_task(
            _periodic_conflict_scanner(settings.CONFLICT_SCAN_INTERVAL_SECONDS)
        )

    yield

    task = getattr(app.state, "conflict_scanner_task", None)
    if task is not None and not task.done():
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
    await engine.dispose()


app = FastAPI(
    title="SmartDept API",
    description="Departmental Activity Automation Platform – PostgreSQL-Backed Management API",
    version="2.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError):
    logger.error("Unhandled database error on %s: %s", request.url.path, exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "A database error occurred. Transaction was safely rolled back."},
    )


# ── CORS ───────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL, "http://localhost:5173", "http://localhost:5174"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Error-Code", "X-Cooldown-Remaining"],
)

# ── Routers ────────────────────────────────────────────────
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(activities.router)
app.include_router(workflow.router)
app.include_router(dashboard.router)
app.include_router(insights.router)
app.include_router(notifications.router)
app.include_router(student_activities.router)
app.include_router(registrations.router)
app.include_router(event_docs.router)


@app.get("/", tags=["Health"])
async def health_check():
    db_ok = await verify_db_connection()
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "postgresql_connected" if db_ok else "postgresql_unreachable",
        "service": settings.APP_NAME,
        "version": "2.0.0",
    }
