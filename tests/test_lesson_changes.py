"""Temporary lesson changes require original text, dates, course and class scope."""
from copy import deepcopy
from datetime import date
from unittest.mock import patch

import pytest
from homeassistant.exceptions import ServiceValidationError

from custom_components.eltern_portal_schulmanager.lesson_changes import (
    lesson_changes, subject_key, substitutions,
)
from custom_components.eltern_portal_schulmanager.schedule import lesson_uid
from tests.test_schedule import manager  # noqa: F401 - shared isolated HA fixture

TODAY = date(2026, 11, 28)
PLAN = [{"weekday": 3, "lesson": "7", "subject": "LInt", "start": "13:20", "end": "14:05"},
        {"weekday": 3, "lesson": "2", "subject": "L", "start": "08:45", "end": "09:30"},
        {"weekday": 1, "lesson": "7", "subject": "MInt", "start": "13:20", "end": "14:05"}]


def letter(body="Die Lateinintensivierung in der 9def wird bis zu den Weihnachtsferien pausiert.", **kwargs):
    return {"uid": "pause", "child": "anna", "sent": "2026-11-28T17:24:00", "title": "Keine Latein-Intensivierung bis zu den Weihnachtsferien",
            "body": body, "url": "https://example.org/letter", **kwargs}


def extract(item=None, plan=None, classname="9d", today=TODAY):
    return lesson_changes([item or letter()], PLAN if plan is None else plan, classname, today)


def test_explicit_pause_targets_only_intensification_and_expires_without_mutation():
    raw = deepcopy(PLAN)
    change = extract()[0]
    assert change["status"] == "confirmed" and change["date"] == "2026-11-28"
    assert change["end"] == "2026-12-23" and change["lesson_uids"] == [lesson_uid(PLAN[0])]
    entries = substitutions([change], PLAN)
    assert [e["date"] for e in entries] == ["2026-12-02", "2026-12-09", "2026-12-16", "2026-12-23"]
    assert all(e["subject"] == "LInt" and e["sources"][0]["item_uid"] == "pause" for e in entries)
    assert PLAN == raw
    assert extract(classname="9f") and not extract(classname="9a")
    for name in ["LInt", "iL", "Latein Int.", "Latein-Intensivierung"]:
        assert subject_key(name) == ("l", True)
    assert subject_key("Latein") == ("l", False)
    assert subject_key("Robotik") == ("robotik", False)


def test_dates_year_holidays_single_days_and_unknown_periods():
    cases = [
        ("Latein Intensivierung in der 9d entfällt ab 30.11. bis 18.12.2026.", "2026-11-30", "2026-12-18", "confirmed"),
        ("Latein in der 9d entfällt am 02.12.2026.", "2026-12-02", "2026-12-02", "confirmed"),
        ("Mathe Intensivierung in der 9d wird ab morgen bis Jahresende ausgesetzt.", "2026-11-29", "2026-12-31", "confirmed"),
        ("Latein Intensivierung in der 9d entfällt bis zum Ende dieses Jahres.", "2026-11-28", "2026-12-31", "confirmed"),
        ("Latein Intensivierung in der 9d entfällt bis 05.01.", "2026-11-28", "2027-01-05", "confirmed"),
        ("Latein Intensivierung in der 9d entfällt bis auf Weiteres.", "2026-11-28", None, "proposed"),
        ("Latein Intensivierung in der 9d entfällt ab Montag bis 18.12.", "2026-11-28", "2026-12-18", "proposed"),
        ("Latein Intensivierung in der 9d entfällt bis 31.11.", "2026-11-28", None, "proposed"),
        ("Latein Intensivierung in der 9d entfällt ab 31.11. bis 18.12.", "2026-11-28", "2026-12-18", "proposed"),
        ("Latein Intensivierung in der 9d entfällt bis 31.12.2030.", "2026-11-28", "2030-12-31", "proposed"),
    ]
    for text, start, end, status in cases:
        row = extract(letter(text, title="Stundenplan"))[0]
        assert (row["date"], row["end"], row["status"]) == (start, end, status), text
    for text in ["Latein Intensivierung in der 9d wird bis vor den Osterferien pausiert.",
                 "Latein Intensivierung in der 9d wird bis den Pfingstferien pausiert."]:
        assert extract(letter(text, title="Plan"))[0]["end"]
    future = letter("Latein Intensivierung in der 9d pausiert bis zu den Weihnachtsferien.", sent="2030-11-01", title="Plan")
    assert extract(future, today=date(2030, 11, 2))[0]["status"] == "proposed"  # no holiday guess beyond table


def test_scope_uncertainty_slots_negation_original_sources_and_title_fallback():
    assert not extract(letter(sent=None))
    assert not extract(letter(sent="bad"))
    assert not extract(letter(sent="2025-11-28"))
    assert not extract(letter(sent="2026-12-01"))
    assert not extract(letter("In der 6a entfällt Latein Intensivierung bis 18.12.", title="Ausfall"))
    assert not extract(letter("Die Schule wünscht schöne Ferien.", title="Info"))
    assert not extract(letter("Latein entfällt nicht bis 18.12.2026 in der 9d.", title="Info"))
    assert not extract(letter("Latein in der 9d wird nicht ausgesetzt bis 18.12.", title="Info"))
    assert not extract(letter("Latein in der 9d fällt am Freitag aus bis 18.12.", title="Info"))
    assert not extract(letter("Latein in der 9d entfällt in der 7. Stunde bis 18.12.", title="Info"))
    assert not extract(letter("Latein in der 9d fällt bis 18.12. aus.", title="Info"), plan=[])
    for text in ["Latein in der 9d entfällt vielleicht bis 18.12.", "Latein entfällt bis 18.12."]:
        assert extract(letter(text, title="Info"))[0]["status"] == "proposed"
    assert extract(letter("Latein in der 9d findet bis 18.12. nicht statt.", title="Info"))[0]["status"] == "confirmed"
    assert extract(letter("Latein in der 9d fällt bis 18.12. aus.", title="Info"))[0]["status"] == "confirmed"
    assert extract(letter("Keine Latein-Intensivierung in der 9d bis 18.12.", title="Info"))[0]["status"] == "confirmed"
    row = extract(letter("", text="Latein in der 9d entfällt bis 18.12.", title="Info"))[0]
    assert row["status"] == "confirmed"
    assert extract(letter("", title="Latein Intensivierung in der 9d entfällt bis 18.12."))[0]["status"] == "confirmed"
    # An AI summary alone cannot cancel a real lesson.
    assert not extract(letter("", title="Information", analysis={"summary": "Latein entfällt bis Weihnachten"}))
    assert extract(letter("<p>Latein in der 9d entfällt bis 18.12.</p>", title="Info"))[0]["status"] == "confirmed"
    assert extract(letter("Robotik in der 9d entfällt bis 18.12.", title="Info"), plan=[{**PLAN[0], "subject": "Robotik"}])[0]["status"] == "confirmed"
    assert extract(letter("Latein und Mathematik Intensivierung in der 9d entfallen bis 18.12.", title="Info"))[0]["status"] == "proposed"


def test_newer_resumption_hidden_proposals_holidays_conflicts_and_slot_scoping():
    pause = extract()[0]
    resumed = extract(letter("Latein Intensivierung in der 9d findet ab 10.12.2026 wieder statt.", title="Wiederaufnahme", uid="resume", sent="2026-12-01T10:00:00"), today=date(2026, 12, 2))[0]
    assert resumed["effect"] == "resume" and resumed["status"] == "confirmed"
    assert [e["date"] for e in substitutions([pause, resumed], PLAN)] == ["2026-12-02", "2026-12-09"]
    assert not substitutions([{**pause, "hidden": True}], PLAN)
    assert not substitutions([{**pause, "status": "proposed"}], PLAN)
    assert not substitutions([pause], [{**l, "hidden": True} for l in PLAN])
    assert not substitutions([{**pause, "end": "2026-12-30", "date": "2026-12-24"}], PLAN)
    tie = {**resumed, "published": pause["published"]}
    assert [e["date"] for e in substitutions([pause, tie], PLAN)] == ["2026-12-02", "2026-12-09"]
    assert len(substitutions([pause, {**pause, "uid": "second"}], PLAN)) == 4
    assert len(extract(letter("Latein Intensivierung in der 9d entfällt bis 18.12.\nLatein Intensivierung in der 9d entfällt bis 18.12.", title="Info"))) == 1
    monday = extract(letter("Mathematik Intensivierung in der 9d entfällt montags in der 7. Stunde bis 18.12.", title="Info"))[0]
    assert monday["lesson_uids"] == [lesson_uid(PLAN[2])]


async def test_manager_projects_read_and_archive_sources_and_preserves_choices(manager):
    m = manager
    m.children["anna"]["classname"] = "9d"
    m.data["timetable"]["anna"] = {"lessons": deepcopy(PLAN)}
    m.items.clear()
    m.data["schedule_sources"]["pause"] = letter(read=True, status="erledigt")
    raw = deepcopy(m.data["timetable"])
    with patch("custom_components.eltern_portal_schulmanager.manager.dt_util.now") as now:
        from datetime import datetime, timezone
        now.return_value = datetime(2026, 11, 28, 12, tzinfo=timezone.utc)
        change = next(e for e in m.schedule_entries("anna") if e["kind"] == "lesson_change")
        days = m.substitution_plan("anna")["days"]
        assert [d["date"] for d in days] == ["2026-12-02", "2026-12-09", "2026-12-16", "2026-12-23"]
        assert not m.substitution_plan("max")["days"]
        assert all(e["subject"] == "LInt" for d in days for e in d["entries"])
        assert m.data["timetable"] == raw and not m.items and not m.tasks
        m.schedule_action("anna", change["uid"], "hide")
        assert not m.substitution_plan("anna")["days"]
        m.schedule_action("anna", change["uid"], "restore")
        assert m.substitution_plan("anna")["days"]
        # Portal and derived cancellation remain one entry; raw portal data is intact.
        portal = {"available": True, "days": [deepcopy(days[0])]}
        portal["days"][0]["entries"] = [{"uid": "portal-cancel", "lesson": "7", "subject": "LInt", "kind": "entfall"}]
        m.data["substitutions"]["anna"] = deepcopy(portal)
        assert len(m.substitution_plan("anna")["days"][0]["entries"]) == 1
        assert m.data["substitutions"]["anna"] == portal
        m.set_schedule_options("anna", False, True)
        assert len(m.substitution_plan("anna")["days"]) == 1


async def test_confirmation_validates_dates_subjects_and_persists_override(manager):
    m = manager
    m.children["anna"]["classname"] = "9d"
    m.data["timetable"]["anna"] = {"lessons": deepcopy(PLAN)}
    m.items["pause"] = letter("Latein Intensivierung in der 9d entfällt bis auf Weiteres.", title="Ausfall")
    with patch("custom_components.eltern_portal_schulmanager.manager.dt_util.now") as now:
        from datetime import datetime, timezone
        now.return_value = datetime(2026, 11, 28, 12, tzinfo=timezone.utc)
        change = next(e for e in m.schedule_entries("anna") if e["kind"] == "lesson_change")
        uid = change["uid"]
        assert change["status"] == "proposed" and not m.substitution_plan("anna")["days"]
        for kwargs in [{}, {"start": "oops", "end": "2026-12-18"}, {"end": "2026-01-01"}, {"end": "2030-01-01"}, {"end": "2026-12-18", "lesson_uids": []}, {"end": "2026-12-18", "lesson_uids": [lesson_uid(PLAN[1])]}]:
            with pytest.raises(ServiceValidationError):
                m.schedule_action("anna", uid, "confirm", **kwargs)
        m.schedule_action("anna", uid, "confirm", start="2026-11-30", end="2026-12-18", lesson_uids=[lesson_uid(PLAN[0])])
        assert next(e for e in m.schedule_entries("anna") if e["uid"] == uid)["status"] == "confirmed"
        assert len(m.substitution_plan("anna")["days"]) == 3
        await m.store.async_save(m.data)
        from custom_components.eltern_portal_schulmanager.manager import SchulManager
        restored = SchulManager(m.hass, m.entry)
        await restored.async_load()
        assert restored.data["lesson_change_overrides"] == m.data["lesson_change_overrides"]
        assert len(restored.substitution_plan("anna")["days"]) == 3
        restored.schedule_action("anna", uid, "hide")
        restored.schedule_action("anna", uid, "restore")
        assert next(e for e in restored.schedule_entries("anna") if e["uid"] == uid)["status"] == "proposed"
        assert not restored.data["lesson_change_overrides"]["anna"]


async def test_service_confirms_with_validated_period_and_selected_lessons(hass, enable_custom_integrations):
    from tests.test_quality_runtime import setup_entry
    from custom_components.eltern_portal_schulmanager.const import DOMAIN
    entry = await setup_entry(hass)
    m = entry.runtime_data
    m.children["anna"]["classname"] = "9d"
    m.data["timetable"]["anna"] = {"lessons": deepcopy(PLAN)}
    m.items["pause"] = letter("Latein Intensivierung in der 9d entfällt bis auf Weiteres.", title="Unterrichtspause")
    from datetime import datetime, timezone
    with patch("custom_components.eltern_portal_schulmanager.manager.dt_util.now", return_value=datetime(2026, 11, 28, 12, tzinfo=timezone.utc)):
        change = next(e for e in m.schedule_entries("anna") if e["kind"] == "lesson_change")
        await hass.services.async_call(DOMAIN, "timetable_entry", {
            "child": "anna", "event_id": change["uid"], "action": "confirm", "start": "2026-11-30", "end": "2026-12-18",
            "lesson_uids": [lesson_uid(PLAN[0])],
        }, blocking=True)
        assert next(e for e in m.schedule_entries("anna") if e["uid"] == change["uid"])["status"] == "confirmed"
        assert len(m.substitution_plan("anna")["days"]) == 3
    await hass.config_entries.async_unload(entry.entry_id)


def test_archive_cache_reuses_evidence_and_invalidates_content_without_version_change():
    from custom_components.eltern_portal_schulmanager import lesson_changes as module

    module._cached_lesson_changes.cache_clear()
    item = letter()
    with patch.object(module, '_extract_lesson_changes', wraps=module._extract_lesson_changes) as scan:
        original = extract(item)
        changed_view = extract(deepcopy(item))
        changed_view[0]['lesson_uids'].clear()
        changed_view[0]['status'] = 'cancelled'
        assert extract(item) == original
        assert scan.call_count == 1
        # A portal edit may retain its ID/version. Actual evidence is the key.
        item['body'] = 'Latein Intensivierung in der 9d entfällt bis 18.12.'
        assert extract(item)[0]['end'] == '2026-12-18'
        assert scan.call_count == 2
        assert not extract(item, classname='6a')
        assert scan.call_count == 3
        assert not extract(item, plan=[])
        assert scan.call_count == 4
        extract(item, today=date(2026, 11, 29))
        assert scan.call_count == 5
    module._cached_lesson_changes.cache_clear()


@pytest.mark.parametrize('field,value', [
    ('title', 'Keine Latein-Intensivierung in der 9d bis 18.12.'),
    ('text', 'Latein Intensivierung in der 9d entfällt bis 18.12.'),
    ('sent', '2025-11-28T17:24:00'),
    ('url', 'https://example.org/corrected-letter'),
    ('uid', 'corrected-source'),
])
def test_archive_cache_invalidates_each_source_field(field, value):
    from custom_components.eltern_portal_schulmanager import lesson_changes as module

    module._cached_lesson_changes.cache_clear()
    item = letter()
    extract(item)
    with patch.object(module, '_extract_lesson_changes', wraps=module._extract_lesson_changes) as scan:
        item[field] = value
        assert extract(item) == module._extract_lesson_changes([item], PLAN, '9d', TODAY)
        assert scan.call_count == 2  # cached API plus the uncached reference
    module._cached_lesson_changes.cache_clear()


def test_large_archive_reuses_results_and_cache_is_bounded():
    from custom_components.eltern_portal_schulmanager import lesson_changes as module

    module._cached_lesson_changes.cache_clear()
    archive = [letter('Informationen zum Schulfest. Bitte Trinkflasche mitbringen.\n' * 30,
                      title='Information', uid=f'archive-{n}') for n in range(266)]
    archive.append(letter())
    with patch.object(module, '_extract_lesson_changes', wraps=module._extract_lesson_changes) as scan:
        expected = lesson_changes(archive, PLAN, '9d', TODAY)
        assert expected == extract()
        for _ in range(10):
            assert lesson_changes(deepcopy(archive), deepcopy(PLAN), '9d', TODAY) == expected
        assert scan.call_count == 2  # one archive and one single-message reference
    for n in range(12):
        extract(letter(uid=f'cache-bound-{n}'))
    assert module._cached_lesson_changes.cache_info().currsize == 8
    module._cached_lesson_changes.cache_clear()
