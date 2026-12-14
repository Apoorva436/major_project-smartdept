"""Non-destructive PostgreSQL JSON snapshot backup before schema migrations."""
import asyncio
from datetime import datetime
import json
import os
import sys

sys.path.insert(0, os.getcwd())

from sqlalchemy import select
from database import AsyncSessionLocal
from models import (
    Activity,
    ActivityBudgetItem,
    ActivityDocument,
    ActivityRegistration,
    Department,
    DepartmentEvent,
    EventParticipant,
    Faculty,
    Student,
    User,
)


def _ser(val):
    if val is None:
        return None
    if hasattr(val, "value"):
        return val.value
    if hasattr(val, "isoformat"):
        return val.isoformat()
    return str(val) if not isinstance(val, (str, int, float, bool, list, dict)) else val


async def run_backup():
    os.makedirs("backups", exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = os.path.join("backups", f"smartdept_backup_{ts}.json")
    snapshot = {}
    async with AsyncSessionLocal() as db:
        for label, model in [
            ("departments", Department),
            ("users", User),
            ("students", Student),
            ("faculty", Faculty),
            ("activities", Activity),
            ("department_events", DepartmentEvent),
            ("event_participants", EventParticipant),
            ("activity_registrations", ActivityRegistration),
            ("activity_documents", ActivityDocument),
            ("activity_budget_items", ActivityBudgetItem),
        ]:
            rows = (await db.execute(select(model))).scalars().all()
            cols = [c.name for c in model.__table__.columns]
            snapshot[label] = [{c: _ser(getattr(r, c)) for c in cols} for r in rows]

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(snapshot, f, indent=2)
    counts = {k: len(v) for k, v in snapshot.items()}
    print(f"Backup written to {out_path} -> {counts}")


if __name__ == "__main__":
    asyncio.run(run_backup())
