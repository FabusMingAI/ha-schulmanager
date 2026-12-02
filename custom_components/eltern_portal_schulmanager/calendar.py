"""Kalender „Schule <Kind>“: Fristen, Termine aus Briefen, Schulaufgaben aus dem Portal.

Dazu je Kind ein Kalender „Hausaufgaben“ mit allen Hausaufgaben aus dem Klassenbuch,
auch erledigten und vergangenen, zum Blättern.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import SchulConfigEntry
from .entity import SchulEntity
from .manager import SchulManager


# All updates use the manager lock; entities do not perform their own I/O.
PARALLEL_UPDATES = 0

async def async_setup_entry(
    hass: HomeAssistant,
    entry: SchulConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    manager = entry.runtime_data
    async_add_entities(
        [SchulCalendar(manager, child) for child in manager.children]
        + [HomeworkCalendar(manager, child) for child in manager.children]
    )


def _as_dt(value: date | datetime) -> datetime:
    if isinstance(value, datetime):
        return dt_util.as_local(value)
    return dt_util.start_of_local_day(value)


class SchulCalendar(SchulEntity, CalendarEntity):
    """Kalender eines Kindes."""

    def __init__(self, manager: SchulManager, child: str) -> None:
        super().__init__(manager, child, "kalender")
        self._attr_icon = "mdi:calendar-school"

    def _events(self) -> list[CalendarEvent]:
        return [
            CalendarEvent(
                start=e["start"],
                end=e["end"],
                summary=e["summary"],
                description=e.get("description"),
                location=e.get("location"),
                uid=e["uid"],
            )
            for e in self.manager.child_events(self.child)
        ]

    @property
    def event(self) -> CalendarEvent | None:
        now = dt_util.now()
        upcoming = [
            e for e in self._events() if _as_dt(e.end) > now
        ]
        upcoming.sort(key=lambda e: _as_dt(e.start))
        return upcoming[0] if upcoming else None

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        return [
            e
            for e in self._events()
            if _as_dt(e.start) < end_date and _as_dt(e.end) > start_date
        ]


class HomeworkCalendar(SchulCalendar):
    """Alle Hausaufgaben eines Kindes am Fälligkeitstag, erledigte mit ✅ (#53)."""

    def __init__(self, manager: SchulManager, child: str) -> None:
        SchulEntity.__init__(self, manager, child, "hausaufgaben")
        self._attr_icon = "mdi:book-open-page-variant"

    def _events(self) -> list[CalendarEvent]:
        events = []
        for h in self.manager.homework_history(self.child):
            first = h["text"].splitlines()[0] if h["text"] else ""
            title = f"{h['subject']}: {first}" if h["subject"] else first
            mark = "✅" if h["done"] else "📚"
            note = " (nicht mehr eingetragen)" if h["removed"] else ""
            details = [h["text"]]
            if h["teacher"]:
                details.append(f"Lehrkraft: {h['teacher']}")
            details.append(f"Aufgegeben: {date.fromisoformat(h['given']):%d.%m.%Y}")
            if not h["due"]:
                details.append("Ohne Datum, angezeigt am nächsten Schultag")
            if h["url"]:
                details.append(h["url"])
            day = date.fromisoformat(h["deadline"])
            events.append(
                CalendarEvent(
                    start=day,
                    end=day + timedelta(days=1),
                    summary=f"{mark} {title}{note}",
                    description="\n".join(details),
                    uid=f"hausaufgabe-{h['uid']}",
                )
            )
        return events


__all__ = ["HomeworkCalendar", "SchulCalendar", "timedelta"]
