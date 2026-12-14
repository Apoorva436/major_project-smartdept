"""
SMARTDEPT Backend - Seed Deepavali Department Activity, 4 Events, and Participants
"""
import sys
import os
import json
import asyncio

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy import select, delete
from database import AsyncSessionLocal
from models import Activity, DepartmentEvent, EventParticipant

SCRATCH_JSON = os.path.join(
    os.path.expanduser("~"),
    ".gemini",
    "antigravity",
    "brain",
    "93f56750-22f6-4383-b220-ebe99f74ab60",
    "scratch",
    "verified_70_entries.json"
)

DEEPAVALI_EVENTS_CONFIG = [
    {
        "id": "EVT-DMG",
        "name": "Guess Madu Guru",
        "category": "Fun & Guessing Challenge",
        "date": "Thursday, 28-10-2026",
        "description": "Teams will be formed on the spot. Register individually and get ready to test your guessing skills.",
        "rules": json.dumps([
            "Teams will be formed on the spot prior to commencement.",
            "Register individually and arrive at the venue 15 minutes before start.",
            "Test your guessing, non-verbal communication, and quick thinking skills.",
            "Fair play, team spirit, and high energy are expected.",
            "Judges and student coordinators hold final authority on scoring."
        ]),
        "team_size_info": "Individual Registration (Teams formed on spot)",
        "order_index": 1,
        "match_keywords": ["guess"]
    },
    {
        "id": "EVT-OLT",
        "name": "Operation: Lakshmi's Treasure",
        "category": "Treasure Hunt & Campus Adventure",
        "date": "Thursday, 28-10-2026",
        "description": "Solve clues, crack riddles, and complete fun challenges. Teamwork, quick thinking, and fair play are the keys to finding the treasure.",
        "rules": json.dumps([
            "Participate in teams of 4 to 5 members.",
            "Solve clues and riddles sequentially across designated department zones.",
            "Teamwork, quick thinking, and fair play are essential.",
            "No unfair means, unauthorized mobility aids, or outside interference allowed.",
            "First team to report back to base with all checkpoints cleared and treasure located wins."
        ]),
        "team_size_info": "Teams of 4-5 members",
        "order_index": 2,
        "match_keywords": ["lakshmi", "treasure", "operation"]
    },
    {
        "id": "EVT-RRD",
        "name": "Rangoli Radiance",
        "category": "Traditional Art & Creativity",
        "date": "Friday, 29-10-2026",
        "description": "Bring all your own rangoli materials, including colours, powders, stencils, flowers, and decorative items. Come prepared to showcase your creativity.",
        "rules": json.dumps([
            "Teams of 2 to 3 members.",
            "Participants must bring all their own rangoli materials (colours, powders, flowers, stencils, decorative items).",
            "Allocated space will be assigned on the day of the event.",
            "Judging criteria: Creativity, Theme Relevance, Symmetry, and Neatness.",
            "Time limits must be strictly adhered to."
        ]),
        "team_size_info": "Teams of 2-3 members",
        "order_index": 3,
        "match_keywords": ["rangoli"]
    },
    {
        "id": "EVT-LOL",
        "name": "Lanterns of Light",
        "category": "Craft & Illumination",
        "date": "Friday, 29-10-2026",
        "description": "Bring your own lantern-making and decorating materials. Newspapers and glue will be provided, but bringing your own is welcome too.",
        "rules": json.dumps([
            "Teams of 2 to 3 members.",
            "Newspapers and glue will be provided by the department.",
            "Participants are welcome and encouraged to bring their own craft materials, scissors, lights, and embellishments.",
            "Eco-friendly materials earn special commendation.",
            "Lanterns will be exhibited and judged for design and illumination."
        ]),
        "team_size_info": "Teams of 2-3 members",
        "order_index": 4,
        "match_keywords": ["lantern"]
    }
]


async def seed_deepavali():
    data_path = SCRATCH_JSON
    if not os.path.exists(data_path):
        data_path = os.path.join(os.path.dirname(__file__), "verified_70_entries.json")

    with open(data_path, "r", encoding="utf-8") as f:
        participants_data = json.load(f)

    async with AsyncSessionLocal() as db:
        print("Checking if Deepavali activity exists...")
        existing_act = await db.execute(select(Activity).where(Activity.id == "ACT-2026-DEEPAVALI"))
        act = existing_act.scalar_one_or_none()

        if act:
            print("Existing Deepavali activity found. Updating records...")
            await db.execute(delete(DepartmentEvent).where(DepartmentEvent.activity_id == "ACT-2026-DEEPAVALI"))
            await db.flush()
        else:
            print("Creating new Deepavali Celebration activity...")
            act = Activity(
                id="ACT-2026-DEEPAVALI",
                title="Deepavali Celebration",
                description="Annual CSE Department Deepavali Celebration (Diwali Utsav 2026) featuring four flagship cultural & technical competitions: Guess Madu Guru, Operation: Lakshmi's Treasure, Rangoli Radiance, and Lanterns of Light.",
                category="Cultural Activities",
                department="Computer Science and Engineering",
                academic_year="2026-2027",
                semester="Semester 7 (Fall)",
                date="2026-10-28 to 2026-10-29",
                start_time="09:30 AM",
                end_time="05:30 PM",
                venue="CSE Department Grounds & Seminar Halls",
                coordinator="Prof. Indira Umarji  & Student Coordinators",
                coordinator_email="indira.umarji@gmail.com",
                coordinator_role="Assistant Professorr & Cultural Coordinator, CSE",
                status="Completed",
                lifecycle_stage="completed",
                target_students="1st, 2nd, 3rd & 4th Year B.Tech (CSE Department)",
                max_participants=150,
                enrolled_count=70,
                estimated_budget=25000,
            )
            db.add(act)
            await db.flush()

        # Seed the 4 events
        event_objs = {}
        for ec in DEEPAVALI_EVENTS_CONFIG:
            devt = DepartmentEvent(
                id=ec["id"],
                activity_id="ACT-2026-DEEPAVALI",
                name=ec["name"],
                category=ec["category"],
                date=ec["date"],
                description=ec["description"],
                rules=ec["rules"],
                team_size_info=ec["team_size_info"],
                order_index=ec["order_index"],
            )
            db.add(devt)
            event_objs[ec["id"]] = devt
        await db.flush()

        # Seed participants
        evt_counts = {ec["id"]: 0 for ec in DEEPAVALI_EVENTS_CONFIG}

        for p in participants_data:
            game_text = p["game"].lower()

            for ec in DEEPAVALI_EVENTS_CONFIG:
                evt_id = ec["id"]
                matches = any(kw in game_text for kw in ec["match_keywords"])

                if matches:
                    team_str = ""
                    if evt_id == "EVT-DMG":
                        team_str = "Individual (Teams formed on spot)"
                    elif evt_id == "EVT-OLT":
                        team_str = p.get("treasure_team") or "Individual / Assigned"
                    elif evt_id == "EVT-RRD":
                        team_str = p.get("rangoli_team") or "Individual / Assigned"
                    elif evt_id == "EVT-LOL":
                        team_str = p.get("lanterns_team") or "Individual / Assigned"

                    part = EventParticipant(
                        event_id=evt_id,
                        registration_id=p["id"],
                        name=p["name"],
                        usn=p["usn"],
                        academic_year=p["year"],
                        email=p["email"],
                        phone=p["phone"],
                        team_members=team_str,
                        timestamp=p["ts"],
                        status="Confirmed"
                    )
                    db.add(part)
                    evt_counts[evt_id] += 1

        await db.commit()
        print("\n=== DEEPAVALI SEEDING COMPLETED SUCCESSFULLY ===")
        print(f"Main Activity: {act.title} (ID: {act.id})")
        for ec in DEEPAVALI_EVENTS_CONFIG:
            print(f"- Event: {ec['name']} ({ec['id']}) -> {evt_counts[ec['id']]} participants seeded")
        print(f"Total event registrations: {sum(evt_counts.values())} across {len(participants_data)} student records.")


if __name__ == "__main__":
    asyncio.run(seed_deepavali())
