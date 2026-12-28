"""Kernlogik von „Eltern Portal Manager Bavaria“ (bis 0.13 „Schulmanager“): Abruf, Ablage, Auswertung, Aufgaben, Erinnerungen."""

from __future__ import annotations

import asyncio
from contextlib import suppress
from collections.abc import Callable
from datetime import date, datetime, time, timedelta
import hashlib
import json
import os
import re
import zipfile
import xml.etree.ElementTree as ET
from urllib.parse import quote, urlencode, urljoin
from typing import Any

import aiohttp
from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, CoreState, Event, HomeAssistant, callback
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryNotReady,
    HomeAssistantError,
    ServiceValidationError,
)
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    async_track_time_change,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util
from homeassistant.util import slugify
from homeassistant.util.ssl import get_default_context

from .analyzer import (
    AnalyzeError,
    analyze_rules,
    async_analyze_ai,
    async_extract_schedule,
    async_translate_summary,
    fmt_eur,
    summary_languages,
)
from .timetable import enrich_timetable
from .lesson_changes import lesson_changes, substitutions as lesson_change_substitutions
from .recovery import quarantine_archive_imports
from .schedule import (
    SCHEDULE_VERSION, holiday_entries, identity, in_holidays, lesson_uid,
    message_entries, occurrences, rule_events,
)
from .classes import concerns_class
from .const import (
    ACTION_DONE,
    ACTION_PREFIX,
    ACTION_READ,
    ACTION_SNOOZE,
    AMPEL_GREEN,
    AMPEL_RED,
    AMPEL_YELLOW,
    APPT_EXAM,
    APPT_TEST,
    CONF_AI_ENTITY,
    CONF_ANALYZE_DAYS,
    CONF_APPOINTMENT_KINDS,
    CONF_AUTO_DOWNLOAD,
    CONF_DASHBOARD,
    DASHBOARD_SINGLE,
    DASHBOARD_URL,
    DEFAULT_DASHBOARD,
    CONF_DIGEST_ENABLED,
    CONF_DIGEST_TIME,
    CONF_LOOKBACK_DAYS,
    CONF_NOTIFY,
    CONF_OWN_CLASS_ONLY,
    CONF_PORTALS,
    CONF_REMINDER_DAYS,
    CONF_REMINDER_TIME,
    CONF_HOMEWORK_ENABLED,
    CONF_HOMEWORK_INTERVAL,
    DEFAULT_HOMEWORK_INTERVAL,
    CONF_SCAN_INTERVAL,
    CONF_SCHOOL,
    CONF_SUMMARY_LANGUAGES,
    CONF_TEACHER_NAMES,
    CONF_WEBUNTIS_CALENDARS,
    CONF_TTS_END,
    CONF_TTS_ENGINE,
    CONF_TTS_START,
    CONF_TTS_TARGETS,
    DEFAULT_ANALYZE_DAYS,
    DEFAULT_APPOINTMENT_KINDS,
    DEFAULT_AUTO_DOWNLOAD,
    DEFAULT_DIGEST_ENABLED,
    DEFAULT_DIGEST_TIME,
    DEFAULT_LOOKBACK_DAYS,
    DEFAULT_OWN_CLASS_ONLY,
    DEFAULT_REMINDER_DAYS,
    DEFAULT_REMINDER_TIME,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TEACHER_NAMES,
    DEFAULT_TTS_END,
    DEFAULT_TTS_START,
    DOMAIN,
    EVENT_CATEGORIES,
    EVENT_NEW_HOMEWORK,
    EVENT_NEW_ITEM,
    EVENT_SUBSTITUTION,
    HOMEWORK_KEEP_DAYS,
    EVENT_TASK_REMINDER,
    FETCH_ATTEMPTS,
    FETCH_RETRY_DELAY,
    FETCH_TIMEOUT,
    KIND_LABELS,
    KIND_BLACKBOARD,
    KIND_LETTER,
    KIND_MANUAL,
    KIND_POLL,
    LANGUAGE_NAMES,
    LEGACY_ACTION_PREFIX,
    LOGGER,
    MEDIA_SUBDIR,
    NAME,
    SIGNAL_UPDATED,
    STATUS_DONE,
    STATUS_OPEN,
    STATUS_PROGRESS,
    STORAGE_VERSION,
    SUBSTITUTION_KINDS,
    TASK_TYPE_ICONS,
    TEACHERS_MAX_AGE,
    TEACHER_NAMES_ABBR,
    TEACHER_NAMES_NAME,
    TRANSLATE_MAX_TRIES,
    TRANSLATE_NOTIFY_MIN,
    TRANSLATE_RETRY,
    TRANSLATE_SECONDS_PER_ITEM,
)
from .webuntis import parse_webuntis_event, webuntis_payload

# Kennung für Benachrichtigungen (tag/group) der Companion-App
TAG = "eltern-portal"
from .portal import (
    appointment_kind,
    appointment_subject,
    clean_appointment_title,
    has_html_tag,
    PortalAuthError,
    PortalConnectionError,
    PortalFile,
    PortalItem,
    PortalResult,
    SchulPortal,
)

MAX_STORED_TEXT = 20000


def _clean_stored_appointment(a: dict[str, Any]) -> dict[str, Any]:
    """Gespeicherte Termine aus Versionen vor dem Fix für #24 nachträglich bereinigen."""
    if not has_html_tag(a.get("title")) and not has_html_tag(a.get("detail")):
        return a
    title, t_start, t_end = clean_appointment_title(a.get("title"))
    detail = clean_appointment_title(a.get("detail"))[0] if a.get("detail") else None
    out = {**a, "title": title or detail or "", "detail": detail if detail != title else None}
    if not out.get("time") and t_start:
        out["time"], out["time_end"] = t_start, t_end
    return out


def school_year(day: date) -> str:
    """Schuljahr als '2026-27' (Wechsel am 1. August)."""
    start = day.year if day.month >= 8 else day.year - 1
    return f"{start}-{(start + 1) % 100:02d}"


def _safe_name(text: str, limit: int = 80) -> str:
    text = re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", text or "").strip(" .")
    text = re.sub(r"\s+", " ", text)
    return text[:limit].rstrip(" .") or "Dokument"


def _content_key(title: str | None, body: str | None) -> str:
    """Inhalt einer Mitteilung ohne Unterschiede in Leerzeichen/Zeilenumbrüchen."""
    return re.sub(r"\s+", " ", f"{title or ''}\n{body or ''}").strip()


# Ändert sich bei einem Abruf die Version so vieler bekannter Mitteilungen auf
# einmal, liegt das am Portal bzw. am Auslesen (z. B. andere Darstellung) und
# nicht an den Lehrkräften: dann nichts als ungelesen markieren (#14).
MASS_CHANGE_MIN = 5
MASS_CHANGE_SHARE = 0.5


def _parse_time(value: str | None, default: str) -> time:
    try:
        return time.fromisoformat(value or default)
    except ValueError:
        return time.fromisoformat(default)


def _fmt_date(value: str | None) -> str:
    if not value:
        return ""
    d = date.fromisoformat(value[:10])
    return d.strftime("%d.%m.")


WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]


def _day_label(day: date, today: date) -> str:
    if day == today:
        return "Heute"
    if day == today + timedelta(days=1):
        return "Morgen"
    return f"{WEEKDAYS[day.weekday()]} {day.strftime('%d.%m.')}"


def _days_text(days: int) -> str:
    if days == 0:
        return "heute"
    if days == 1:
        return "morgen"
    if days == -1:
        return "seit gestern überfällig"
    if days < 0:
        return f"seit {-days} Tagen überfällig"
    return f"in {days} Tagen"


class SchulManager:
    """Verwaltet alle Portale, Kinder, Eingänge und Aufgaben."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self.data: dict[str, Any] = {}
        self.last_update: datetime | None = None
        self.last_errors: list[str] = []
        # während eines Abrufs gesammelte Vertretungsmeldungen je Kind (sonst None)
        self._queued_substitutions: dict[str, list[tuple[str, dict[str, Any]]]] | None = None
        # Runtime-only health, never inferred from cached data after restart.
        self.portal_status: dict[str, str] = {}
        self.webuntis_status: dict[str, str] = {}
        self.section_status: dict[str, dict[str, bool]] = {}
        self._lock = asyncio.Lock()
        self._queue_event = asyncio.Event()
        self._worker: asyncio.Task | None = None
        self._translate_batch: dict[str, Any] | None = None
        self._unsubs: list[CALLBACK_TYPE] = []

    # ------------------------------------------------------------------
    # Hilfen
    # ------------------------------------------------------------------
    def opt(self, key: str, default: Any = None) -> Any:
        return self.entry.options.get(key, default)

    @property
    def items(self) -> dict[str, dict[str, Any]]:
        return self.data["items"]

    @property
    def tasks(self) -> dict[str, dict[str, Any]]:
        return self.data["tasks"]

    @property
    def children(self) -> dict[str, dict[str, Any]]:
        return self.data["children"]

    @property
    def media_root(self) -> tuple[str, str]:
        """(media-source-Schlüssel, Pfad auf der Platte)."""
        dirs = self.hass.config.media_dirs or {}
        if "local" in dirs:
            return "local", dirs["local"]
        if dirs:
            key = next(iter(dirs))
            return key, dirs[key]
        return "local", self.hass.config.path("media")

    def file_abspath(self, rel: str) -> str:
        return os.path.join(self.media_root[1], rel)

    def media_content_id(self, rel: str) -> str:
        return f"media-source://media_source/{self.media_root[0]}/{rel}"

    def _save(self) -> None:
        self.store.async_delay_save(lambda: self.data, 2)

    @callback
    def _changed(self) -> None:
        self._save()
        async_dispatcher_send(self.hass, f"{SIGNAL_UPDATED}_{self.entry.entry_id}")

    # ------------------------------------------------------------------
    # Lebenszyklus
    # ------------------------------------------------------------------
    async def async_load(self) -> None:
        stored = await self.store.async_load() or {}
        self.data = {
            "items": stored.get("items", {}),
            "tasks": stored.get("tasks", {}),
            "events": stored.get("events", {}),
            "appointments": stored.get("appointments", {}),
            "children": stored.get("children", {}),
            "initialized": stored.get("initialized", []),
            "dashboard": stored.get("dashboard", {}),
            "timetable": stored.get("timetable", {}),
            "substitutions": stored.get("substitutions", {}),
            "webuntis": stored.get("webuntis", {}),
            "subs_seen": stored.get("subs_seen", {}),
            "substitution_notifications": stored.get("substitution_notifications", {}),
            "sicknotes": stored.get("sicknotes", {}),
            # Klassenbuch: {child: {"days": {ISO: [Einträge]}, "updated": iso}}
            "homework": stored.get("homework", {}),
            "homework_seen": stored.get("homework_seen", {}),
            "archived": stored.get("archived", {}),
            # Stundenplankürzel je Schule: {school: {"updated": iso, "list": {kürzel: name}}}
            "teachers": stored.get("teachers", {}),
            "portal_last_success": stored.get("portal_last_success", {}),
            "schedule_choices": stored.get("schedule_choices", {}),
            "lesson_change_overrides": stored.get("lesson_change_overrides", {}),
            "schedule_options": stored.get("schedule_options", {}),
            "archive_fetched": stored.get("archive_fetched", []),
            "schedule_sources": stored.get("schedule_sources", {}),
            "schedule_recovery": stored.get("schedule_recovery", {"items": {}, "tasks": {}}),
            "schedule_scans": stored.get("schedule_scans", {}),
            "schedule_event_ids": stored.get("schedule_event_ids", {}),
        }
        recovered = quarantine_archive_imports(self.data, int(self.opt(CONF_LOOKBACK_DAYS, DEFAULT_LOOKBACK_DAYS)))
        if recovered:
            LOGGER.warning("%d historische v0.15.0-Importe aus dem Postfach in die gesicherte Terminablage verschoben", recovered)
            await self.store.async_save(self.data)
        # Seed older installations from their cached imports, without notifying.
        self._remember_substitution_slots()

    async def async_start(self) -> None:
        if self.opt(CONF_WEBUNTIS_CALENDARS, {}) and self.hass.state is not CoreState.running:
            self._unsubs.append(async_at_started(self.hass, self._async_webuntis_started))
        interval = timedelta(
            minutes=max(10, int(self.opt(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)))
        )
        self._unsubs.append(
            async_track_time_interval(
                self.hass, self._scheduled_refresh, interval, name=f"{NAME} Abruf"
            )
        )
        rt = _parse_time(self.opt(CONF_REMINDER_TIME), DEFAULT_REMINDER_TIME)
        self._unsubs.append(
            async_track_time_change(
                self.hass, self._scheduled_reminders, rt.hour, rt.minute, 0
            )
        )
        if self.opt(CONF_DIGEST_ENABLED, DEFAULT_DIGEST_ENABLED):
            dt_ = _parse_time(self.opt(CONF_DIGEST_TIME), DEFAULT_DIGEST_TIME)
            self._unsubs.append(
                async_track_time_change(
                    self.hass, self._scheduled_digest, dt_.hour, dt_.minute, 0
                )
            )
        self._unsubs.append(
            self.hass.bus.async_listen(
                "mobile_app_notification_action", self._handle_mobile_action
            )
        )
        self._worker = self.entry.async_create_background_task(
            self.hass, self._analysis_worker(), f"{DOMAIN}_analyse"
        )
        if self._pending() or self._missing_translations() or self._schedule_pending():
            self._queue_event.set()

    async def async_stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        if self._worker:
            self._worker.cancel()
            with suppress(asyncio.CancelledError):
                await self._worker
            self._worker = None
        await self.store.async_save(self.data)

    # ------------------------------------------------------------------
    # Abruf
    # ------------------------------------------------------------------
    async def _scheduled_refresh(self, _now: datetime) -> None:
        try:
            await self.async_refresh()
        except HomeAssistantError as err:
            LOGGER.warning("Abruf fehlgeschlagen: %s", err)

    async def async_refresh(self, initial: bool = False) -> None:
        """Alle Portale abrufen und neue Eingänge verarbeiten."""
        async with self._lock:
            # Only already initialized schools with saved children can start offline.
            # A new school still requires successful live validation.
            cached_schools = set(self.data["initialized"]) & {
                child.get("school") for child in self.children.values()
            }
            errors: list[str] = []
            webuntis_errors: list[str] = []
            archive_scan = False
            self._remember_substitution_slots()
            # Collect substitution notifications of both sources during this refresh
            # and send one combined message per child afterwards. Both sources use
            # the same companion-app tag, so separate messages would replace each other.
            self._queued_substitutions = {}
            try:
                for portal in self.entry.data.get(CONF_PORTALS, []):
                    school = portal[CONF_SCHOOL]
                    archive_import = school not in self.data["archive_fetched"]
                    archive_scan = archive_scan or archive_import
                    try:
                        result = await self._async_fetch_portal(portal)
                    except PortalAuthError as err:
                        msg = f"{school}: Anmeldung fehlgeschlagen ({err})"
                        if initial:
                            raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="portal_auth_failed", translation_placeholders={"school": school}) from err
                        self._set_portal_status(school, "auth_failed")
                        self.entry.async_start_reauth(self.hass)
                        errors.append(msg)
                        continue
                    except PortalConnectionError as err:
                        msg = f"{school}: Portal nicht erreichbar ({err})"
                        if initial and school not in cached_schools:
                            raise ConfigEntryNotReady(translation_domain=DOMAIN, translation_key="portal_connection_failed", translation_placeholders={"school": school}) from err
                        self._set_portal_status(school, "connection_failed")
                        errors.append(msg)
                        continue
                    self._set_portal_status(school, "partial" if result.errors else "ok")
                    errors.extend(f"{school}: {e}" for e in result.errors)
                    self._store_teachers(result)
                    await self._merge(result, archive_import=archive_import)
                    if not result.errors:
                        self.data["portal_last_success"][school] = dt_util.now().isoformat()
                        if school not in self.data["archive_fetched"]:
                            self.data["archive_fetched"].append(school)
                await self._async_refresh_webuntis(webuntis_errors)
            finally:
                queued, self._queued_substitutions = self._queued_substitutions or {}, None
            for key, fresh in queued.items():
                await self._send_substitutions(key, fresh)
            self.last_errors = errors + webuntis_errors
            self.last_update = dt_util.now()
            if not errors and not archive_scan:
                # only portal errors matter here; the optional WebUntis source must
                # not block cleaning up the portal archive
                self._prune_archived()
            self._changed()
            if self._pending() or self._missing_translations() or self._schedule_pending():
                self._queue_event.set()

    @callback
    def _set_portal_status(self, school: str, status: str) -> None:
        """Log outages and recovery once per transition, without server text."""
        previous = self.portal_status.get(school)
        self.portal_status[school] = status
        if status == previous:
            return
        if status != "ok":
            LOGGER.warning("%s: Eltern-Portal unavailable or incomplete (%s)", school, status)
        elif previous is not None:
            LOGGER.info("%s: Eltern-Portal available again", school)

    def portal_available(self, child: str, section: str | None = None) -> bool:
        school = self.children.get(child, {}).get("school")
        return (
            self.portal_status.get(school) in ("ok", "partial")
            and (section is None or self.section_status.get(child, {}).get(section, False))
        )

    async def _async_fetch_portal(self, portal: dict[str, Any]) -> PortalResult:
        """Ein Portal abrufen, mit eigener Verbindung und einem Wiederholversuch.

        Jeder Abruf bekommt eine frische Sitzung mit eigenem Verbindungspool.
        Früher teilten sich beide Schulen (und ganz Home Assistant) einen Pool;
        das Portal schließt ruhende Keep-Alive-Verbindungen nach einigen
        Minuten, und die Wiederverwendung beim nächsten Abruf scheiterte dann
        mit "Server disconnected" (#8). Ein zweiter Versuch fängt kurze
        Aussetzer des Portals ab.
        """
        school = portal[CONF_SCHOOL]
        for attempt in range(1, FETCH_ATTEMPTS + 1):
            connector = aiohttp.TCPConnector(
                ssl=get_default_context(), limit_per_host=2
            )
            async with aiohttp.ClientSession(
                connector=connector,
                # kein Gesamtlimit: der erste Abruf lädt viele PDFs
                timeout=aiohttp.ClientTimeout(
                    total=None, sock_connect=30, sock_read=FETCH_TIMEOUT
                ),
            ) as session:
                api = SchulPortal(
                    session,
                    school,
                    portal["username"],
                    portal["password"],
                    int(self.opt(CONF_LOOKBACK_DAYS, DEFAULT_LOOKBACK_DAYS)),
                    full_archive=school not in self.data.get("archive_fetched", []),
                )
                api.homework_pending = {str(c["student_id"]): {h["given"] for h in self.child_homework(key)}
                                        for key, c in self.children.items() if c.get("school") == school and c.get("student_id") is not None}
                api.homework_fetch = self._homework_due(school)
                try:
                    return await api.async_fetch(
                        self._need_download, teachers=self._teachers_due(school)
                    )
                except PortalConnectionError as err:
                    if attempt >= FETCH_ATTEMPTS:
                        raise
                    LOGGER.info(
                        "%s: Portal nicht erreichbar (%s), neuer Versuch",
                        school,
                        err or type(err).__name__,
                    )
            await asyncio.sleep(FETCH_RETRY_DELAY)
        raise AssertionError("unreachable")

    # ------------------------------------------------------------------
    # Lehrkräfte: Stundenplankürzel -> Name (#9)
    # ------------------------------------------------------------------
    def _teachers_due(self, school: str) -> bool:
        """Liste neu lesen? Höchstens einmal am Tag und nur, wenn Namen gewünscht."""
        if self.opt(CONF_TEACHER_NAMES, DEFAULT_TEACHER_NAMES) == TEACHER_NAMES_ABBR:
            return False
        updated = self.data["teachers"].get(school, {}).get("updated")
        if not updated:
            return True
        try:
            return dt_util.now() - datetime.fromisoformat(updated) >= TEACHERS_MAX_AGE
        except ValueError:
            return True

    def _store_teachers(self, result: PortalResult) -> None:
        teachers = getattr(result, "teachers", None)
        if teachers is None:  # nicht abgerufen oder Fehler: alte Liste bleibt
            return
        known = self.data["teachers"].get(result.school, {}).get("list") or {}
        self.data["teachers"][result.school] = {
            "updated": dt_util.now().isoformat(),
            # leere Antwort (Seite gerade anders/leer) überschreibt keine bekannte Liste
            "list": dict(teachers) if teachers or not known else known,
        }

    def teacher_names(self, child: str | None) -> dict[str, str]:
        """Kürzel -> Name für die Schule eines Kindes."""
        school = self.children.get(child or "", {}).get("school")
        return self.data["teachers"].get(school or "", {}).get("list") or {}

    def teacher_label(self, child: str | None, value: str | None) -> str:
        """Kürzel (auch mehrere, kommagetrennt) laut Einstellung anzeigen.

        Unbekannte Kürzel bleiben unverändert stehen.
        """
        if not value:
            return value or ""
        mode = self.opt(CONF_TEACHER_NAMES, DEFAULT_TEACHER_NAMES)
        names = self.teacher_names(child)
        if mode == TEACHER_NAMES_ABBR or not names:
            return value
        parts = []
        for abbr in value.split(", "):
            name = names.get(abbr.strip())
            if not name:
                parts.append(abbr)
            elif mode == TEACHER_NAMES_NAME:
                parts.append(name)
            else:
                parts.append(f"{abbr} ({name})")
        return ", ".join(parts)

    def teacher_name(self, child: str | None, value: str | None) -> str | None:
        """Nur die Namen (für Sensor-Attribute); None, wenn keiner bekannt ist."""
        if not value:
            return None
        names = self.teacher_names(child)
        found = [names[a] for a in value.split(", ") if a in names]
        return ", ".join(found) or None

    def _need_download(self, item: PortalItem) -> bool:
        if not self.opt(CONF_AUTO_DOWNLOAD, DEFAULT_AUTO_DOWNLOAD):
            return False
        stored = self.schedule_sources().get(item.uid)
        if stored is None or not stored.get("files"):
            return True
        return stored.get("version") != item.version

    def _child_key(self, school: str, student_id: str, firstname: str) -> str:
        """Keep existing entity identities, including when names change."""
        for key, known in self.children.items():
            if known.get("school") == school and str(known.get("student_id")) == str(student_id):
                return key
        base = slugify(firstname) or slugify(str(student_id))
        if base not in self.children:
            return base
        candidate = slugify(f"{base}_{school}_{student_id}")
        key, number = candidate, 2
        while key in self.children:
            key = f"{candidate}_{number}"
            number += 1
        return key

    async def _merge(self, result: PortalResult, *, archive_import: bool = False) -> None:
        first_import = result.school not in self.data["initialized"]
        today = dt_util.now().date()
        analyze_from = today - timedelta(
            days=int(self.opt(CONF_ANALYZE_DAYS, DEFAULT_ANALYZE_DAYS))
        )
        new_count = 0
        fresh_subs: dict[str, list[tuple[str, dict[str, Any]]]] = {}
        fresh_homework: list[tuple[str, dict[str, Any]]] = []
        known = [
            (p, self.items[p.uid])
            for c in result.children
            for p in c.items
            if p.uid in self.items
        ]
        changed = [
            p
            for p, s in known
            if s.get("version") != p.version
            and _content_key(s.get("title"), s.get("body")) != _content_key(p.title, p.body)
        ]
        mass_change = len(changed) >= MASS_CHANGE_MIN and len(changed) > len(known) * MASS_CHANGE_SHARE
        if mass_change:
            LOGGER.warning(
                "%s: %d von %d bekannten Mitteilungen sehen anders aus als beim letzten Abruf. "
                "Vermutlich hat sich die Darstellung im Portal geändert; sie werden "
                "aktualisiert, aber nicht erneut als ungelesen markiert",
                result.school,
                len(changed),
                len(known),
            )
        for pchild in result.children:
            key = self._child_key(result.school, pchild.student_id, pchild.firstname)
            previous = self.section_status.get(key, {})
            current = {
                "lesson": bool(pchild.timetable),
                "substitution": pchild.substitutions is not None and bool(pchild.substitutions.get("available")),
                "sicknote": pchild.sicknotes is not None and (bool(pchild.sicknotes) or not self.data["sicknotes"].get(key)),
                "homework": pchild.homework is not None,
            }
            if pchild.homework_skipped:
                current.pop("homework")
            for section, available in current.items():
                if previous.get(section) is False and available:
                    LOGGER.info("%s: %s available again", result.school, section)
                elif previous.get(section) is True and not available:
                    LOGGER.warning("%s: %s unavailable", result.school, section)
            self.section_status[key] = current
            self.children[key] = {
                "name": pchild.firstname,
                "fullname": pchild.fullname,
                "classname": pchild.classname,
                "school": result.school,
                "school_name": result.school_name,
                "student_id": pchild.student_id,
                "portal_url": result.base_url,
            }
            self.data["appointments"][key] = [
                {
                    "uid": a["uid"],
                    "title": a["title"],
                    "detail": a.get("detail"),
                    "kind": a.get("kind"),
                    "start": a["start"].isoformat() if a["start"] else None,
                    "end": a["end"].isoformat() if a["end"] else None,
                    "time": a.get("time"),
                    "time_end": a.get("time_end"),
                }
                for a in pchild.appointments
            ]
            if pchild.timetable is not None and (
                pchild.timetable or not self.data["timetable"].get(key, {}).get("lessons")
            ):
                # leere Antwort (z. B. Seite gerade nicht erreichbar) überschreibt nichts
                self.data["timetable"][key] = {
                    **self.data["timetable"].get(key, {}),
                    "lessons": pchild.timetable,
                    "updated": dt_util.now().isoformat(),
                }
            if pchild.course_registrations is not None:
                plan = self.data["timetable"].setdefault(key, {})
                plan["course_registrations"] = pchild.course_registrations
                plan["registrations_year"] = school_year(today)
            if pchild.sicknotes is not None and (
                pchild.sicknotes or not self.data["sicknotes"].get(key)
            ):
                # leere Antwort überschreibt keine bekannten Krankmeldungen
                self.data["sicknotes"][key] = sorted(
                    pchild.sicknotes, key=lambda n: (n["start"], n["end"])
                )
            if pchild.homework is not None:
                fresh_homework += [(key, h) for h in self._merge_homework(key, pchild.homework)]
            if pchild.substitutions is not None and (
                pchild.substitutions.get("available")
                or key not in self.data["substitutions"]
            ):
                if fresh := self._merge_substitutions(key, pchild.substitutions):
                    fresh_subs[key] = fresh
            for pitem in pchild.items:
                old_archive_item = archive_import and pitem.sent and pitem.sent.date() < today - timedelta(days=int(self.opt(CONF_LOOKBACK_DAYS, DEFAULT_LOOKBACK_DAYS)))
                if (archive_import and (not first_import or old_archive_item)) or pitem.uid in self.data.get("schedule_sources", {}):
                    # An archive scan may only extend the timetable source cache.
                    # Existing inbox records, tasks and read state are untouched.
                    if pitem.uid not in self.items:
                        archive_sources = self.data.setdefault("schedule_sources", {})
                        source = archive_sources.get(pitem.uid)
                        if source is None:
                            source = self._new_item(key, result, pitem)
                            source.update(read=True, notify=False, schedule_only=True, analysis={"status": "archiv"})
                            archive_sources[pitem.uid] = source
                        elif source.get("version") != pitem.version:
                            source.update(title=pitem.title, body=pitem.body, version=pitem.version)
                        await self._store_files(source, pitem.files)
                    continue
                stored = self.items.get(pitem.uid)
                if stored is None:
                    if pitem.kind == KIND_POLL:
                        end = pitem.meta.get("ende")
                        recent = bool(end) and date.fromisoformat(end) >= today
                    else:
                        recent = (
                            pitem.sent is None
                            or pitem.sent.date() >= analyze_from
                            or (
                                pitem.kind == KIND_LETTER
                                and not pitem.meta.get("empfang_bestaetigt", True)
                            )
                        )
                    stored = self._new_item(key, result, pitem)
                    if first_import and not recent:
                        stored["read"] = True
                        stored["analysis"] = {"status": "archiv"}
                    else:
                        stored["notify"] = not first_import
                        new_count += 1
                    self.items[pitem.uid] = stored
                    await self._store_files(stored, pitem.files)
                elif pitem.kind == KIND_BLACKBOARD and (
                    (not stored.get("body") and pitem.body)
                    or (not stored.get("files") and pitem.files)
                ):
                    # Nach #30 fehlende Inhalte ergänzen und neu auswerten, ohne
                    # gelesene Aushänge erneut als neue Mitteilung zu melden.
                    stored.update(body=pitem.body or stored.get("body", ""), version=pitem.version, meta=pitem.meta)
                    await self._store_files(stored, pitem.files)
                    stored["analysis"] = {"status": "pending"}
                    stored["notify"] = False
                elif stored.get("version") != pitem.version and (
                    mass_change
                    or _content_key(stored.get("title"), stored.get("body"))
                    == _content_key(pitem.title, pitem.body)
                ):
                    # Nur Darstellung/Zeitstempel anders oder viele auf einmal (#14):
                    # Stand übernehmen, Gelesen/Status und Auswertung bleiben.
                    LOGGER.debug("%s: neue Version ohne inhaltliche Änderung", pitem.uid)
                    stored.update(
                        title=pitem.title,
                        body=pitem.body,
                        sent=pitem.sent.isoformat() if pitem.sent else stored.get("sent"),
                        version=pitem.version,
                        meta=pitem.meta,
                    )
                    if pitem.files and not stored.get("files"):
                        await self._store_files(stored, pitem.files)
                elif stored.get("version") != pitem.version:
                    LOGGER.info(
                        "%s: Mitteilung „%s“ wurde im Portal geändert, wird neu ausgewertet",
                        pitem.uid,
                        pitem.title,
                    )
                    stored.update(
                        title=pitem.title,
                        body=pitem.body,
                        sent=pitem.sent.isoformat() if pitem.sent else stored.get("sent"),
                        version=pitem.version,
                        meta=pitem.meta,
                        read=False,
                        notify=not first_import,
                        updated=dt_util.now().isoformat(),
                    )
                    stored["analysis"] = {"status": "pending"}
                    await self._store_files(stored, pitem.files)
                else:
                    stored["meta"] = pitem.meta
                    if pitem.files and not stored.get("files"):
                        await self._store_files(stored, pitem.files)
                self._sync_portal_tasks(stored, today)
        for key, fresh in fresh_subs.items():
            await self._notify_substitutions(key, fresh)
        for key, homework in fresh_homework:
            self.hass.bus.async_fire(EVENT_NEW_HOMEWORK, {"child": key, **homework})
        if first_import:
            self.data["initialized"].append(result.school)
            if new_count:
                await self._notify(
                    f"{NAME}: {result.school_name}",
                    f"Eingerichtet. {new_count} aktuelle Mitteilungen werden ausgewertet, "
                    "ältere liegen im Archiv.",
                    {"tag": f"{TAG}-init-{result.school}"},
                )

    def _new_item(self, child: str, result: PortalResult, p: PortalItem) -> dict[str, Any]:
        return {
            "uid": p.uid,
            "child": child,
            "classname": self.children.get(child, {}).get("classname") if p.sent and school_year(p.sent.date()) == school_year(dt_util.now().date()) else None,
            "school": result.school,
            "school_name": result.school_name,
            "kind": p.kind,
            "title": p.title,
            "body": p.body,
            "sender": p.sender,
            "sent": p.sent.isoformat() if p.sent else None,
            "url": p.url,
            "version": p.version,
            "meta": p.meta,
            "files": [],
            "text": "",
            "read": False,
            "notify": False,
            "analysis": {"status": "pending"},
            "created": dt_util.now().isoformat(),
        }

    # ------------------------------------------------------------------
    # Ablage
    # ------------------------------------------------------------------
    async def _store_files(self, item: dict[str, Any], files: list[PortalFile]) -> None:
        if not files:
            return
        child = self.children.get(item["child"], {}).get("name", item["child"])
        sent = date.fromisoformat(item["sent"][:10]) if item.get("sent") else dt_util.now().date()
        rel_dir = os.path.join(MEDIA_SUBDIR, _safe_name(child), school_year(sent))
        base = f"{sent.isoformat()} {KIND_LABELS.get(item['kind'], '')} - {_safe_name(item['title'], 60)}"
        known = {f["name"] for f in item.get("files", [])}

        def _write() -> tuple[list[dict[str, Any]], str]:
            abs_dir = self.file_abspath(rel_dir)
            os.makedirs(abs_dir, exist_ok=True)
            saved: list[dict[str, Any]] = []
            texts: list[str] = []
            for f in files:
                if f.name in known:
                    continue
                stem, ext = os.path.splitext(f.name)
                if not ext and f.content_type == "application/pdf":
                    ext = ".pdf"
                name = base if len(files) == 1 else f"{base} - {_safe_name(stem, 40)}"
                fname = f"{name}{ext.lower()}"
                n = 2
                while os.path.exists(os.path.join(abs_dir, fname)):
                    fname = f"{name} ({n}){ext.lower()}"
                    n += 1
                with open(os.path.join(abs_dir, fname), "wb") as fh:
                    fh.write(f.content)
                saved.append(
                    {
                        "name": f.name,
                        "path": os.path.join(rel_dir, fname),
                        "content_type": f.content_type,
                        "size": len(f.content),
                    }
                )
                text = _document_text(os.path.join(abs_dir, fname), f.content_type)
                saved[-1]["text_extracted"] = bool(text)
                texts.append(text)
            return saved, "\n\n".join(t for t in texts if t)

        saved, text = await self.hass.async_add_executor_job(_write)
        item.setdefault("files", []).extend(saved)
        if text:
            item["text"] = ((item.get("text") or "") + "\n\n" + text).strip()[:MAX_STORED_TEXT]

    # ------------------------------------------------------------------
    # Aufgaben, die direkt aus dem Portal folgen (ohne KI)
    # ------------------------------------------------------------------
    def _sync_portal_tasks(self, item: dict[str, Any], today: date) -> None:
        meta = item.get("meta") or {}
        if item["kind"] == KIND_POLL:
            tid = f"{item['uid']}-umfrage"
            voted = bool(meta.get("abgestimmt"))
            end = meta.get("ende")
            if not voted and end and date.fromisoformat(end) >= today:
                self._ensure_task(
                    tid,
                    item,
                    title=f"Umfrage beantworten: {item['title']}",
                    type_="rueckmeldung",
                    due=end,
                    source="portal",
                )
            elif voted and tid in self.tasks:
                self._set_done(tid, True)
        elif item["kind"] == KIND_LETTER:
            tid = f"{item['uid']}-empfang"
            confirmed = meta.get("empfang_bestaetigt", True)
            if not confirmed and not item.get("files"):
                self._ensure_task(
                    tid,
                    item,
                    title=f"Elternbrief lesen und Empfang im Portal bestätigen: {item['title']}",
                    type_="lesen",
                    due=None,
                    source="portal",
                )
            elif confirmed and tid in self.tasks:
                self._set_done(tid, True)

    def _ensure_task(
        self,
        tid: str,
        item: dict[str, Any] | None,
        *,
        title: str,
        type_: str,
        due: str | None,
        source: str,
        amount: float | None = None,
        details: str | None = None,
        payee: str | None = None,
        iban: str | None = None,
        reference: str | None = None,
    ) -> dict[str, Any]:
        task = self.tasks.get(tid)
        if task is None:
            task = self.tasks[tid] = {
                "id": tid,
                "child": item["child"] if item else None,
                "item_uid": item["uid"] if item else None,
                "status": STATUS_OPEN,
                "created": dt_util.now().isoformat(),
                "completed": None,
                "reminded": [],
                "snoozed_until": None,
            }
        task.update(
            title=title,
            type=type_,
            due=due,
            amount=amount,
            details=details,
            payee=payee,
            iban=iban,
            reference=reference,
            source=source,
        )
        return task

    def _set_done(self, tid: str, done: bool) -> None:
        task = self.tasks[tid]
        if done and task["status"] != STATUS_DONE:
            task["status"] = STATUS_DONE
            task["completed"] = dt_util.now().isoformat()
        elif not done and task["status"] == STATUS_DONE:
            task["status"] = STATUS_OPEN
            task["completed"] = None

    def _set_status(self, tid: str, status: str) -> None:
        if status not in (STATUS_OPEN, STATUS_PROGRESS, STATUS_DONE):
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="invalid_status")
        if status == STATUS_DONE:
            self._set_done(tid, True)
            return
        task = self.tasks[tid]
        task["status"] = STATUS_PROGRESS if status == STATUS_PROGRESS else STATUS_OPEN
        task["completed"] = None

    # ------------------------------------------------------------------
    # KI-Auswertung (Warteschlange)
    # ------------------------------------------------------------------
    def _pending(self) -> list[dict[str, Any]]:
        return sorted(
            (i for i in self.items.values() if i.get("analysis", {}).get("status") == "pending"),
            key=lambda i: i.get("sent") or "",
        )

    def _missing_translations(self) -> list[dict[str, Any]]:
        """Ausgewertete Mitteilungen, denen eine der gewählten Sprachen fehlt.

        Fehlgeschlagene Übersetzungen werden nach ``TRANSLATE_RETRY`` erneut versucht,
        höchstens ``TRANSLATE_MAX_TRIES``-mal; eine geänderte Sprachauswahl beginnt von vorn.
        """
        if not self.opt(CONF_AI_ENTITY):
            return []
        langs = self.summary_languages
        now = dt_util.now()
        out = []
        for item in self.items.values():
            a = item.get("analysis", {})
            if a.get("status") != "fertig" or not a.get("summary"):
                continue
            have = set(a.get("summaries") or {}) or {"de"}
            if all(lang in have for lang in langs):
                continue
            failed = a.get("translate_failed")
            if failed and failed.get("langs") == langs:
                if failed.get("count", 0) >= TRANSLATE_MAX_TRIES:
                    continue
                at = dt_util.parse_datetime(failed.get("at") or "")
                if at and now - at < TRANSLATE_RETRY:
                    continue
            out.append(item)
        return sorted(out, key=lambda i: i.get("sent") or "", reverse=True)

    async def _translate(self, item: dict[str, Any]) -> bool:
        """Fehlende Sprachen der Zusammenfassung ergänzen – ohne Aufgaben neu zu erzeugen."""
        a = item["analysis"]
        a.pop("translate_tried", None)  # Feld aus 0.8.1 (kein erneuter Versuch) ablösen
        summaries = dict(a.get("summaries") or {})
        if not summaries:
            # vor 0.8.0 ausgewertet: Zusammenfassung ist deutsch
            summaries = {"de": a["summary"]}
        source = next(iter(summaries))
        langs = self.summary_languages
        missing = [lang for lang in langs if lang not in summaries]
        try:
            summaries.update(
                await async_translate_summary(
                    self.hass, self.opt(CONF_AI_ENTITY), summaries[source], source, missing
                )
            )
        except AnalyzeError as err:
            LOGGER.debug("Übersetzung von %s fehlgeschlagen: %s", item["uid"], err)
        a["summaries"] = summaries
        if all(lang in summaries for lang in langs):
            a.pop("translate_failed", None)
            return True
        prev = a.get("translate_failed") or {}
        count = prev.get("count", 0) + 1 if prev.get("langs") == langs else 1
        a["translate_failed"] = {"langs": langs, "count": count, "at": dt_util.now().isoformat()}
        return False

    @property
    def translation_progress(self) -> dict[str, Any] | None:
        """Fortschritt der laufenden Übersetzung (für Karte und Sensor) oder None."""
        batch = self._translate_batch
        if not batch:
            return None
        return {
            "done": batch["done"] + batch["failed"],
            "total": batch["total"],
            "languages": [LANGUAGE_NAMES[lang] for lang in batch["new_langs"]],
        }

    def _translation_notice(self, text: str) -> None:
        persistent_notification.async_create(
            self.hass, text, title=NAME, notification_id=f"{DOMAIN}_uebersetzung"
        )

    async def _translate_missing(self) -> None:
        todo = self._missing_translations()
        if not todo:
            return
        langs = self.summary_languages
        new_langs = sorted(
            {
                lang
                for i in todo
                for lang in langs
                if lang not in (i["analysis"].get("summaries") or {"de": ""})
            },
            key=langs.index,
        )
        self._translate_batch = {"total": len(todo), "done": 0, "failed": 0, "new_langs": new_langs}
        names = ", ".join(LANGUAGE_NAMES[lang] for lang in new_langs)
        notify = len(todo) >= TRANSLATE_NOTIFY_MIN
        if notify:
            minutes = max(1, round(len(todo) * TRANSLATE_SECONDS_PER_ITEM / 60))
            self._translation_notice(
                f"Die KI-Zusammenfassungen von {len(todo)} Mitteilungen werden ins {names} "
                f"übersetzt (ca. {minutes} Min.). Aufgaben bleiben dabei unverändert."
            )
        self._changed()
        try:
            for item in todo:
                if self._pending():
                    break  # neue Mitteilungen haben Vorrang
                try:
                    ok = await self._translate(item)
                except Exception:  # noqa: BLE001
                    LOGGER.exception("Übersetzung von %s fehlgeschlagen", item["uid"])
                    ok = False
                self._translate_batch["done" if ok else "failed"] += 1
                self._changed()
                await asyncio.sleep(1)
        finally:
            batch, self._translate_batch = self._translate_batch, None
            self._changed()
        if notify:
            text = f"Fertig: {batch['done']} Zusammenfassungen ins {names} übersetzt."
            if batch["failed"]:
                text += f" {batch['failed']} fehlgeschlagen – neuer Versuch in einigen Stunden."
            left = batch["total"] - batch["done"] - batch["failed"]
            if left > 0:
                text = f"Übersetzung unterbrochen (neue Mitteilungen gehen vor), {left} folgen gleich."
            self._translation_notice(text)

    async def _analysis_worker(self) -> None:
        while True:
            await self._queue_event.wait()
            self._queue_event.clear()
            await self._work_queue()
            await self._schedule_backfill()
            # danach fehlende Sprachen der Zusammenfassung nachtragen (neue Mitteilungen haben Vorrang)
            await self._translate_missing()
            await self._work_queue()
            if self._missing_translations():
                self._queue_event.set()

    async def _work_queue(self) -> None:
        while pending := self._pending():
            item = pending[0]
            try:
                await self._analyze(item)
            except Exception as err:  # noqa: BLE001
                LOGGER.exception("Auswertung von %s fehlgeschlagen", item["uid"])
                item["analysis"] = {"status": "fehler", "error": str(err)}
            if item.get("analysis", {}).get("status") == "pending":
                continue  # Content changed during the request; process its new version first.
            self._changed()
            if item.pop("notify", False):
                # Ein Fehler bei Push/Event/Ansage darf den Auswerte-Worker nicht beenden
                try:
                    await self._notify_item(item)
                except Exception:  # noqa: BLE001
                    LOGGER.exception("Benachrichtigung für %s fehlgeschlagen", item["uid"])
            await asyncio.sleep(0)

    def _context(self, item: dict[str, Any]) -> dict[str, Any]:
        child = self.children.get(item["child"], {})
        body = item.get("body") or ""
        if item.get("text"):
            body = f"{body}\n\n--- Inhalt der angehängten Datei(en) ---\n{item['text']}"
        sent = item.get("sent")
        return {
            "child": child.get("name"),
            "classname": self._item_classname(item),
            "school": item.get("school_name"),
            "kind": KIND_LABELS.get(item["kind"], item["kind"]),
            "sender": item.get("sender"),
            "sent": sent[:16].replace("T", " ") if sent else None,
            "sent_date": date.fromisoformat(sent[:10]) if sent else None,
            "title": item.get("title"),
            "body": body.strip(),
        }

    def _item_classname(self, item: dict[str, Any]) -> str:
        if item.get("classname"):
            return item["classname"]
        sent = dt_util.parse_datetime(item.get("sent") or "")
        if sent and school_year(sent.date()) != school_year(dt_util.now().date()):
            return ""
        return self.children.get(item.get("child"), {}).get("classname") or ""

    async def _analyze(self, item: dict[str, Any]) -> None:
        content = self._schedule_content(item)
        ctx = await self._schedule_context(item)
        ai_entity = self.opt(CONF_AI_ENTITY)
        method = "regeln"
        error = None
        result = None
        if ai_entity:
            attachments = self._schedule_attachments(item, ctx)
            try:
                result = await async_analyze_ai(
                    self.hass, ai_entity, ctx, attachments, self.summary_languages
                )
                method = "ki"
            except AnalyzeError as err:
                error = str(err)
                LOGGER.warning("KI-Auswertung fehlgeschlagen, nutze Regeln: %s", err)
        if result is None:
            result = analyze_rules(ctx)
        if ai_entity and method == "ki" and len(ctx.get("body") or "") > 14000:
            result["events"] = await async_extract_schedule(self.hass, ai_entity, ctx, attachments, self.summary_languages)
        if self.items.get(item["uid"]) is not item or content != self._schedule_content(item):
            return
        if ctx.get("document_text") and not item.get("text"):
            item["text"] = ctx["document_text"][:MAX_STORED_TEXT]
            content = self._schedule_content(item)
        warnings = list(dict.fromkeys([*(result.get("warnings") or []), *(ctx.get("attachment_warnings") or [])]))
        if warnings:
            error = " ".join(filter(None, [error, *warnings]))
            LOGGER.warning("KI-Auswertung unvollständig: %s", error)
        self._apply_analysis(item, result, method)
        item["analysis"] = {
            "status": "fertig",
            "method": method,
            "summary": result["summary"],
            "summaries": result.get("summaries") or {},
            "category": result["category"],
            "urgency": result["urgency"],
            "error": error,
            "warnings": warnings,
            "at": dt_util.now().isoformat(),
        }
        self.data.setdefault("schedule_scans", {})[item["uid"]] = {"version": SCHEDULE_VERSION, "content": content,
                                 "status": "done", "method": method, "error": error}

    def _schedule_content(self, item: dict[str, Any]) -> str:
        return identity(item.get("version"), item.get("body"), item.get("text"), item.get("files"))

    def schedule_sources(self) -> dict[str, dict[str, Any]]:
        return {**self.data.get("schedule_sources", {}), **self.items}

    def _schedule_scan(self, item: dict[str, Any]) -> dict[str, Any]:
        return self.data.get("schedule_scans", {}).get(item["uid"], item.get("schedule_scan", {}))

    def _schedule_attachments(self, item: dict[str, Any], ctx: dict[str, Any] | None = None) -> list[dict[str, str]] | None:
        extracted = (ctx or {}).get("extracted_attachment_paths", [])
        attachments = []
        for file in item.get("files", []):
            mime = _attachment_type(file["path"], file.get("content_type"))
            if mime not in AI_ATTACHMENT_TYPES:
                continue
            if mime == "application/pdf" and (file["path"] in extracted or (ctx is None and file.get("text_extracted"))):
                continue
            attachments.append({"media_content_id": self.media_content_id(file["path"]),
                                "media_content_type": mime})
        return attachments or None

    async def _schedule_context(self, item: dict[str, Any]) -> dict[str, Any]:
        ctx = self._context(item)
        documents = [f for f in item.get("files", [])
                     if _attachment_type(f["path"], f.get("content_type")) in {"application/pdf", DOCX_MIME}]
        if documents:
            texts = await self.hass.async_add_executor_job(
                lambda: [_document_text(self.file_abspath(f["path"]), f.get("content_type"), max_pages=None)
                         for f in documents])
            ctx["extracted_attachment_paths"] = [f["path"] for f, text in zip(documents, texts) if text]
            if any(texts):
                ctx["document_text"] = "\n\n".join(text for text in texts if text)
                ctx["body"] = (item.get("body") or "") + "\n\n" + ctx["document_text"]
        skipped = [f for f in item.get("files", [])
                   if f["path"] not in ctx.get("extracted_attachment_paths", [])
                   and _attachment_type(f["path"], f.get("content_type")) not in
                   AI_ATTACHMENT_TYPES]
        if skipped:
            ctx["attachment_warnings"] = [f"{len(skipped)} Datei-Anhang/Anhänge ohne auslesbaren Text wurden nicht an die KI übergeben."]
        return ctx

    def _schedule_needs_scan(self, item: dict[str, Any]) -> bool:
        scan = self._schedule_scan(item)
        # Older versions recorded AI failures as failed rule scans without saving proposals.
        legacy_ai_failure = scan.get("status") == "failed" and scan.get("method") == "regeln"
        return (legacy_ai_failure or scan.get("version") != SCHEDULE_VERSION
                or scan.get("content") != self._schedule_content(item))

    def _schedule_pending(self) -> list[dict[str, Any]]:
        return [item for item in self.schedule_sources().values() if self._schedule_needs_scan(item)]

    @property
    def schedule_progress(self) -> dict[str, int]:
        sources = self.schedule_sources()
        scans = [self._schedule_scan(item) for item in sources.values() if not self._schedule_needs_scan(item)]
        return {"total": len(sources), "pending": len(sources) - len(scans),
                "failed": sum(s.get("status") == "failed" for s in scans),
                "fallback": sum(s.get("status") == "fallback" for s in scans),
                "unreadable": sum(bool(i.get("files") and not i.get("text")) for i in sources.values())}

    async def _schedule_backfill(self) -> None:
        """Resume the entire archive, without generating old tasks or notifications."""
        for item in self._schedule_pending():
            if self._pending():
                await self._work_queue()
            if not self._schedule_needs_scan(item):
                continue
            uid = item["uid"]
            content = self._schedule_content(item)
            try:
                ctx = await self._schedule_context(item)
                method, error, status = "regeln", None, "done"
                if ai := self.opt(CONF_AI_ENTITY):
                    method = "ki"
                    try:
                        events = await async_extract_schedule(
                            self.hass, ai, ctx, self._schedule_attachments(item, ctx), self.summary_languages
                        )
                    except AnalyzeError as err:
                        error = str(err)
                        status = "failed"
                        events = rule_events(ctx)
                else:
                    events = rule_events(ctx)
                # A refresh may have replaced the message while the AI was running.
                if self.schedule_sources().get(uid) is not item or content != self._schedule_content(item):
                    continue
                if ctx.get("document_text") and not item.get("text"):
                    item["text"] = ctx["document_text"][:MAX_STORED_TEXT]
                    content = self._schedule_content(item)
                if status == "done":
                    self._replace_events(item, events, method)
                elif events:
                    existing = [ev for ev in self.data["events"].values() if ev.get("item_uid") == uid]
                    # A rules-only result may omit cancellations or confirmed dates from an earlier scan.
                    if not existing:
                        self._replace_events(item, events, "regeln")
                    if not existing or all(ev.get("method") == "regeln" for ev in existing):
                        method, status = "regeln", "fallback"
                self.data.setdefault("schedule_scans", {})[uid] = {
                    "version": SCHEDULE_VERSION, "content": content,
                    "status": status, "method": method, "error": error,
                    "warnings": ctx.get("attachment_warnings") or [],
                }
            except Exception as err:  # noqa: BLE001
                if self.schedule_sources().get(uid) is not item or content != self._schedule_content(item):
                    continue
                LOGGER.exception("Archiv-Termine aus %s konnten nicht gelesen werden", uid)
                self.data.setdefault("schedule_scans", {})[uid] = {
                    "version": SCHEDULE_VERSION, "content": content,
                    "status": "failed", "error": str(err),
                }
            self._changed()
            await asyncio.sleep(0)

    def rescan_schedule(self) -> None:
        self.data["archive_fetched"] = []
        for item in self.schedule_sources().values():
            self.data.setdefault("schedule_scans", {})[item["uid"]] = {}
        self._queue_event.set()
        self._changed()

    def _apply_analysis(self, item: dict[str, Any], result: dict[str, Any], method: str) -> None:
        uid = item["uid"]
        keep: set[str] = set()
        for t in result["tasks"]:
            tid = f"{uid}-{hashlib.sha1(t['title'].lower().encode()).hexdigest()[:8]}"
            keep.add(tid)
            existing = self.tasks.get(tid)
            if existing and existing["status"] == STATUS_DONE:
                continue
            self._ensure_task(
                tid,
                item,
                title=t["title"],
                type_=t["type"],
                due=t["due"],
                source=method,
                amount=t["amount"],
                details=t["details"],
                payee=t["payee"],
                iban=t["iban"],
                reference=t["reference"],
            )
        for tid, task in list(self.tasks.items()):
            if (
                task.get("item_uid") == uid
                and task.get("source") in ("ki", "regeln")
                and task["status"] == STATUS_OPEN
                and tid not in keep
            ):
                del self.tasks[tid]
        self._replace_events(item, result["events"], method)

    def _replace_events(self, item: dict[str, Any], extracted: list[dict[str, Any]], method: str) -> None:
        uid = item["uid"]
        events = self.data["events"]
        old = {identity(ev.get("title"), ev.get("date"), ev.get("time")): ev["uid"]
               for ev in events.values() if ev.get("item_uid") == uid}
        stable_ids = dict(self.data.get("schedule_event_ids", {}).get(uid, item.get("schedule_event_ids")) or {})
        stable_ids.update({ev["stable"]: ev["uid"] for ev in events.values()
                           if ev.get("item_uid") == uid and ev.get("stable")})
        extracted = list({identity(ev.get("title"), ev.get("date"), ev.get("time"), ev.get("end"),
                                   ev.get("weekday"), ev.get("repeat_until")): ev for ev in extracted}.values())
        replacements = {}
        titles = [str(ev["title"]).casefold() for ev in extracted]
        for ev in extracted:
            # Title identity survives reordering, date corrections and cancellation.
            title = str(ev["title"]).casefold()
            if not self._item_classname(item) and ev.get("status") in ("confirmed", "cancelled"):
                ev = {**ev, "status": "proposed"}
            stable = identity(uid, title, ev.get("date") if titles.count(title) > 1 else "")
            eid = stable_ids.get(stable) or old.get(identity(ev.get("title"), ev.get("date"), ev.get("time")), f"{uid}-termin-{stable}")
            stable_ids[stable] = eid
            replacements[eid] = {**ev, "uid": eid, "stable": stable, "item_uid": uid, "child": item["child"], "method": method}
        for eid in [e for e, ev in events.items() if ev.get("item_uid") == uid]:
            del events[eid]
        events.update(replacements)
        self.data.setdefault("schedule_event_ids", {})[uid] = stable_ids

    # ------------------------------------------------------------------
    # Öffentliche Aktionen
    # ------------------------------------------------------------------
    async def async_reanalyze(self, uid: str) -> None:
        if uid not in self.items:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="unknown_item")
        self.items[uid]["analysis"] = {"status": "pending"}
        self._changed()
        self._queue_event.set()

    def validate_child(self, child: str | None) -> None:
        if child is not None and child not in self.children:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="unknown_child")

    def mark_read(self, uid: str | None = None, child: str | None = None, read: bool = True) -> int:
        self.validate_child(child)
        if uid is not None and uid not in self.items:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="unknown_item")
        count = 0
        for item in self.items.values():
            if uid and item["uid"] != uid:
                continue
            if child and item["child"] != child:
                continue
            if item.get("read") != read:
                item["read"] = read
                count += 1
        self._changed()
        return count

    @property
    def summary_languages(self) -> list[str]:
        return summary_languages(self.opt(CONF_SUMMARY_LANGUAGES))

    def set_item_status(
        self, uid: str | None, status: str, child: str | None = None
    ) -> int:
        """Status einer Mitteilung: offen, in Arbeit oder erledigt (erledigt = gelesen).

        Ohne ``uid`` gilt der Status für alle Mitteilungen (eines Kindes), die ihn
        noch nicht haben. Gibt die Zahl der geänderten Mitteilungen zurück.
        """
        self.validate_child(child)
        if status not in (STATUS_OPEN, STATUS_PROGRESS, STATUS_DONE):
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="invalid_status")
        if uid is not None:
            item = self.items.get(uid)
            if item is None:
                raise ServiceValidationError(translation_domain=DOMAIN, translation_key="unknown_item")
            targets = [item]
        else:
            targets = [
                i
                for i in self.items.values()
                if (not child or i["child"] == child)
                and (i.get("status") or STATUS_OPEN) != status
            ]
        now = dt_util.now().isoformat()
        for item in targets:
            item["status"] = status
            if status == STATUS_DONE:
                item["read"] = True
                item["done_at"] = now
            else:
                item.pop("done_at", None)
        self._changed()
        return len(targets)

    def complete_task(self, tid: str, done: bool = True) -> None:
        if tid not in self.tasks:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="unknown_task")
        self._set_done(tid, done)
        self._changed()

    def add_task(
        self,
        child: str,
        title: str,
        due: str | None = None,
        amount: float | None = None,
        details: str | None = None,
        type_: str = "aufgabe",
    ) -> dict[str, Any]:
        if child not in self.children:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="unknown_child")
        tid = f"manuell-{dt_util.now().strftime('%Y%m%d%H%M%S%f')}"
        task = self._ensure_task(
            tid,
            None,
            title=title,
            type_="zahlung" if amount else type_,
            due=due,
            source=KIND_MANUAL,
            amount=amount,
            details=details,
        )
        task["child"] = child
        self._changed()
        return task

    def update_task(self, tid: str, **changes: Any) -> None:
        task = self.tasks.get(tid)
        if task is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="unknown_task")
        if "status" in changes:
            status = changes.pop("status")
            # „offen“ aus der To-do-Liste soll „in Arbeit“ nicht zurücksetzen
            if not (status == STATUS_OPEN and task["status"] == STATUS_PROGRESS):
                self._set_status(tid, status)
        if "due" in changes and changes["due"] != task.get("due"):
            task["reminded"] = []
            task["snoozed_until"] = None
        if "comment" in changes:
            task["comment"] = (changes.pop("comment") or "").strip() or None
            task["comment_at"] = dt_util.now().isoformat()
        task.update({k: v for k, v in changes.items() if k in ("title", "due", "details")})
        self._changed()

    def delete_tasks(self, tids: list[str]) -> None:
        if any(tid not in self.tasks for tid in tids):
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="unknown_task")
        for tid in dict.fromkeys(tids):
            self.tasks.pop(tid)
        self._changed()

    # ------------------------------------------------------------------
    # Auswertung für Sensoren / Dashboard
    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # Archiv für Termine & Fristen
    # ------------------------------------------------------------------
    def archived_events(self, child: str) -> dict[str, str]:
        """Archivierte Termine eines Kindes: uid -> Zeitpunkt der Archivierung."""
        return self.data["archived"].get(child, {})

    def set_event_archived(self, child: str, uid: str, archived: bool = True) -> None:
        """Einen Termin bzw. eine Frist ins Archiv schieben oder zurückholen."""
        if child not in self.children:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="unknown_child")
        if self.find_event(child, uid) is None and uid not in self.archived_events(child):
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="unknown_event")
        store = self.data["archived"].setdefault(child, {})
        if archived:
            store[uid] = dt_util.now().isoformat()
        else:
            store.pop(uid, None)
        if not store:
            self.data["archived"].pop(child, None)
        self._changed()

    def _prune_archived(self) -> None:
        """Archiv-Einträge entfernen, deren Termin es nicht mehr gibt."""
        for child in list(self.data["archived"]):
            if child not in self.children:
                self.data["archived"].pop(child)
                continue
            current = {e["uid"] for e in self.child_events(child)}
            store = self.data["archived"][child]
            for uid in [u for u in store if u not in current]:
                store.pop(uid)
            if not store:
                self.data["archived"].pop(child)

    def child_tasks(self, child: str, include_done: bool = False) -> list[dict[str, Any]]:
        tasks = [
            t
            for t in self.tasks.values()
            if t.get("child") == child and (include_done or t["status"] != STATUS_DONE)
        ]
        return sorted(tasks, key=lambda t: (t["status"] == STATUS_DONE, t.get("due") or "9999", t["created"]))

    def child_items(self, child: str) -> list[dict[str, Any]]:
        items = [i for i in self.items.values() if i["child"] == child]
        return sorted(items, key=lambda i: i.get("sent") or i.get("created") or "", reverse=True)

    def child_summary(self, child: str) -> dict[str, Any]:
        today = dt_util.now().date()
        open_tasks = self.child_tasks(child)
        overdue, soon, week = [], [], []
        for t in open_tasks:
            if not t.get("due"):
                continue
            days = (date.fromisoformat(t["due"]) - today).days
            if days < 0:
                overdue.append(t)
            elif days <= 1:
                soon.append(t)
            elif days <= 7:
                week.append(t)
        unread = [i for i in self.child_items(child) if not i.get("read")]
        urgent_unread = [
            i for i in unread if i.get("analysis", {}).get("urgency") == "hoch"
        ]
        payments = [t for t in open_tasks if t.get("type") == "zahlung"]
        if overdue or soon or urgent_unread:
            ampel = AMPEL_RED
        elif week or unread or open_tasks:
            ampel = AMPEL_YELLOW
        else:
            ampel = AMPEL_GREEN
        dated = [t for t in open_tasks if t.get("due")]
        return {
            "ampel": ampel,
            "open_tasks": open_tasks,
            "overdue": overdue,
            "due_soon": soon,
            "due_week": week,
            "unread": unread,
            "payments": payments,
            "payments_total": round(sum(t.get("amount") or 0 for t in payments), 2),
            "next_task": dated[0] if dated else None,
        }

    def find_event(self, child: str, uid: str) -> dict[str, Any] | None:
        """Einen Eintrag aus ``child_events`` über seine ID (für .ics, #12)."""
        if child not in self.children:
            return None
        return next((e for e in self.child_events(child) if e["uid"] == uid), None)

    def event_portal_url(self, ev: dict[str, Any]) -> str | None:
        """Link ins Eltern-Portal zur Mitteilung eines Eintrags, sonst None."""
        item = self.schedule_sources().get(ev.get("item_uid") or "")
        return item.get("url") if item else None

    def child_events(self, child: str, subst_from: date | None = None) -> list[dict[str, Any]]:
        """Alle Kalendereinträge eines Kindes (normalisiert).

        Neben den Feldern für den Kalender enthält jeder Eintrag ``category``,
        ``icon``, ``title`` und ``hover`` (Kurzbeschreibung, bei Mitteilungen die
        KI-Zusammenfassung) sowie ggf. ``item_uid``/``task_id`` für die Karte.
        """
        out: list[dict[str, Any]] = []
        tz = dt_util.get_default_time_zone()
        kinds = set(self.opt(CONF_APPOINTMENT_KINDS, DEFAULT_APPOINTMENT_KINDS) or [])
        classname = self.children.get(child, {}).get("classname")
        own_only = self.opt(CONF_OWN_CLASS_ONLY, DEFAULT_OWN_CLASS_ONLY)

        def other_class(text: str | None) -> bool:
            return bool(own_only) and concerns_class(text, classname) is False

        for stored in self.data["appointments"].get(child, []):
            if not stored.get("start"):
                continue
            a = _clean_stored_appointment(stored)
            kind = a.get("kind") or appointment_kind(None, a.get("title"))
            if kind not in kinds:
                continue
            if other_class(f"{a.get('title') or ''} {a.get('detail') or ''}"):
                continue
            category = {APPT_EXAM: "schulaufgabe", APPT_TEST: "test"}.get(kind, "portal")
            icon, label = EVENT_CATEGORIES[category]
            start = datetime.fromisoformat(a["start"])
            end = datetime.fromisoformat(a["end"]) if a.get("end") else start
            end = end - timedelta(hours=2)  # pyelternportal addiert 2 h
            hover = a.get("detail") or a["title"]
            if a.get("time"):
                # Termin mit Uhrzeit (#24): Beginn/Ende aus dem Titel
                begin = datetime.combine(start.date(), time.fromisoformat(a["time"]), tz)
                finish = (
                    datetime.combine(start.date(), time.fromisoformat(a["time_end"]), tz)
                    if a.get("time_end")
                    else None
                )
                if finish is None or finish <= begin:
                    finish = begin + timedelta(hours=1)
                span = {"start": begin, "end": finish}
            else:
                span = {
                    "start": start.date(),
                    "end": max(end.date(), start.date()) + timedelta(days=1),
                }
            out.append(
                {
                    "uid": a["uid"],
                    "summary": f"{icon} {a['title']}",
                    **span,
                    "description": f"{label} (Eltern-Portal)",
                    "category": category,
                    "icon": icon,
                    "title": a["title"],
                    "hover": f"{hover} – {label}",
                    "subject": appointment_subject(a.get("detail") or a["title"]),
                }
            )
        schedule = self.schedule_entries(child)
        expanded = []
        for ev in schedule:
            if ev["kind"] != "message" or ev["hidden"] or ev.get("status") != "confirmed":
                continue
            for day in occurrences(ev):
                if ev.get("weekday") and ev.get("repeat_until") and in_holidays(day):
                    continue
                expanded.append({**ev, "date": day.isoformat(),
                                 "uid": f"{ev['uid']}-{day.isoformat()}" if ev.get("repeat_until") else ev["uid"],
                                 "end": None if ev.get("repeat_until") else ev.get("end")})
        for ev in expanded:
            if not self.schedule_options(child)["messages"]:
                continue
            item = self.schedule_sources().get(ev.get("item_uid"), {})
            day = date.fromisoformat(ev["date"])
            desc = f"Aus: {item.get('title', '')}"
            if ev.get("time"):
                start = datetime.combine(day, time.fromisoformat(ev["time"]), tz)
                end_day = date.fromisoformat(ev["end"]) if ev.get("end") else day
                finish = datetime.combine(end_day, time.fromisoformat(ev["time_end"]), tz) if ev.get("time_end") else start + timedelta(hours=1)
                entry = {"start": start, "end": finish if finish > start else start + timedelta(hours=1)}
            else:
                end_day = date.fromisoformat(ev["end"]) if ev.get("end") else day
                entry = {"start": day, "end": max(end_day, day) + timedelta(days=1)}
            summary = item.get("analysis", {}).get("summary")
            hover = [summary or ev.get("details") or ""]
            if ev.get("location"):
                hover.append(f"Ort: {ev['location']}")
            if item:
                hover.append(f"Aus: {item.get('title', '')}")
            out.append(
                {
                    "uid": ev["uid"],
                    "summary": f"📅 {ev['title']}",
                    "description": desc,
                    "location": ev.get("location"),
                    "category": "termin",
                    "icon": "📅",
                    "title": ev["title"],
                    "hover": " · ".join(h for h in hover if h),
                    "item_uid": ev.get("item_uid"),
                    **entry,
                }
            )
        for t in self.child_tasks(child):
            if not t.get("due"):
                continue
            day = date.fromisoformat(t["due"])
            item = self.items.get(t.get("item_uid") or "", {})
            icon = TASK_TYPE_ICONS.get(t["type"], "✅")
            hover = [
                t.get("details") or "",
                item.get("analysis", {}).get("summary") or "",
            ]
            if item:
                hover.append(f"Aus: {item.get('title', '')}")
            out.append(
                {
                    "uid": f"frist-{t['id']}",
                    "summary": f"{icon} Frist: {self.task_label(t)}",
                    "start": day,
                    "end": day + timedelta(days=1),
                    "description": self.task_description(t),
                    "category": f"frist_{t['type']}",
                    "icon": icon,
                    "title": f"Frist: {self.task_label(t)}",
                    "hover": " · ".join(dict.fromkeys(h for h in hover if h)),
                    "item_uid": t.get("item_uid"),
                    "task_id": t["id"],
                }
            )
        for n in self.data["sicknotes"].get(child, []):
            first = date.fromisoformat(n["start"])
            last = date.fromisoformat(n.get("end") or n["start"])
            name = self.children.get(child, {}).get("name", child)
            span = "" if first == last else f" ({first.strftime('%d.%m.')}–{last.strftime('%d.%m.')})"
            out.append(
                {
                    "uid": f"krank-{child}-{n['start']}-{n.get('end')}",
                    "summary": f"🤒 Krankmeldung {name}",
                    "start": first,
                    "end": max(last, first) + timedelta(days=1),
                    "description": n.get("comment") or "Krankmeldung im Eltern-Portal",
                    "category": "krank",
                    "icon": "🤒",
                    "title": f"Krankmeldung{span}",
                    "hover": (n.get("comment") or "Krankmeldung im Eltern-Portal")
                    + span,
                }
            )
        since = subst_from or dt_util.now().date() - timedelta(days=7)
        for d in self.substitution_plan(child).get("days", []):
            day = date.fromisoformat(d["date"])
            if day < since:
                continue
            for e in d["entries"]:
                kind = e.get("kind") if e.get("kind") in SUBSTITUTION_KINDS else "vertretung"
                icon = EVENT_CATEGORIES[kind][0]
                begin, finish = self.lesson_times(child, day, e.get("lesson") or "")
                if e.get("start") and e.get("end"):
                    entry = {"start": datetime.fromisoformat(e["start"]), "end": datetime.fromisoformat(e["end"])}
                elif begin:
                    start = datetime.combine(day, time.fromisoformat(begin), tz)
                    stop = (
                        datetime.combine(day, time.fromisoformat(finish), tz)
                        if finish
                        else start + timedelta(minutes=45)
                    )
                    entry = {"start": start, "end": max(stop, start + timedelta(minutes=5))}
                else:
                    entry = {"start": day, "end": day + timedelta(days=1)}
                text = self.substitution_text(e, child=child)
                hover = [text]
                if e.get("teacher"):
                    label = "Lehrkräfte" if ", " in e["teacher"] else "Lehrkraft"
                    hover.append(
                        f"{label} laut Plan: {self.teacher_label(child, e['teacher'])}"
                    )
                out.append(
                    {
                        "uid": f"vertretung-{e['uid']}",
                        "summary": f"{icon} {self.substitution_text(e, with_teacher=False)}",
                        "description": "\n".join(hover),
                        "location": e.get("room") or None,
                        "category": kind,
                        "icon": icon,
                        "title": self.substitution_text(e, with_teacher=False),
                        "hover": " · ".join(hover),
                        **entry,
                    }
                )
        return out

    def published(self, t_or_item: dict[str, Any]) -> date | None:
        """Erscheinungsdatum im Portal; bei Aufgaben das der zugehörigen Mitteilung.

        Eigene Aufgaben ohne Mitteilung nutzen ihr Anlagedatum.
        """
        source = t_or_item
        if "kind" not in t_or_item:  # Aufgabe -> Mitteilung, aus der sie stammt
            source = self.items.get(t_or_item.get("item_uid") or "") or t_or_item
        raw = source.get("sent") or source.get("created")
        try:
            return date.fromisoformat(str(raw)[:10]) if raw else None
        except ValueError:
            return None

    def date_prefix(self, day: date | None, full: bool = False) -> str:
        """„29.09.“ – mit Jahr in Dialogen und für Mitteilungen aus einem früheren Schuljahr."""
        if day is None:
            return ""
        if full or school_year(day) != school_year(dt_util.now().date()):
            return day.strftime("%d.%m.%Y")
        return day.strftime("%d.%m.")

    def dated(self, text: str, source: dict[str, Any]) -> str:
        """Text mit vorangestelltem Erscheinungsdatum, z. B. „29.09. · Skilager“."""
        prefix = self.date_prefix(self.published(source))
        return f"{prefix} · {text}" if prefix else text

    def task_label(self, t: dict[str, Any]) -> str:
        label = t["title"]
        if t.get("amount"):
            label += f" ({fmt_eur(t['amount'])})"
        return label

    def task_description(self, t: dict[str, Any]) -> str:
        lines = []
        if t.get("details"):
            lines.append(t["details"])
        if t.get("amount"):
            pay = [f"Betrag: {fmt_eur(t['amount'])}"]
            if t.get("payee"):
                pay.append(f"Empfänger: {t['payee']}")
            if t.get("iban"):
                pay.append(f"IBAN: {t['iban']}")
            if t.get("reference"):
                pay.append(f"Verwendungszweck: {t['reference']}")
            lines.append("\n".join(pay))
        item = self.items.get(t.get("item_uid") or "")
        if item:
            src = f"Quelle: {KIND_LABELS.get(item['kind'], '')} „{item['title']}“"
            if item.get("sent"):
                src += f" vom {_fmt_date(item['sent'])}"
            lines.append(src)
            lines.append(f"Portal: {item['url']}")
        if t.get("comment"):
            lines.append(f"💬 Kommentar: {t['comment']}")
        if t.get("source") == "regeln":
            lines.append("⚠️ Ohne KI erkannt – bitte prüfen.")
        return "\n\n".join(lines)


    # ------------------------------------------------------------------
    # Stundenplan und Vertretungsplan
    # ------------------------------------------------------------------
    async def _async_refresh_webuntis(self, errors: list[str]) -> None:
        """Read only explicitly assigned calendars; preserve last data on failures."""
        if self.hass.state is not CoreState.running:
            return  # Calendar platforms may not have been set up yet.
        calendars = self.opt(CONF_WEBUNTIS_CALENDARS, {})
        cache = self.data["webuntis"]
        self.webuntis_status.clear()
        for child in list(cache):
            if child not in self.children or calendars.get(child) != cache[child].get("entity_id"):
                cache.pop(child)
        start = dt_util.start_of_local_day()
        end = start + timedelta(days=14)
        for child, entity_id in calendars.items():
            if child not in self.children:
                continue
            try:
                # Also check at runtime: options may have been restored or edited.
                from homeassistant.helpers import entity_registry as er

                registered = er.async_get(self.hass).async_get(entity_id)
                state = self.hass.states.get(entity_id)
                if (
                    not entity_id.startswith("calendar.")
                    or registered is not None and registered.platform == DOMAIN
                    or state is None or state.state in ("unavailable", "unknown")
                ):
                    raise HomeAssistantError("Kalender fehlt, ist nicht verfügbar oder ist ein eigener Kalender")
                async with asyncio.timeout(30):
                    response = await self.hass.services.async_call(
                        "calendar", "get_events",
                        {"entity_id": entity_id, "start_date_time": start.isoformat(), "end_date_time": end.isoformat()},
                        blocking=True, return_response=True,
                    )
                events = response.get(entity_id, {}).get("events") if isinstance(response, dict) else None
                if not isinstance(events, list):
                    raise HomeAssistantError("Kalender lieferte keine gültige Ereignisliste")
                if events and not any(isinstance(e, dict) and webuntis_payload(e) is not None for e in events):
                    raise HomeAssistantError("WebUntis-Kalenderbeschreibung muss auf JSON eingestellt sein")
                days: dict[str, list[dict[str, Any]]] = {}
                skipped = 0
                teachers_observed = bool(cache.get(child, {}).get("teachers_observed"))
                structured_events = False
                for event in events:
                    payload = webuntis_payload(event) if isinstance(event, dict) else None
                    if payload is not None:
                        structured_events = True
                        teachers_observed |= isinstance(payload.get("teachers"), list)
                    parsed = parse_webuntis_event(event) if isinstance(event, dict) else None
                    if parsed is None:
                        continue
                    try:
                        begin = datetime.fromisoformat(parsed["start"])
                        finish = datetime.fromisoformat(parsed["end"])
                        if begin.tzinfo is None or finish.tzinfo is None or finish <= begin:
                            raise ValueError
                    except (ValueError, TypeError):
                        # One unusable entry (e.g. all-day) must not block all other changes.
                        skipped += 1
                        LOGGER.debug("WebUntis-Eintrag ohne gültige Beginn-/Endzeit übersprungen: %s", event)
                        continue
                    if finish <= start or begin >= end:
                        continue
                    begin, finish = dt_util.as_local(begin), dt_util.as_local(finish)
                    day = begin.date().isoformat()
                    lesson = self._webuntis_lesson(child, begin, finish)
                    entry = {
                        "uid": hashlib.sha1(f"{entity_id}|{parsed['uid']}|{begin.isoformat()}".encode()).hexdigest()[:12],
                        "kind": parsed["kind"], "lesson": lesson, "subject": parsed["summary"],
                        "teacher": parsed["original_teacher"] or parsed["teacher"],
                        "substitute": parsed["teacher"] if parsed["kind"] != "entfall" else "",
                        "room": parsed["room"], "original_room": parsed["original_room"],
                        "info": parsed["description"], "start": begin.isoformat(), "end": finish.isoformat(),
                        "source": "webuntis", "source_entity": entity_id,
                    }
                    days.setdefault(day, []).append(entry)
                self.webuntis_status[child] = entity_id
                previous = cache.get(child)
                seen = set(previous.get("seen", [])) if previous else set()
                if previous and previous.get("seen_version") != 2:
                    # Old hashes included the derived lesson number. Rebuild the
                    # baseline from the saved snapshot, so upgrading stays quiet
                    # while actual source changes can still be detected.
                    seen.update(
                        self._webuntis_fingerprint(entry)
                        for day in previous.get("days", []) for entry in day["entries"]
                    )
                fresh = []
                current = []
                for day, entries in days.items():
                    for entry in entries:
                        fingerprint = self._webuntis_fingerprint(entry)
                        current.append(fingerprint)
                        if fingerprint not in seen:
                            fresh.append((day, entry))
                now = dt_util.now().isoformat()
                cache[child] = {
                    "entity_id": entity_id, "available": True,
                    "stand": dt_util.now().strftime("%d.%m.%Y %H:%M"), "updated": now,
                    "days": [{"date": day, "entries": entries} for day, entries in sorted(days.items())],
                    "seen": (current + sorted(seen - set(current)))[:300],
                    "seen_version": 2,
                    "skipped": skipped,
                    "teachers_observed": teachers_observed,
                }
                if structured_events and not teachers_observed:
                    errors.append(
                        f"WebUntis {self.children[child]['name']} ({entity_id}): "
                        "bisher keine teachers-Daten; Lehrerwechsel nicht erkennbar "
                        "(Rechte und exclude_data in WebUntis prüfen)"
                    )
                if skipped:
                    errors.append(
                        f"WebUntis {self.children[child]['name']} ({entity_id}): "
                        f"{skipped} Eintrag/Einträge ohne gültige Beginn-/Endzeit übersprungen"
                    )
                visible = {e["uid"] for d in self.substitution_plan(child)["days"] for e in d["entries"]}
                fresh = [(day, e) for day, e in fresh if e["uid"] in visible]
                if previous and fresh:
                    await self._notify_substitutions(child, fresh)
            except (HomeAssistantError, TimeoutError, ValueError, TypeError) as err:
                self.webuntis_status.pop(child, None)
                errors.append(f"WebUntis {self.children[child]['name']} ({entity_id}): {err or type(err).__name__}")
            except Exception as err:  # noqa: BLE001 - an optional source must never abort the portal refresh
                self.webuntis_status.pop(child, None)
                LOGGER.exception("WebUntis-Abruf für %s fehlgeschlagen", entity_id)
                errors.append(
                    f"WebUntis {self.children[child]['name']} ({entity_id}): "
                    f"unerwarteter Fehler ({type(err).__name__}: {err})"
                )

    async def _async_webuntis_started(self, _hass: HomeAssistant) -> None:
        """Finish the deferred calendar import without repeating the portal fetch."""
        async with self._lock:
            self._remember_substitution_slots()
            errors: list[str] = []
            await self._async_refresh_webuntis(errors)
            self.last_errors.extend(errors)
            self._changed()

    def _webuntis_lesson(self, child: str, begin: datetime, finish: datetime) -> str:
        """Match at least half a portal period; ambiguous matches keep clock times."""
        matches: dict[str, tuple[datetime, datetime, float]] = {}
        for lesson in self.data["timetable"].get(child, {}).get("lessons", []):
            if lesson.get("weekday") != begin.isoweekday():
                continue
            try:
                start = datetime.combine(begin.date(), time.fromisoformat(lesson["start"]), begin.tzinfo)
                end = datetime.combine(begin.date(), time.fromisoformat(lesson["end"]), begin.tzinfo)
                duration = (end - start).total_seconds()
                overlap = (min(end, finish) - max(start, begin)).total_seconds()
                number = str(lesson["lesson"])
                if not number.isdigit() or duration <= 0 or overlap < duration / 2:
                    continue
            except (KeyError, ValueError, TypeError):
                continue
            if number in matches and matches[number][:2] != (start, end):
                return ""  # Conflicting times for the same period.
            matches[number] = (start, end, overlap / duration)
        nums = sorted(matches, key=int)
        if len(nums) > 1:
            # A boundary-straddling single lesson is not a double lesson. Nor
            # are overlapping or non-consecutive portal periods unambiguous.
            if any(matches[n][2] <= 0.5 for n in nums) or any(
                int(right) != int(left) + 1 or matches[left][1] > matches[right][0]
                for left, right in zip(nums, nums[1:])
            ):
                return ""
            return f"{nums[0]}-{nums[-1]}"
        return nums[0] if nums else ""

    @staticmethod
    def _webuntis_fingerprint(entry: dict[str, Any]) -> str:
        """Only calendar content, never a timetable-derived lesson or identifier."""
        content = {key: value for key, value in entry.items() if key not in ("lesson", "uid")}
        return hashlib.sha1(json.dumps(content, sort_keys=True).encode()).hexdigest()

    def substitution_plan(self, child: str) -> dict[str, Any]:
        """Combine the portal and selected WebUntis source without mutating either."""
        portal = self.data["substitutions"].get(child, {})
        external = self.data.get("webuntis", {}).get(child, {})
        if not self.opt(CONF_WEBUNTIS_CALENDARS, {}).get(child) or (
            external.get("entity_id") != self.opt(CONF_WEBUNTIS_CALENDARS, {}).get(child)
        ):
            external = {}
        by_day: dict[str, list[dict[str, Any]]] = {}
        seen = set()
        for plan in (portal, external):
            for day in plan.get("days", []):
                entries = by_day.setdefault(day["date"], [])
                for entry in day["entries"]:
                    times = self.lesson_times(child, date.fromisoformat(day["date"]), entry.get("lesson") or "")
                    begin = datetime.fromisoformat(entry["start"]).strftime("%H:%M") if entry.get("start") else times[0] or entry.get("lesson")
                    finish = datetime.fromisoformat(entry["end"]).strftime("%H:%M") if entry.get("end") else times[1]
                    identity = (day["date"], begin, finish, *(
                        entry.get(field) or "" for field in (
                            "kind", "subject", "old_subject", "teacher", "substitute",
                            "room", "original_room", "info",
                        )
                    ))
                    if identity not in seen:
                        entries.append(entry)
                        seen.add(identity)
        if self.schedule_options(child)["messages"]:
            changes = [e for e in self.schedule_entries(child) if e["kind"] == "lesson_change"]
            for entry in lesson_change_substitutions(changes, self.child_timetable(child)):
                day = entry.pop("date")
                entries = by_day.setdefault(day, [])
                # A portal cancellation for the same subject/slot remains one row.
                existing = next((e for e in entries if e.get("kind") == "entfall"
                                 and str(e.get("lesson")) == entry["lesson"]
                                 and e.get("subject") == entry["subject"]), None)
                if existing is None:
                    entries.append(entry)
                else:
                    entries[entries.index(existing)] = {**existing, "lesson_uid": entry["lesson_uid"],
                        "sources": entry["sources"], "lesson_change_uid": entry["lesson_change_uid"]}
        return {
            "available": bool(portal.get("available") or external.get("available")),
            "stand": portal.get("stand") or external.get("stand"),
            "updated": max(portal.get("updated") or "", external.get("updated") or "") or None,
            "days": [{"date": day, "entries": entries} for day, entries in sorted(by_day.items())],
        }

    def _merge_substitutions(
        self, key: str, subst: dict[str, Any]
    ) -> list[tuple[str, dict[str, Any]]]:
        """Vertretungsplan speichern; liefert neu aufgetauchte Einträge ab heute."""
        today = dt_util.now().date()
        known = key in self.data["substitutions"]
        seen = set(self.data["subs_seen"].get(key, []))
        days: list[dict[str, Any]] = []
        fresh: list[tuple[str, dict[str, Any]]] = []
        for d in subst.get("days", []):
            entries: list[dict[str, Any]] = []
            by_uid: dict[str, dict[str, Any]] = {}
            for e in d.get("entries", []):
                e = dict(e)
                raw = "|".join(
                    [key, d["date"]]
                    + [str(e.get(k) or "") for k in ("lesson", "subject", "substitute", "room", "info")]
                )
                e["uid"] = hashlib.sha1(raw.encode()).hexdigest()[:12]
                # Geteilte Klassen: das Portal führt je Gruppe/Lehrkraft eine eigene
                # Zeile, die sich sonst nicht unterscheidet -> ein Eintrag, alle
                # Lehrkräfte in "teacher" (sonst doppelte Termine mit gleicher uid).
                if (prev := by_uid.get(e["uid"])) is not None:
                    teachers = [t for t in (prev.get("teacher") or "").split(", ") if t]
                    if (t := e.get("teacher")) and t not in teachers:
                        prev["teacher"] = ", ".join([*teachers, t])
                    continue
                by_uid[e["uid"]] = e
                if not e.get("subject"):
                    # Vertretungsplan mit 5 Spalten (ohne „Fach“): Fach aus dem Stundenplan
                    if subj := self.lesson_subject(key, date.fromisoformat(d["date"]), e.get("lesson")):
                        e["subject"] = subj
                        e["subject_from_timetable"] = True
                entries.append(e)
                if date.fromisoformat(d["date"]) >= today and e["uid"] not in seen:
                    fresh.append((d["date"], e))
            days.append({"date": d["date"], "entries": entries})
        self.data["substitutions"][key] = {
            "available": bool(subst.get("available")),
            "stand": subst.get("stand"),
            "days": days,
            "updated": dt_util.now().isoformat(),
        }
        current = [e["uid"] for d in days for e in d["entries"]]
        self.data["subs_seen"][key] = (current + [u for u in seen if u not in current])[:300]
        return fresh if known else []

    def child_timetable(self, child: str) -> list[dict[str, Any]]:
        """Enrich the raw class grid with current, child-scoped evidence."""
        plan = self.data["timetable"].get(child, {})
        today = dt_util.now().date()
        registrations = plan.get("course_registrations") if plan.get("registrations_year") == school_year(today) else None
        lessons = enrich_timetable(
            plan.get("lessons", []), self.child_items(child),
            self.children.get(child, {}).get("classname") or "",
            self.teacher_names(child), today, registrations,
        )
        choices = self.data.get("schedule_choices", {}).get(child, {})
        return [{**lesson, "schedule_uid": lesson_uid(lesson),
                 "hidden": choices.get(lesson_uid(lesson)) == "hidden"} for lesson in lessons]

    def schedule_entries(self, child: str) -> list[dict[str, Any]]:
        own_only = self.opt(CONF_OWN_CLASS_ONLY, DEFAULT_OWN_CLASS_ONLY)
        events = [{**ev, "source_classname": self._item_classname(self.schedule_sources().get(ev.get("item_uid"), {})) if own_only else ""}
                  for ev in self.data["events"].values() if ev.get("child") == child]
        classname = self.children.get(child, {}).get("classname") or ""
        choices = self.data.get("schedule_choices", {}).get(child, {})
        events = [{**ev, "status": "cancelled" if ev.get("cancelled") else "confirmed"} if choices.get(ev["uid"]) == "confirmed"
                  and ev.get("status") != "cancelled" else ev for ev in events]
        sources = [item for item in self.schedule_sources().values() if item.get("child") == child]
        changes = lesson_changes(sources, self.data["timetable"].get(child, {}).get("lessons", []),
                                 classname, dt_util.now().date())
        for change in changes:
            override = self.data.get("lesson_change_overrides", {}).get(child, {}).get(change["uid"], {})
            change.update({k: v for k, v in override.items() if k in ("date", "end", "lesson_uids")})
            if choices.get(change["uid"]) == "confirmed":
                change["status"] = "confirmed"
        entries = message_entries(events, self.schedule_sources(), classname) + changes + holiday_entries()
        for entry in entries:
            aliases = entry.get("aliases") or [entry["uid"]]
            if entry.get("choice_key"):
                aliases = [*aliases, entry["choice_key"]]
            entry["hidden"] = any(choices.get(uid) == "hidden" for uid in aliases)
            # An invitation for the class does not prove this child's participation.
            # Apply this to stored events too, without rescanning the archive.
            participation_text = " ".join([entry.get("title") or "", *(
                source.get("title") or "" for source in entry.get("sources", [])
            )])
            if entry["kind"] == "message" and entry.get("status") != "cancelled" and (
                entry.get("optional") or re.search(
                    r"austausch|sprachenfahrt|wahlkurs|wahlunterricht|freiwillig|optional", participation_text, re.I
                )
            ):
                entry["status"] = "proposed"
            if entry.get("status") != "cancelled" and any(choices.get(uid) == "confirmed" for uid in aliases):
                entry["status"] = "cancelled" if entry.get("cancelled") else "confirmed"
            entry.setdefault("status", "proposed")
        return entries

    def schedule_action(self, child: str, uid: str, action: str, *,
                        start: str | None = None, end: str | None = None,
                        lesson_uids: list[str] | None = None) -> None:
        self.validate_child(child)
        entry = next((e for e in self.schedule_entries(child) if e["uid"] == uid), None)
        lesson = next((l for l in self.child_timetable(child) if l["schedule_uid"] == uid and l.get("optional")), None)
        if entry is None and lesson is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="unknown_event")
        if entry and entry["kind"] == "lesson_change" and action == "confirm":
            begin = start or entry["date"]
            finish = end or entry.get("end")
            try:
                first = date.fromisoformat(begin)
                last = date.fromisoformat(finish) if finish else None
                valid = (last is None and entry["effect"] == "resume") or (last is not None and first <= last <= first + timedelta(days=366))
            except (ValueError, TypeError):
                valid = False
            candidates = {lesson_uid(l) for l in self.data["timetable"].get(child, {}).get("lessons", [])}
            selected = lesson_uids if lesson_uids is not None else entry["lesson_uids"]
            if not valid or not selected or not set(selected) <= (candidates & set(entry["lesson_uids"])) or (len(entry["subjects"]) > 1 and lesson_uids is None):
                raise ServiceValidationError("Bitte passenden Unterricht und einen gültigen Zeitraum (höchstens ein Jahr) auswählen.")
            self.data.setdefault("lesson_change_overrides", {}).setdefault(child, {})[uid] = {
                "date": begin, "end": finish, "lesson_uids": list(dict.fromkeys(selected)),
            }
        if entry and entry["kind"] == "lesson_change" and action == "restore":
            self.data.get("lesson_change_overrides", {}).get(child, {}).pop(uid, None)
        choices = self.data.setdefault("schedule_choices", {}).setdefault(child, {})
        keys = entry.get("aliases", [uid]) + ([entry["choice_key"]] if entry.get("choice_key") else []) if entry else [uid]
        for key in keys:
            if action == "restore":
                choices.pop(key, None)
            else:
                choices[key] = "confirmed" if action == "confirm" else "hidden"
        self._changed()

    def schedule_options(self, child: str) -> dict[str, bool]:
        return {"messages": True, "holidays": True, **self.data.get("schedule_options", {}).get(child, {})}

    def set_schedule_options(self, child: str, messages: bool, holidays: bool) -> None:
        self.validate_child(child)
        self.data.setdefault("schedule_options", {})[child] = {"messages": messages, "holidays": holidays}
        self._changed()

    def lesson_times(self, child: str, day: date, lesson: str) -> tuple[str | None, str | None]:
        """Beginn und Ende einer Stunde (z. B. '3' oder '3-4') laut Stundenplan."""
        lessons = self.data["timetable"].get(child, {}).get("lessons", [])
        nums = re.findall(r"\d+", lesson or "")
        if not nums or not lessons:
            return None, None

        def find(num: str, field: str) -> str | None:
            same_day = [x for x in lessons if x["weekday"] == day.isoweekday()]
            for pool in (same_day, lessons):
                for x in pool:
                    if x["lesson"] == num and x.get(field):
                        return x[field]
            return None

        return find(nums[0], "start"), find(nums[-1], "end")

    def lesson_subject(self, child: str, day: date, lesson: str | None) -> str | None:
        """Fach einer Stunde laut Stundenplan – nur wenn es eindeutig ist."""
        lessons = self.data["timetable"].get(child, {}).get("lessons", [])
        nums = re.findall(r"\d+", lesson or "")
        if not nums or not lessons:
            return None
        subjects = {
            x.get("subject")
            for x in lessons
            if x["weekday"] == day.isoweekday() and x["lesson"] == nums[0] and x.get("subject")
        }
        return subjects.pop() if len(subjects) == 1 else None

    # ------------------------------------------------------------------
    # Klassenbuch: Hausaufgaben (#53)
    # ------------------------------------------------------------------
    def _homework_due(self, school: str) -> bool:
        if not self.opt(CONF_HOMEWORK_ENABLED, False):
            return False
        interval = max(30, int(self.opt(CONF_HOMEWORK_INTERVAL, DEFAULT_HOMEWORK_INTERVAL)))
        stamps = [self.data["homework"].get(k, {}).get("updated") for k, c in self.children.items() if c.get("school") == school]
        return not stamps or any(not stamp or dt_util.now() - datetime.fromisoformat(stamp) >= timedelta(minutes=interval) for stamp in stamps)

    @staticmethod
    def _homework_uid(child: str, day: str, e: dict[str, Any]) -> str:
        # Text and due date may change; identity belongs to the lesson occurrence.
        raw = "|".join([child, day, e.get("subject") or "", str(e.get("occurrence", 0))])
        return hashlib.sha1(raw.encode()).hexdigest()[:12]

    def _merge_homework(self, key: str, days: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
        """Sync source-backed tasks without changing user status or comments."""
        today = dt_util.now().date()
        self.data.setdefault("tasks", {})
        known = key in self.data["homework"]
        plan = self.data["homework"].setdefault(key, {"days": {}})
        plan["days"].update(days)
        fresh = []
        active = set()
        for day, entries in plan["days"].items():
            counts = {}
            for entry in entries:
                group = entry.get("subject")
                occurrence = counts.get(group, 0)
                counts[group] = occurrence + 1
                if not entry.get("homework"):
                    continue
                entry = {**entry, "occurrence": occurrence}
                uid = self._homework_uid(key, day, entry)
                tid = "hausaufgabe-" + uid
                active.add(tid)
                given = date.fromisoformat(day)
                last = self._homework_deadline(given, entry.get("due"))
                # Do not flood a first import with historical overdue homework.
                if tid not in self.tasks and last < today:
                    continue
                is_new = tid not in self.tasks
                subject = entry.get("subject")
                text = entry["homework"]
                title = f"{subject}: {text.splitlines()[0]}" if subject else text.splitlines()[0]
                previous_due = self.tasks.get(tid, {}).get("due")
                task = self._ensure_task(tid, None, title=title, type_="aufgabe", due=entry.get("due"), source="klassenbuch", details=text)
                if previous_due != entry.get("due"):
                    task["reminded"] = []
                task.update(child=key, given=day, subject=subject, teacher=entry.get("teacher"), homework_text=text,
                            substitute=bool(entry.get("substitute")), source_removed=False, source_url=urljoin(self.children.get(key, {}).get("portal_url") or "",
                                "service/klassenbuch?cur_date=" + given.strftime("%d.%m.%Y")))
                if is_new and known:
                    fresh.append({"uid":uid,"subject":subject,"teacher":task["teacher"],"text":text,"given":day,"due":task["due"]})
        # A withdrawal is visible, never interpreted as the parent's completion.
        for task in self.child_tasks(key, include_done=True):
            if task.get("source") == "klassenbuch" and task.get("given") in days and task["id"] not in active:
                task.update(source_removed=True, details="Im Klassenbuch nicht mehr eingetragen.\n" + task.get("homework_text", ""))
        oldest = (today - timedelta(days=HOMEWORK_KEEP_DAYS)).isoformat()
        open_days = {h["given"] for h in self.child_homework(key)}
        plan["days"] = {d:e for d,e in sorted(plan["days"].items()) if d >= oldest or d in open_days}
        plan["updated"] = dt_util.now().isoformat()
        return fresh

    @staticmethod
    def _homework_deadline(given: date, due: str | None) -> date:
        """The due date, or without one the next school day after the entry."""
        if due:
            return date.fromisoformat(due)
        last = given + timedelta(days=1)
        while last.isoweekday() > 5 or in_holidays(last):
            last += timedelta(days=1)
        return last

    def homework_history(self, child: str) -> list[dict[str, Any]]:
        """All homework for browsing: every entry of the stored Klassenbuch days (past and coming,
        including ones never imported as tasks because they were already due) plus older imported
        tasks whose day is no longer stored. Done/withdrawn come from the matching task."""
        tasks = {t["id"]: t for t in self.child_tasks(child, include_done=True) if t.get("source") == "klassenbuch"}
        portal = self.children.get(child, {}).get("portal_url") or ""
        out: list[dict[str, Any]] = []

        def row(day: str, uid: str, subject: str | None, teacher: str | None, text: str, due: str | None) -> None:
            task = tasks.get("hausaufgabe-" + uid, {})
            given = date.fromisoformat(day)
            out.append({
                "uid": uid,
                "task_id": task.get("id"),
                "given": day,
                "due": due,
                "deadline": self._homework_deadline(given, due).isoformat(),
                "subject": subject,
                "teacher": teacher,
                "text": text,
                "done": task.get("status") == STATUS_DONE,
                "removed": bool(task.get("source_removed")),
                "url": urljoin(portal, "service/klassenbuch?cur_date=" + given.strftime("%d.%m.%Y")) if portal else None,
            })

        seen = set()
        for day, entries in self.data["homework"].get(child, {}).get("days", {}).items():
            counts: dict[str | None, int] = {}
            for entry in entries:
                group = entry.get("subject")
                occurrence = counts.get(group, 0)
                counts[group] = occurrence + 1
                if not entry.get("homework"):
                    continue
                uid = self._homework_uid(child, day, {**entry, "occurrence": occurrence})
                seen.add("hausaufgabe-" + uid)
                row(day, uid, entry.get("subject"), entry.get("teacher"), entry["homework"], entry.get("due"))
        for tid, t in tasks.items():
            if tid not in seen and t.get("given"):
                row(t["given"], tid.removeprefix("hausaufgabe-"), t.get("subject"), t.get("teacher"),
                    t.get("homework_text") or t.get("title") or "", t.get("due"))
        return sorted(out, key=lambda h: (h["deadline"], h["subject"] or "", h["given"]))

    def child_homework(self, child: str, include_done: bool = False) -> list[dict[str, Any]]:
        """Homework stays open until the user completes it, including overdue tasks."""
        today = dt_util.now().date().isoformat()
        return [{"uid":t["id"].removeprefix("hausaufgabe-"), "task_id":t["id"], "given":t["given"],
                 "due":t.get("due"), "subject":t.get("subject"), "teacher":t.get("teacher"),
                 "text":t["homework_text"], "substitute":t.get("substitute", False),
                 "overdue":bool(t.get("due") and t["due"] < today)}
                for t in self.child_tasks(child, include_done) if t.get("source") == "klassenbuch"]

    def child_sicknotes(self, child: str, school_year_only: bool = False) -> list[dict[str, Any]]:
        """Krankmeldungen eines Kindes, neueste zuerst, mit Zahl der Schultage."""
        today = dt_util.now().date()
        start_year = date(today.year if today.month >= 8 else today.year - 1, 8, 1)
        out = []
        for n in self.data["sicknotes"].get(child, []):
            first = date.fromisoformat(n["start"])
            last = date.fromisoformat(n.get("end") or n["start"])
            if school_year_only and last < start_year:
                continue
            days = sum(
                1
                for i in range((last - first).days + 1)
                if (first + timedelta(days=i)).isoweekday() <= 5
            )
            out.append({**n, "days": days})
        return sorted(out, key=lambda n: n["start"], reverse=True)

    def child_substitutions(self, child: str, include_past: bool = False) -> list[dict[str, Any]]:
        """Tage des Vertretungsplans ab heute (mit Einträgen und leeren Tagen)."""
        today = dt_util.now().date()
        plan = self.substitution_plan(child)
        return [
            d for d in plan.get("days", [])
            if include_past or date.fromisoformat(d["date"]) >= today
        ]

    def substitution_text(
        self, e: dict[str, Any], with_teacher: bool = True, child: str | None = None
    ) -> str:
        lesson = f"{e['lesson']}. Std." if e.get("lesson") else (
            datetime.fromisoformat(e["start"]).strftime("%H:%M") if e.get("start") else ""
        )
        subj = e.get("subject") or e.get("old_subject") or ""
        head = " ".join(x for x in (lesson, subj) if x)
        info = (e.get("info") or "").strip()
        if e.get("kind") == "entfall":
            text = f"{head} entfällt"
            if info and not re.fullmatch(r"(?i)entf[aä]llt\.?", info):
                text += f" – {info}"
            return text
        if e.get("kind") == "raum":
            previous_room = f"{e['original_room']} → " if e.get("original_room") else ""
            text = f"{head}: Raum {previous_room}{e.get('room') or '?'}"
            if re.fullmatch(r"(?i)raum(änderung|wechsel)\.?", info):
                info = ""
        else:
            text = f"{head}: Vertretung"
            if with_teacher and e.get("substitute"):
                text += f" {self.teacher_label(child, e['substitute'])}"
            if e.get("room"):
                text += f", Raum {e['room']}"
        if e.get("old_subject"):
            text += f" (statt {e['old_subject']})"
        if info:
            text += f" – {info}"
        return text

    async def _notify_substitutions(
        self, child: str, fresh: list[tuple[str, dict[str, Any]]]
    ) -> None:
        """Melden oder – während eines Abrufs – für eine gemeinsame Meldung sammeln."""
        if self._queued_substitutions is not None:
            self._queued_substitutions.setdefault(child, []).extend(fresh)
            return
        await self._send_substitutions(child, fresh)

    async def _send_substitutions(
        self, child: str, fresh: list[tuple[str, dict[str, Any]]]
    ) -> None:
        fresh = self._notification_entries(child, fresh)
        if not fresh:
            return
        name = self.children.get(child, {}).get("name", child)
        today = dt_util.now().date()
        lines = []
        for day, e in sorted(fresh, key=lambda x: (x[0], x[1].get("lesson") or "")):
            lines.append(f"{_day_label(date.fromisoformat(day), today)}: {self.substitution_text(e, child=child)}")
        await self._notify(
            f"🔁 Vertretungsplan {name}",
            "\n".join(lines[:8]) + (f"\n… und {len(lines) - 8} weitere" if len(lines) > 8 else ""),
            {"tag": f"{TAG}-vertretung-{child}", "group": f"{TAG}-{child}",
             "url": self.notification_url(child), "clickAction": self.notification_url(child)},
        )
        self.hass.bus.async_fire(
            EVENT_SUBSTITUTION,
            {
                "child": child,
                "entries": [{"date": d, **e} for d, e in fresh],
            },
        )

    def _substitution_slot(self, child: str, day: str, entry: dict[str, Any]) -> str | None:
        """Identify a notification by date, actual start/end and change kind."""
        try:
            lesson_start, lesson_end = self.lesson_times(child, date.fromisoformat(day), entry.get("lesson") or "")
            tz = dt_util.get_default_time_zone()
            begin = datetime.fromisoformat(entry["start"]) if entry.get("start") else (
                datetime.combine(date.fromisoformat(day), time.fromisoformat(lesson_start), tz) if lesson_start else None
            )
            finish = datetime.fromisoformat(entry["end"]) if entry.get("end") else (
                datetime.combine(date.fromisoformat(day), time.fromisoformat(lesson_end), tz) if lesson_end else None
            )
            if not begin or not finish or not begin.tzinfo or not finish.tzinfo:
                return None  # Unknown times cannot safely identify a cross-source duplicate.
            identity = [day, dt_util.as_utc(begin).isoformat(), dt_util.as_utc(finish).isoformat(), entry.get("kind")]
            return hashlib.sha1(json.dumps(identity).encode()).hexdigest()
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _substitution_source(entry: dict[str, Any]) -> str:
        return (entry.get("source_entity") or "webuntis") if entry.get("source") == "webuntis" else "portal"

    def _remember_substitution_slots(self) -> None:
        """Persist observed source slots, including the quiet initial imports."""
        history = self.data["substitution_notifications"]
        today = dt_util.now().date().isoformat()
        for child in list(history):
            if child not in self.children:
                history.pop(child)
                continue
            history[child] = {key: value for key, value in history[child].items() if value["date"] >= today}
        for child in self.children:
            plans = [self.data["substitutions"].get(child, {})]
            external = self.data["webuntis"].get(child, {})
            if external.get("entity_id") == self.opt(CONF_WEBUNTIS_CALENDARS, {}).get(child):
                plans.append(external)
            for plan in plans:
                for day in plan.get("days", []):
                    if day["date"] < today:
                        continue
                    for entry in day["entries"]:
                        if slot := self._substitution_slot(child, day["date"], entry):
                            record = history.setdefault(child, {}).setdefault(slot, {"date": day["date"], "sources": []})
                            source = self._substitution_source(entry)
                            if source not in record["sources"]:
                                record["sources"].append(source)

    def _notification_entries(
        self, child: str, fresh: list[tuple[str, dict[str, Any]]]
    ) -> list[tuple[str, dict[str, Any]]]:
        """Coalesce cross-source slots in notifications only; leave displays intact."""
        history = self.data["substitution_notifications"].setdefault(child, {})
        groups: dict[str, list[tuple[str, dict[str, Any]]]] = {}
        for index, (day, entry) in enumerate(fresh):
            slot = self._substitution_slot(child, day, entry)
            groups.setdefault(slot or f"unknown-{index}", []).append((day, entry))
        result = []
        for slot, entries in groups.items():
            sources = {self._substitution_source(entry) for _, entry in entries}
            previous = set(history.get(slot, {}).get("sources", []))
            allowed = [item for item in entries if not previous or self._substitution_source(item[1]) in previous]
            if not slot.startswith("unknown-"):
                history[slot] = {"date": entries[0][0], "sources": sorted(previous | sources)}
            if not allowed:
                continue  # A newly arriving source repeats a slot observed earlier.
            if len(sources) == 1:
                result.extend(allowed)
            else:
                day, first = allowed[0]
                combined = {**first, "sources": sorted(sources)}
                combined["info"] = " / ".join(dict.fromkeys(
                    entry["info"].strip() for _, entry in entries if (entry.get("info") or "").strip()
                ))
                result.append((day, combined))
        return result

    # ------------------------------------------------------------------
    # Benachrichtigungen
    # ------------------------------------------------------------------
    def notification_url(self, child: str | None = None, *, item: str | None = None, task: str | None = None) -> str:
        """Relative app link, with only internal identifiers in the query."""
        mode = self.data.get("dashboard", {}).get("mode") or self.opt(CONF_DASHBOARD, DEFAULT_DASHBOARD)
        view = quote(child, safe="") if child and mode != DASHBOARD_SINGLE else "0"
        url = f"/{DASHBOARD_URL}/{view}"
        if child and (item or task):
            params = {"sm_child": child}
            params["sm_item" if item else "sm_task"] = item or task
            url += "?" + urlencode(params)
        return url

    async def _notify(self, title: str, message: str, data: dict[str, Any] | None = None, *, strict: bool = False) -> bool:
        target = self.notification_url()
        data = {"url": target, "clickAction": target, **(data or {})}
        services = self.opt(CONF_NOTIFY, []) or []
        if strict and not services:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="notification_not_configured")
        delivered = True
        for svc in services:
            svc = svc.removeprefix("notify.")
            try:
                await self.hass.services.async_call(
                    "notify",
                    svc,
                    {"title": title, "message": message, "data": data or {}},
                    blocking=True,
                )
            except (HomeAssistantError, ValueError) as err:
                if strict:
                    raise HomeAssistantError(translation_domain=DOMAIN, translation_key="notification_failed") from err
                delivered = False
                LOGGER.warning("Benachrichtigung über notify.%s fehlgeschlagen: %s", svc, err)
        return delivered

    def _tts_allowed(self) -> bool:
        now = dt_util.now().time()
        start = _parse_time(self.opt(CONF_TTS_START), DEFAULT_TTS_START)
        end = _parse_time(self.opt(CONF_TTS_END), DEFAULT_TTS_END)
        return start <= now <= end

    async def async_announce(self, text: str, force: bool = False, *, strict: bool = False) -> None:
        targets = self.opt(CONF_TTS_TARGETS, []) or []
        if not targets or not (force or self._tts_allowed()):
            return
        engine = self.opt(CONF_TTS_ENGINE)
        for target in targets:
            try:
                if target.startswith("assist_satellite."):
                    await self.hass.services.async_call(
                        "assist_satellite",
                        "announce",
                        {"entity_id": target, "message": text},
                        blocking=True,
                    )
                elif target.startswith("media_player.") and engine:
                    await self.hass.services.async_call(
                        "tts",
                        "speak",
                        {
                            "entity_id": engine,
                            "media_player_entity_id": target,
                            "message": text,
                        },
                        blocking=True,
                    )
            except HomeAssistantError as err:
                if strict:
                    raise HomeAssistantError(translation_domain=DOMAIN, translation_key="notification_failed") from err
                LOGGER.warning("Ansage auf %s fehlgeschlagen: %s", target, err)

    async def _notify_item(self, item: dict[str, Any]) -> None:
        child = self.children.get(item["child"], {}).get("name", item["child"])
        analysis = item.get("analysis", {})
        tasks = [
            t for t in self.tasks.values()
            if t.get("item_uid") == item["uid"] and t["status"] != STATUS_DONE
        ]
        lines = [item["title"]]
        if analysis.get("summary"):
            lines.append(analysis["summary"])
        for t in tasks[:4]:
            due = f" – bis {_fmt_date(t['due'])}" if t.get("due") else ""
            lines.append(f"{TASK_TYPE_ICONS.get(t['type'], '✅')} {self.task_label(t)}{due}")
        if item.get("files"):
            lines.append(f"📎 {len(item['files'])} Anhang/Anhänge abgelegt")
        actions = [{"action": f"{ACTION_READ}::{item['uid']}", "title": "Gelesen"}]
        if len(tasks) == 1:
            actions.append({"action": f"{ACTION_DONE}::{tasks[0]['id']}", "title": "Erledigt"})
        actions.append({"action": "URI", "title": "Im Portal öffnen", "uri": item["url"]})
        prefix = "🔴" if analysis.get("urgency") == "hoch" else "📬"
        await self._notify(
            f"{prefix} {child} · {KIND_LABELS.get(item['kind'], '')}",
            "\n".join(lines),
            {
                "tag": f"{TAG}-{item['uid']}",
                "group": f"{TAG}-{item['child']}",
                "url": self.notification_url(item["child"], item=item["uid"]),
                "clickAction": self.notification_url(item["child"], item=item["uid"]),
                "actions": actions,
            },
        )
        self.hass.bus.async_fire(
            EVENT_NEW_ITEM,
            {
                "child": item["child"],
                "kind": item["kind"],
                "title": item["title"],
                "summary": analysis.get("summary"),
                "urgency": analysis.get("urgency"),
                "item_uid": item["uid"],
                "tasks": [self.task_label(t) for t in tasks],
            },
        )
        if analysis.get("urgency") == "hoch":
            await self.async_announce(
                f"Neue wichtige Nachricht der Schule für {child}: {item['title']}. "
                f"{analysis.get('summary', '')}"
            )

    async def _scheduled_reminders(self, _now: datetime) -> None:
        await self.async_send_reminders()

    async def async_send_reminders(self, *, strict: bool = False) -> int:
        """Fällige Erinnerungen verschicken (einmal pro Stufe, überfällig täglich)."""
        today = dt_util.now().date()
        try:
            stages = {
                int(x) for x in str(self.opt(CONF_REMINDER_DAYS, DEFAULT_REMINDER_DAYS)).split(",") if x.strip()
            }
        except ValueError:
            stages = {3, 1, 0}
        spoken: list[str] = []
        sent = 0
        for t in list(self.tasks.values()):
            if t["status"] == STATUS_DONE:
                continue
            snoozed = t.get("snoozed_until")
            key = None
            if snoozed and snoozed == today.isoformat():
                key = f"snooze-{today.isoformat()}"
            elif snoozed and snoozed > today.isoformat():
                continue
            elif t.get("due"):
                days = (date.fromisoformat(t["due"]) - today).days
                if days < 0:
                    key = f"over-{today.isoformat()}"
                elif days in stages:
                    key = f"d{days}"
            if key is None or key in t.get("reminded", []):
                continue
            if not await self._remind(t, today, strict=strict):
                continue
            t.setdefault("reminded", []).append(key)
            sent += 1
            if t.get("due") and (date.fromisoformat(t["due"]) - today).days <= 1:
                child = self.children.get(t["child"], {}).get("name", "")
                spoken.append(f"für {child}: {t['title']}, {_days_text((date.fromisoformat(t['due']) - today).days)}")
        if spoken:
            await self.async_announce("Erinnerung Schule. " + ". ".join(spoken) + ".", strict=strict)
        if sent:
            self._changed()
        return sent

    async def _remind(self, t: dict[str, Any], today: date, *, strict: bool = False) -> bool:
        child = self.children.get(t["child"], {}).get("name", t.get("child") or "")
        when = ""
        if t.get("due"):
            days = (date.fromisoformat(t["due"]) - today).days
            when = f"Fällig {_days_text(days)} ({_fmt_date(t['due'])})"
        body = "\n".join(x for x in (self.task_label(t), when, t.get("details") or "") if x)
        if t.get("iban"):
            body += f"\nIBAN: {t['iban']}"
        if t.get("reference"):
            body += f"\nVerwendungszweck: {t['reference']}"
        item = self.items.get(t.get("item_uid") or "")
        actions = [
            {"action": f"{ACTION_DONE}::{t['id']}", "title": "Erledigt"},
            {"action": f"{ACTION_SNOOZE}::{t['id']}", "title": "Morgen erinnern"},
        ]
        if item:
            actions.append({"action": "URI", "title": "Im Portal öffnen", "uri": item["url"]})
        delivered = await self._notify(
            f"⏰ {child}: {TASK_TYPE_ICONS.get(t['type'], '✅')} Schul-Erinnerung",
            body,
            {
                "url": self.notification_url(t.get("child"), task=t["id"]),
                "clickAction": self.notification_url(t.get("child"), task=t["id"]),
                "tag": f"{TAG}-task-{t['id']}",
                "group": f"{TAG}-{t.get('child')}",
                "actions": actions,
            },
            strict=strict,
        )
        if not delivered:
            return False
        self.hass.bus.async_fire(
            EVENT_TASK_REMINDER,
            {"child": t.get("child"), "task_id": t["id"], "title": t["title"], "due": t.get("due")},
        )
        return True

    async def _scheduled_digest(self, _now: datetime) -> None:
        await self.async_send_digest()

    def digest_text(self) -> str:
        today = dt_util.now().date()
        icons = {AMPEL_RED: "🔴", AMPEL_YELLOW: "🟡", AMPEL_GREEN: "🟢"}
        blocks = []
        for key, child in sorted(self.children.items()):
            s = self.child_summary(key)
            lines = [f"{icons[s['ampel']]} {child['name']}"]
            for t in s["overdue"] + s["due_soon"] + s["due_week"]:
                days = (date.fromisoformat(t["due"]) - today).days
                lines.append(f"  • {self.dated(self.task_label(t), t)} – {_days_text(days)}")
            undated = [t for t in s["open_tasks"] if not t.get("due")]
            if undated:
                lines.append(f"  • {len(undated)} weitere Aufgabe(n) ohne Frist")
            if s["unread"]:
                lines.append(
                    f"  📬 {len(s['unread'])} ungelesen: "
                    + "; ".join(self.dated(i["title"], i) for i in s["unread"][:3])
                )
            for ev in self.child_events(key):
                start = ev["start"]
                day = start.date() if isinstance(start, datetime) else start
                if day == today and not ev["uid"].startswith("frist-"):
                    lines.append(f"  {ev['icon']} Heute: {ev['title']}")
                elif day == today + timedelta(days=1) and ev.get("category") in ("schulaufgabe", "test"):
                    lines.append(f"  {ev['icon']} Morgen: {ev['title']}")
            if len(lines) == 1:
                lines.append("  Alles erledigt.")
            blocks.append("\n".join(lines))
        return "\n".join(blocks)

    async def async_send_digest(self, force: bool = False) -> bool:
        today = dt_util.now().date()
        has_content = any(
            (s := self.child_summary(k))["overdue"] or s["due_soon"] or s["due_week"] or s["unread"]
            for k in self.children
        ) or any(
            d["entries"]
            for k in self.children
            for d in self.child_substitutions(k)
            if d["date"] == today.isoformat()
        )
        if not (has_content or force):
            return False
        await self._notify(
            "🎒 Schule heute",
            self.digest_text(),
            {"tag": f"{TAG}-digest", "group": TAG},
            strict=force,
        )
        return True

    async def _handle_mobile_action(self, event: Event) -> None:
        action = str(event.data.get("action", ""))
        if "::" not in action:
            return
        kind, _, ref = action.partition("::")
        # Buttons aus Push-Nachrichten von vor der Umbenennung (SCHULMANAGER_DONE …)
        if kind.startswith(f"{LEGACY_ACTION_PREFIX}_"):
            kind = ACTION_PREFIX + kind[len(LEGACY_ACTION_PREFIX):]
        if kind == ACTION_DONE and ref in self.tasks:
            self.complete_task(ref, True)
        elif kind == ACTION_SNOOZE and ref in self.tasks:
            self.tasks[ref]["snoozed_until"] = (dt_util.now().date() + timedelta(days=1)).isoformat()
            self._changed()
        elif kind == ACTION_READ and ref in self.items:
            self.mark_read(uid=ref)

    def remove_portal_data(self, school: str) -> None:
        """Daten einer entfernten Schule löschen (Dateien bleiben liegen)."""
        self.portal_status.pop(school, None)
        self.data.get("portal_last_success", {}).pop(school, None)
        kids = [k for k, c in self.children.items() if c.get("school") == school]
        for k in kids:
            self.children.pop(k)
            self.section_status.pop(k, None)
            self.data["appointments"].pop(k, None)
            self.data["timetable"].pop(k, None)
            self.data["substitutions"].pop(k, None)
            self.data.get("webuntis", {}).pop(k, None)
            self.data["subs_seen"].pop(k, None)
            self.data["sicknotes"].pop(k, None)
            self.data.get("homework", {}).pop(k, None)
            self.data.get("homework_seen", {}).pop(k, None)
            self.data.get("schedule_choices", {}).pop(k, None)
            self.data.get("lesson_change_overrides", {}).pop(k, None)
            self.data.get("schedule_options", {}).pop(k, None)
        if school in self.data.get("archive_fetched", []):
            self.data["archive_fetched"].remove(school)
        for uid in [u for u, i in self.items.items() if i.get("school") == school]:
            self.items.pop(uid)
        for uid in [u for u, i in self.data.get("schedule_sources", {}).items() if i.get("school") == school]:
            self.data["schedule_sources"].pop(uid)
        recovery = self.data.get("schedule_recovery", {})
        for uid in [u for u, i in recovery.get("items", {}).items() if i.get("school") == school]:
            recovery["items"].pop(uid)
        for tid in [t for t, task in recovery.get("tasks", {}).items() if task.get("child") in kids]:
            recovery["tasks"].pop(tid)
        for tid in [t for t, v in self.tasks.items() if v.get("child") in kids]:
            self.tasks.pop(tid)
        for eid in [e for e, v in self.data["events"].items() if v.get("child") in kids]:
            self.data["events"].pop(eid)
        if school in self.data["initialized"]:
            self.data["initialized"].remove(school)


DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MAX_DOCX_XML = 5_000_000
AI_ATTACHMENT_TYPES = {"application/pdf", "image/jpeg", "image/png", "image/webp", "image/gif"}


def _attachment_type(path: str, content_type: str | None) -> str:
    """Use known extensions even when portals return a generic MIME type."""
    return {".pdf": "application/pdf", ".docx": DOCX_MIME, ".doc": "application/msword",
            ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
            ".gif": "image/gif", ".webp": "image/webp"}.get(
                os.path.splitext(path)[1].lower(), (content_type or "").split(";", 1)[0].strip().lower())


def _document_text(path: str, content_type: str | None, max_pages: int | None = 15) -> str:
    mime = _attachment_type(path, content_type)
    if mime == "application/pdf":
        return _pdf_text(path, max_pages=max_pages)
    if mime == DOCX_MIME:
        return _docx_text(path)
    return ""


def _docx_text(path: str) -> str:
    """Read bounded Word body/table text locally; never extract archive paths."""
    try:
        with zipfile.ZipFile(path) as archive:
            entry = archive.getinfo("word/document.xml")
            if entry.file_size > MAX_DOCX_XML:
                return ""
            with archive.open(entry) as stream:
                xml = stream.read(MAX_DOCX_XML + 1)
            if len(xml) > MAX_DOCX_XML:
                return ""
        root = ET.fromstring(xml)
        w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        paragraphs = []
        for paragraph in root.iter(f"{w}p"):
            text = "".join(node.text or "" if node.tag == f"{w}t" else
                           "\t" if node.tag == f"{w}tab" else "\n" if node.tag in {f"{w}br", f"{w}cr"} else ""
                           for node in paragraph.iter())
            if text.strip():
                paragraphs.append(text.strip())
        return "\n".join(paragraphs)
    except Exception:  # noqa: BLE001 - malformed/unsupported archives must not abort a message.
        LOGGER.debug("Word-Anhang konnte nicht als Text gelesen werden")
        return ""


def _pdf_text(path: str, max_pages: int | None = 15) -> str:
    """Text aus einem PDF lesen (läuft im Executor)."""
    try:
        from pypdf import PdfReader

        reader = PdfReader(path)
        parts = []
        for page in reader.pages[:max_pages]:
            parts.append(page.extract_text() or "")
        text = "\n".join(parts)
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()
    except Exception as err:  # noqa: BLE001
        LOGGER.debug("PDF-Text aus %s nicht lesbar: %s", path, err)
        return ""


__all__ = ["SchulManager", "school_year", "Callable"]
