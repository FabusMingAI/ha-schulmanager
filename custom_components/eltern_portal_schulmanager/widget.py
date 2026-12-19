"""Small, authenticated, child-scoped snapshot for the iOS timetable."""

from __future__ import annotations

from datetime import date, datetime, timedelta
import re
from typing import Any

from aiohttp import web
from homeassistant.auth.permissions.const import POLICY_READ
from homeassistant.components.http import HomeAssistantView
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .const import DOMAIN


def _allowed(hass, user, manager, key: str) -> bool:
    """Do not reveal even a name if a required entity is unavailable to this user."""
    if user is None:
        return False
    registry = er.async_get(hass)
    for domain, suffix in (("sensor", "stundenplan"), ("sensor", "vertretungen"), ("calendar", "kalender")):
        uid = f"{manager.entry.entry_id}_{key}_{suffix}"
        eid = registry.async_get_entity_id(domain, DOMAIN, uid)
        if not eid or not hass.states.get(eid) or not user.permissions.check_entity(eid, POLICY_READ):
            return False
    return True


def _exam(event: dict[str, Any]) -> str | None:
    category = event.get("category")
    if category not in ("schulaufgabe", "test", "termin", "portal"):
        return None
    title = event.get("title") or ""
    if re.search(r"abgesagt|entfällt|prüfungsfrei|rückgabe|vorbereitung|besprechung|keine?\s+(?:ex|tests?|schulaufgaben?)\b", title, re.I):
        return None
    if re.search(r"\b(?:ex|extemporale|stegreifaufgabe)\b", title, re.I):
        return "Ex"
    if category == "schulaufgabe" or re.search(r"\b(?:schulaufgabe|sa)\b", title, re.I):
        return "SA"
    if category == "test" or re.search(r"\b(?:test|kurzarbeit|vokabeltest|leistungstest)\b", title, re.I):
        return "Test"
    return None


def snapshot(manager, key: str, today: date) -> dict[str, Any]:
    """Cover all four offsets with one request. Never return message or event text."""
    first = today - timedelta(days=today.weekday() + 7)
    last = first + timedelta(days=27)
    lo, hi = first.isoformat(), last.isoformat()
    lessons = []
    for lesson in manager.child_timetable(key):
        if lesson.get("hidden") or lesson.get("participation") == "not_registered":
            continue
        lessons.append({k: lesson.get(k) for k in ("weekday", "lesson", "start", "end", "subject", "schedule_uid")})
    plan = manager.substitution_plan(key)
    changes, known = [], []
    for day in plan.get("days", []):
        if lo <= day["date"] <= hi:
            known.append(day["date"])
            for entry in day["entries"]:
                changes.append({"date": day["date"], "n": entry.get("lesson"), "kind": entry.get("kind"),
                                "uid": entry.get("lesson_uid")})
    events = []
    archived = manager.archived_events(key)
    for event in manager.child_events(key, subst_from=first):
        kind = _exam(event)
        if not kind or event["uid"] in archived:
            continue
        start = event["start"]
        timed = isinstance(start, datetime)
        if timed:
            start = dt_util.as_local(start)
        day = (start.date() if timed else start).isoformat()
        if lo <= day <= hi:
            events.append({"date": day, "time": start.strftime("%H:%M") if timed else None,
                           "type": kind, "sub": event.get("subject")})
    if manager.schedule_options(key).get("holidays", True):
        for item in manager.schedule_entries(key):
            if item["kind"] != "holiday" or item.get("hidden") or item.get("status") in ("cancelled", "proposed"):
                continue
            end = item.get("end") or item["date"]
            if item["date"] <= hi and end >= lo:
                events.append({"free": True, "date": item["date"],
                               "end": (date.fromisoformat(end) + timedelta(days=1)).isoformat()})
    return {"lessons": lessons, "events": events, "changes": changes, "known": known,
            "available": bool(plan.get("available")), "today": today.isoformat()}


class WidgetView(HomeAssistantView):
    """GET without child lists authorized profiles, GET with child returns one snapshot."""

    url = f"/api/{DOMAIN}/widget"
    name = f"api:{DOMAIN}:widget"
    requires_auth = True

    async def get(self, request: web.Request) -> web.Response:
        hass = request.app["hass"]
        user = request.get("hass_user")
        entry = next(iter(hass.config_entries.async_loaded_entries(DOMAIN)), None)
        if entry is None:
            raise web.HTTPServiceUnavailable()
        manager = entry.runtime_data
        child = request.query.get("child")
        headers = {"Cache-Control": "private, no-store"}
        if child is None:
            profiles = [{"key": k, "name": info["name"], "grade": info.get("classname") or "",
                         "path": manager.notification_url(k)}
                        for k, info in manager.children.items() if _allowed(hass, user, manager, k)]
            return web.json_response({"children": profiles}, headers=headers)
        if child not in manager.children or not _allowed(hass, user, manager, child):
            raise web.HTTPNotFound()
        return web.json_response(snapshot(manager, child, dt_util.now().date()), headers=headers)
