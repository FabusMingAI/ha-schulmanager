"""Klassenbuch: Hausaufgaben lesen, speichern, melden (#53). Nur erfundene Daten."""
from __future__ import annotations

from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.eltern_portal_schulmanager.const import DOMAIN, EVENT_NEW_HOMEWORK
from custom_components.eltern_portal_schulmanager.portal import (
    HOMEWORK_DAYS_AHEAD,
    HOMEWORK_DAYS_BACK,
    SchulPortal,
    parse_klassenbuch,
)

from .test_eltern_portal_schulmanager import (  # noqa: F401 - Fixtures
    _fake_result,
    auto_enable_custom_integrations,
    media_dir,
)

# Aufbau wie die Portalseite service/klassenbuch?cur_date=TT.MM.JJJJ (gekürzt, erfunden)
_PAGE = """<html><body><div id="asam_content"><h2>Klassenbuch</h2>
<div id='ktb_datepicker'><input type='text' name='cur_date' value='{date}' /></div>
<table class='table table-bordered'><thead><tr><th scope='col'></th>
<th scope='col'>Mathematik - Lehrkraft: Frau Huber (Doppelstunde)</th></tr></thead>
<tbody><tr><td>Hausaufgabe</td><td>Buch S. 12 Nr. 3a-c
AH S. 4 <br />- <i>Zu Erledigen bis: {due}</i></td></tr></tbody></table>
<table class='table table-bordered'><thead><tr><th scope='col'></th>
<th scope='col'>Englisch - Lehrkraft: Herr Klein (Einzelstunde, Vertretung)</th></tr></thead>
<tbody><tr><td>Hausaufgabe</td><td><i>Keine Hausaufgabe eingetragen.</i></td></tr>
<tr><td>Thema</td><td>Unit 2 &quot;at the zoo&quot;</td></tr></tbody></table>
<table class='table table-bordered'><thead><tr><th scope='col'></th>
<th scope='col'>Sport</th></tr></thead>
<tbody><tr><td>Hausaufgabe</td><td>Turnschuhe mitbringen</td></tr></tbody></table>
<table><thead><tr><th>ohne Zeilen</th></tr></thead><tbody></tbody></table>
</div></body></html>"""


def _page(day: date, due: date) -> str:
    return _PAGE.format(date=day.strftime("%d.%m.%Y"), due=due.strftime("%d.%m.%Y"))


def test_parse_klassenbuch() -> None:
    res = parse_klassenbuch(_page(date(2026, 3, 9), date(2026, 3, 11)))
    assert res["date"] == "2026-03-09"
    math, english, sport = res["entries"]
    assert math == {
        "subject": "Mathematik",
        "teacher": "Frau Huber",
        "info": ["Doppelstunde"],
        "substitute": False,
        "homework": "Buch S. 12 Nr. 3a-c\nAH S. 4",
        "due": "2026-03-11",
        "details": {},
    }
    # keine Hausaufgabe; weitere Zeilen als Details; Vertretung erkannt
    assert english["homework"] is None and english["due"] is None
    assert english["substitute"] is True and english["teacher"] == "Herr Klein"
    assert english["details"] == {"Thema": 'Unit 2 "at the zoo"'}
    # Kopfzeile ohne Lehrkraft, Hausaufgabe ohne Datum
    assert sport["subject"] == "Sport" and sport["teacher"] is None
    assert sport["homework"] == "Turnschuhe mitbringen" and sport["due"] is None


def test_parse_klassenbuch_without_entries() -> None:
    assert parse_klassenbuch("<html><body>Login</body></html>") == {"date": None, "entries": []}
    broken = "<input name='cur_date' value='31.02.2026'>"
    assert parse_klassenbuch(broken)["date"] is None


def test_homework_days_recheck_old_and_pending_assignments() -> None:
    api = SchulPortal.__new__(SchulPortal)
    api._student = SimpleNamespace(student_id=7)
    today = date(2026, 3, 11)
    api.homework_pending = {"7": {"2026-01-07"}}
    days = api.homework_days(today)
    assert today - timedelta(days=4) in days  # late edits must be read again
    assert date(2026,1,7) in days  # older, still-open project
    assert max(days) == today + timedelta(days=HOMEWORK_DAYS_AHEAD)
    assert today - timedelta(days=HOMEWORK_DAYS_BACK) in days
    assert all(d.isoweekday() != 7 for d in days)


async def test_homework_online_reads_each_day(hass: HomeAssistant, aioclient_mock) -> None:
    api = SchulPortal(async_get_clientsession(hass), "bspgym", "x", "p")
    api._student = SimpleNamespace(student_id=7)
    today = date.today()
    candidates = api.homework_days(today)
    for day in candidates:
        aioclient_mock.get(
            f"{api.base_url}service/klassenbuch?cur_date={day:%d.%m.%Y}",
            text=_page(day, day + timedelta(days=2)),
        )
    await api.async_homework_online()
    read = {d for d in candidates if d.isoweekday() != 7}
    assert set(api._homework) == {d.isoformat() for d in read}
    assert aioclient_mock.call_count == len(read)
    await api.async_homework_demo()
    assert api._homework == {}
    # unerwartete Seite (z. B. Anmeldung): Fehler statt eines leeren Tags
    aioclient_mock.clear_requests()
    for day in candidates:
        aioclient_mock.get(f"{api.base_url}service/klassenbuch?cur_date={day:%d.%m.%Y}", text="<html>Login</html>")
    with pytest.raises(ValueError, match="unerwartete Seite"):
        await api.async_homework_online()


async def test_homework_flow(hass: HomeAssistant, media_dir) -> None:
    """Sensor, Kalender und Ereignis: neu nur, was nach dem ersten Abruf dazukommt."""
    today = dt_util.now().date()
    two_weeks_ago = today - timedelta(days=14)
    state: dict = {"homework": {
        today.isoformat(): parse_klassenbuch(_page(today, today + timedelta(days=2)))["entries"],
        # längst erledigt: weder im Sensor noch im Kalender
        two_weeks_ago.isoformat(): parse_klassenbuch(_page(two_weeks_ago, two_weeks_ago + timedelta(days=1)))["entries"],
    }}

    async def fake_fetch(self, need_download=None, teachers=False):
        res = _fake_result(today)
        res.children[0].homework = state["homework"]
        return res

    events: list[dict] = []
    hass.bus.async_listen(EVENT_NEW_HOMEWORK, lambda e: events.append(dict(e.data)))
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"portals": [{"school": "bspgym", "school_name": "M", "username": "x", "password": "p"}]},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    with patch("custom_components.eltern_portal_schulmanager.portal.SchulPortal.async_fetch", fake_fetch):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        m = entry.runtime_data
        # erster Abruf: gespeichert, aber nichts als neu gemeldet
        assert events == []
        st = hass.states.get("sensor.schule_anna_hausaufgaben")
        assert st.state == "2", st  # Mathematik (mit Datum) + Sport (ohne)
        rows = {r["fach"]: r for r in st.attributes["hausaufgaben"]}
        assert rows["Mathematik"]["faellig"] == (today + timedelta(days=2)).isoformat()
        assert rows["Sport"]["faellig"] is None
        cal = [e for e in m.child_events("anna") if e["category"] == "frist_aufgabe"]
        assert len(cal) == 1 and "Mathematik" in cal[0]["title"]  # only explicit due dates produce calendar deadlines
        assert all(e.get("task_id") for e in cal)

        # neue Hausaufgabe am nächsten Abruf -> genau ein Ereignis, Wiederholung -> keins
        tomorrow = today + timedelta(days=1)
        state["homework"] = {
            today.isoformat(): state["homework"][today.isoformat()]
            + [{"subject": "Biologie", "teacher": None, "info": [], "substitute": False,
                "homework": "Plakat fertig", "due": tomorrow.isoformat(), "details": {}},
               # ohne Fach (Kopfzeile nicht lesbar): nur der Text
               {"subject": None, "teacher": None, "info": [], "substitute": False,
                "homework": "Elternbrief unterschreiben", "due": tomorrow.isoformat(), "details": {}}],
        }
        await hass.services.async_call(DOMAIN, "refresh", {}, blocking=True)
        await hass.async_block_till_done()
        assert len(events) == 2
        bio = next(e for e in events if e["subject"] == "Biologie")
        assert bio["child"] == "anna" and bio["due"] == tomorrow.isoformat() and bio["text"] == "Plakat fertig"
        await hass.services.async_call(DOMAIN, "refresh", {}, blocking=True)
        await hass.async_block_till_done()
        assert len(events) == 2
        st = hass.states.get("sensor.schule_anna_hausaufgaben")
        assert st.state == "4"
        assert sorted(st.attributes["morgen"]) == ["Biologie: Plakat fertig", "Elternbrief unterschreiben"]
        assert any("Elternbrief unterschreiben" in e["summary"] for e in m.child_events("anna"))

        # Klassenbuch nicht lesbar -> Sensor nicht verfügbar, gespeicherte Tage bleiben
        state["homework"] = None
        await hass.services.async_call(DOMAIN, "refresh", {}, blocking=True)
        await hass.async_block_till_done()
        assert hass.states.get("sensor.schule_anna_hausaufgaben").state == "unavailable"
        assert m.data["homework"]["anna"]["days"]


def test_child_homework_dates(hass: HomeAssistant) -> None:
    """Fällig bis zum Datum; ohne Datum bis zum nächsten Schultag; alte Tage fallen weg."""
    from custom_components.eltern_portal_schulmanager.manager import SchulManager

    m = SchulManager.__new__(SchulManager)
    today = dt_util.now().date()
    friday = today - timedelta(days=(today.isoweekday() - 5) % 7 or 7)
    m.data = {"homework": {}, "homework_seen": {}, "children": {}}
    old = (today - timedelta(days=40)).isoformat()
    item = {"subject": "Kunst", "teacher": None, "homework": "Skizze", "due": None, "substitute": False}
    assert m._merge_homework("anna", {old: [item], friday.isoformat(): [item]}) == []
    assert list(m.data["homework"]["anna"]["days"]) == [friday.isoformat()]  # 40 Tage alt: weg
    # schon für die nächste Stunde eingetragen (Seite eines kommenden Tages): offen
    soon = today + timedelta(days=1)
    entered_ahead = dict(item, subject="Mathematik", homework="Heft", due=(soon + timedelta(days=2)).isoformat())
    m._merge_homework("anna", {soon.isoformat(): [entered_ahead]})
    assert any(h["subject"] == "Mathematik" and h["given"] == soon.isoformat() for h in m.child_homework("anna"))
    # No invented deadline; once imported, only a user's completion closes it.
    assert any(h["subject"] == "Mathematik" for h in m.child_homework("anna"))

from .test_schedule import manager  # noqa: F401
from custom_components.eltern_portal_schulmanager.const import CONF_HOMEWORK_ENABLED, CONF_HOMEWORK_INTERVAL
from datetime import datetime, timezone


def assignment(text="Projekt", due="2027-01-20", **kwargs):
    return {"subject":"Kunst", "teacher":"Frau Beispiel", "homework":text, "due":due, **kwargs}


async def test_homework_keeps_long_projects_edits_user_status_and_comments(manager):
    m = manager
    with patch("custom_components.eltern_portal_schulmanager.manager.dt_util.now", return_value=datetime(2026,11,28,12,tzinfo=timezone.utc)):
        assert m._merge_homework("anna", {"2026-10-20":[assignment()]}) == []
        task = m.child_tasks("anna")[0]
        tid = task["id"]
        assert "2026-10-20" in m.data["homework"]["anna"]["days"]
        m.update_task(tid, status="erledigt", comment="Fertig")
        task["reminded"] = ["d1"]
        assert not m.child_homework("anna")
        assert len(m.child_homework("anna", include_done=True)) == 1
        assert not m._merge_homework("anna", {"2026-10-20":[assignment("Projekt mit Quellen", due="2027-01-22", teacher="Herr Vertretung")]})
        assert task["status"] == "erledigt" and task["comment"] == "Fertig"
        assert task["due"] == "2027-01-22" and task["id"] == tid
        assert task["reminded"] == []
        m.complete_task(tid, False)
        assert len(m.child_homework("anna")) == 1
        m._merge_homework("anna", {"2026-10-20":[]})
        assert task["source_removed"] and "nicht mehr eingetragen" in task["details"]
        assert task["status"] == "offen"
        # Expired imported tasks stay open and visible until completed.
        m._merge_homework("anna", {"2026-10-20":[assignment(due="2026-11-27")]})
        assert m.child_homework("anna")[0]["overdue"]
        assert not m.child_homework("max")
        await m.store.async_save(m.data)
        from custom_components.eltern_portal_schulmanager.manager import SchulManager
        restored = SchulManager(m.hass, m.entry)
        await restored.async_load()
        assert restored.tasks[tid]["comment"] == "Fertig"
        assert restored.child_homework("anna")[0]["task_id"] == tid


async def test_homework_first_import_duplicates_and_school_day_boundary(manager):
    m = manager
    with patch("custom_components.eltern_portal_schulmanager.manager.dt_util.now", return_value=datetime(2026,11,30,12,tzinfo=timezone.utc)):
        m._merge_homework("anna", {"2026-11-28":[assignment(due=None),assignment("Zweites Projekt")]})
        assert len(m.child_tasks("anna")) == 2  # Saturday without due remains available Monday
        ids = [t["id"] for t in m.child_tasks("anna")]
        fresh = m._merge_homework("anna", {"2026-11-30":[assignment(subject=None)]})
        assert len(fresh) == 1 and fresh[0]["subject"] is None
        assert not m._merge_homework("anna", {"2026-11-30":[assignment(subject=None)]})
        assert len(set(ids)) == 2
        assert not m._merge_homework("max", {"2026-10-01":[assignment(due="2026-10-02")]})
        assert not m.child_tasks("max")


async def test_homework_fetch_opt_in_throttle_and_invalid_response(manager, aioclient_mock):
    m = manager
    assert not m._homework_due("demo")
    m.hass.config_entries.async_update_entry(m.entry, options={CONF_HOMEWORK_ENABLED:True, CONF_HOMEWORK_INTERVAL:180})
    assert m._homework_due("demo")
    m._merge_homework("anna", {})
    assert not m._homework_due("demo")
    with patch("custom_components.eltern_portal_schulmanager.manager.dt_util.now", return_value=dt_util.now()+timedelta(hours=4)):
        assert m._homework_due("demo")
    assert m._homework_due("unknown-school")
    api = SchulPortal(async_get_clientsession(m.hass), "bspgym", "x", "p")
    api._student = SimpleNamespace(student_id=7)
    day = date(2026,11,30)
    api.homework_days = lambda: [day]
    aioclient_mock.get(f"{api.base_url}service/klassenbuch?cur_date=30.11.2026",text=_page(day+timedelta(days=1),day+timedelta(days=2)))
    with pytest.raises(ValueError, match="unerwartete Seite"):
        await api.async_homework_online()
    assert not api._homework


def test_klassenbuch_tolerates_extra_table_cells():
    page = _page(date(2026,11,30),date(2026,12,2)).replace('<td>Hausaufgabe</td>', '<td>Hausaufgabe</td>').replace('</td></tr>', '</td><td>Zusatzspalte</td></tr>')
    assert parse_klassenbuch(page)["entries"][0]["homework"]


async def test_homework_history_and_calendar(hass: HomeAssistant, manager):
    """Browsing: past (never imported), done, withdrawn and coming homework, plus older tasks."""
    from custom_components.eltern_portal_schulmanager.calendar import HomeworkCalendar

    m = manager
    m.children["anna"]["portal_url"] = "https://bspgym.eltern-portal.org/"
    now = datetime(2026, 11, 27, 12, tzinfo=timezone.utc)   # a Friday
    with patch("custom_components.eltern_portal_schulmanager.manager.dt_util.now", return_value=now):
        # already due before the first import: no task, but still in the history
        m._merge_homework("anna", {"2026-11-16": [assignment("Altes Blatt", due="2026-11-18", subject="Physik")]})
        assert not m.child_tasks("anna")
        # imported: one done, one withdrawn later, one without date given on Friday
        m._merge_homework("anna", {"2026-11-26": [assignment("Plakat", due="2026-12-01"),
                                                   assignment("Vokabeln", due="2026-11-30", subject="Englisch")],
                                   "2026-11-27": [assignment("Lesen", due=None, subject="Deutsch")]})
        tasks = {t["subject"]: t for t in m.child_tasks("anna")}
        m.update_task(tasks["Englisch"]["id"], status="erledigt")
        m._merge_homework("anna", {"2026-11-26": [assignment("Plakat", due="2026-12-01")]})   # Vokabeln withdrawn
        # an older open task whose day has left the stored window
        old = m._ensure_task("hausaufgabe-oldtask", None, title="Geschichte: Referat", type_="aufgabe",
                             due="2026-12-10", source="klassenbuch", details="Referat")
        old.update(child="anna", given="2026-09-30", subject="Geschichte", homework_text="Referat")
        history = m.homework_history("anna")
    rows = {h["subject"]: h for h in history}
    assert [h["subject"] for h in history] == ["Physik", "Deutsch", "Englisch", "Kunst", "Geschichte"]   # by deadline
    assert rows["Physik"]["task_id"] is None and not rows["Physik"]["done"]
    assert rows["Deutsch"]["due"] is None and rows["Deutsch"]["deadline"] == "2026-11-30"    # Friday -> Monday
    assert rows["Kunst"]["url"] == "https://bspgym.eltern-portal.org/service/klassenbuch?cur_date=26.11.2026"
    assert rows["Geschichte"]["given"] == "2026-09-30" and rows["Geschichte"]["task_id"] == "hausaufgabe-oldtask"
    # withdrawn by the teacher: still listed (from its task), marked, with the parent's status
    assert rows["Englisch"]["removed"] and rows["Englisch"]["done"]
    m.complete_task(tasks["Kunst"]["id"], True)
    assert {h["subject"]: h for h in m.homework_history("anna")}["Kunst"]["done"]

    cal = HomeworkCalendar(m, "anna")
    cal.hass = hass
    events = await cal.async_get_events(hass, datetime(2026, 11, 1, tzinfo=timezone.utc),
                                        datetime(2026, 12, 31, tzinfo=timezone.utc))
    by_summary = {e.summary: e for e in events}
    assert "📚 Physik: Altes Blatt" in by_summary
    assert "✅ Kunst: Plakat" in by_summary
    assert "✅ Englisch: Vokabeln (nicht mehr eingetragen)" in by_summary
    lesen = by_summary["📚 Deutsch: Lesen"]
    assert lesen.start == date(2026, 11, 30)
    assert "Ohne Datum, angezeigt am nächsten Schultag" in lesen.description
    assert "Aufgegeben: 27.11.2026" in lesen.description and "Lehrkraft: Frau Beispiel" in lesen.description
    # a week's window shows only that week
    week = await cal.async_get_events(hass, datetime(2026, 11, 16, tzinfo=timezone.utc),
                                      datetime(2026, 11, 22, tzinfo=timezone.utc))
    assert [e.summary for e in week] == ["📚 Physik: Altes Blatt"]


async def test_homework_calendar_without_homework(hass: HomeAssistant, manager):
    """Children without class-register homework have an empty usable calendar."""
    from custom_components.eltern_portal_schulmanager.calendar import HomeworkCalendar

    assert not manager._homework_due("demo")
    assert manager.homework_history("anna") == []
    cal = HomeworkCalendar(manager, "anna")
    cal.hass = hass
    assert cal.event is None
    assert await cal.async_get_events(hass, dt_util.now(), dt_util.now() + timedelta(days=7)) == []


def test_homework_history_preserves_same_subject_occurrences(manager):
    """Two lessons of one subject retain their own task IDs and completion state."""
    now = datetime(2026, 11, 27, 12, tzinfo=timezone.utc)
    with patch("custom_components.eltern_portal_schulmanager.manager.dt_util.now", return_value=now):
        manager._merge_homework("anna", {"2026-11-27": [
            assignment("Erstes Blatt", due="2026-11-30", subject="Mathematik"),
            assignment("Zweites Blatt", due="2026-11-30", subject="Mathematik"),
        ]})
    tasks = {t["homework_text"]: t for t in manager.child_tasks("anna")}
    manager.complete_task(tasks["Zweites Blatt"]["id"], True)
    history = {h["text"]: h for h in manager.homework_history("anna")}
    assert len(history) == 2
    for text, task in tasks.items():
        assert history[text]["task_id"] == task["id"]
    assert not history["Erstes Blatt"]["done"]
    assert history["Zweites Blatt"]["done"]
