"""Konstanten für „Eltern Portal Manager Bavaria“ (bis 0.13: „Schulmanager“)."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Final

DOMAIN: Final = "eltern_portal_schulmanager"
NAME: Final = "Eltern Portal Manager Bavaria"
# Bis 0.13.x hieß die Integration „Schulmanager“ mit der Domain „schulmanager“. Dieselbe
# Domain nutzt „Schulmanager Online“ (MrIcemanLE) – beide ließen sich nicht gleichzeitig
# installieren. Siehe migration.py.
LEGACY_DOMAIN: Final = "schulmanager"
LOGGER = logging.getLogger(__package__)

PLATFORMS: Final = ["sensor", "todo", "calendar"]

STORAGE_VERSION: Final = 1

# --- Konfiguration (entry.data) ---
CONF_PORTALS: Final = "portals"
CONF_SCHOOL: Final = "school"
CONF_SCHOOL_NAME: Final = "school_name"

# --- Optionen (entry.options) ---
CONF_AI_ENTITY: Final = "ai_task_entity"
CONF_NOTIFY: Final = "notify_services"
CONF_TTS_TARGETS: Final = "tts_targets"
CONF_TTS_ENGINE: Final = "tts_engine"
CONF_TTS_START: Final = "tts_start"
CONF_TTS_END: Final = "tts_end"
CONF_DIGEST_ENABLED: Final = "digest_enabled"
CONF_DIGEST_TIME: Final = "digest_time"
CONF_REMINDER_TIME: Final = "reminder_time"
CONF_REMINDER_DAYS: Final = "reminder_days"
CONF_HOMEWORK_ENABLED: Final = "homework_enabled"
CONF_HOMEWORK_INTERVAL: Final = "homework_interval"
DEFAULT_HOMEWORK_INTERVAL: Final = 180
CONF_SCAN_INTERVAL: Final = "scan_interval"
CONF_AUTO_DOWNLOAD: Final = "auto_download"
CONF_LOOKBACK_DAYS: Final = "lookback_days"
CONF_ANALYZE_DAYS: Final = "analyze_days"
CONF_DASHBOARD: Final = "dashboard"
CONF_APPOINTMENT_KINDS: Final = "appointment_kinds"
CONF_OWN_CLASS_ONLY: Final = "own_class_only"
CONF_SUMMARY_LANGUAGES: Final = "summary_languages"
CONF_TEACHER_NAMES: Final = "teacher_names"
CONF_WEBUNTIS_CALENDARS: Final = "webuntis_calendars"  # {child_key: calendar entity_id}

DEFAULT_DIGEST_ENABLED: Final = True
DEFAULT_DIGEST_TIME: Final = "06:45:00"
DEFAULT_REMINDER_TIME: Final = "18:30:00"
DEFAULT_REMINDER_DAYS: Final = "3,1,0"
DEFAULT_TTS_START: Final = "07:00:00"
DEFAULT_TTS_END: Final = "20:30:00"
DEFAULT_SCAN_INTERVAL: Final = 30  # Minuten
DEFAULT_AUTO_DOWNLOAD: Final = True
DEFAULT_LOOKBACK_DAYS: Final = 120
DEFAULT_ANALYZE_DAYS: Final = 21

# Termine aus dem Portal (Kalender „Termine“): Arten laut Legende im Portal
APPT_SCHOOL: Final = "schule"  # Termin der Schule (event-info)
APPT_EXAM: Final = "schulaufgabe"  # Schulaufgabe der Klasse (event-important)
APPT_TEST: Final = "test"  # Test / Kurzarbeit / kl. Leistungsnachweis / Stegreifaufgabe (event-warning)
APPOINTMENT_KINDS: Final = [APPT_EXAM, APPT_TEST, APPT_SCHOOL]
DEFAULT_APPOINTMENT_KINDS: Final = [APPT_EXAM, APPT_TEST]
DEFAULT_OWN_CLASS_ONLY: Final = True

# Lehrkräfte: Anzeige der Stundenplankürzel (Service → Schulinformationen)
TEACHER_NAMES_ABBR: Final = "kuerzel"  # nur Kürzel, z. B. "Mü"
TEACHER_NAMES_BOTH: Final = "beide"  # Kürzel und Name, z. B. "Mü (Maria Müller)"
TEACHER_NAMES_NAME: Final = "name"  # nur Name, z. B. "Maria Müller"
TEACHER_NAMES_MODES: Final = [TEACHER_NAMES_BOTH, TEACHER_NAMES_NAME, TEACHER_NAMES_ABBR]
DEFAULT_TEACHER_NAMES: Final = TEACHER_NAMES_BOTH
TEACHERS_MAX_AGE: Final = timedelta(days=1)  # Liste höchstens einmal am Tag neu lesen

# Abruf: eigene Verbindung je Abruf, ein Wiederholversuch bei Verbindungsfehlern (#8)
FETCH_ATTEMPTS: Final = 2
FETCH_RETRY_DELAY: Final = 5  # Sekunden
FETCH_TIMEOUT: Final = 60  # Sekunden ohne Antwort, bis eine Anfrage abbricht

# Sprachen der KI-Zusammenfassung (Reihenfolge = Reihenfolge der Reiter)
SUMMARY_LANGUAGES: Final = ["de", "en", "es", "ca"]
DEFAULT_SUMMARY_LANGUAGES: Final = ["de", "en"]
MAX_SUMMARY_LANGUAGES: Final = 4
LANGUAGE_NAMES: Final = {"de": "Deutsch", "en": "English", "es": "Español", "ca": "Català"}
LANGUAGE_PROMPT_NAMES: Final = {"de": "Deutsch", "en": "Englisch", "es": "Spanisch", "ca": "Katalanisch"}
# Nachträgliche Übersetzung der Zusammenfassung
TRANSLATE_RETRY: Final = timedelta(hours=6)  # erneuter Versuch nach einem Fehlschlag
TRANSLATE_MAX_TRIES: Final = 3
TRANSLATE_NOTIFY_MIN: Final = 5  # ab so vielen Mitteilungen Benachrichtigung bei Start/Ende
TRANSLATE_SECONDS_PER_ITEM: Final = 5  # Schätzung für die Dauer

# --- Datenmodell ---
KIND_LETTER: Final = "elternbrief"
KIND_MESSAGE: Final = "nachricht"
KIND_BLACKBOARD: Final = "schwarzes_brett"
KIND_POLL: Final = "umfrage"
KIND_MANUAL: Final = "manuell"

KIND_LABELS: Final = {
    KIND_LETTER: "Elternbrief",
    KIND_MESSAGE: "Nachricht Lehrkraft",
    KIND_BLACKBOARD: "Schwarzes Brett",
    KIND_POLL: "Umfrage",
    KIND_MANUAL: "Manuell",
}

TASK_TYPES: Final = [
    "aufgabe",
    "zahlung",
    "rueckmeldung",
    "unterschrift",
    "mitbringen",
    "termin",
    "lesen",
]
TASK_TYPE_ICONS: Final = {
    "aufgabe": "✅",
    "zahlung": "💶",
    "rueckmeldung": "↩️",
    "unterschrift": "✍️",
    "mitbringen": "🎒",
    "termin": "📅",
    "lesen": "📖",
}

TASK_TYPE_LABELS: Final = {
    "aufgabe": "Aufgabe",
    "zahlung": "Zahlung",
    "rueckmeldung": "Rückmeldung",
    "unterschrift": "Unterschrift",
    "mitbringen": "Mitbringen",
    "termin": "Termin",
    "lesen": "Lesen",
}

# Kategorien im Kalender / in der Terminliste (Icon, Legende)
EVENT_CATEGORIES: Final = {
    "schulaufgabe": ("📝", "Schulaufgabe"),
    "test": ("✏️", "Test / Kurzarbeit / Stegreifaufgabe"),
    "portal": ("🏫", "Termin der Schule"),
    "termin": ("📅", "Termin aus einer Mitteilung"),
    "entfall": ("❌", "Stunde entfällt"),
    "vertretung": ("🔁", "Vertretung / Änderung"),
    "raum": ("🚪", "Raumänderung"),
    "krank": ("🤒", "Krankmeldung"),
    "hausaufgabe": ("📚", "Hausaufgabe"),
}
SUBSTITUTION_KINDS: Final = ("entfall", "vertretung", "raum")

STATUS_OPEN: Final = "offen"
STATUS_DONE: Final = "erledigt"
STATUS_PROGRESS: Final = "in_arbeit"
TASK_STATUSES: Final = [STATUS_OPEN, STATUS_PROGRESS, STATUS_DONE]
STATUS_LABELS: Final = {STATUS_OPEN: "Offen", STATUS_PROGRESS: "In Arbeit", STATUS_DONE: "Erledigt"}

AMPEL_GREEN: Final = "gruen"
AMPEL_YELLOW: Final = "gelb"
AMPEL_RED: Final = "rot"

# --- Events ---
EVENT_NEW_ITEM: Final = f"{DOMAIN}_new_item"
EVENT_TASK_REMINDER: Final = f"{DOMAIN}_task_reminder"
EVENT_SUBSTITUTION: Final = f"{DOMAIN}_substitution"
EVENT_NEW_HOMEWORK: Final = f"{DOMAIN}_new_homework"
# Klassenbuch-Tage werden so lange gespeichert
HOMEWORK_KEEP_DAYS: Final = 30
SIGNAL_UPDATED: Final = f"{DOMAIN}_updated"

# Aktionen der Companion-App-Benachrichtigungen
ACTION_PREFIX: Final = "ELTERNPORTAL"
# Buttons in Push-Nachrichten, die noch vor der Umbenennung verschickt wurden
LEGACY_ACTION_PREFIX: Final = "SCHULMANAGER"
ACTION_DONE: Final = f"{ACTION_PREFIX}_DONE"
ACTION_SNOOZE: Final = f"{ACTION_PREFIX}_SNOOZE"
ACTION_READ: Final = f"{ACTION_PREFIX}_READ"

MEDIA_SUBDIR: Final = "eltern_portal_schulmanager"
LEGACY_MEDIA_SUBDIR: Final = "schulmanager"
FILE_URL_BASE: Final = f"/api/{DOMAIN}/datei"
ICS_URL_BASE: Final = f"/api/{DOMAIN}/ics"
# Gültigkeit der signierten .ics-Links (die Karte holt bei Bedarf neue)
ICS_LINK_VALIDITY: Final = timedelta(hours=24)
CARD_FILE: Final = "eltern-portal-schulmanager-card.js"
CARD_URL: Final = f"/{DOMAIN}_static/{CARD_FILE}"
ICON_URL: Final = f"/{DOMAIN}_static/icon.png"
# Nur zum Ersetzen bestehender Lovelace-Ressourcen aus Versionen bis 0.14.2.
LEGACY_LOCAL_CARD_URL: Final = f"/local/{DOMAIN}/{CARD_FILE}"

# Dashboard „Schule“
DASHBOARD_URL: Final = "dashboard-schule"
DASHBOARD_TITLE: Final = "Schule"
DASHBOARD_ICON: Final = "mdi:school"
DASHBOARD_TABS: Final = "tabs"
DASHBOARD_SINGLE: Final = "single"
DASHBOARD_OFF: Final = "off"
DASHBOARD_MODES: Final = [DASHBOARD_TABS, DASHBOARD_SINGLE, DASHBOARD_OFF]
DEFAULT_DASHBOARD: Final = DASHBOARD_TABS

# Kartentypen (bis 0.13: custom:schulmanager-*); die Migration schreibt Dashboards um
CARD_PREFIX: Final = "eltern-portal-schulmanager"
LEGACY_CARD_TYPES: Final = {
    f"custom:schulmanager-{name}": f"custom:{CARD_PREFIX}-{'header' if name == 'heute' else name}"
    for name in ("card", "termine", "stundenplan", "header", "heute")
}
LEGACY_CARD_URLS: Final = (
    "/local/schulmanager/schulmanager-card.js",
    "/schulmanager_static/schulmanager-card.js",
)
