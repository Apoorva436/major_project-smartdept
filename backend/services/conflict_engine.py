"""
SMARTDEPT - Backend Conflict Detection Engine (PostgreSQL-Backed)
Detects real operational conflicts across 7 domains:
  A. VENUE        (overlapping bookings, capacity overflow, maintenance/unavailable venues, sub-event overlap)
  B. FACULTY      (coordinator double-booking, configurable weekly workload limit, unavailability, concurrent load)
  C. SCHEDULING   (transition/setup buffer gaps, scheduled/ongoing before approvals complete)
  D. RESOURCE     (overlapping equipment allocations, maintenance resources, quantity > inventory)
  E. BUDGET       (spent > sanctioned, warning threshold %, breakdown mismatch, missing financial info)
  F. APPROVAL     (pending HOD/Admin approvals, returned/rejected proposals uncorrected)
  G. PARTICIPATION(registration > capacity, duplicate student registrations, incomplete records)

Idempotency & Lifecycle:
  - Repeated scans NEVER duplicate active (`Open` / `Acknowledged`) conflict records or notifications.
  - Resolved issues automatically transition to `Resolved` (`resolved_at = now()`) when verified gone.
  - Previously resolved issues that reappear generate a fresh `Open` ConflictRecord + new Notification.
"""
from collections import defaultdict
from datetime import date, datetime, timezone
import json
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from models import (
    Activity,
    ActivityBudgetItem,
    ApprovalRequest,
    ConflictRecord,
    DepartmentEvent,
    DepartmentResource,
    EventParticipant,
    Faculty,
    ResourceAllocation,
    SystemSetting,
    User,
)
from services.ai_explainer import build_deterministic_explanation, generate_optional_ai_summary
from services.notification_service import dispatch_conflict_notification


INACTIVE_ACTIVITY_STATUSES = {"cancelled", "canceled", "rejected"}
CLOSED_ACTIVITY_STATUSES = {"completed", "cancelled", "canceled", "rejected"}


# ── Date & Time Interval Helpers ─────────────────────────────

_MONTH_MAP = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6,
    "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}


def _parse_single_date(token: str) -> Optional[date]:
    s = (token or "").strip()
    if not s:
        return None
    # Strip weekday prefixes like "Thursday, "
    s = re.sub(r"^[A-Za-z]+,\s*", "", s)

    # ISO YYYY-MM-DD
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", s)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None

    # DD-MM-YYYY or DD/MM/YYYY
    m = re.match(r"^(\d{1,2})[-/](\d{1,2})[-/](\d{4})$", s)
    if m:
        try:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            return None

    # "Aug 28, 2026" or "28 Oct 2026"
    m = re.match(r"^([A-Za-z]+)\s+(\d{1,2}),?\s*(\d{4})$", s)
    if m and m.group(1).lower() in _MONTH_MAP:
        try:
            return date(int(m.group(3)), _MONTH_MAP[m.group(1).lower()], int(m.group(2)))
        except ValueError:
            return None

    return None


def parse_date_range(date_str: Optional[str]) -> Optional[Tuple[date, date]]:
    """Parse single date or 'YYYY-MM-DD to YYYY-MM-DD' into (start_date, end_date)."""
    if not date_str:
        return None
    raw = date_str.strip()
    if " to " in raw.lower():
        parts = re.split(r"\s+to\s+", raw, maxsplit=1, flags=re.IGNORECASE)
        d1 = _parse_single_date(parts[0])
        d2 = _parse_single_date(parts[1])
        if d1 and d2:
            return (min(d1, d2), max(d1, d2))
        if d1:
            return (d1, d1)
    d = _parse_single_date(raw)
    return (d, d) if d else None


def parse_time_to_minutes(time_str: Optional[str], default_min: int) -> int:
    """Parse '09:30 AM' / '14:00' / '08:00 AM (Next Day)' into minutes."""
    if not time_str:
        return default_min
    raw = time_str.strip()
    next_day = "next day" in raw.lower()
    cleaned = re.sub(r"\(.*?\)", "", raw).strip()

    m = re.match(r"^(\d{1,2}):(\d{2})\s*(AM|PM)?$", cleaned, re.IGNORECASE)
    if not m:
        return default_min
    hh = int(m.group(1))
    mm = int(m.group(2))
    ampm = (m.group(3) or "").upper()
    if ampm == "PM" and hh < 12:
        hh += 12
    elif ampm == "AM" and hh == 12:
        hh = 0
    total = hh * 60 + mm
    if next_day:
        total += 1440
    return total


def parse_activity_interval(act: Activity) -> Optional[Tuple[date, date, int, int]]:
    dr = parse_date_range(act.date)
    if not dr:
        return None
    start_m = parse_time_to_minutes(act.start_time, 9 * 60)
    end_m = parse_time_to_minutes(act.end_time, 17 * 60)
    if end_m <= start_m:
        end_m += 1440 if "next day" in (act.end_time or "").lower() else 60
    return (dr[0], dr[1], start_m, end_m)


def intervals_overlap(a: Tuple[date, date, int, int], b: Tuple[date, date, int, int]) -> bool:
    """True when date ranges overlap AND time-of-day intervals intersect."""
    if a[1] < b[0] or b[1] < a[0]:
        return False
    return a[2] < b[3] and b[2] < a[3]


def transition_gap_minutes(a: Tuple[date, date, int, int], b: Tuple[date, date, int, int]) -> Optional[int]:
    """Returns non-negative gap in minutes between adjacent non-overlapping intervals on same dates."""
    if a[1] < b[0] or b[1] < a[0]:
        return None
    if intervals_overlap(a, b):
        return None
    if a[3] <= b[2]:
        return b[2] - a[3]
    if b[3] <= a[2]:
        return a[2] - b[3]
    return None


def _normalize_venue_tokens(venue_str: Optional[str]) -> List[str]:
    if not venue_str:
        return []
    parts = re.split(r"[,&+/]| and ", venue_str, flags=re.IGNORECASE)
    tokens = []
    for p in parts:
        cleaned = re.sub(r"\(.*?\)", "", p).strip().lower()
        cleaned = re.sub(r"\s+", " ", cleaned)
        if cleaned and cleaned not in ("n/a", "tbd", "campus", "department"):
            tokens.append(cleaned)
    return tokens


def _venues_match(v1: Optional[str], v2: Optional[str]) -> Optional[str]:
    """Returns shared normalized venue label if two venue strings refer to the same hall/room."""
    t1 = _normalize_venue_tokens(v1)
    t2 = _normalize_venue_tokens(v2)
    for a in t1:
        for b in t2:
            if a == b or (len(a) >= 6 and len(b) >= 6 and (a in b or b in a)):
                return a.title()
    return None


def _match_resource_for_venue(venue: Optional[str], resources: List[DepartmentResource]) -> Optional[DepartmentResource]:
    tokens = _normalize_venue_tokens(venue)
    for res in resources:
        r_norm = res.name.strip().lower()
        for t in tokens:
            if t == r_norm or (len(t) >= 6 and (t in r_norm or r_norm in t)):
                return res
    return None


def _parse_capacity_number(res: DepartmentResource) -> Optional[int]:
    if res.capacity_count is not None:
        return res.capacity_count
    m = re.search(r"(\d+)", res.capacity or "")
    return int(m.group(1)) if m else None


def _is_active_for_scheduling(act: Activity) -> bool:
    return (act.status or "").strip().lower() not in INACTIVE_ACTIVITY_STATUSES


# ── Core Conflict Evaluator ──────────────────────────────────

async def evaluate_all_conflicts(
    db: AsyncSession,
    detection_source: str = "Rule Engine",
) -> List[Dict[str, Any]]:
    """
    Inspects live PostgreSQL records and returns deterministic conflict dictionaries.
    """
    settings_rows = (await db.execute(select(SystemSetting))).scalars().all()
    cfg = {s.key: s.value for s in settings_rows}

    min_transition_mins = int(cfg.get("min_transition_minutes", 30))
    budget_warn_pct = int(cfg.get("budget_warning_pct", 90))
    default_max_hours = int(cfg.get("default_faculty_max_hours", 42))
    max_concurrent_acts = int(cfg.get("max_concurrent_activities", 3))

    activities = (
        await db.execute(
            select(Activity).options(
                selectinload(Activity.events).selectinload(DepartmentEvent.participants),
                selectinload(Activity.budget_items),
                selectinload(Activity.approval_requests),
            )
        )
    ).scalars().all()

    resources = (await db.execute(select(DepartmentResource))).scalars().all()
    allocations = (await db.execute(select(ResourceAllocation))).scalars().all()
    faculty_list = (await db.execute(select(Faculty))).scalars().all()
    approval_reqs = (await db.execute(select(ApprovalRequest))).scalars().all()

    fac_by_id = {f.id: f for f in faculty_list}
    fac_by_email = {f.email.lower(): f for f in faculty_list if f.email}
    fac_by_name = {f.name.strip().lower(): f for f in faculty_list}
    res_by_id = {r.id: r for r in resources}
    act_by_id = {a.id: a for a in activities}
    reqs_by_act = defaultdict(list)
    for r in approval_reqs:
        if r.activity_id:
            reqs_by_act[r.activity_id].append(r)

    def _resolve_faculty(act: Activity) -> Optional[Faculty]:
        if act.coordinator_faculty_id and act.coordinator_faculty_id in fac_by_id:
            return fac_by_id[act.coordinator_faculty_id]
        if act.coordinator_email and act.coordinator_email.lower() in fac_by_email:
            return fac_by_email[act.coordinator_email.lower()]
        if act.coordinator:
            cname = act.coordinator.replace(" & Student Coordinators", "").strip().lower()
            if cname in fac_by_name:
                return fac_by_name[cname]
        return None

    detected: List[Dict[str, Any]] = []
    seen_keys: Set[str] = set()

    def _add(item: Dict[str, Any]):
        if item["conflict_key"] not in seen_keys:
            seen_keys.add(item["conflict_key"])
            item["detection_source"] = detection_source
            detected.append(item)

    schedulable = [a for a in activities if _is_active_for_scheduling(a)]
    intervals = {a.id: parse_activity_interval(a) for a in schedulable}

    # ── A. VENUE & C. SCHEDULING & B. FACULTY PAIRWISE CHECKS ──
    for i in range(len(schedulable)):
        a1 = schedulable[i]
        iv1 = intervals.get(a1.id)
        for j in range(i + 1, len(schedulable)):
            a2 = schedulable[j]
            iv2 = intervals.get(a2.id)
            if not iv1 or not iv2:
                continue

            pair_ids = sorted([a1.id, a2.id])
            overlap = intervals_overlap(iv1, iv2)

            # 1. Venue Overlap
            shared_venue = _venues_match(a1.venue, a2.venue) or _venues_match(a1.required_room, a2.required_room)
            if shared_venue and overlap:
                both_confirmed = (
                    (a1.status in ("Scheduled", "Ongoing", "Approved"))
                    and (a2.status in ("Scheduled", "Ongoing", "Approved"))
                )
                _add({
                    "conflict_key": f"VENUE_OVERLAP:{shared_venue.lower()}:{'|'.join(pair_ids)}",
                    "conflict_type": "VENUE",
                    "severity": "CRITICAL" if both_confirmed else "HIGH",
                    "title": f"Venue Double-Booking: {shared_venue}",
                    "description": (
                        f"'{a1.title}' ({a1.date}, {a1.start_time}-{a1.end_time}) and "
                        f"'{a2.title}' ({a2.date}, {a2.start_time}-{a2.end_time}) are both assigned to {shared_venue} with overlapping time windows."
                    ),
                    "affected_activity_ids": pair_ids,
                    "affected_entity_type": "venue",
                    "affected_entity_id": shared_venue,
                    "affected_entity_name": shared_venue,
                    "affected_faculty_id": None,
                    "recommended_action": f"Reassign one activity to an available hall or reschedule non-overlapping time slots for {shared_venue}.",
                })
            elif shared_venue:
                gap = transition_gap_minutes(iv1, iv2)
                if gap is not None and gap < min_transition_mins:
                    _add({
                        "conflict_key": f"SCHED_TRANSITION_VENUE:{shared_venue.lower()}:{'|'.join(pair_ids)}",
                        "conflict_type": "SCHEDULING",
                        "severity": "MEDIUM",
                        "title": f"Insufficient Venue Transition Buffer ({gap} mins)",
                        "description": (
                            f"Only {gap} minutes separate '{a1.title}' and '{a2.title}' at {shared_venue} "
                            f"(minimum setup buffer: {min_transition_mins} mins)."
                        ),
                        "affected_activity_ids": pair_ids,
                        "affected_entity_type": "venue",
                        "affected_entity_id": shared_venue,
                        "affected_entity_name": shared_venue,
                        "affected_faculty_id": None,
                        "recommended_action": f"Leave at least {min_transition_mins} minutes between bookings at {shared_venue}.",
                    })

            # 2. Faculty Coordinator Overlap
            f1 = _resolve_faculty(a1)
            f2 = _resolve_faculty(a2)
            same_fac = False
            fac_label = None
            fac_id = None
            if f1 and f2 and f1.id == f2.id:
                same_fac = True
                fac_label = f1.name
                fac_id = f1.id
            elif a1.coordinator and a2.coordinator and a1.coordinator.strip().lower() == a2.coordinator.strip().lower():
                same_fac = True
                fac_label = a1.coordinator

            if same_fac and overlap and fac_label:
                _add({
                    "conflict_key": f"FACULTY_OVERLAP:{fac_label.lower()}:{'|'.join(pair_ids)}",
                    "conflict_type": "FACULTY",
                    "severity": "HIGH",
                    "title": f"Faculty Schedule Overlap: {fac_label}",
                    "description": (
                        f"{fac_label} is assigned as coordinator to both '{a1.title}' ({a1.date}, {a1.start_time}-{a1.end_time}) "
                        f"and '{a2.title}' ({a2.date}, {a2.start_time}-{a2.end_time}) during overlapping hours."
                    ),
                    "affected_activity_ids": pair_ids,
                    "affected_entity_type": "faculty",
                    "affected_entity_id": str(fac_id) if fac_id else fac_label,
                    "affected_entity_name": fac_label,
                    "affected_faculty_id": fac_id,
                    "recommended_action": f"Assign a co-coordinator or reschedule one of the overlapping activities for {fac_label}.",
                })

    # ── A2. Sub-event Venue Overlap ──
    all_events = [
        (act, evt)
        for act in schedulable
        for evt in act.events
    ]
    for idx1 in range(len(all_events)):
        act1, ev1 = all_events[idx1]
        dr1 = parse_date_range(ev1.date)
        if not dr1 or not ev1.time:
            continue
        tparts1 = [p.strip() for p in ev1.time.split("-")]
        if len(tparts1) != 2:
            continue
        iv1 = (dr1[0], dr1[1], parse_time_to_minutes(tparts1[0], 540), parse_time_to_minutes(tparts1[1], 1020))
        for idx2 in range(idx1 + 1, len(all_events)):
            act2, ev2 = all_events[idx2]
            if act1.id == act2.id and (ev1.venue or "").lower() == "cse department":
                # Department-wide multi-event festival umbrella campus check skips generic "CSE Department"
                continue
            shared_ev_venue = _venues_match(ev1.venue, ev2.venue)
            if not shared_ev_venue:
                continue
            dr2 = parse_date_range(ev2.date)
            if not dr2 or not ev2.time:
                continue
            tparts2 = [p.strip() for p in ev2.time.split("-")]
            if len(tparts2) != 2:
                continue
            iv2 = (dr2[0], dr2[1], parse_time_to_minutes(tparts2[0], 540), parse_time_to_minutes(tparts2[1], 1020))
            if intervals_overlap(iv1, iv2):
                e_ids = sorted([ev1.id, ev2.id])
                _add({
                    "conflict_key": f"EVENT_VENUE_OVERLAP:{shared_ev_venue.lower()}:{'|'.join(e_ids)}",
                    "conflict_type": "VENUE",
                    "severity": "HIGH",
                    "title": f"Sub-Event Venue Double-Booking: {shared_ev_venue}",
                    "description": f"Events '{ev1.name}' and '{ev2.name}' overlap at {shared_ev_venue} on {ev1.date}.",
                    "affected_activity_ids": sorted(list({act1.id, act2.id})),
                    "affected_entity_type": "venue",
                    "affected_entity_id": shared_ev_venue,
                    "affected_entity_name": shared_ev_venue,
                    "affected_faculty_id": None,
                    "recommended_action": f"Assign separate rooms or stagger event timings at {shared_ev_venue}.",
                })

    # ── A3 & A4. Venue Capacity & Maintenance Checks ──
    for act in schedulable:
        is_closed = (act.status or "").strip().lower() in CLOSED_ACTIVITY_STATUSES
        matched_res = _match_resource_for_venue(act.venue, resources) or _match_resource_for_venue(act.required_room, resources)
        if matched_res:
            if not is_closed and matched_res.status in ("Under Maintenance", "Unavailable"):
                _add({
                    "conflict_key": f"VENUE_UNAVAILABLE:{matched_res.id}:{act.id}",
                    "conflict_type": "VENUE",
                    "severity": "CRITICAL" if act.status in ("Scheduled", "Ongoing") else "HIGH",
                    "title": f"Venue Unavailable / Under Maintenance: {matched_res.name}",
                    "description": (
                        f"'{act.title}' ({act.date}) is assigned to '{matched_res.name}', which is currently marked '{matched_res.status}'."
                    ),
                    "affected_activity_ids": [act.id],
                    "affected_entity_type": "venue",
                    "affected_entity_id": str(matched_res.id),
                    "affected_entity_name": matched_res.name,
                    "affected_faculty_id": None,
                    "recommended_action": f"Relocate '{act.title}' to an available venue or complete maintenance on {matched_res.name}.",
                })

            cap = _parse_capacity_number(matched_res)
            needed = max(act.max_participants or 0, act.enrolled_count or 0)
            if not is_closed and cap and needed > cap:
                _add({
                    "conflict_key": f"VENUE_CAPACITY:{matched_res.id}:{act.id}",
                    "conflict_type": "VENUE",
                    "severity": "HIGH",
                    "title": f"Venue Capacity Exceeded: {matched_res.name}",
                    "description": (
                        f"'{act.title}' targets/enrolled {needed} participants, exceeding {matched_res.name} capacity of {cap}."
                    ),
                    "affected_activity_ids": [act.id],
                    "affected_entity_type": "venue",
                    "affected_entity_id": str(matched_res.id),
                    "affected_entity_name": matched_res.name,
                    "affected_faculty_id": None,
                    "recommended_action": f"Move '{act.title}' to a larger hall or reduce max_participants to <= {cap}.",
                })

    # ── B2 & B3 & B4. Faculty Workload, Unavailability & Concurrent Responsibilities ──
    fac_activities = defaultdict(list)
    for act in schedulable:
        if (act.status or "").strip().lower() in CLOSED_ACTIVITY_STATUSES:
            continue
        f = _resolve_faculty(act)
        if f:
            fac_activities[f.id].append(act)

    for fac in faculty_list:
        assigned = fac_activities.get(fac.id, [])
        max_limit = fac.max_weekly_hours or default_max_hours

        # Calculate activity duration hours from assigned active/upcoming events
        extra_hours = 0.0
        for act in assigned:
            iv = intervals.get(act.id)
            if iv:
                dur = max(1.0, (iv[3] - iv[2]) / 60.0)
                extra_hours += min(dur, 16.0)

        effective_hours = round(fac.weekly_hours + (extra_hours * 0.25 if assigned else 0), 1)
        if fac.weekly_hours > max_limit or effective_hours > max_limit:
            _add({
                "conflict_key": f"FACULTY_WORKLOAD:{fac.id}",
                "conflict_type": "FACULTY",
                "severity": "HIGH" if effective_hours > max_limit + 4 else "MEDIUM",
                "title": f"Faculty Workload Exceeds Limit: {fac.name}",
                "description": (
                    f"{fac.name} has {fac.weekly_hours} base weekly hours (effective {effective_hours}h with {len(assigned)} active activities), "
                    f"exceeding the configured limit of {max_limit}h/week."
                ),
                "affected_activity_ids": [a.id for a in assigned],
                "affected_entity_type": "faculty",
                "affected_entity_id": str(fac.id),
                "affected_entity_name": fac.name,
                "affected_faculty_id": fac.id,
                "recommended_action": f"Rebalance departmental duties or reassign one activity from {fac.name}.",
            })

        if len(assigned) >= max_concurrent_acts:
            _add({
                "conflict_key": f"FACULTY_CONCURRENT:{fac.id}",
                "conflict_type": "FACULTY",
                "severity": "MEDIUM",
                "title": f"Simultaneous Faculty Responsibilities: {fac.name}",
                "description": f"{fac.name} is simultaneously coordinating {len(assigned)} active/upcoming activities (threshold: {max_concurrent_acts}).",
                "affected_activity_ids": [a.id for a in assigned],
                "affected_entity_type": "faculty",
                "affected_entity_id": str(fac.id),
                "affected_entity_name": fac.name,
                "affected_faculty_id": fac.id,
                "recommended_action": "Delegate co-coordinator responsibilities to another CSE faculty member.",
            })

        # Unavailability checks
        unavail_list = []
        if fac.unavailable_dates:
            try:
                unavail_list = json.loads(fac.unavailable_dates)
            except Exception:
                unavail_list = []

        for act in assigned:
            if not fac.is_available:
                _add({
                    "conflict_key": f"FACULTY_UNAVAILABLE:{fac.id}:{act.id}",
                    "conflict_type": "FACULTY",
                    "severity": "HIGH",
                    "title": f"Coordinator Marked Unavailable: {fac.name}",
                    "description": f"{fac.name} is marked unavailable in the faculty directory while assigned to '{act.title}' ({act.date}).",
                    "affected_activity_ids": [act.id],
                    "affected_entity_type": "faculty",
                    "affected_entity_id": str(fac.id),
                    "affected_entity_name": fac.name,
                    "affected_faculty_id": fac.id,
                    "recommended_action": f"Assign an available faculty coordinator to '{act.title}'.",
                })
            elif unavail_list and act.id in intervals and intervals[act.id]:
                iv = intervals[act.id]
                for ud in unavail_list:
                    d_parsed = _parse_single_date(str(ud))
                    if d_parsed and iv[0] <= d_parsed <= iv[1]:
                        _add({
                            "conflict_key": f"FACULTY_UNAVAIL_DATE:{fac.id}:{act.id}:{d_parsed.isoformat()}",
                            "conflict_type": "FACULTY",
                            "severity": "HIGH",
                            "title": f"Coordinator Leave Conflict: {fac.name}",
                            "description": f"{fac.name} is unavailable on {d_parsed.isoformat()}, overlapping '{act.title}' ({act.date}).",
                            "affected_activity_ids": [act.id],
                            "affected_entity_type": "faculty",
                            "affected_entity_id": str(fac.id),
                            "affected_entity_name": fac.name,
                            "affected_faculty_id": fac.id,
                            "recommended_action": "Appoint an acting coordinator or move the event date.",
                        })

    # ── D. RESOURCE ALLOCATION & MAINTENANCE CONFLICTS ──
    allocs_by_res = defaultdict(list)
    for al in allocations:
        if al.activity_id in act_by_id and _is_active_for_scheduling(act_by_id[al.activity_id]):
            allocs_by_res[al.resource_id].append(al)

    for res_id, res_allocs in allocs_by_res.items():
        res = res_by_id.get(res_id)
        if not res:
            continue

        for al in res_allocs:
            act = act_by_id[al.activity_id]
            if (act.status or "").lower() in CLOSED_ACTIVITY_STATUSES:
                continue
            if res.status in ("Under Maintenance", "Unavailable"):
                _add({
                    "conflict_key": f"RESOURCE_MAINTENANCE:{res.id}:{act.id}",
                    "conflict_type": "RESOURCE",
                    "severity": "HIGH",
                    "title": f"Resource Under Maintenance: {res.name}",
                    "description": f"'{res.name}' is marked '{res.status}' but allocated to '{act.title}' ({act.date}).",
                    "affected_activity_ids": [act.id],
                    "affected_entity_type": "resource",
                    "affected_entity_id": str(res.id),
                    "affected_entity_name": res.name,
                    "affected_faculty_id": None,
                    "recommended_action": f"Reallocate an operational resource or clear maintenance on {res.name}.",
                })
            if al.quantity_requested > (res.quantity_available or 1):
                _add({
                    "conflict_key": f"RESOURCE_QTY:{res.id}:{act.id}",
                    "conflict_type": "RESOURCE",
                    "severity": "HIGH",
                    "title": f"Resource Quantity Exceeds Inventory: {res.name}",
                    "description": f"'{act.title}' requested {al.quantity_requested} unit(s) of '{res.name}', exceeding available inventory ({res.quantity_available}).",
                    "affected_activity_ids": [act.id],
                    "affected_entity_type": "resource",
                    "affected_entity_id": str(res.id),
                    "affected_entity_name": res.name,
                    "affected_faculty_id": None,
                    "recommended_action": f"Reduce requested quantity to <= {res.quantity_available} or procure additional units.",
                })

        # Pairwise overlapping resource allocation check
        for i in range(len(res_allocs)):
            al1 = res_allocs[i]
            act1 = act_by_id[al1.activity_id]
            iv1 = parse_activity_interval(act1)
            if al1.allocation_date:
                dr = parse_date_range(al1.allocation_date)
                if dr:
                    iv1 = (
                        dr[0], dr[1],
                        parse_time_to_minutes(al1.start_time or act1.start_time, 540),
                        parse_time_to_minutes(al1.end_time or act1.end_time, 1020),
                    )
            for j in range(i + 1, len(res_allocs)):
                al2 = res_allocs[j]
                act2 = act_by_id[al2.activity_id]
                iv2 = parse_activity_interval(act2)
                if al2.allocation_date:
                    dr = parse_date_range(al2.allocation_date)
                    if dr:
                        iv2 = (
                            dr[0], dr[1],
                            parse_time_to_minutes(al2.start_time or act2.start_time, 540),
                            parse_time_to_minutes(al2.end_time or act2.end_time, 1020),
                        )
                if iv1 and iv2 and intervals_overlap(iv1, iv2):
                    total_qty = al1.quantity_requested + al2.quantity_requested
                    if total_qty > (res.quantity_available or 1):
                        pair = sorted([act1.id, act2.id])
                        _add({
                            "conflict_key": f"RESOURCE_OVERLAP:{res.id}:{'|'.join(pair)}",
                            "conflict_type": "RESOURCE",
                            "severity": "HIGH",
                            "title": f"Concurrent Resource Conflict: {res.name}",
                            "description": (
                                f"'{res.name}' (available: {res.quantity_available}) is concurrently allocated to "
                                f"'{act1.title}' ({al1.quantity_requested}) and '{act2.title}' ({al2.quantity_requested}) during overlapping times."
                            ),
                            "affected_activity_ids": pair,
                            "affected_entity_type": "resource",
                            "affected_entity_id": str(res.id),
                            "affected_entity_name": res.name,
                            "affected_faculty_id": None,
                            "recommended_action": f"Stagger schedules or assign alternate equipment instead of {res.name}.",
                        })

    # ── E. BUDGET & F. APPROVAL WORKFLOW & C2. UNAPPROVED SCHEDULING & G. PARTICIPATION ──
    for act in activities:
        status_low = (act.status or "").strip().lower()
        stage_low = (act.lifecycle_stage or "").strip().lower()

        # E1. Budget Exceeded
        est = act.estimated_budget or 0
        spent = act.spent_budget or 0
        if (est > 0 and spent > est) or (est == 0 and spent > 0):
            overshoot_pct = round(((spent - est) / max(1, est)) * 100)
            _add({
                "conflict_key": f"BUDGET_EXCEEDED:{act.id}",
                "conflict_type": "BUDGET",
                "severity": "CRITICAL" if overshoot_pct >= 20 or est == 0 else "HIGH",
                "title": f"Budget Overshoot: {act.title}",
                "description": (
                    f"Actual expenditure (₹{spent:,}) exceeds sanctioned budget (₹{est:,}) by ₹{(spent - est):,}."
                ),
                "affected_activity_ids": [act.id],
                "affected_entity_type": "activity",
                "affected_entity_id": act.id,
                "affected_entity_name": act.title,
                "affected_faculty_id": None,
                "recommended_action": "Submit a revised budget sanction request to HOD/Admin or reconcile expense claims.",
            })
        elif est > 0 and (spent * 100 / est) >= budget_warn_pct:
            pct = round((spent * 100) / est, 1)
            _add({
                "conflict_key": f"BUDGET_THRESHOLD:{act.id}",
                "conflict_type": "BUDGET",
                "severity": "MEDIUM",
                "title": f"Budget Approaching Limit ({pct}%): {act.title}",
                "description": f"Spent ₹{spent:,} of ₹{est:,} ({pct}%), reaching the {budget_warn_pct}% department warning threshold.",
                "affected_activity_ids": [act.id],
                "affected_entity_type": "activity",
                "affected_entity_id": act.id,
                "affected_entity_name": act.title,
                "affected_faculty_id": None,
                "recommended_action": "Monitor remaining expenses closely before final settlement.",
            })

        # E3. Budget breakdown mismatch
        if act.budget_items:
            sum_alloc = sum(b.allocated for b in act.budget_items)
            sum_spent = sum(b.spent for b in act.budget_items)
            if (est > 0 and sum_alloc != est) or (spent > 0 and sum_spent != spent):
                _add({
                    "conflict_key": f"BUDGET_MISMATCH:{act.id}",
                    "conflict_type": "BUDGET",
                    "severity": "LOW",
                    "title": f"Budget Ledger Inconsistency: {act.title}",
                    "description": (
                        f"Line items sum (allocated ₹{sum_alloc:,}, spent ₹{sum_spent:,}) differs from activity totals "
                        f"(sanctioned ₹{est:,}, spent ₹{spent:,})."
                    ),
                    "affected_activity_ids": [act.id],
                    "affected_entity_type": "activity",
                    "affected_entity_id": act.id,
                    "affected_entity_name": act.title,
                    "affected_faculty_id": None,
                    "recommended_action": "Reconcile budget line items with the sanctioned activity budget.",
                })
        elif status_low in ("approved", "scheduled", "ongoing", "completed") and est <= 0 and act.category != "Department Meeting":
            _add({
                "conflict_key": f"BUDGET_MISSING:{act.id}",
                "conflict_type": "BUDGET",
                "severity": "LOW",
                "title": f"Missing Financial Details: {act.title}",
                "description": f"Activity '{act.title}' is '{act.status}' without a budget estimate or line items.",
                "affected_activity_ids": [act.id],
                "affected_entity_type": "activity",
                "affected_entity_id": act.id,
                "affected_entity_name": act.title,
                "affected_faculty_id": None,
                "recommended_action": "Record sanctioned budget or zero-cost confirmation in the Budget tab.",
            })

        # F & C2. Approval Workflow Monitoring
        linked_reqs = reqs_by_act.get(act.id, [])
        pending_reqs = [r for r in linked_reqs if r.status == "Pending"]
        rejected_or_changes = [r for r in linked_reqs if r.status in ("Rejected", "Changes Requested")]

        # Scheduled/Ongoing without completed approval
        if status_low in ("scheduled", "ongoing") or stage_low in ("scheduled", "ongoing"):
            unapproved = [r for r in linked_reqs if r.status != "Approved"]
            if unapproved:
                _add({
                    "conflict_key": f"SCHED_UNAPPROVED:{act.id}",
                    "conflict_type": "SCHEDULING",
                    "severity": "CRITICAL",
                    "title": f"Scheduled Without Full Approval: {act.title}",
                    "description": (
                        f"'{act.title}' is marked '{act.status}' ({act.lifecycle_stage}), while approval request "
                        f"'{unapproved[0].id}' is '{unapproved[0].status}'."
                    ),
                    "affected_activity_ids": [act.id],
                    "affected_entity_type": "activity",
                    "affected_entity_id": act.id,
                    "affected_entity_name": act.title,
                    "affected_faculty_id": None,
                    "recommended_action": "Complete pending HOD/Admin clearances immediately or revert activity to Pending Approval.",
                })

        if status_low in ("pending approval",) or stage_low in ("submitted", "under_review") or pending_reqs:
            if status_low not in ("rejected", "cancelled"):
                req_ref = pending_reqs[0] if pending_reqs else None
                is_high = (req_ref and req_ref.priority == "High")
                _add({
                    "conflict_key": f"APPROVAL_PENDING:{act.id}",
                    "conflict_type": "APPROVAL",
                    "severity": "HIGH" if is_high else "MEDIUM",
                    "title": f"Pending Approval Clearance: {act.title}",
                    "description": (
                        f"'{act.title}' ({act.date}) is awaiting approval"
                        + (f" at step {req_ref.current_step_index + 1} ({req_ref.id})." if req_ref else ".")
                    ),
                    "affected_activity_ids": [act.id],
                    "affected_entity_type": "activity",
                    "affected_entity_id": req_ref.id if req_ref else act.id,
                    "affected_entity_name": act.title,
                    "affected_faculty_id": None,
                    "recommended_action": "Review and approve/return the proposal in the Approvals Queue.",
                })

        if rejected_or_changes and status_low not in ("cancelled", "canceled"):
            r0 = rejected_or_changes[0]
            _add({
                "conflict_key": f"APPROVAL_UNRESOLVED:{act.id}:{r0.status}",
                "conflict_type": "APPROVAL",
                "severity": "MEDIUM",
                "title": f"Proposal {r0.status}: {act.title}",
                "description": f"Approval request {r0.id} for '{act.title}' is '{r0.status}' and has not been revised or closed.",
                "affected_activity_ids": [act.id],
                "affected_entity_type": "activity",
                "affected_entity_id": r0.id,
                "affected_entity_name": act.title,
                "affected_faculty_id": None,
                "recommended_action": "Revise proposal parameters per reviewer remarks and resubmit, or cancel the activity.",
            })

        # G. Participation & Registration Checks
        if (act.max_participants or 0) > 0 and (act.enrolled_count or 0) > act.max_participants:
            _add({
                "conflict_key": f"PARTICIPATION_CAPACITY:{act.id}",
                "conflict_type": "PARTICIPATION",
                "severity": "HIGH",
                "title": f"Registration Exceeds Activity Capacity: {act.title}",
                "description": f"{act.enrolled_count} participants enrolled, exceeding max capacity of {act.max_participants}.",
                "affected_activity_ids": [act.id],
                "affected_entity_type": "activity",
                "affected_entity_id": act.id,
                "affected_entity_name": act.title,
                "affected_faculty_id": None,
                "recommended_action": "Close registrations, waitlist overflow students, or increase approved capacity.",
            })

        for evt in act.events:
            seen_stu = defaultdict(int)
            incomplete_cnt = 0
            for p in evt.participants:
                key = str(p.student_id) if p.student_id else (p.usn or p.email or "").strip().lower()
                if key:
                    seen_stu[key] += 1
                if not (p.name or "").strip() or (not (p.usn or "").strip() and not (p.email or "").strip()):
                    incomplete_cnt += 1
            dups = [k for k, cnt in seen_stu.items() if cnt > 1]
            if dups:
                _add({
                    "conflict_key": f"PARTICIPATION_DUPLICATE:{evt.id}",
                    "conflict_type": "PARTICIPATION",
                    "severity": "HIGH",
                    "title": f"Duplicate Event Registrations: {evt.name}",
                    "description": f"Detected {len(dups)} duplicate student registration(s) under '{evt.name}' ({act.title}).",
                    "affected_activity_ids": [act.id],
                    "affected_entity_type": "event",
                    "affected_entity_id": evt.id,
                    "affected_entity_name": evt.name,
                    "affected_faculty_id": None,
                    "recommended_action": f"Deduplicate participant entries in '{evt.name}'.",
                })
            if incomplete_cnt > 0:
                _add({
                    "conflict_key": f"PARTICIPATION_INCOMPLETE:{evt.id}",
                    "conflict_type": "PARTICIPATION",
                    "severity": "LOW",
                    "title": f"Incomplete Participant Records: {evt.name}",
                    "description": f"{incomplete_cnt} participant record(s) in '{evt.name}' are missing USN/email identifiers.",
                    "affected_activity_ids": [act.id],
                    "affected_entity_type": "event",
                    "affected_entity_id": evt.id,
                    "affected_entity_name": evt.name,
                    "affected_faculty_id": None,
                    "recommended_action": "Verify and complete missing student USN/email records.",
                })

    return detected


async def run_conflict_scan(
    db: AsyncSession,
    source: str = "Rule Engine",
) -> Dict[str, Any]:
    """
    Runs the full PostgreSQL conflict scan idempotently:
      - Keeps existing Open/Acknowledged conflicts updated without duplicating alerts.
      - Marks previously active conflicts as Resolved when the DB issue is fixed.
      - Creates fresh Open ConflictRecords + targeted Notifications when new or
        reappearing conflicts are detected.
    """
    detected_list = await evaluate_all_conflicts(db, detection_source=source)
    detected_map = {d["conflict_key"]: d for d in detected_list}

    existing_records = (await db.execute(select(ConflictRecord))).scalars().all()
    active_by_key = {
        c.conflict_key: c
        for c in existing_records
        if c.status in ("Open", "Acknowledged")
    }

    # Next numeric conflict code sequence
    max_code_num = 0
    for c in existing_records:
        m = re.match(r"^CNF-(\d+)$", c.conflict_code or "")
        if m:
            max_code_num = max(max_code_num, int(m.group(1)))

    now_utc = datetime.now(timezone.utc)
    activities_by_id = {a.id: a for a in (await db.execute(select(Activity))).scalars().all()}
    users = (await db.execute(select(User).where(User.is_active == True))).scalars().all()
    faculty_rows = (await db.execute(select(Faculty))).scalars().all()

    newly_created = 0
    auto_resolved = 0
    updated_active = 0

    # 1. Auto-resolve active conflicts that no longer exist in PostgreSQL
    for key, rec in active_by_key.items():
        if key not in detected_map:
            rec.status = "Resolved"
            rec.resolved_at = now_utc
            rec.last_checked_at = now_utc
            auto_resolved += 1

    # 2. Upsert detected conflicts & dispatch notifications only for new/reopened conflicts
    for key, item in detected_map.items():
        act_ids_json = json.dumps(item["affected_activity_ids"])
        if key in active_by_key:
            rec = active_by_key[key]
            rec.severity = item["severity"]
            rec.title = item["title"]
            rec.description = item["description"]
            rec.affected_activity_ids = act_ids_json
            rec.recommended_action = item["recommended_action"]
            rec.last_checked_at = now_utc
            if not rec.explanation:
                rec.explanation = build_deterministic_explanation(item)
            updated_active += 1
        else:
            max_code_num += 1
            ai_text = await generate_optional_ai_summary(item)
            rec = ConflictRecord(
                conflict_code=f"CNF-{max_code_num:04d}",
                conflict_key=key,
                conflict_type=item["conflict_type"],
                severity=item["severity"],
                title=item["title"],
                description=item["description"],
                affected_activity_ids=act_ids_json,
                affected_entity_type=item.get("affected_entity_type"),
                affected_entity_id=item.get("affected_entity_id"),
                affected_entity_name=item.get("affected_entity_name"),
                affected_faculty_id=item.get("affected_faculty_id"),
                detection_source=source,
                recommended_action=item["recommended_action"],
                explanation=ai_text or build_deterministic_explanation(item),
                status="Open",
                detected_at=now_utc,
                last_checked_at=now_utc,
            )
            db.add(rec)
            await db.flush()
            await dispatch_conflict_notification(db, rec, activities_by_id, users, faculty_rows)
            newly_created += 1

    await db.flush()
    return {
        "scanned_at": now_utc.isoformat(),
        "source": source,
        "total_detected": len(detected_list),
        "newly_created": newly_created,
        "updated_active": updated_active,
        "auto_resolved": auto_resolved,
    }
