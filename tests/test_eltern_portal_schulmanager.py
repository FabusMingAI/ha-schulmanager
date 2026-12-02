"""Tests für „Eltern Portal Manager Bavaria“ in einer echten Home-Assistant-Testinstanz."""

from __future__ import annotations

from datetime import date, datetime, timedelta
import asyncio
import io
import json
import pathlib
from unittest.mock import patch

import pytest
from pypdf import PdfWriter
from pypdf.generic import NameObject

from homeassistant import config_entries
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

from pytest_homeassistant_custom_component.common import MockConfigEntry, async_capture_events

from custom_components.eltern_portal_schulmanager.const import DOMAIN
from custom_components.eltern_portal_schulmanager.portal import (
    PortalAttachment,
    PortalChild,
    PortalFile,
    PortalItem,
    PortalResult,
)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(hass, enable_custom_integrations):
    # Entity-IDs in den Tests sind deutsch (z. B. todo.schule_anna_aufgaben)
    hass.config.language = "de"
    yield


@pytest.fixture
def media_dir(hass: HomeAssistant, tmp_path):
    hass.config.media_dirs = {"local": str(tmp_path)}
    return tmp_path


def _pdf_bytes(text: str) -> bytes:
    """Kleines PDF mit Text erzeugen (reportlab-frei)."""
    from pypdf import PdfWriter
    from pypdf.generic import (
        DecodedStreamObject,
        DictionaryObject,
        NameObject,
    )

    writer = PdfWriter()
    page = writer.add_blank_page(width=595, height=842)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})}
    )
    stream = DecodedStreamObject()
    lines = "".join(
        f"BT /F1 11 Tf 50 {800 - 16 * n} Td ({line}) Tj ET\n"
        for n, line in enumerate(text.split("\n"))
    )
    stream.set_data(lines.encode("latin-1"))
    page[NameObject("/Contents")] = writer._add_object(stream)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _fake_result(today: date, with_pdf: bool = True) -> PortalResult:
    sent = datetime.combine(today - timedelta(days=1), datetime.min.time())
    letter = PortalItem(
        uid="bspgym-7-elternbrief-501",
        kind="elternbrief",
        title="Klassenfahrt Berchtesgaden 8b",
        body="Bitte beachten Sie den angehängten Brief.",
        sent=sent,
        url="https://bspgym.eltern-portal.org/aktuelles/elternbriefe",
        version="v1",
        attachments=[PortalAttachment("Klassenfahrt", "aktuelles/get_file/?repo=501&csrf=x")],
        meta={"nummer": "#12", "empfang_bestaetigt": False, "verteiler": "8b"},
    )
    if with_pdf:
        due = (today + timedelta(days=3)).strftime("%d.%m.%Y")
        letter.files = [
            PortalFile(
                "Klassenfahrt.pdf",
                _pdf_bytes(
                    "Liebe Eltern,\nbitte ueberweisen Sie 185,00 EUR\n"
                    f"bis spaetestens {due} auf das Schulkonto."
                ),
                "application/pdf",
            )
        ]
    message = PortalItem(
        uid="bspgym-7-nachricht-11_3",
        kind="nachricht",
        title="Mathe-Hausaufgaben",
        body="— Frau Huber:\nAnna hat dreimal die Hausaufgaben vergessen.",
        sent=sent,
        sender="Huber, StRin",
        url="https://bspgym.eltern-portal.org/meldungen/kommunikation_fachlehrer/11/3",
        version="m1",
    )
    old = PortalItem(
        uid="bspgym-7-elternbrief-100",
        kind="elternbrief",
        title="Alter Brief",
        body="Info vom letzten Schuljahr",
        sent=sent - timedelta(days=90),
        url="https://bspgym.eltern-portal.org/aktuelles/elternbriefe",
        version="o1",
        meta={"empfang_bestaetigt": True},
    )
    child = PortalChild(
        student_id="7",
        fullname="Anna Muster (8b)",
        firstname="Anna",
        classname="8b",
        items=[letter, message, old],
        appointments=[
            {
                "uid": "bspgym-7-termin-1",
                "title": "SA Mathematik",
                "start": dt_util.start_of_local_day(today + timedelta(days=5)),
                "end": dt_util.start_of_local_day(today + timedelta(days=5)) + timedelta(hours=2),
            }
        ],
    )
    return PortalResult(
        school="bspgym",
        school_name="Beispiel-Gymnasium",
        base_url="https://bspgym.eltern-portal.org/",
        children=[child],
    )


async def test_config_flow_demo(hass: HomeAssistant) -> None:
    """Einrichtung mit der Demo-Schule (kein Netz nötig) inkl. Link-Erkennung."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"school": "https://demo.eltern-portal.org?username=a%40b.de", "username": "A@b.de", "password": "x"},
    )
    assert result["type"] is FlowResultType.MENU
    with patch("custom_components.eltern_portal_schulmanager.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"next_step_id": "finish"}
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    portal = result["data"]["portals"][0]
    assert portal["school"] == "demo"
    assert portal["school_name"] == "Gymnasium Demo"
    assert portal["username"] == "a@b.de"


async def test_demo_setup_rules(hass: HomeAssistant, media_dir) -> None:
    """Komplette Einrichtung gegen das Demo-Portal, Auswertung ohne KI."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"portals": [{"school": "demo", "school_name": "Demo", "username": "", "password": ""}]},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    m = entry.runtime_data
    for _ in range(20):
        if not m._pending():
            break
        await hass.async_block_till_done()
    assert "erika" in m.children
    assert hass.states.get("sensor.schule_erika_status") is not None
    assert hass.states.get("todo.schule_erika_aufgaben") is not None
    assert hass.states.get("calendar.schule_erika_kalender") is not None
    assert all(i["analysis"]["status"] == "fertig" for i in m.items.values())
    print({k: (v["kind"], v["analysis"]) for k, v in m.items.items()})
    await hass.config_entries.async_unload(entry.entry_id)


async def test_full_flow_ai_files_reminders(hass: HomeAssistant, media_dir) -> None:
    """Neue Mitteilung mit PDF -> Ablage -> KI -> Aufgaben -> Push -> Erinnerung -> Erledigt."""
    await async_setup_component(hass, "http", {})
    today = dt_util.now().date()
    due = (today + timedelta(days=3)).isoformat()

    notified: list[dict] = []

    async def fake_notify(call: ServiceCall) -> None:
        notified.append(dict(call.data))

    hass.services.async_register("notify", "mobile_app_handy_1", fake_notify)

    prompts: list[str] = []

    async def fake_ai(call: ServiceCall):
        prompts.append(call.data["instructions"])
        if "Klassenfahrt" in call.data["instructions"]:
            data = {
                "zusammenfassung": "Klassenfahrt nach Berchtesgaden, 185 € bis zum Termin überweisen.",
                "kategorie": "zahlung",
                "dringlichkeit": "hoch",
                "aufgaben": [
                    {"titel": "Klassenfahrt bezahlen", "typ": "zahlung", "faellig": due,
                     "betrag": "185,00", "empfaenger": "Förderverein", "iban": "DE02 1203 0000 0000 2020 51",
                     "verwendungszweck": "KF 8b Anna", "details": None},
                ],
                "termine": [{"titel": "Abfahrt Klassenfahrt", "datum": (today + timedelta(days=20)).isoformat(),
                             "uhrzeit": "7:30", "ort": "Schulhof"}],
            }
            return {"data": "```json\n" + json.dumps(data, ensure_ascii=False) + "\n```"}
        return {"data": {"zusammenfassung": "Hausaufgaben fehlen.", "kategorie": "info",
                         "dringlichkeit": "mittel", "aufgaben": [], "termine": []}}

    hass.services.async_register(
        "ai_task", "generate_data", fake_ai, supports_response=SupportsResponse.ONLY
    )

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"portals": [{"school": "bspgym", "school_name": "Beispiel", "username": "x@y.de", "password": "p"}]},
        options={"ai_task_entity": "ai_task.claude", "notify_services": ["mobile_app_handy_1"], "reminder_days": "3,1,0"},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    new_item_events = async_capture_events(hass, "eltern_portal_schulmanager_new_item")
    # Erster Abruf: Erst-Import (keine Einzel-Pushes); zweiter Abruf liefert den neuen Brief
    first = _fake_result(today)
    first.children[0].items = [first.children[0].items[2]]  # nur alter Brief
    calls = {"n": 0}

    async def fake_fetch(self, need_download=None, teachers=False):
        calls["n"] += 1
        res = first if calls["n"] == 1 else _fake_result(today)
        if need_download:
            for c in res.children:
                for it in c.items:
                    if not need_download(it):
                        it.files = []
        return res

    with patch("custom_components.eltern_portal_schulmanager.portal.SchulPortal.async_fetch", fake_fetch):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        m = entry.runtime_data
        assert m.items["bspgym-7-elternbrief-100"]["analysis"]["status"] == "archiv"
        await m.async_refresh()
        await hass.async_block_till_done()
        for _ in range(100):
            if not m._pending() and any(e.data["item_uid"] == "bspgym-7-elternbrief-501" for e in new_item_events):
                break
            await asyncio.sleep(0.01)
            await hass.async_block_till_done()

    letter = m.items["bspgym-7-elternbrief-501"]
    # Event für Automationen mit gültigem Namen und Daten
    ev = next(e for e in new_item_events if e.data["item_uid"] == "bspgym-7-elternbrief-501")
    assert ev.data["urgency"] == "hoch"
    assert ev.data["tasks"] and "Klassenfahrt" in ev.data["tasks"][0]
    # Datei abgelegt + Text gelesen
    assert letter["files"], letter
    path = letter["files"][0]["path"]
    assert path.startswith("eltern_portal_schulmanager/Anna/")
    assert (media_dir / path).exists()
    assert "185,00 EUR" in letter["text"]
    assert any("185,00 EUR" in p for p in prompts)
    # Aufgabe aus KI
    task = next(t for t in m.tasks.values() if t["type"] == "zahlung")
    assert task["amount"] == 185.0 and task["due"] == due and task["iban"] == "DE02120300000000202051"
    # Sensoren
    st = hass.states.get("sensor.schule_anna_status")
    assert st.state == "rot"  # dringende ungelesene Mitteilung
    assert float(hass.states.get("sensor.schule_anna_offene_zahlungen").state) == 185.0
    assert hass.states.get("sensor.schule_anna_nachste_frist").state == due
    assert hass.states.get("todo.schule_anna_aufgaben").state == "1"
    url = st.attributes["mitteilungen"][0]["dateien"][0]["url"]
    assert "authSig=" in url
    # Legacy AI responses without explicit evidence require confirmation.
    for proposed in m.schedule_entries("anna"):
        if proposed["title"] == "Abfahrt Klassenfahrt":
            m.schedule_action("anna", proposed["uid"], "confirm")
    resp = await hass.services.async_call(
        "calendar", "get_events",
        {"entity_id": "calendar.schule_anna_kalender", "duration": {"days": 30}},
        blocking=True, return_response=True,
    )
    summaries = [e["summary"] for e in resp["calendar.schule_anna_kalender"]["events"]]
    assert any("Frist: Klassenfahrt bezahlen" in s for s in summaries), summaries
    assert any("Abfahrt Klassenfahrt" in s for s in summaries)
    assert any("SA Mathematik" in s for s in summaries)
    # Push für neue Mitteilungen (nicht für den Erst-Import des alten Briefs)
    titles = [n["title"] for n in notified]
    assert any("Anna · Elternbrief" in t for t in titles), titles
    assert not any("Alter Brief" in n["message"] for n in notified)
    push = next(n for n in notified if "Elternbrief" in n["title"])
    assert "185,00 €" in push["message"]
    # Erinnerung 3 Tage vorher, nur einmal
    notified.clear()
    assert await m.async_send_reminders() == 1
    assert await m.async_send_reminders() == 0
    assert "Fällig in 3 Tagen" in notified[0]["message"]
    action = notified[0]["data"]["actions"][0]["action"]
    # "Erledigt" aus der Handy-Benachrichtigung
    hass.bus.async_fire("mobile_app_notification_action", {"action": action})
    await hass.async_block_till_done()
    assert m.tasks[task["id"]]["status"] == "erledigt"
    assert float(hass.states.get("sensor.schule_anna_offene_zahlungen").state) == 0
    # Gelesen markieren -> Ampel
    await hass.services.async_call(DOMAIN, "mark_read", {"child": "anna"}, blocking=True)
    assert hass.states.get("sensor.schule_anna_status").state in ("gruen", "gelb")
    # Datei über die gesicherte Ansicht abrufbar, ohne Signatur nicht
    from custom_components.eltern_portal_schulmanager import SchulFileView

    # Übersicht für Sprachassistent / Skripte
    ov = await hass.services.async_call(DOMAIN, "get_overview", {}, blocking=True, return_response=True)
    assert "Anna" in ov["digest"]
    # Todo: eigene Aufgabe über die To-do-Liste anlegen und abhaken
    await hass.services.async_call(
        "todo", "add_item",
        {"entity_id": "todo.schule_anna_aufgaben", "item": "Turnbeutel kaufen", "due_date": due},
        blocking=True,
    )
    items = await hass.services.async_call(
        "todo", "get_items", {"entity_id": "todo.schule_anna_aufgaben"},
        blocking=True, return_response=True,
    )
    names = [i["summary"] for i in items["todo.schule_anna_aufgaben"]["items"]]
    assert any("Turnbeutel kaufen" in n for n in names), names
    await hass.services.async_call(
        "todo", "update_item",
        {"entity_id": "todo.schule_anna_aufgaben", "item": next(n for n in names if "Turnbeutel" in n), "status": "completed"},
        blocking=True,
    )
    assert any(t["title"] == "Turnbeutel kaufen" and t["status"] == "erledigt" for t in m.tasks.values())
    # Digest
    notified.clear()
    await hass.services.async_call(DOMAIN, "send_digest", {}, blocking=True)
    assert notified and "Anna" in notified[0]["message"]
    print(notified[0]["message"])
    # Neustart: Daten bleiben erhalten
    await hass.config_entries.async_unload(entry.entry_id)
    with patch("custom_components.eltern_portal_schulmanager.portal.SchulPortal.async_fetch", fake_fetch):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    assert entry.runtime_data.tasks[task["id"]]["status"] == "erledigt"
    await hass.config_entries.async_unload(entry.entry_id)
    _ = (SchulFileView, PdfWriter, NameObject)


async def test_rules_without_ai(hass: HomeAssistant) -> None:
    from custom_components.eltern_portal_schulmanager.analyzer import analyze_rules

    r = analyze_rules(
        {
            "title": "Wandertag",
            "body": "Bitte geben Sie die Einverständniserklärung bis Freitag, 10.10. zurück. "
            "Kosten: 12,50 € in bar.",
            "sent_date": date(2026, 10, 1),
        }
    )
    assert r["tasks"][0]["amount"] == 12.5
    assert r["tasks"][0]["due"] == "2026-10-10"


async def test_file_view_signed(hass: HomeAssistant, media_dir, hass_client_no_auth) -> None:
    """Abgelegte PDFs sind nur über signierte Links erreichbar."""
    await async_setup_component(hass, "http", {})
    today = dt_util.now().date()

    async def fake_fetch(self, need_download=None, teachers=False):
        return _fake_result(today)

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"portals": [{"school": "bspgym", "school_name": "M", "username": "x", "password": "p"}]},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    with patch("custom_components.eltern_portal_schulmanager.portal.SchulPortal.async_fetch", fake_fetch):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    st = hass.states.get("sensor.schule_anna_status")
    letter = next(i for i in st.attributes["mitteilungen"] if i["dateien"])
    url = letter["dateien"][0]["url"]
    client = await hass_client_no_auth()
    import threading
    from custom_components.eltern_portal_schulmanager import _attachment_path

    loop_thread = threading.get_ident()

    def checked_path(path, root):
        assert threading.get_ident() != loop_thread
        return _attachment_path(path, root)

    with patch("custom_components.eltern_portal_schulmanager._attachment_path", new=checked_path):
        resp = await client.get(url)
        assert resp.status == 200
        assert (await resp.read()).startswith(b"%PDF")
    # Fehlende Dateien, Verzeichnisse und Ausbrüche (auch per Symlink) bleiben gesperrt.
    m = entry.runtime_data
    source = next(i for i in m.items.values() if i["files"])
    meta = source["files"][0]
    original = meta["path"]
    sibling = media_dir.with_name(media_dir.name + "-outside")
    sibling.mkdir()
    outside = sibling / "secret.pdf"
    outside.write_bytes(b"private")
    link = media_dir / "escape.pdf"
    link.symlink_to(outside)
    for candidate in (str(outside), "../" + sibling.name + "/secret.pdf", "escape.pdf", "missing.pdf", "."):
        meta["path"] = candidate
        resp = await client.get(url)
        assert resp.status == 404, candidate
    meta["path"] = original
    resp = await client.get(url.split("?")[0])
    assert resp.status == 401
    # Regel-Erkennung (ohne KI) hat Betrag + Frist aus dem PDF gelesen
    m = entry.runtime_data
    pay = [t for t in m.tasks.values() if t["type"] == "zahlung"]
    assert pay and pay[0]["amount"] == 185.0, m.tasks
    await hass.config_entries.async_unload(entry.entry_id)


async def test_portal_parsing_links() -> None:
    """Download-Links von Briefen und Nachrichten-Anhänge werden erkannt."""
    import aiohttp
    from custom_components.eltern_portal_schulmanager.portal import SchulPortal
    from pyelternportal.student import Student

    async with aiohttp.ClientSession() as s:
        p = SchulPortal(s, "demo", "", "")
        p._student = Student("1", "Max Muster (6c)")
        html = (
            "<table><tr><td>#7</td><td id='empf_77'>Empfang noch nicht bestätigt.</td></tr>"
            "<tr><td colspan='2'><a href='aktuelles/get_file/?repo=77&csrf=abc' onclick='eb_bestaetigung(77);' "
            "class='link_nachrichten' target='_blank'><h4>Wandertag</h4> 30.09.2026 12:01</a>"
            "<br /><span style='font-size: 8pt;'>Klasse/n: 6c</span><br />Bitte Rückmeldung.</td></tr></table>"
        )
        await p.async_letter_parse(html)
        assert p._letter_links == {"77": "aktuelles/get_file/?repo=77&csrf=abc"}
        assert p._student.letters[0].new is True
        detail = (
            '<div class="ui grid" id="message-thread-grid">'
            '<div class="row"><div><strong>Betreff:</strong></div><div><strong>Schulaufgabe</strong></div></div>'
            '<div class="row"><div><strong>Frau Huber:</strong><br/>(30.09.2026)</div>'
            '<div><div class="ui segment">Anbei die Ergebnisse.<br/>'
            '<a href="meldungen/get_file/?f=55&amp;csrf=x">Ergebnis.pdf</a></div></div></div></div>'
        )
        subj, body, atts = p._parse_message_detail(detail)
        assert subj == "Schulaufgabe"
        assert "Anbei die Ergebnisse" in body and "Frau Huber" in body
        assert atts[0].name == "Ergebnis.pdf" and "f=55" in atts[0].href


async def test_options_flow(hass: HomeAssistant, media_dir) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"portals": [{"school": "demo", "school_name": "Demo", "username": "", "password": ""}]},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "settings"})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"benachrichtigungen": {"notify_services": ["mobile_app_handy_2"], "reminder_days": "2,0", "digest_time": "07:00:00"}},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    # gespeichert wird weiterhin flach, nicht nach Abschnitten
    assert "benachrichtigungen" not in entry.options and entry.options["digest_time"] == "07:00:00"
    await hass.async_block_till_done()
    assert entry.options["notify_services"] == ["mobile_app_handy_2"]
    assert entry.runtime_data.opt("reminder_days") == "2,0"
    # Schule hinzufügen (zweites Demo-Portal ist dieselbe Kennung -> Fehler)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "add_portal"})
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"school": "demo", "username": "a@b.de", "password": "x"}
    )
    assert result["errors"] == {"school": "already_added"}
    await hass.config_entries.async_unload(entry.entry_id)


async def test_dashboard_templates_render(hass: HomeAssistant, media_dir) -> None:
    """Die Markdown-Vorlagen des Dashboards rendern mit echten Zuständen."""
    import pathlib
    import yaml
    from homeassistant.helpers.template import Template

    await async_setup_component(hass, "http", {})
    today = dt_util.now().date()

    async def fake_fetch(self, need_download=None, teachers=False):
        return _fake_result(today)

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"portals": [{"school": "bspgym", "school_name": "M", "username": "x", "password": "p"}]},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    with patch("custom_components.eltern_portal_schulmanager.portal.SchulPortal.async_fetch", fake_fetch):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    dash = yaml.safe_load(pathlib.Path("dashboard/eltern_portal_schulmanager_dashboard.yaml").read_text())
    cards = dash["views"][0]["sections"][0]["cards"]
    for card in cards:
        if card["type"] == "markdown":
            out = Template(card["content"], hass).async_render(parse_result=False)
            print(out)
            assert "Klassenfahrt" in out
    await hass.config_entries.async_unload(entry.entry_id)


async def test_websocket_and_task_status(hass: HomeAssistant, media_dir, hass_ws_client, hass_client) -> None:
    """Karte: Daten, Details mit PDF, Status in Arbeit, Kommentar."""
    await async_setup_component(hass, "http", {})
    today = dt_util.now().date()

    async def fake_fetch(self, need_download=None, teachers=False):
        return _fake_result(today)

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"portals": [{"school": "bspgym", "school_name": "M", "username": "x", "password": "p"}]},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    with patch("custom_components.eltern_portal_schulmanager.portal.SchulPortal.async_fetch", fake_fetch):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "eltern_portal_schulmanager/subscribe"})
    assert (await ws.receive_json())["success"]
    await ws.send_json({"id": 2, "type": "eltern_portal_schulmanager/data"})
    res = (await ws.receive_json())["result"]
    child = res["children"][0]
    assert child["name"] == "Anna" and child["tasks"]
    # Kopfzeile: Version und letzter Abruf; kein Tagesüberblick mehr (seit 0.10.1)
    manifest = json.loads(pathlib.Path("custom_components/eltern_portal_schulmanager/manifest.json").read_text())
    assert res["version"] == manifest["version"] and res["repo_url"].startswith("https://github.com/")
    assert res["last_update"]
    assert "day" not in child
    task = next(t for t in child["tasks"] if t["amount"])
    await ws.send_json({"id": 3, "type": "eltern_portal_schulmanager/task", "task_id": task["id"]})
    detail = (await ws.receive_json())["result"]
    assert detail["item"]["files"][0]["url"].startswith("/api/eltern_portal_schulmanager/datei/")
    assert "185,00 EUR" in detail["item"]["text"]
    # Status „in Arbeit“ + Kommentar
    await hass.services.async_call(
        DOMAIN, "update_task",
        {"task_id": task["id"], "status": "in_arbeit", "comment": "Überweisung vorbereitet"},
        blocking=True,
    )
    ev = await ws.receive_json()
    assert ev["type"] == "event" and ev["event"]["changed"]
    m = entry.runtime_data
    assert m.tasks[task["id"]]["status"] == "in_arbeit"
    assert m.tasks[task["id"]]["comment"] == "Überweisung vorbereitet"
    # bleibt offen (zählt mit, wird weiter erinnert) und erscheint in der To-do-Liste mit ⏳
    assert hass.states.get("sensor.schule_anna_offene_aufgaben").state == "1"
    items = await hass.services.async_call(
        "todo", "get_items", {"entity_id": "todo.schule_anna_aufgaben"}, blocking=True, return_response=True
    )
    it = items["todo.schule_anna_aufgaben"]["items"][0]
    assert it["summary"].startswith("⏳") and "Überweisung vorbereitet" in it["description"]
    # Abhaken in der To-do-Liste -> erledigt; wieder öffnen -> offen
    await hass.services.async_call(
        "todo", "update_item", {"entity_id": "todo.schule_anna_aufgaben", "item": it["uid"], "status": "completed"}, blocking=True
    )
    assert m.tasks[task["id"]]["status"] == "erledigt"
    await hass.services.async_call(DOMAIN, "update_task", {"task_id": task["id"], "status": "offen"}, blocking=True)
    assert m.tasks[task["id"]]["status"] == "offen"
    # Karte wird ausgeliefert
    client = await hass_client()
    resp = await client.get("/eltern_portal_schulmanager_static/eltern-portal-schulmanager-card.js")
    assert resp.status == 200 and "eltern-portal-schulmanager-card" in await resp.text()
    await hass.config_entries.async_unload(entry.entry_id)


async def test_card_registered_as_lovelace_resource(hass: HomeAssistant, hass_client_no_auth) -> None:
    """Karte und Icon funktionieren ohne www; alte Ressourcen werden ersetzt."""
    from custom_components.eltern_portal_schulmanager import _async_register_resource
    from custom_components.eltern_portal_schulmanager.const import (
        CARD_URL, ICON_URL, LEGACY_LOCAL_CARD_URL,
    )

    assert await async_setup_component(hass, "lovelace", {})
    res = hass.data["lovelace"].resources
    await res.async_load()
    res.loaded = True
    await res.async_create_item({"res_type": "module", "url": f"{LEGACY_LOCAL_CARD_URL}?v=old"})
    await res.async_create_item({"res_type": "module", "url": f"{CARD_URL}?v=duplicate"})
    await res.async_create_item({"res_type": "module", "url": "/unrelated.js"})
    # Update von 0.14.0–0.14.2: Ressourcen und Kopien werden bereinigt.
    copies = pathlib.Path(hass.config.path("www", DOMAIN))
    copies.mkdir(parents=True)
    (copies / "eltern-portal-schulmanager-card.js").write_text("old card")
    (copies / "icon.png").write_bytes(b"old icon")
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()
    items = res.async_items()
    urls = [i["url"] for i in items]
    url = next(u for u in urls if u.startswith(f"{CARD_URL}?v="))
    assert len(items) == 2 and "/unrelated.js" in urls
    assert not any(u.startswith(LEGACY_LOCAL_CARD_URL) for u in urls)
    assert not pathlib.Path(hass.config.path("www", DOMAIN)).exists()
    # Wiederholtes Eintragen erzeugt keine Duplikate.
    assert await _async_register_resource(hass, url.split("?v=")[1])
    assert res.async_items() == items
    # Öffentlich sind ausschließlich die mitgelieferten statischen Dateien.
    client = await hass_client_no_auth()
    resp = await client.get(url)
    assert resp.status == 200 and "javascript" in resp.content_type
    assert "eltern-portal-schulmanager-card" in await resp.text()
    resp = await client.get(ICON_URL)
    assert resp.status == 200 and resp.content_type == "image/png"
    assert (await resp.read()).startswith(b"\x89PNG")


async def _dashboard_once(hass: HomeAssistant, ready, timeout: float = 8.0):
    """Wait until the "Schule" dashboard satisfies ready(cfg): the integration rebuilds it
    2 s after each (re)load, so a fixed sleep just above that races a slower reload."""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while True:
        await hass.async_block_till_done()
        dashes = hass.data["lovelace"].dashboards
        cfg = None
        if "dashboard-schule" in dashes:
            try:
                cfg = await dashes["dashboard-schule"].async_load(False)
            except Exception:  # noqa: BLE001 - not written yet
                cfg = None
        if cfg is not None and ready(cfg):
            return cfg
        if loop.time() > deadline:
            raise AssertionError(f"dashboard not ready: {cfg}")
        await asyncio.sleep(0.2)


async def test_dashboard_tabs_single_and_protection(hass: HomeAssistant, media_dir) -> None:
    """Dashboard „Schule“: Reiter je Kind, Umschalten, Schutz eigener Änderungen."""
    import os

    from homeassistant.setup import async_setup_component

    from custom_components.eltern_portal_schulmanager import dashboard as dash_mod

    os.makedirs(hass.config.path("www"), exist_ok=True)
    assert await async_setup_component(hass, "lovelace", {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"portals": [{"school": "demo", "school_name": "Demo", "username": "", "password": ""}]},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    m = entry.runtime_data
    cfg = await _dashboard_once(hass, lambda c: len(c.get("views", [])) == 1 + len(m.children))
    dashes = hass.data["lovelace"].dashboards
    titles = [v["title"] for v in cfg["views"]]
    assert titles[0] == "Übersicht" and len(titles) == 1 + len(m.children), titles
    overview = json.dumps(cfg["views"][0])
    assert "custom:eltern-portal-schulmanager-agenda" in overview
    assert "custom:eltern-portal-schulmanager-termine" not in overview
    assert "custom:eltern-portal-schulmanager-card" not in overview
    # Timetables are now rendered inside the unified card's first tab.
    assert cfg["views"][0]["sections"][0]["column_span"] == 2
    assert cfg["views"][0]["sections"][0]["cards"] == [{
        "type": "custom:eltern-portal-schulmanager-agenda", "grid_options": {"columns": 24}
    }]
    assert "custom:eltern-portal-schulmanager-stundenplan" not in overview
    assert "sensor.schule_erika_status" not in overview
    assert cfg["views"][1]["sections"][0]["cards"][0] == {
        "type": "custom:eltern-portal-schulmanager-agenda", "child": "erika", "grid_options": {"columns": 24}
    }
    assert len(cfg["views"][1]["sections"]) == 2
    assert all("header" not in view for view in cfg["views"])
    assert all(view["sections"][-1]["cards"][0]["type"] == "custom:eltern-portal-schulmanager-header" for view in cfg["views"])

    # eigene Änderung bleibt erhalten
    cfg["views"].append({"title": "Eigene Ansicht", "cards": []})
    await dashes["dashboard-schule"].async_save(cfg)
    assert not await dash_mod.async_apply(hass, m)
    assert len((await dashes["dashboard-schule"].async_load(False))["views"]) == len(titles) + 1

    # bewusste Wahl „Eine Seite“ in den Einstellungen überschreibt
    hass.config_entries.async_update_entry(entry, options={**entry.options, "dashboard": "single"})
    cfg = await _dashboard_once(hass, lambda c: len(c.get("views", [])) == 1)
    m = entry.runtime_data
    assert len(cfg["views"]) == 1 and "schulmanager-agenda" in json.dumps(cfg)
    assert sum(c["type"] == "custom:eltern-portal-schulmanager-agenda" for section in cfg["views"][0]["sections"] for c in section["cards"]) == 1

    # „Nicht verwalten“ fasst nichts an
    hass.config_entries.async_update_entry(entry, options={**entry.options, "dashboard": "off"})
    await asyncio.sleep(2.2)  # Dashboard wird kurz nach dem Start erzeugt
    for _ in range(5):
        await hass.async_block_till_done()
    assert not await dash_mod.async_apply(hass, entry.runtime_data, force=True)
    await hass.config_entries.async_unload(entry.entry_id)


_SUBST_HTML = """
<div id="asam_content"><div class="main_center">
<div class="list bold full_width text_center">Mo., {d0} - KW 41</div>
<table class="table"><tbody>
<tr class="vp_plan_head"><td>Std.</td><td>Betrifft</td><td>Vertretung</td><td>Fach</td><td>Raum</td><td>Info</td></tr>
<tr><td>3.</td><td>Huber</td><td>Maier</td><td><span style="text-decoration: line-through;">&nbsp;M&nbsp;</span> D</td><td>104</td><td></td></tr>
<tr><td>5.-6.</td><td>Huber</td><td>---</td><td>E</td><td></td><td>entfällt</td></tr>
<tr><td>2.</td><td>Kurz</td><td></td><td>B</td><td>N12</td><td>Raumänderung</td></tr>
</tbody></table>
<div class="list bold full_width text_center">Di., {d1} - KW 41</div>
<table class="table"><tbody>
<tr class="vp_plan_head"><td>Std.</td><td>Betrifft</td><td>Vertretung</td><td>Fach</td><td>Raum</td><td>Info</td></tr>
<tr><td colspan="6">Keine Vertretungen</td></tr>
</tbody></table>
<div>Stand: 05.10.2026 07:15</div>
</div></div>
"""


async def test_portal_parsing_timetable_substitutions() -> None:
    """Stundenplan mit Uhrzeiten, Vertretungsplan mit Entfall, Raumänderung, altem Fach."""
    from pyelternportal.demo import DEMO_HTML_LESSON

    from custom_components.eltern_portal_schulmanager.portal import parse_substitutions, parse_timetable

    plan = parse_timetable(DEMO_HTML_LESSON)
    first = plan[0]
    assert first == {
        "weekday": 1, "lesson": "1", "start": "08:10", "end": "08:55", "subject": "Ku", "room": "OG2_24"
    }
    assert {x["weekday"] for x in plan} == {1, 2, 3, 4, 5}
    res = parse_substitutions(_SUBST_HTML.format(d0="05.10.2026", d1="06.10.2026"))
    assert res["available"] and len(res["days"]) == 2
    e1, e2, e3 = res["days"][0]["entries"]
    assert e1["subject"] == "D" and e1["old_subject"] == "M" and e1["kind"] == "vertretung"
    assert e2["lesson"] == "5-6"
    assert e2["kind"] == "entfall"
    assert e3["kind"] == "raum"
    assert res["days"][1] == {"date": "2026-10-06", "entries": []}
    assert parse_substitutions("<html><body>Login</body></html>")["available"] is False


async def test_timetable_substitutions_flow(
    hass: HomeAssistant, media_dir, hass_ws_client
) -> None:
    """Stundenplan + Vertretungen: Sensoren, Kalender, Push nur bei Neuem, Karte-Daten."""
    from custom_components.eltern_portal_schulmanager.portal import parse_substitutions, parse_timetable
    from pyelternportal.demo import DEMO_HTML_LESSON

    await async_setup_component(hass, "http", {})
    today = dt_util.now().date()
    tomorrow = today + timedelta(days=1)
    html = _SUBST_HTML.format(d0=today.strftime("%d.%m.%Y"), d1=tomorrow.strftime("%d.%m.%Y"))
    state = {"subst": parse_substitutions(html)}

    async def fake_fetch(self, need_download=None, teachers=False):
        res = _fake_result(today)
        res.children[0].timetable = state.get("timetable", parse_timetable(DEMO_HTML_LESSON))
        res.children[0].substitutions = state["subst"]
        return res

    notified: list[dict] = []

    async def fake_notify(call: ServiceCall) -> None:
        notified.append(dict(call.data))

    hass.services.async_register("notify", "handy", fake_notify)
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"portals": [{"school": "bspgym", "school_name": "M", "username": "x", "password": "p"}]},
        options={"notify_services": ["notify.handy"]},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    with patch("custom_components.eltern_portal_schulmanager.portal.SchulPortal.async_fetch", fake_fetch):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        m = entry.runtime_data
        # erster Abruf: keine Vertretungs-Push (nur Einrichtung)
        assert not any("Vertretungsplan" in n.get("title", "") for n in notified)
        st = hass.states.get("sensor.schule_anna_vertretungen")
        assert st.state == "3", st
        assert any("entfällt" in t for t in st.attributes["heute"])
        assert st.attributes["morgen"] == []
        tt = hass.states.get("sensor.schule_anna_stundenplan")
        assert tt is not None and tt.attributes["woche"]["Montag"][0].startswith("1. 08:10 Ku")

        # neue Vertretung für morgen -> genau eine Push
        state["subst"]["days"][1]["entries"].append(
            {"lesson": "1", "teacher": "Kurz", "substitute": "Lang", "subject": "Ph",
             "old_subject": None, "room": "P1", "info": "", "kind": "vertretung"}
        )
        await hass.services.async_call(DOMAIN, "refresh", {}, blocking=True)
        await hass.async_block_till_done()
        pushes = [n for n in notified if "Vertretungsplan" in n.get("title", "")]
        assert len(pushes) == 1 and "Morgen: 1. Std. Ph: Vertretung Lang, Raum P1" in pushes[0]["message"]
        # unverändert -> keine weitere Push
        await hass.services.async_call(DOMAIN, "refresh", {}, blocking=True)
        await hass.async_block_till_done()
        assert len([n for n in notified if "Vertretungsplan" in n.get("title", "")]) == 1
        # geteilte Klasse: zweite Zeile, nur andere Lehrkraft -> ein Eintrag, keine Push
        state["subst"]["days"][1]["entries"].append(
            {"lesson": "1", "teacher": "Breit", "substitute": "Lang", "subject": "Ph",
             "old_subject": None, "room": "P1", "info": "", "kind": "vertretung"}
        )
        await hass.services.async_call(DOMAIN, "refresh", {}, blocking=True)
        await hass.async_block_till_done()
        assert len([n for n in notified if "Vertretungsplan" in n.get("title", "")]) == 1
        st = hass.states.get("sensor.schule_anna_vertretungen")
        assert st.state == "4" and len(st.attributes["morgen"]) == 1
        day1 = m.data["substitutions"]["anna"]["days"][1]["entries"]
        assert len(day1) == 1 and day1[0]["teacher"] == "Kurz, Breit"
        evs = [x for x in m.child_events("anna") if x["uid"].startswith("vertretung-")]
        assert len({x["uid"] for x in evs}) == len(evs)
        assert any("Lehrkräfte laut Plan: Kurz, Breit" in x["hover"] for x in evs)
        # Portal liefert kurzzeitig nichts (z. B. Seite weg) -> alte Daten bleiben
        good = state["subst"]
        state["subst"] = {"available": False, "stand": None, "days": []}
        state["timetable"] = []
        await hass.services.async_call(DOMAIN, "refresh", {}, blocking=True)
        await hass.async_block_till_done()
        assert hass.states.get("sensor.schule_anna_vertretungen").state == "unavailable"
        assert m.data["substitutions"]["anna"]["days"]
        assert m.data["timetable"]["anna"]["lessons"]
        state["subst"] = good
        state.pop("timetable")

    # Kalender: Vertretung mit Uhrzeit aus dem Stundenplan, Entfall als Eintrag
    events = m.child_events("anna")
    subs = [e for e in events if e["uid"].startswith("vertretung-")]
    assert any(e["category"] == "entfall" and "entfällt" in e["summary"] for e in subs)
    ph = next(e for e in subs if "Ph" in e["title"])
    if tomorrow.isoweekday() <= 5:
        assert ph["start"].strftime("%H:%M") == "08:10"
    # Tagesübersicht nennt heutige Änderungen
    assert "entfällt" in m.digest_text()

    # Kartendaten: Termine mit Kategorie + Kurzbeschreibung, Legende, Stundenplan
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "eltern_portal_schulmanager/data"})
    res = (await ws.receive_json())["result"]
    child = res["children"][0]
    cats = {e["category"] for e in child["events"]}
    assert {"schulaufgabe", "entfall", "raum"} <= cats and any(c.startswith("frist_") for c in cats)
    frist = next(e for e in child["events"] if e["task_id"])
    assert frist["hover"] and frist["item_uid"]
    assert res["legend"]["entfall"][0] == "❌" and res["legend"]["frist_zahlung"][0] == "💶"
    assert child["timetable"][0]["start"] == "08:10"
    assert child["substitutions"]["days"][0]["entries"][0]["text"].startswith("3. Std. D")
    await hass.config_entries.async_unload(entry.entry_id)


async def test_sicknotes(hass: HomeAssistant, media_dir, hass_ws_client) -> None:
    """Krankmeldungen: Demo-Portal, Sensor, Kalender (Kategorie krank), leerer Abruf behält Daten."""
    # Demo-Schule liefert eine Krankmeldung für heute
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"portals": [{"school": "demo", "school_name": "Demo", "username": "", "password": ""}]},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    m = entry.runtime_data
    assert m.data["sicknotes"]["erika"], m.data["sicknotes"]
    assert hass.states.get("sensor.schule_erika_krankmeldungen") is not None
    await hass.config_entries.async_unload(entry.entry_id)


async def test_sicknotes_fake_portal(hass: HomeAssistant, media_dir, hass_ws_client) -> None:
    await async_setup_component(hass, "http", {})
    today = dt_util.now().date()
    # Montag bis Mittwoch einer Woche im laufenden Schuljahr
    monday = today - timedelta(days=today.weekday())
    state = {
        "notes": [
            {"start": monday.isoformat(), "end": (monday + timedelta(days=2)).isoformat(), "comment": "Fieber"},
            {"start": "2020-01-13", "end": "2020-01-14", "comment": None},
        ]
    }

    async def fake_fetch(self, need_download=None, teachers=False):
        res = _fake_result(today)
        res.children[0].sicknotes = state["notes"]
        return res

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
        st = hass.states.get("sensor.schule_anna_krankmeldungen")
        # nur das laufende Schuljahr zählt: 3 Schultage
        assert st.state == "3", st
        assert st.attributes["letzte"]["kommentar"] == "Fieber"
        assert len(st.attributes["krankmeldungen"]) == 2
        ev = [e for e in m.child_events("anna") if e["category"] == "krank"]
        assert len(ev) == 2 and ev[0]["icon"] == "🤒" and "Fieber" in ev[0]["hover"] + ev[1]["hover"]
        # leerer Abruf (Seite gerade weg) löscht nichts
        state["notes"] = []
        await hass.services.async_call(DOMAIN, "refresh", {}, blocking=True)
        await hass.async_block_till_done()
        assert hass.states.get("sensor.schule_anna_krankmeldungen").state == "unavailable"
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "eltern_portal_schulmanager/data"})
    res = (await ws.receive_json())["result"]
    assert res["legend"]["krank"][0] == "🤒"
    child = res["children"][0]
    assert child["sicknotes"][0]["comment"] == "Fieber"
    # in der Terminliste stehen nur aktuelle Krankmeldungen (ab gestern)
    assert all(e["date"] >= (today - timedelta(days=1)).isoformat() or e.get("until") for e in child["events"] if e["category"] == "krank")
    m.data["sicknotes"]["anna"].append({"start": today.isoformat(), "end": today.isoformat(), "comment": "Arzttermin"})
    await ws.send_json({"id": 2, "type": "eltern_portal_schulmanager/data"})
    res = (await ws.receive_json())["result"]
    assert any(e["category"] == "krank" and "Arzttermin" in e["hover"] for e in res["children"][0]["events"])
    await hass.config_entries.async_unload(entry.entry_id)


async def test_optional_section_disconnect_keeps_fetch(hass: HomeAssistant, media_dir) -> None:
    """Trennt das Portal bei einem Zusatzbereich die Verbindung, laufen die übrigen Bereiche weiter."""
    import aiohttp

    async def boom(self):
        raise aiohttp.ServerDisconnectedError()

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"portals": [{"school": "demo", "school_name": "Demo", "username": "", "password": ""}]},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    with patch("custom_components.eltern_portal_schulmanager.portal.SchulPortal.async_sicknote_demo", boom):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    m = entry.runtime_data
    assert "erika" in m.children and m.items, "Abruf darf nicht abbrechen"
    assert m.data["timetable"]["erika"]["lessons"]
    assert any("sicknote" in e for e in m.last_errors), m.last_errors
    await hass.config_entries.async_unload(entry.entry_id)


def test_clean_appointment_title() -> None:
    """Termintitel mit Uhrzeit kommen als HTML aus dem Portal (#24)."""
    from custom_components.eltern_portal_schulmanager.portal import clean_appointment_title

    assert clean_appointment_title("14:00 - 16:00<br />5: Lernwerkstatt") == ("5: Lernwerkstatt", "14:00", "16:00")
    assert clean_appointment_title("8:30 - 9:15<br>Elternabend<br>") == ("Elternabend", "08:30", "09:15")
    assert clean_appointment_title("19.00 Uhr<br/>Info &amp; Austausch") == ("Info & Austausch", "19:00", None)
    assert clean_appointment_title("Wandertag<br />Klassen 5–7") == ("Wandertag Klassen 5–7", None, None)
    assert clean_appointment_title("<b>SA</b> in Deutsch (Mü)") == ("SA in Deutsch (Mü)", None, None)
    assert clean_appointment_title("SA in Deutsch (Mü)") == ("SA in Deutsch (Mü)", None, None)
    assert clean_appointment_title("8.30 Uhr Gottesdienst") == ("8.30 Uhr Gottesdienst", None, None)
    assert clean_appointment_title("25:00 - 26:00<br />Ungültig") == ("25:00 - 26:00 Ungültig", None, None)
    assert clean_appointment_title(None) == ("", None, None)
    # Datum mit Punkt ist keine Uhrzeit, mit „Uhr“ oder als Spanne schon
    assert clean_appointment_title("12.10<br />Wandertag") == ("12.10 Wandertag", None, None)
    assert clean_appointment_title("8.30 - 9.15<br />Elternsprechtag") == ("Elternsprechtag", "08:30", "09:15")
    # Maskierte Tags und echtes „<“ als Zeichen
    assert clean_appointment_title("Info &lt;b&gt;neu&lt;/b&gt;") == ("Info neu", None, None)
    assert clean_appointment_title("Nachschrift bei Note &lt; 3") == ("Nachschrift bei Note < 3", None, None)
    # Erneutes Bereinigen ändert nichts (gespeicherte Titel)
    for raw in ("14:00 - 16:00<br />A &amp; B", "Info &lt;b&gt;neu&lt;/b&gt;", "Note &lt; 3", "12.10<br />Wandertag"):
        once = clean_appointment_title(raw)[0]
        assert clean_appointment_title(once)[0] == once


async def test_appointment_html_and_time(hass: HomeAssistant, media_dir) -> None:
    """Termine mit Uhrzeit: keine HTML-Tags, Beginn/Ende aus dem Titel, auch für alte Daten (#24)."""
    from custom_components.eltern_portal_schulmanager.ics import build_ics
    from custom_components.eltern_portal_schulmanager.portal import portal_appointment

    today = dt_util.now().date()
    tomorrow = dt_util.start_of_local_day(today + timedelta(days=1))
    end = tomorrow + timedelta(hours=2)

    timed = portal_appointment("t1", "14:00 - 16:00<br />5: Lernwerkstatt", "14:00 - 16:00<br />5: Lernwerkstatt", "event-info", tomorrow, end)
    assert timed["title"] == "5: Lernwerkstatt" and timed["detail"] is None
    assert (timed["time"], timed["time_end"]) == ("14:00", "16:00") and timed["kind"] == "schule"
    # Uhrzeit nur im langen Titel (pyelternportal hat sie im Kurztitel schon entfernt)
    exam = portal_appointment("t2", "SA in Englisch", "10:00 - 11:30<br />Schulaufgabe in Englisch", "event-important", tomorrow, end)
    assert exam["title"] == "SA in Englisch" and exam["detail"] == "Schulaufgabe in Englisch"
    assert exam["time"] == "10:00" and exam["kind"] == "schulaufgabe"
    plain = portal_appointment("t3", "kLN in Chemie (Sch)", "kLN in Chemie (Sch)", "event-warning", tomorrow, end)
    assert plain["time"] is None and plain["detail"] is None

    async def fake_fetch(self, need_download=None, teachers=False):
        res = _fake_result(today)
        res.children[0].appointments = [timed, exam, plain]
        return res

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"portals": [{"school": "bspgym", "school_name": "M", "username": "x", "password": "p"}]},
        options={"appointment_kinds": ["schulaufgabe", "test", "schule"]},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    with patch("custom_components.eltern_portal_schulmanager.portal.SchulPortal.async_fetch", fake_fetch):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        m = entry.runtime_data
        ev = {e["uid"]: e for e in m.child_events("anna")}
        for e in ev.values():
            assert "<" not in e["summary"] and "<" not in e["hover"]
        t1 = ev["t1"]
        assert t1["title"] == "5: Lernwerkstatt" and t1["summary"].endswith("5: Lernwerkstatt")
        assert isinstance(t1["start"], datetime) and dt_util.as_local(t1["start"]).strftime("%H:%M") == "14:00"
        assert dt_util.as_local(t1["end"]).strftime("%H:%M") == "16:00"
        assert t1["start"].date() == tomorrow.date()
        t2 = ev["t2"]
        assert dt_util.as_local(t2["start"]).strftime("%H:%M") == "10:00" and t2["subject"] == "Englisch"
        assert ev["t3"]["start"] == tomorrow.date()  # ohne Uhrzeit weiter ganztägig
        assert "📝 Morgen: SA in Englisch" in m.digest_text()

        ics = build_ics(t1, "anna", "Anna")
        assert "DTSTART:" in ics and "VALUE=DATE" not in ics.split("DTSTART")[1].split("\n")[0]
        assert "<br" not in ics

        # Daten aus älteren Versionen (ungereinigt gespeichert) werden beim Anzeigen bereinigt
        m.data["appointments"]["anna"] = [
            {"uid": "old", "title": "14:00 - 16:00<br />5: Lernwerkstatt", "detail": None, "kind": "schule",
             "start": tomorrow.isoformat(), "end": end.isoformat()}
        ]
        old = {e["uid"]: e for e in m.child_events("anna")}["old"]
        assert old["title"] == "5: Lernwerkstatt"
        assert dt_util.as_local(old["start"]).strftime("%H:%M") == "14:00"

        state = hass.states.get("calendar.schule_anna_kalender")
        assert state is not None
    await hass.config_entries.async_unload(entry.entry_id)


async def test_appointment_kinds_and_setting(hass: HomeAssistant, media_dir) -> None:
    """Portal-Termine: Standard nur Schulaufgaben und Tests, Termine der Schule per Einstellung."""
    from custom_components.eltern_portal_schulmanager.portal import appointment_kind, appointment_subject

    assert appointment_kind("event-important", "x") == "schulaufgabe"
    assert appointment_kind("event-warning", "x") == "test"
    assert appointment_kind("event-info", "Sommerferien") == "schule"
    assert appointment_kind(None, "kLN in Chemie (Sch)") == "test"
    assert appointment_subject("kLN in Französisch (8_F_8B_Ab) (Ab)") == "Französisch"
    assert appointment_subject("SA in Deutsch (Mü)") == "Deutsch"

    today = dt_util.now().date()
    tomorrow = dt_util.start_of_local_day(today + timedelta(days=1))

    async def fake_fetch(self, need_download=None, teachers=False):
        res = _fake_result(today)
        res.children[0].appointments = [
            {"uid": "a1", "title": "SA in Deutsch (Mü)", "kind": "schulaufgabe", "start": tomorrow, "end": tomorrow + timedelta(hours=2)},
            {"uid": "a2", "title": "kLN in Chemie (Sch)", "kind": "test", "start": tomorrow, "end": tomorrow + timedelta(hours=2)},
            {"uid": "a3", "title": "Sommerferien", "kind": "schule", "start": tomorrow, "end": tomorrow + timedelta(hours=2)},
        ]
        return res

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
        ev = {e["uid"]: e for e in m.child_events("anna")}
        assert ev["a1"]["category"] == "schulaufgabe" and ev["a1"]["icon"] == "📝" and ev["a1"]["subject"] == "Deutsch"
        assert ev["a2"]["category"] == "test" and ev["a2"]["icon"] == "✏️"
        assert "a3" not in ev  # Termine der Schule standardmäßig aus
        assert "📝 Morgen: SA in Deutsch (Mü)" in m.digest_text()

        # Einstellung: auch Termine der Schule, aber keine Tests
        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "settings"})
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"termine": {"appointment_kinds": ["schulaufgabe", "schule"]}}
        )
        await hass.async_block_till_done()
        m = entry.runtime_data
        ev = {e["uid"]: e for e in m.child_events("anna")}
        assert "a3" in ev and ev["a3"]["category"] == "portal" and "a2" not in ev
    await hass.config_entries.async_unload(entry.entry_id)


def test_concerns_class() -> None:
    """Termine anderer Klassen/Jahrgangsstufen erkennen (Beispiele aus echten Portalen, anonymisiert)."""
    from custom_components.eltern_portal_schulmanager.classes import concerns_class

    nine_d = {
        "Grundwissenstest Chemie Jgst. 10": False,
        "1. Wandertag": None,
        "kLN in Französisch (9_F_9D_Ab) (Ab)": True,
        "kLN in Evang. Religionslehre (9_Ev_9ABCDEF_Xy) (Xy)": True,
        "SA in Englisch (9_E_9ABC_Xy)": False,
        "Schullandheim 5b+5c": False,
        "Projekt Bauernhof 8A": False,
        "Wissenschaftswoche 11. Klassen": False,
        "18:00 - 20:00<br />Elternsprechabend 5. Klassen": False,
        "17:00 - 20:00<br />Elternsprechabend 6-13": True,
        "Berufsinformationsmesse für die Jgst. 11 und 12": False,
        "Theater 09:00 - 13:15<br>9Uhr: Jahrgangsstufe 6 – 10:30: Jahrgangsstufe 9": True,
        "Wandertag Klasse 9d – Schloss": True,
        "SA in Deutsch (Mü)": None,
        "3D-Druck AG": None,
    }
    for text, expected in nine_d.items():
        assert concerns_class(text, "9D") is expected, text
    six_a = {
        "Klassenelternabend der Klassen 6 bis 11": True,
        "Modell Europaparlament Jgst. 10": False,
        "Tage der Orientierung 8a+8b": False,
        "Bundesjugendspiele Geräteturnen (6. Klassen)": True,
        "Berufsinformationsabend 11-13": False,
        "Klassenfotos für den Jahresbericht": None,
    }
    for text, expected in six_a.items():
        assert concerns_class(text, "6A") is expected, text
    assert concerns_class("Schullandheim 5b", None) is None
    assert concerns_class("Q11 Kursfahrt Jgst. 11", "11") is True


def test_normalize_summaries() -> None:
    """KI-Zusammenfassung in mehreren Sprachen; erste gewählte Sprache ist die Haupt-Zusammenfassung."""
    from custom_components.eltern_portal_schulmanager.analyzer import normalize, summary_languages

    assert summary_languages(None) == ["de", "en"]
    assert summary_languages(["ca", "de"]) == ["de", "ca"]
    raw = {
        "zusammenfassung": "Wandertag am Freitag.",
        "zusammenfassungen": {"de": "Wandertag am Freitag.", "en": "Hiking day on Friday.", "es": "Excursión el viernes.", "fr": "x"},
    }
    out = normalize(raw, ["de", "en", "es"])
    assert out["summary"] == "Wandertag am Freitag."
    assert out["summaries"] == {"de": "Wandertag am Freitag.", "en": "Hiking day on Friday.", "es": "Excursión el viernes."}
    # ohne Übersetzungen: Haupt-Zusammenfassung landet unter der ersten Sprache
    out = normalize({"zusammenfassung": "Nur Deutsch."}, ["de", "en"])
    assert out["summaries"] == {"de": "Nur Deutsch."}
    out = normalize({"zusammenfassungen": {"en": "Only English."}}, ["en", "ca"])
    assert out["summary"] == "Only English."


async def test_item_status_languages_class_filter(hass: HomeAssistant, media_dir, hass_ws_client) -> None:
    """Status für Mitteilungen, Sprachen der KI-Zusammenfassung, Termine anderer Klassen, Einstellungs-Link."""
    from custom_components.eltern_portal_schulmanager import dashboard as dash_mod

    today = dt_util.now().date()
    tomorrow = dt_util.start_of_local_day(today + timedelta(days=1))
    prompts: list[str] = []

    async def fake_ai(call: ServiceCall):
        prompts.append(call.data["instructions"])
        return {"data": {
            "zusammenfassung": "Hausaufgaben fehlen.",
            "zusammenfassungen": {"de": "Hausaufgaben fehlen.", "en": "Homework missing.", "ca": "Falten deures."},
            "kategorie": "info", "dringlichkeit": "mittel", "aufgaben": [],
            "termine": [
                {"titel": "Elternabend 8b", "datum": (today + timedelta(days=4)).isoformat()},
                {"titel": "Schullandheim 5a+5b", "datum": (today + timedelta(days=5)).isoformat()},
            ],
        }}

    hass.services.async_register("ai_task", "generate_data", fake_ai, supports_response=SupportsResponse.ONLY)

    async def fake_fetch(self, need_download=None, teachers=False):
        res = _fake_result(today, with_pdf=False)
        res.children[0].appointments = [
            {"uid": "a1", "title": "SA in Deutsch (Mü)", "kind": "schulaufgabe", "start": tomorrow, "end": tomorrow + timedelta(hours=2)},
            {"uid": "a2", "title": "kLN in Chemie (8_C_8ABC_Sch) (Sch)", "kind": "test", "start": tomorrow, "end": tomorrow + timedelta(hours=2)},
            {"uid": "a3", "title": "Grundwissenstest Chemie Jgst. 10", "kind": "test", "start": tomorrow, "end": tomorrow + timedelta(hours=2)},
            {"uid": "a4", "title": "SA in Englisch", "detail": "SA in Englisch (7_E_7C_Hu)", "kind": "schulaufgabe", "start": tomorrow, "end": tomorrow + timedelta(hours=2)},
        ]
        return res

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"portals": [{"school": "bspgym", "school_name": "M", "username": "x", "password": "p"}]},
        options={"ai_task_entity": "ai_task.claude", "summary_languages": ["de", "en", "ca"]},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    with patch("custom_components.eltern_portal_schulmanager.portal.SchulPortal.async_fetch", fake_fetch):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        m = entry.runtime_data
        uid = "bspgym-7-nachricht-11_3"
        for _ in range(20):
            if m.items[uid]["analysis"].get("status") == "fertig":
                break
            await asyncio.sleep(0.05)

        # Sprachen im Prompt und in der Auswertung
        assert prompts and '"ca": "Zusammenfassung auf Katalanisch"' in prompts[0]
        assert "nicht Klasse 8b" in prompts[0]
        assert m.items[uid]["analysis"]["summaries"] == {
            "de": "Hausaufgaben fehlen.", "en": "Homework missing.", "ca": "Falten deures."
        }

        # An uncertain AI appointment is confirmed before calendar inclusion.
        for proposed in m.schedule_entries("anna"):
            if proposed["title"] == "Elternabend 8b":
                m.schedule_action("anna", proposed["uid"], "confirm")
        # Termine anderer Klassen ausgeblendet (Portal und KI)
        ev = {e["uid"]: e for e in m.child_events("anna")}
        assert "a1" in ev and "a2" in ev
        assert "a3" not in ev and "a4" not in ev
        titles = {e["title"] for e in m.child_events("anna")}
        assert "Elternabend 8b" in titles and "Schullandheim 5a+5b" not in titles

        # Status einer Mitteilung
        assert m.items[uid].get("status") in (None, "offen")
        await hass.services.async_call(DOMAIN, "update_item", {"item_id": uid, "status": "in_arbeit"}, blocking=True)
        assert m.items[uid]["status"] == "in_arbeit"
        await hass.services.async_call(DOMAIN, "update_item", {"item_id": uid, "status": "erledigt"}, blocking=True)
        assert m.items[uid]["status"] == "erledigt" and m.items[uid]["read"] is True and m.items[uid]["done_at"]

        client = await hass_ws_client(hass)
        await client.send_json({"id": 1, "type": "eltern_portal_schulmanager/data"})
        res = (await client.receive_json())["result"]
        assert res["languages"] == [["de", "Deutsch"], ["en", "English"], ["ca", "Català"]]
        item = next(i for i in res["children"][0]["items"] if i["uid"] == uid)
        assert item["status"] == "erledigt" and item["status_label"] == "Erledigt"
        assert item["summaries"]["en"] == "Homework missing."

        await hass.services.async_call(DOMAIN, "update_item", {"item_id": uid, "status": "offen"}, blocking=True)
        assert m.items[uid]["status"] == "offen" and "done_at" not in m.items[uid]

        # Einstellung aus: alle Termine wieder sichtbar
        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "settings"})
        result = await hass.config_entries.options.async_configure(
            result["flow_id"],
            {"ki": {"ai_task_entity": "ai_task.claude", "summary_languages": []}, "termine": {"own_class_only": False}},
        )
        await hass.async_block_till_done()
        m = entry.runtime_data
        assert m.summary_languages == ["de", "en"]  # leer -> Standard
        ev = {e["uid"]: e for e in m.child_events("anna")}
        assert "a3" in ev and "a4" in ev

        # Einstellungen von der Startseite erreichbar
        cfg = dash_mod.build_config(hass, m, "tabs")
        head = cfg["views"][0]["sections"][-1]["cards"][0]
        assert head["type"] == "custom:eltern-portal-schulmanager-header"
        assert head["settings_path"] == "/config/integrations/integration/eltern_portal_schulmanager"
    await hass.config_entries.async_unload(entry.entry_id)


async def test_translate_missing_summaries(hass: HomeAssistant, media_dir) -> None:
    """Fehlende Sprachen werden nur übersetzt – Aufgaben, Status und Kommentare bleiben unberührt."""
    today = dt_util.now().date()
    calls: list[str] = []

    async def fake_ai(call: ServiceCall):
        text = call.data["instructions"]
        calls.append(text)
        if text.startswith("Übersetze"):
            return {"data": {"en": "Class trip, transfer 185 €.", "es": "Viaje escolar, transferir 185 €."}}
        # Auswertung wie vor 0.8.0: nur deutsche Zusammenfassung
        return {"data": {
            "zusammenfassung": "Klassenfahrt, 185 € überweisen.", "kategorie": "zahlung", "dringlichkeit": "mittel",
            "aufgaben": [{"titel": "Klassenfahrt bezahlen", "typ": "zahlung", "betrag": 185}], "termine": [],
        }}

    hass.services.async_register("ai_task", "generate_data", fake_ai, supports_response=SupportsResponse.ONLY)

    async def fake_fetch(self, need_download=None, teachers=False):
        res = _fake_result(today, with_pdf=False)
        res.children[0].items = [res.children[0].items[0]]
        return res

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"portals": [{"school": "bspgym", "school_name": "M", "username": "x", "password": "p"}]},
        options={"ai_task_entity": "ai_task.claude", "summary_languages": ["de"]},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    uid = "bspgym-7-elternbrief-501"
    with patch("custom_components.eltern_portal_schulmanager.portal.SchulPortal.async_fetch", fake_fetch):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        m = entry.runtime_data
        for _ in range(40):
            if m.items[uid]["analysis"].get("status") == "fertig":
                break
            await asyncio.sleep(0.05)
        tid = next(t for t, task in m.tasks.items() if task.get("item_uid") == uid and task.get("source") == "ki")
        before = {t: dict(task) for t, task in m.tasks.items()}
        m.update_task(tid, status="erledigt", comment="überwiesen")
        m.items[uid]["analysis"].pop("summaries", None)  # Stand vor 0.8.0
        analyses = sum(1 for c in calls if not c.startswith("Übersetze"))

        # Sprachen erweitern -> nur Übersetzung, keine neue Auswertung
        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "settings"})
        await hass.config_entries.options.async_configure(result["flow_id"], {"ki": {"ai_task_entity": "ai_task.claude", "summary_languages": ["de", "en", "es"]}})
        await hass.async_block_till_done()
        m = entry.runtime_data
        for _ in range(60):
            if len(m.items[uid]["analysis"].get("summaries") or {}) == 3:
                break
            await asyncio.sleep(0.05)
        a = m.items[uid]["analysis"]
        assert a["summaries"] == {
            "de": "Klassenfahrt, 185 € überweisen.",
            "en": "Class trip, transfer 185 €.",
            "es": "Viaje escolar, transferir 185 €.",
        }
        assert sum(1 for c in calls if not c.startswith("Übersetze")) == analyses
        assert any(c.startswith("Übersetze") and "Englisch (en)" in c for c in calls)
        assert set(m.tasks) == set(before)  # keine neuen oder doppelten Aufgaben
        assert m.tasks[tid]["status"] == "erledigt" and m.tasks[tid]["comment"] == "überwiesen"
        # kein zweiter Versuch, wenn schon alles da ist
        assert m._missing_translations() == []
    await hass.config_entries.async_unload(entry.entry_id)


async def test_translation_retry_and_progress(hass: HomeAssistant, media_dir, hass_ws_client) -> None:
    """#2: fehlgeschlagene Übersetzungen erneut versuchen; #3: Fortschritt und Benachrichtigung."""
    from unittest.mock import MagicMock

    today = dt_util.now().date()
    state = {"fail_next": 0}

    async def fake_ai(call: ServiceCall):
        text = call.data["instructions"]
        if text.startswith("Übersetze"):
            if state["fail_next"]:
                state["fail_next"] -= 1
                return {"data": "keine JSON-Antwort"}
            return {"data": {"en": "English summary."}}
        return {"data": {"zusammenfassung": "Deutsche Zusammenfassung.", "kategorie": "info",
                         "dringlichkeit": "niedrig", "aufgaben": [], "termine": []}}

    hass.services.async_register("ai_task", "generate_data", fake_ai, supports_response=SupportsResponse.ONLY)

    async def fake_fetch(self, need_download=None, teachers=False):
        return _fake_result(today, with_pdf=False)

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"portals": [{"school": "bspgym", "school_name": "M", "username": "x", "password": "p"}]},
        options={"ai_task_entity": "ai_task.claude", "summary_languages": ["de"]},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    notices = MagicMock()
    with patch("custom_components.eltern_portal_schulmanager.portal.SchulPortal.async_fetch", fake_fetch), \
         patch("custom_components.eltern_portal_schulmanager.manager.TRANSLATE_NOTIFY_MIN", 1), \
         patch("custom_components.eltern_portal_schulmanager.manager.persistent_notification.async_create", notices):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        m = entry.runtime_data
        analysed = [i for i in m.items.values() if i["analysis"].get("summary")]
        for _ in range(40):
            analysed = [i for i in m.items.values() if i["analysis"].get("status") == "fertig"]
            if len(analysed) >= 2:
                break
            await asyncio.sleep(0.05)
        assert len(analysed) >= 2

        # Fortschritt für Karte und Sensor
        m._translate_batch = {"total": 4, "done": 1, "failed": 1, "new_langs": ["ca"]}
        assert m.translation_progress == {"done": 2, "total": 4, "languages": ["Català"]}
        client = await hass_ws_client(hass)
        await client.send_json({"id": 1, "type": "eltern_portal_schulmanager/data"})
        assert (await client.receive_json())["result"]["translation"]["total"] == 4
        m._translate_batch = None

        # Englisch dazu: eine Übersetzung schlägt fehl
        state["fail_next"] = 1
        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "settings"})
        await hass.config_entries.options.async_configure(
            result["flow_id"], {"ki": {"ai_task_entity": "ai_task.claude", "summary_languages": ["de", "en"]}}
        )
        await hass.async_block_till_done()
        m = entry.runtime_data
        items = [i for i in m.items.values() if i["analysis"].get("summary")]
        for _ in range(80):
            if m._translate_batch is None and all(
                "en" in (i["analysis"].get("summaries") or {}) or i["analysis"].get("translate_failed") for i in items
            ):
                break
            await asyncio.sleep(0.05)
        failed = [i for i in items if i["analysis"].get("translate_failed")]
        assert len(failed) == 1 and failed[0]["analysis"]["translate_failed"]["count"] == 1
        assert m._missing_translations() == []  # Wartezeit läuft
        texts = [c.args[1] for c in notices.call_args_list]
        assert any("übersetzt (ca." in t and "English" in t for t in texts)
        assert any(t.startswith("Fertig:") and "1 fehlgeschlagen" in t for t in texts)
        sensor = hass.states.get("sensor.eltern_portal_manager_bavaria_letzter_abruf")
        assert sensor.attributes["uebersetzung_ausstehend"] == 0

        # nach der Wartezeit: neuer Versuch klappt
        item = failed[0]
        item["analysis"]["translate_failed"]["at"] = (dt_util.now() - timedelta(hours=7)).isoformat()
        assert m._missing_translations() == [item]
        m._queue_event.set()
        for _ in range(60):
            if "en" in (item["analysis"].get("summaries") or {}):
                break
            await asyncio.sleep(0.05)
        assert item["analysis"]["summaries"]["en"] == "English summary."
        assert "translate_failed" not in item["analysis"]

        # nach 3 Fehlschlägen kein weiterer Versuch – außer die Sprachauswahl ändert sich
        item["analysis"]["summaries"].pop("en")
        item["analysis"]["translate_failed"] = {"langs": ["de", "en"], "count": 3, "at": (dt_util.now() - timedelta(days=2)).isoformat()}
        assert m._missing_translations() == []
        item["analysis"]["translate_failed"]["langs"] = ["de"]
        assert m._missing_translations() == [item]
    await hass.config_entries.async_unload(entry.entry_id)


async def test_settings_sections(hass: HomeAssistant, media_dir) -> None:
    """#4: Einstellungen in einklappbaren Abschnitten, gespeichert wird flach."""
    from custom_components.eltern_portal_schulmanager.config_flow import SETTINGS_SECTIONS

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"portals": [{"school": "demo", "school_name": "Demo", "username": "x", "password": "p"}]},
        options={"reminder_days": "1,0", "summary_languages": ["de", "ca"]},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "settings"})
    schema = result["data_schema"].schema
    names = [str(k) for k in schema]
    assert names == [n for n, _keys, _c in SETTINGS_SECTIONS]
    sec = {str(k): v for k, v in schema.items()}
    assert sec["sprachansagen"].options["collapsed"] is True and sec["ki"].options["collapsed"] is False
    # gespeicherte Werte erscheinen als Vorgabe im richtigen Abschnitt
    bell = {str(k): k for k in sec["benachrichtigungen"].schema.schema}
    assert bell["reminder_days"].default() == "1,0"
    # so, wie die Oberfläche das Formular bekommt: Abschnitte ohne eigenen Vorgabewert,
    # die gespeicherten Werte stecken in den Feldern (sonst bleiben die Felder leer)
    import voluptuous as vol

    assert all(marker.default is vol.UNDEFINED for marker in schema)
    language_fields = {str(k): k for k in sec["ki"].schema.schema}
    assert language_fields["summary_languages"].default() == ["de", "ca"]
    # jede Option steckt in genau einem Abschnitt und hat Texte in beiden Sprachen
    all_keys = [k for _n, keys, _c in SETTINGS_SECTIONS for k in keys]
    assert len(all_keys) == len(set(all_keys))
    for lang in ("de", "en"):
        tr = json.load(open(f"custom_components/eltern_portal_schulmanager/translations/{lang}.json"))
        sections = tr["options"]["step"]["settings"]["sections"]
        for name, keys, _c in SETTINGS_SECTIONS:
            assert sections[name]["name"]
            assert set(keys) <= set(sections[name]["data"]) and set(keys) <= set(sections[name]["data_description"])
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"dashboard": {"dashboard": "single"}, "abruf": {"scan_interval": 60}}
    )
    await hass.async_block_till_done()
    assert entry.options["dashboard"] == "single" and entry.options["scan_interval"] == 60
    assert entry.options["reminder_days"] == "1,0" and entry.options["summary_languages"] == ["de", "ca"]
    assert not any(n in entry.options for n, _k, _c in SETTINGS_SECTIONS if n != "dashboard")
    # in einem mitgeschickten Abschnitt lässt sich ein Feld leeren (KI-Dienst entfernen)
    hass.config_entries.async_update_entry(entry, options={**entry.options, "ai_task_entity": "ai_task.x"})
    await hass.async_block_till_done()
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "settings"})
    await hass.config_entries.options.async_configure(result["flow_id"], {"ki": {"summary_languages": ["de"]}})
    await hass.async_block_till_done()
    assert "ai_task_entity" not in entry.options and entry.options["reminder_days"] == "1,0"
    await hass.config_entries.async_unload(entry.entry_id)


async def test_published_date_prefix(hass: HomeAssistant, media_dir, hass_ws_client) -> None:
    """#5: Erscheinungsdatum im Portal vor dem Betreff (Tagesübersicht, Aufgaben, To-do-Liste)."""
    today = dt_util.now().date()
    sent = today - timedelta(days=1)
    prefix = sent.strftime("%d.%m.")

    async def fake_fetch(self, need_download=None, teachers=False):
        return _fake_result(today)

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
        for _ in range(40):
            if any(t.get("type") == "zahlung" for t in m.tasks.values()):
                break
            await asyncio.sleep(0.05)
        pay = next(t for t in m.tasks.values() if t.get("type") == "zahlung")
        title_before, ids_before = pay["title"], set(m.tasks)

        # Tagesübersicht
        assert f"{prefix} · {m.task_label(pay)}" in m.digest_text()

        # eigene Aufgabe: Anlagedatum
        own = m.add_task("anna", "Turnbeutel mitgeben")
        assert m.dated("x", own) == f"{today.strftime('%d.%m.')} · x"
        # früheres Schuljahr mit Jahr
        assert m.date_prefix(today - timedelta(days=400)).count(".") == 2

        # Karte
        client = await hass_ws_client(hass)
        await client.send_json({"id": 1, "type": "eltern_portal_schulmanager/data"})
        res = (await client.receive_json())["result"]
        t = next(x for x in res["children"][0]["tasks"] if x["id"] == pay["id"])
        assert t["published"] == sent.isoformat() and t["title"] == title_before

        # To-do-Liste mit Datum; Umbenennen übernimmt den Titel ohne Datum
        items = await hass.services.async_call(
            "todo", "get_items", {"entity_id": "todo.schule_anna_aufgaben"}, blocking=True, return_response=True
        )
        summary = next(i["summary"] for i in items["todo.schule_anna_aufgaben"]["items"] if i["uid"] == pay["id"])
        assert f"{prefix} · " in summary
        await hass.services.async_call(
            "todo", "update_item",
            {"entity_id": "todo.schule_anna_aufgaben", "item": pay["id"], "rename": summary.replace("bezahlen", "überweisen")},
            blocking=True,
        )
        assert prefix not in m.tasks[pay["id"]]["title"] and "überweisen" in m.tasks[pay["id"]]["title"]
        assert set(m.tasks) >= ids_before
    await hass.config_entries.async_unload(entry.entry_id)


async def test_archive_events(hass: HomeAssistant, media_dir, hass_ws_client) -> None:
    """Termine & Fristen: archivieren, reaktivieren, bleibt gespeichert, wird aufgeräumt."""
    await async_setup_component(hass, "http", {})
    today = dt_util.now().date()

    async def fake_fetch(self, need_download=None, teachers=False):
        return _fake_result(today)

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"portals": [{"school": "bspgym", "school_name": "M", "username": "x", "password": "p"}]},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    with patch("custom_components.eltern_portal_schulmanager.portal.SchulPortal.async_fetch", fake_fetch):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        ws = await hass_ws_client(hass)

        async def events() -> list[dict]:
            await ws.send_json({"id": events.n, "type": "eltern_portal_schulmanager/data"})
            events.n += 1
            return (await ws.receive_json())["result"]["children"][0]["events"]

        events.n = 1
        evs = await events()
        assert evs and not any(e["archived"] for e in evs)
        uid = evs[0]["uid"]
        child = "anna"

        await hass.services.async_call(DOMAIN, "archive_event", {"child": child, "event_id": uid}, blocking=True)
        evs = await events()
        assert next(e for e in evs if e["uid"] == uid)["archived"]
        assert sum(e["archived"] for e in evs) == 1
        m = entry.runtime_data
        assert uid in m.data["archived"][child]

        # bleibt nach einem Abruf erhalten, weil es den Termin noch gibt
        await hass.services.async_call(DOMAIN, "refresh", {}, blocking=True)
        await hass.async_block_till_done()
        assert uid in m.archived_events(child)

        # unbekanntes Kind -> Fehler
        with pytest.raises(Exception):
            await hass.services.async_call(DOMAIN, "archive_event", {"child": "nobody", "event_id": uid}, blocking=True)

        # Reaktivieren
        await hass.services.async_call(DOMAIN, "unarchive_event", {"child": child, "event_id": uid}, blocking=True)
        assert not any(e["archived"] for e in await events())
        assert child not in m.data["archived"]

        # verschwundene Termine werden beim nächsten fehlerfreien Abruf aus dem Archiv entfernt
        from homeassistant.exceptions import ServiceValidationError
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(DOMAIN, "archive_event", {"child": child, "event_id": "gibt-es-nicht"}, blocking=True)
        # Simulate a stale archive record from an older installation.
        m.data["archived"].setdefault(child, {})["gibt-es-nicht"] = dt_util.now().isoformat()
        assert "gibt-es-nicht" in m.archived_events(child)
        await hass.services.async_call(DOMAIN, "refresh", {}, blocking=True)
        await hass.async_block_till_done()
        assert "gibt-es-nicht" not in m.archived_events(child)
    await hass.config_entries.async_unload(entry.entry_id)


# Aufbau wie im Eltern-Portal unter Service → Schulinformationen (erfundene Namen)
_TEACHERS_HTML = """<div id="asam_content">
<div class="row m_bot"><div class="col-md-4"></div><div class="col-md-8"><h3>Wer macht Was</h3></div></div>
<div class="row m_bot"><div class="col-md-4"><b>Schulkürzel</b></div><div class="col-md-6">BSP</div></div>
<div class="row m_bot"><div class="col-md-4"></div><div class="col-md-8"><h3>Stundenplankürzel der Lehrkräfte</h3></div></div>
<div class="row m_bot"><div class="col-md-4"><div class="text-right hidden-xs hidden-sm"><b>Kurz</b></div><div class="hidden-md hidden-lg"><b>Kurz</b></div></div><div class="col-md-6">Karla   Kurzweil</div></div>
<div class="row m_bot"><div class="col-md-4"><div class="text-right hidden-xs hidden-sm"><b>Lang</b></div><div class="hidden-md hidden-lg"><b>Lang</b></div></div><div class="col-md-6">Lena Lang-Weilig</div></div>
<div class="row m_bot"><div class="col-md-4"></div><div class="col-md-8"><h3>Sonstiges</h3></div></div>
<div class="row m_bot"><div class="col-md-4"><b>X</b></div><div class="col-md-6">gehört nicht dazu</div></div>
</div>"""


def test_parse_teachers() -> None:
    """Stundenplankürzel aus den Schulinformationen; Seite ohne Abschnitt -> None."""
    from custom_components.eltern_portal_schulmanager.portal import parse_teachers

    assert parse_teachers(_TEACHERS_HTML) == {"Kurz": "Karla Kurzweil", "Lang": "Lena Lang-Weilig"}
    assert parse_teachers("<div id='asam_content'><h3>Wer macht Was</h3></div>") is None
    table = "<h3>Stundenplankürzel der Lehrkräfte</h3><table><tr><th>Kürzel</th><th>Name</th></tr><tr><td>Mü</td><td>Maria Müller</td></tr></table>"
    assert parse_teachers(table) == {"Mü": "Maria Müller"}


async def test_teacher_names(hass: HomeAssistant, media_dir, hass_ws_client, monkeypatch) -> None:
    """Kürzel werden je Schule zu Namen; Liste höchstens täglich, Einstellung wirkt."""
    from custom_components.eltern_portal_schulmanager.portal import parse_substitutions, parse_teachers

    await async_setup_component(hass, "http", {})
    today = dt_util.now().date()
    tomorrow = today + timedelta(days=1)
    html = _SUBST_HTML.format(d0=today.strftime("%d.%m.%Y"), d1=tomorrow.strftime("%d.%m.%Y"))
    state = {"subst": parse_substitutions(html), "teacher_calls": [], "list": parse_teachers(_TEACHERS_HTML)}

    async def fake_fetch(self, need_download=None, teachers=False):
        state["teacher_calls"].append(teachers)
        res = _fake_result(today)
        res.children[0].substitutions = state["subst"]
        res.teachers = state["list"] if teachers else None
        return res

    # gilt für den ganzen Test: Optionsänderungen laden die Integration neu und rufen dabei ab
    monkeypatch.setattr("custom_components.eltern_portal_schulmanager.portal.SchulPortal.async_fetch", fake_fetch)

    notified: list[dict] = []

    async def fake_notify(call: ServiceCall) -> None:
        notified.append(dict(call.data))

    hass.services.async_register("notify", "handy", fake_notify)
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"portals": [{"school": "bspgym", "school_name": "M", "username": "x", "password": "p"}]},
        options={"notify_services": ["notify.handy"]},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    with patch("custom_components.eltern_portal_schulmanager.portal.SchulPortal.async_fetch", fake_fetch):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        m = entry.runtime_data
        assert state["teacher_calls"] == [True]
        assert m.data["teachers"]["bspgym"]["list"]["Kurz"] == "Karla Kurzweil"
        # neue Vertretung -> Push nennt Kürzel und Namen
        state["subst"]["days"][1]["entries"].append(
            {"lesson": "1", "teacher": "Kurz", "substitute": "Lang", "subject": "Ph",
             "old_subject": None, "room": "P1", "info": "", "kind": "vertretung"}
        )
        state["subst"]["days"][1]["entries"].append(
            {"lesson": "1", "teacher": "Unbek", "substitute": "Lang", "subject": "Ph",
             "old_subject": None, "room": "P1", "info": "", "kind": "vertretung"}
        )
        await hass.services.async_call(DOMAIN, "refresh", {}, blocking=True)
        await hass.async_block_till_done()
        # Liste nur einmal am Tag
        assert state["teacher_calls"] == [True, False]
        push = [n for n in notified if "Vertretungsplan" in n.get("title", "")][-1]
        assert "Vertretung Lang (Lena Lang-Weilig), Raum P1" in push["message"]

    st = hass.states.get("sensor.schule_anna_vertretungen")
    e = next(x for x in st.attributes["eintraege"] if x["vertretung"] == "Lang")
    assert e["vertretung_name"] == "Lena Lang-Weilig" and e["lehrkraft_name"] == "Karla Kurzweil"
    assert "Lang (Lena Lang-Weilig)" in e["text"]
    ev = next(x for x in m.child_events("anna") if x["uid"].startswith("vertretung-") and "Ph" in x["title"])
    # unbekanntes Kürzel bleibt stehen
    assert "Lehrkräfte laut Plan: Kurz (Karla Kurzweil), Unbek" in ev["hover"]
    m.data["timetable"]["anna"] = {"lessons": [{"weekday": 1, "lesson": "1", "subject": "M", "teacher": "Kurz"}]}
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "eltern_portal_schulmanager/data"})
    res = (await ws.receive_json())["result"]
    assert res["children"][0]["timetable"][0]["teacher_label"] == "Kurz (Karla Kurzweil)"
    ent = next(x for d in res["children"][0]["substitutions"]["days"] for x in d["entries"] if x["substitute"] == "Lang")
    assert ent["substitute_label"] == "Lang (Lena Lang-Weilig)"

    # nur Name
    hass.config_entries.async_update_entry(entry, options={**entry.options, "teacher_names": "name"})
    await hass.async_block_till_done()
    m = entry.runtime_data
    assert m.teacher_label("anna", "Kurz, Lang") == "Karla Kurzweil, Lena Lang-Weilig"
    # nur Kürzel: keine Auflösung, Liste wird nicht mehr abgerufen
    hass.config_entries.async_update_entry(entry, options={**entry.options, "teacher_names": "kuerzel"})
    await hass.async_block_till_done()
    m = entry.runtime_data
    assert m.teacher_label("anna", "Kurz") == "Kurz"
    assert m._teachers_due("bspgym") is False
    # Liste ist älter als ein Tag -> wieder fällig; leere Antwort überschreibt nichts
    hass.config_entries.async_update_entry(entry, options={**entry.options, "teacher_names": "beide"})
    await hass.async_block_till_done()
    m = entry.runtime_data
    m.data["teachers"]["bspgym"]["updated"] = (dt_util.now() - timedelta(days=2)).isoformat()
    assert m._teachers_due("bspgym") is True
    state["list"] = {}
    with patch("custom_components.eltern_portal_schulmanager.portal.SchulPortal.async_fetch", fake_fetch):
        await hass.services.async_call(DOMAIN, "refresh", {}, blocking=True)
        await hass.async_block_till_done()
    assert m.data["teachers"]["bspgym"]["list"]["Lang"] == "Lena Lang-Weilig"
    assert m._teachers_due("bspgym") is False
    await hass.config_entries.async_unload(entry.entry_id)


async def test_fetch_retries_after_disconnect(hass: HomeAssistant, media_dir) -> None:
    """Trennt das Portal die Verbindung, wird einmal neu versucht – mit frischer Sitzung (#8)."""
    import aiohttp

    today = dt_util.now().date()
    calls: list[int] = []

    async def flaky(self, need_download=None, teachers=False):
        calls.append(id(self._session))
        if len(calls) == 1:
            raise aiohttp.ServerDisconnectedError()
        return _fake_result(today)

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"portals": [{"school": "bspgym", "school_name": "M", "username": "x", "password": "p"}]},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    with patch("custom_components.eltern_portal_schulmanager.portal.SchulPortal.async_fetch", flaky), \
         patch("custom_components.eltern_portal_schulmanager.manager.FETCH_RETRY_DELAY", 0):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        m = entry.runtime_data
        assert len(calls) == 2 and m.last_errors == [], m.last_errors
        assert m.items

    async def always_down(self, need_download=None, teachers=False):
        calls.append(1)
        raise aiohttp.ServerDisconnectedError()

    calls.clear()
    with patch("custom_components.eltern_portal_schulmanager.portal.SchulPortal.async_fetch", always_down), \
         patch("custom_components.eltern_portal_schulmanager.manager.FETCH_RETRY_DELAY", 0):
        from homeassistant.exceptions import HomeAssistantError
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(DOMAIN, "refresh", {}, blocking=True)
        await hass.async_block_till_done()
    assert len(calls) == 2
    assert any("Portal nicht erreichbar" in e for e in m.last_errors), m.last_errors
    await hass.config_entries.async_unload(entry.entry_id)


def test_build_ics() -> None:
    """Einzelner Termin als .ics nach RFC 5545 (#12): ganztägig, mit Uhrzeit, Maskierung, Umbruch."""
    from zoneinfo import ZoneInfo

    from custom_components.eltern_portal_schulmanager import ics

    now = datetime(2026, 10, 10, 8, 0, tzinfo=ZoneInfo("UTC"))
    day = date(2026, 10, 20)
    frist = {
        "uid": "frist-abc",
        "summary": "💶 Frist: Klassenfahrt bezahlen",
        "title": "Frist: Klassenfahrt bezahlen",
        "start": day,
        "end": day + timedelta(days=1),
        "description": "Betrag: 185,00 €\nIBAN: DE00 1234; Verwendungszweck: Anna, 8b",
        "hover": "Bitte überweisen " + "sehr lange Beschreibung " * 8,
        "category": "frist_zahlung",
    }
    text = ics.build_ics(frist, "anna", "Anna", "https://bspgym.eltern-portal.org/x", now=now)
    assert text.startswith("BEGIN:VCALENDAR\r\nVERSION:2.0\r\n")
    assert text.endswith("END:VCALENDAR\r\n")
    lines = text.split("\r\n")
    assert all(len(line.encode("utf-8")) <= 75 for line in lines)
    unfolded = text.replace("\r\n ", "")
    assert "UID:anna-frist-abc@schulmanager" in unfolded
    assert "DTSTART;VALUE=DATE:20261020" in unfolded
    assert "DTEND;VALUE=DATE:20261021" in unfolded
    assert "SUMMARY:Anna: 💶 Frist: Klassenfahrt bezahlen" in unfolded
    assert r"IBAN: DE00 1234\; Verwendungszweck: Anna\, 8b" in unfolded
    assert "\\nEltern-Portal: https://bspgym.eltern-portal.org/x" in unfolded
    assert "URL:https://bspgym.eltern-portal.org/x" in unfolded
    assert "TRIGGER:-PT6H" in unfolded
    # gleiche UID bei erneutem Erzeugen -> kein Duplikat im Kalender
    assert ics.build_ics(frist, "anna", "Anna", now=now).count("UID:anna-frist-abc@schulmanager") == 1

    tz = ZoneInfo("Europe/Berlin")
    start = datetime(2026, 10, 21, 18, 30, tzinfo=tz)
    termin = {
        "uid": "x-termin-0",
        "summary": "📅 Elternabend",
        "title": "Elternabend",
        "start": start,
        "end": start + timedelta(hours=1),
        "description": "Aus: Einladung",
        "hover": "Infos zur Fahrt · Ort: Aula · Aus: Einladung",
        "location": "Aula",
    }
    unfolded = ics.build_ics(termin, "anna", "Anna", now=now).replace("\r\n ", "")
    assert "DTSTART:20261021T163000Z" in unfolded and "DTEND:20261021T173000Z" in unfolded
    assert "LOCATION:Aula" in unfolded and "TRIGGER:-PT1H" in unfolded
    assert unfolded.count("Aus: Einladung") == 1  # Beschreibung ohne Wiederholung
    g = ics.google_url(termin, "Anna", "Europe/Berlin")
    assert g.startswith("https://calendar.google.com/calendar/render?action=TEMPLATE")
    assert "dates=20261021T183000%2F20261021T193000" in g and "ctz=Europe%2FBerlin" in g
    assert "dates=20261020%2F20261021" in ics.google_url(frist, "Anna", "Europe/Berlin")
    assert ics.ics_filename(termin) == "2026-10-21 Elternabend.ics"


async def test_event_ics_view_and_links(
    hass: HomeAssistant, media_dir, hass_ws_client, hass_client_no_auth
) -> None:
    """„In Kalender eintragen“: signierter .ics-Link je Termin, Google-Link, Frist im Aufgaben-Dialog (#12)."""
    await async_setup_component(hass, "http", {})
    today = dt_util.now().date()

    async def fake_fetch(self, need_download=None, teachers=False):
        return _fake_result(today)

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
        ws = await hass_ws_client(hass)
        await ws.send_json({"id": 1, "type": "eltern_portal_schulmanager/event_links", "child": "anna", "event_id": "bspgym-7-termin-1"})
        res = await ws.receive_json()
        assert res["success"], res
        links = res["result"]
        assert "authSig=" in links["ics"] and links["google"].startswith("https://calendar.google.com/")

        client = await hass_client_no_auth()
        resp = await client.get(links["ics"])
        assert resp.status == 200
        assert resp.headers["Content-Type"].startswith("text/calendar")
        body = (await resp.text()).replace("\r\n ", "")
        assert "BEGIN:VEVENT" in body and "SUMMARY:Anna: 📝 SA Mathematik" in body
        assert body.count("BEGIN:VEVENT") == 1
        # ohne Signatur nicht abrufbar
        assert (await client.get(links["ics"].split("?")[0])).status == 401

        await ws.send_json({"id": 2, "type": "eltern_portal_schulmanager/event_links", "child": "anna", "event_id": "gibt-es-nicht"})
        assert not (await ws.receive_json())["success"]

        # Frist einer Aufgabe: Links direkt im Aufgaben-Dialog
        task = next(t for t in m.tasks.values() if t.get("due"))
        await ws.send_json({"id": 3, "type": "eltern_portal_schulmanager/task", "task_id": task["id"]})
        cal = (await ws.receive_json())["result"]["calendar"]
        resp = await client.get(cal["ics"])
        assert resp.status == 200
        assert f"UID:anna-frist-{task['id']}@schulmanager" in (await resp.text()).replace("\r\n ", "")
    await hass.config_entries.async_unload(entry.entry_id)


async def test_version_change_keeps_read_and_bulk_done(hass: HomeAssistant, media_dir) -> None:
    """#14: Neue Versionen ohne echte Änderung (oder viele auf einmal) setzen nichts auf ungelesen; alle erledigt."""
    today = dt_util.now().date()
    sent = datetime.combine(today - timedelta(days=1), datetime.min.time())
    state = {"versions": {}, "bodies": {}}

    def items() -> list[PortalItem]:
        return [
            PortalItem(
                uid=f"bspgym-7-nachricht-{n}",
                kind="nachricht",
                title=f"Nachricht {n}",
                body=state["bodies"].get(n, f"Text {n}"),
                sent=sent,
                url="https://bspgym.eltern-portal.org/x",
                version=state["versions"].get(n, "v1"),
            )
            for n in range(6)
        ]

    async def fake_fetch(self, need_download=None, teachers=False):
        res = _fake_result(today, with_pdf=False)
        res.children[0].items = items()
        return res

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
        m.mark_read()
        uid0 = "bspgym-7-nachricht-0"
        await hass.services.async_call(DOMAIN, "update_item", {"item_id": uid0, "status": "erledigt"}, blocking=True)

        async def refresh() -> None:
            await hass.services.async_call(DOMAIN, "refresh", {}, blocking=True)
            await hass.async_block_till_done()

        # nur Leerzeichen/Zeilenumbrüche anders -> bleibt gelesen
        state["versions"][1] = "v2"
        state["bodies"][1] = "  Text\n 1 "
        await refresh()
        assert m.items["bspgym-7-nachricht-1"]["read"] is True
        assert m.items["bspgym-7-nachricht-1"]["version"] == "v2"

        # echte Änderung einer einzelnen Mitteilung -> wieder ungelesen
        state["versions"][2] = "v2"
        state["bodies"][2] = "Text 2 – Termin verschoben"
        await refresh()
        assert m.items["bspgym-7-nachricht-2"]["read"] is False
        m.mark_read()

        # alle sehen auf einmal anders aus (z. B. Darstellung im Portal geändert)
        for n in range(6):
            state["versions"][n] = "v3"
            state["bodies"][n] = f"<p>Text {n}</p>"
        await refresh()
        assert all(i["read"] for i in m.items.values()), [i["uid"] for i in m.items.values() if not i["read"]]
        assert m.items[uid0]["status"] == "erledigt"
        assert all(i["version"] == "v3" for i in m.items.values())

        # „Alle als erledigt markieren“ für ein Kind
        resp = await hass.services.async_call(
            DOMAIN, "update_item", {"child": "anna", "status": "erledigt"}, blocking=True, return_response=True
        )
        assert resp == {"changed": 5}
        assert all(i["status"] == "erledigt" and i["read"] for i in m.items.values())
    await hass.config_entries.async_unload(entry.entry_id)


# ----------------------------------------------------------------------
# 0.14: Umbenennung „Schulmanager“ → „Eltern Portal Manager Bavaria“ (#18)
# ----------------------------------------------------------------------
async def test_migration_from_schulmanager(hass: HomeAssistant, media_dir) -> None:
    """Alte Einrichtung (Domain „schulmanager“) wird mit Daten, Entitäten und Dateien übernommen."""
    import os

    from homeassistant.helpers import device_registry as dr, entity_registry as er
    from homeassistant.helpers.storage import Store

    from custom_components.eltern_portal_schulmanager import dashboard as dash_mod
    from custom_components.eltern_portal_schulmanager.const import LEGACY_DOMAIN

    os.makedirs(hass.config.path("www"), exist_ok=True)
    assert await async_setup_component(hass, "lovelace", {})
    today = dt_util.now().date()
    portals = [{"school": "bspgym", "school_name": "Beispiel-Gymnasium", "username": "x@y.de", "password": "p"}]
    old = MockConfigEntry(
        domain=LEGACY_DOMAIN,
        title="Schulmanager",
        data={"portals": portals},
        options={"reminder_days": "2,0", "dashboard": "tabs"},
        unique_id=LEGACY_DOMAIN,
        entry_id="old01",
    )
    old.add_to_hass(hass)
    # „Schulmanager Online“ nutzt dieselbe Domain – darf nie angefasst werden
    other = MockConfigEntry(domain=LEGACY_DOMAIN, title="Schulmanager Online", data={"username": "z@y.de"}, entry_id="other1")
    other.add_to_hass(hass)

    dev_reg, ent_reg = dr.async_get(hass), er.async_get(hass)
    device = dev_reg.async_get_or_create(
        config_entry_id="old01", identifiers={(LEGACY_DOMAIN, "old01_anna")}, name="Schule Anna"
    )
    dev_reg.async_update_device(device.id, area_id="kinderzimmer")
    status = ent_reg.async_get_or_create(
        "sensor", LEGACY_DOMAIN, "old01_anna_ampel", config_entry=old, device_id=device.id,
        suggested_object_id="schule_anna_status",
    )
    diag = ent_reg.async_get_or_create(
        "sensor", LEGACY_DOMAIN, "old01_letzter_abruf", config_entry=old,
        suggested_object_id="schulmanager_letzter_abruf",
    )
    foreign = ent_reg.async_get_or_create(
        "sensor", LEGACY_DOMAIN, "other1_noten", config_entry=other, suggested_object_id="noten"
    )
    hass.states.async_set(status.entity_id, "unavailable", {"restored": True})

    # Abgelegte Datei und gespeicherte Daten der alten Version
    old_rel = os.path.join("schulmanager", "Anna", "2026-27", "brief.pdf")
    (media_dir / old_rel).parent.mkdir(parents=True)
    (media_dir / old_rel).write_bytes(b"%PDF-1.4")
    stored = {
        "items": {
            "bspgym-7-elternbrief-9": {
                "uid": "bspgym-7-elternbrief-9", "child": "anna", "school": "bspgym",
                "school_name": "Beispiel-Gymnasium", "kind": "elternbrief", "title": "Wandertag",
                "body": "", "sent": f"{today.isoformat()}T08:00:00", "url": None, "version": "v1",
                "meta": {}, "files": [{"name": "brief.pdf", "path": old_rel}], "text": "",
                "read": True, "status": "erledigt", "notify": False,
                "analysis": {"status": "fertig", "summary": "Wandertag am Freitag"},
            }
        },
        "tasks": {
            "t1": {"id": "t1", "child": "anna", "title": "Eigene Aufgabe", "type": "aufgabe",
                   "status": "in_arbeit", "comment": "schon angefangen", "source": "manuell",
                   "created": dt_util.now().isoformat()}
        },
        "children": {"anna": {"name": "Anna", "school": "bspgym", "school_name": "Beispiel-Gymnasium",
                              "classname": "8b", "student_id": "7"}},
        "initialized": ["bspgym"],
        "archived": {"anna": ["bspgym-7-termin-1"]},
    }
    await Store(hass, 1, f"{LEGACY_DOMAIN}.old01").async_save(stored)

    # Von Hand angepasstes Dashboard mit den alten Kartentypen
    dash = await dash_mod._async_get_dashboard(hass, create=True)
    await dash.async_save({"views": [{"title": "Meins", "cards": [
        {"type": "custom:schulmanager-heute", "settings_path": "/config/integrations/integration/schulmanager"},
        {"type": "custom:schulmanager-card", "child": "anna"},
        {"type": "entities", "entities": [{"type": "button", "tap_action": {
            "action": "perform-action", "perform_action": "schulmanager.refresh"}}]},
    ]}]})

    async def fake_fetch(self, need_download=None, teachers=False):
        return _fake_result(today, with_pdf=False)

    with patch("custom_components.eltern_portal_schulmanager.portal.SchulPortal.async_fetch", fake_fetch):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        assert result["type"] is FlowResultType.FORM and result["step_id"] == "migrate"
        assert "Beispiel-Gymnasium" in result["description_placeholders"]["schools"]
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
        assert result["type"] is FlowResultType.CREATE_ENTRY
        assert result["title"] == "Eltern Portal Manager Bavaria"
        await hass.async_block_till_done()

    new = hass.config_entries.async_entries(DOMAIN)[0]
    assert "migrated_from" not in new.data and new.data["portals"] == portals
    assert new.options["reminder_days"] == "2,0"
    # alter Eintrag weg, fremder bleibt
    assert hass.config_entries.async_get_entry("old01") is None
    assert hass.config_entries.async_get_entry("other1") is not None
    assert ent_reg.async_get(foreign.entity_id).platform == LEGACY_DOMAIN
    # Entity-IDs bleiben, gehören jetzt zur neuen Integration
    moved = ent_reg.async_get(status.entity_id)
    assert moved.platform == DOMAIN and moved.config_entry_id == new.entry_id
    assert moved.unique_id == f"{new.entry_id}_anna_ampel"
    assert ent_reg.async_get(diag.entity_id).platform == DOMAIN
    assert hass.states.get("sensor.schule_anna_status") is not None
    assert hass.states.get("sensor.schulmanager_letzter_abruf") is not None
    # Gerät samt Raum bleibt erhalten
    dev = dev_reg.async_get(device.id)
    assert dev is not None and dev.area_id == "kinderzimmer"
    assert (DOMAIN, f"{new.entry_id}_anna") in dev.identifiers and (dev.config_entry_id == new.entry_id if hasattr(dev, "config_entry_id") else new.entry_id in dev.config_entries)
    # Daten übernommen
    m = new.runtime_data
    assert m.tasks["t1"]["status"] == "in_arbeit" and m.tasks["t1"]["comment"] == "schon angefangen"
    assert m.items["bspgym-7-elternbrief-9"]["status"] == "erledigt"
    assert m.data["archived"] == {"anna": ["bspgym-7-termin-1"]}
    # Datei in den neuen Medienordner verschoben
    new_rel = m.items["bspgym-7-elternbrief-9"]["files"][0]["path"]
    assert new_rel == os.path.join("eltern_portal_schulmanager", "Anna", "2026-27", "brief.pdf")
    assert (media_dir / new_rel).is_file() and not (media_dir / "schulmanager").exists()
    # Dashboard umgeschrieben
    cfg = json.dumps(await dash.async_load(False))
    import re

    assert not re.search(r"custom:schulmanager-|(?<![\w-])schulmanager\.refresh", cfg), cfg
    assert "custom:eltern-portal-schulmanager-header" in cfg
    assert "custom:eltern-portal-schulmanager-card" in cfg
    assert "eltern_portal_schulmanager.refresh" in cfg
    assert "/config/integrations/integration/eltern_portal_schulmanager" in cfg
    # Hinweis an den Nutzer
    from homeassistant.components.persistent_notification import _async_get_or_create_notifications

    note = _async_get_or_create_notifications(hass)[f"{DOMAIN}_migration"]
    assert "Eltern Portal Manager Bavaria" in note["message"] and "Reparaturen" in note["message"]
    # zweiter Einrichtungsversuch: schon eingerichtet
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.ABORT
    await hass.config_entries.async_unload(new.entry_id)


async def test_legacy_folder_removed_only_if_ours(hass: HomeAssistant, tmp_path) -> None:
    """custom_components/schulmanager wird nur gelöscht, wenn es von diesem Projekt stammt."""
    import os

    from custom_components.eltern_portal_schulmanager.migration import _remove_legacy_folder

    hass.config.config_dir = str(tmp_path)
    folder = tmp_path / "custom_components" / "schulmanager"
    folder.mkdir(parents=True)
    (folder / "manifest.json").write_text(json.dumps({
        "domain": "schulmanager", "name": "Schulmanager Online",
        "documentation": "https://github.com/MrIcemanLE/Schulmanager-homeassistant",
    }))
    assert not _remove_legacy_folder(hass) and folder.is_dir()
    (folder / "manifest.json").write_text(json.dumps({
        "domain": "schulmanager", "name": "Schulmanager (Eltern-Portal)",
        "documentation": "https://github.com/FabusMingAI/ha-schulmanager",
    }))
    assert _remove_legacy_folder(hass) and not os.path.exists(folder)
    assert not _remove_legacy_folder(hass)  # nichts mehr da


def test_replace_legacy_names() -> None:
    from custom_components.eltern_portal_schulmanager.migration import replace_legacy_names

    text = (
        "custom:schulmanager-card custom:schulmanager-heute custom:schulmanager-stundenplan "
        "schulmanager.refresh schulmanager.clear_cache schulmanager_new_item "
        "schulmanager_homework_new custom:schulmanager-foo"
    )
    out = replace_legacy_names(text)
    assert "custom:eltern-portal-schulmanager-card" in out
    assert "custom:eltern-portal-schulmanager-header" in out
    assert "custom:eltern-portal-schulmanager-stundenplan" in out
    assert "eltern_portal_schulmanager.refresh" in out
    assert "eltern_portal_schulmanager_new_item" in out
    # Namen anderer Integrationen bleiben
    assert "schulmanager.clear_cache" in out and "schulmanager_homework_new" in out
    assert "custom:schulmanager-foo" in out


async def test_repair_issue_for_legacy_automations(hass: HomeAssistant, media_dir) -> None:
    """Automationen mit alten Aktionen/Events erscheinen als Reparatur-Hinweis."""
    from homeassistant.helpers import issue_registry as ir

    from custom_components.eltern_portal_schulmanager.migration import (
        ISSUE_LEGACY_REFERENCES,
        async_check_legacy_references,
    )

    assert await async_setup_component(hass, "automation", {"automation": [
        {"id": "a1", "alias": "Flurlicht bei dringender Mitteilung",
         "triggers": [{"trigger": "event", "event_type": "schulmanager_new_item"}],
         "actions": [{"action": "light.turn_on", "target": {"entity_id": "light.flur"}}]},
        {"id": "a2", "alias": "Morgens abrufen",
         "triggers": [{"trigger": "time", "at": "06:00:00"}],
         "actions": [{"action": "schulmanager.refresh"}]},
        {"id": "a3", "alias": "Schon umgestellt",
         "triggers": [{"trigger": "time", "at": "06:00:00"}],
         "actions": [{"action": "eltern_portal_schulmanager.refresh"}]},
    ]})
    await hass.async_block_till_done()
    async_check_legacy_references(hass)
    issue = ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_LEGACY_REFERENCES)
    assert issue is not None and issue.translation_key == ISSUE_LEGACY_REFERENCES
    items = issue.translation_placeholders["items"]
    assert "Flurlicht bei dringender Mitteilung" in items and "Morgens abrufen" in items
    assert "Schon umgestellt" not in items
    for lang in ("de", "en"):
        tr = json.load(open(f"custom_components/eltern_portal_schulmanager/translations/{lang}.json"))
        assert "{items}" in tr["issues"][ISSUE_LEGACY_REFERENCES]["description"]
        assert "{schools}" in tr["config"]["step"]["migrate"]["description"]

    # Mit „Schulmanager Online“ (gleiche Domain) ist schulmanager.refresh nicht eindeutig
    MockConfigEntry(domain="schulmanager", data={"username": "z"}).add_to_hass(hass)
    async_check_legacy_references(hass)
    items = ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_LEGACY_REFERENCES).translation_placeholders["items"]
    assert "Morgens abrufen" not in items and "Flurlicht" in items

    # nach dem Umstellen verschwindet der Hinweis
    await hass.services.async_call("automation", "turn_off", {"entity_id": "all"}, blocking=True)
    with patch(
        "custom_components.eltern_portal_schulmanager.migration.find_legacy_references", return_value=[]
    ):
        async_check_legacy_references(hass)
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_LEGACY_REFERENCES) is None


def test_parse_substitutions_five_and_six_columns() -> None:
    """Vertretungsplan mit 5 Spalten (ohne Fach) und mit 6 Spalten (Fach durchgestrichen)."""
    from custom_components.eltern_portal_schulmanager.portal import parse_substitutions

    five = """<div id="asam_content"><div class='main_center'>
      <div class='list bold full_width text_center'>Di., 29.09.2026 - KW 40</div>
      <table class='table'>
        <tr class='vp_plan_head'><td>Std.</td><td>Betrifft.</td><td>Vertretung</td><td>Raum</td><td>Info</td></tr>
        <tr class='liste_grau'><td>3.</td><td>Bz</td><td>Sf</td><td>B003</td><td>Vertretung</td></tr>
        <tr class='liste_weiss'><td>5.</td><td>Mü</td><td>&nbsp;</td><td></td><td>entfällt</td></tr>
      </table></div></div>"""
    days = parse_substitutions(five)["days"]
    assert [d["date"] for d in days] == ["2026-09-29"]
    first, second = days[0]["entries"]
    assert first == {
        "lesson": "3", "teacher": "Bz", "substitute": "Sf", "subject": "", "old_subject": None,
        "room": "B003", "info": "Vertretung", "kind": "vertretung",
    }
    assert second["kind"] == "entfall" and second["room"] == ""

    six = """<div id="asam_content"><div class='main_center'>
      <div class='list bold full_width text_center'>Mi., 07.10.2026 - KW 41</div>
      <table class='table'>
        <tr class='vp_plan_head'><td>Std.</td><td>Betrifft.</td><td>Vertretung</td><td>Fach</td><td>Raum</td><td>Info</td></tr>
        <tr class=''><td colspan='6'>Keine Vertretungen für 8b</td></tr>
      </table>
      <div class='list bold full_width text_center'>Do., 08.10.2026 - KW 41</div>
      <table class='table'>
        <tr class='vp_plan_head'><td>Std.</td><td>Betrifft.</td><td>Vertretung</td><td>Fach</td><td>Raum</td><td>Info</td></tr>
        <tr class='liste_grau'><td>1.</td><td>Abc</td><td>&nbsp;</td><td>C</td><td>1</td><td>entfällt</td></tr>
        <tr class='liste_grau'><td>3.</td><td>Abc</td><td>Xyz</td>
          <td><span style='text-decoration: line-through;'>&nbsp;M&nbsp;</span> PuG</td><td>2</td><td>verlegt</td></tr>
      </table></div></div>"""
    days = parse_substitutions(six)["days"]
    assert [d["date"] for d in days] == ["2026-10-07", "2026-10-08"]
    assert days[0]["entries"] == []
    cancel, moved = days[1]["entries"]
    assert cancel["subject"] == "C" and cancel["kind"] == "entfall"
    assert moved["subject"] == "PuG" and moved["old_subject"] == "M" and moved["substitute"] == "Xyz"


async def test_five_column_subject_from_timetable(hass: HomeAssistant, media_dir) -> None:
    """Ohne Spalte „Fach“ kommt das Fach aus dem Stundenplan (nur wenn eindeutig)."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"portals": [{"school": "demo", "school_name": "Demo", "username": "", "password": ""}]},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    from custom_components.eltern_portal_schulmanager.manager import SchulManager

    m = SchulManager(hass, entry)
    await m.async_load()
    day = date(2026, 9, 29)  # Dienstag
    m.data["timetable"]["anna"] = {"lessons": [
        {"weekday": 2, "lesson": "3", "subject": "B"},
        {"weekday": 2, "lesson": "4", "subject": "E"},
        {"weekday": 2, "lesson": "4", "subject": "F"},
    ]}
    m._merge_substitutions("anna", {"available": True, "days": [{"date": day.isoformat(), "entries": [
        {"lesson": "3", "teacher": "Bz", "substitute": "Sf", "subject": "", "room": "B003", "info": "", "kind": "vertretung"},
        {"lesson": "4", "teacher": "Mü", "substitute": "", "subject": "", "room": "", "info": "entfällt", "kind": "entfall"},
    ]}]})
    e3, e4 = m.data["substitutions"]["anna"]["days"][0]["entries"]
    assert e3["subject"] == "B" and e3["subject_from_timetable"]
    assert e4["subject"] == ""  # geteilte Stunde: nicht eindeutig


async def test_legacy_push_buttons_still_work(hass: HomeAssistant, media_dir) -> None:
    """Buttons aus Push-Nachrichten von vor der Umbenennung (SCHULMANAGER_DONE::…) funktionieren."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"portals": [{"school": "demo", "school_name": "Demo", "username": "", "password": ""}]},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    m = entry.runtime_data
    task = m.add_task("erika", "Turnbeutel mitbringen")
    hass.bus.async_fire("mobile_app_notification_action", {"action": f"SCHULMANAGER_DONE::{task['id']}"})
    await hass.async_block_till_done()
    assert m.tasks[task["id"]]["status"] == "erledigt"
    task2 = m.add_task("erika", "Brief unterschreiben")
    hass.bus.async_fire("mobile_app_notification_action", {"action": f"ELTERNPORTAL_DONE::{task2['id']}"})
    await hass.async_block_till_done()
    assert m.tasks[task2["id"]]["status"] == "erledigt"
    await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("extra", [None, "notes.txt", "directory", "symlink", "folder_symlink"])
async def test_cleanup_static_copies(hass: HomeAssistant, tmp_path, extra) -> None:
    """Altdateien bereinigen; fremde Dateien, Ordner und Links erhalten."""
    from custom_components.eltern_portal_schulmanager.migration import async_cleanup_static_copies

    hass.config.config_dir = str(tmp_path)
    folder = tmp_path / "www" / DOMAIN
    folder.mkdir(parents=True)
    for name in ("eltern-portal-schulmanager-card.js", "eltern-portal-schulmanager-card.txt", "icon.png"):
        (folder / name).write_text("old")
    target = tmp_path / "user-data"
    target.write_text("keep me")
    if extra == "notes.txt":
        (folder / extra).write_text("keep me")
    elif extra == "directory":
        (folder / "icon.png").unlink()
        (folder / "icon.png").mkdir()
        (folder / "icon.png" / "user.txt").write_text("keep me")
    elif extra == "symlink":
        (folder / "icon.png").unlink()
        (folder / "icon.png").symlink_to(target)
    elif extra == "folder_symlink":
        real = tmp_path / "other-folder"
        folder.rename(real)
        folder.symlink_to(real, target_is_directory=True)
    assert await async_cleanup_static_copies(hass) is (extra is None)
    assert folder.exists() is (extra is not None)
    assert target.read_text() == "keep me"
    if extra is not None:
        assert (folder / "eltern-portal-schulmanager-card.js").read_text() == "old"
    else:
        assert not await async_cleanup_static_copies(hass)  # wiederholter Start


def test_migrated_icon_uses_static_path() -> None:
    from custom_components.eltern_portal_schulmanager.const import ICON_URL
    from custom_components.eltern_portal_schulmanager.migration import rewrite_config

    config = {"icon": "/local/schulmanager/icon.png", "other": "/local/other/icon.png"}
    migrated = rewrite_config(config)
    assert migrated == {"icon": ICON_URL, "other": config["other"]}
    assert rewrite_config(migrated) == migrated


async def test_blackboard_rich_text_and_attachments() -> None:
    """Text und mehrere Anhänge funktionieren unabhängig von ihrer Position."""
    import aiohttp
    from pyelternportal.student import Student
    from custom_components.eltern_portal_schulmanager.portal import SchulPortal, _stable_id

    today = date.today()
    stamp = today.strftime('%d.%m.%Y')
    async with aiohttp.ClientSession() as session:
        portal = SchulPortal(session, 'demo', '', '')
        portal._student = Student('1', 'Anna Muster (6c)')
        markup = f'''<div id="asam_content"><div class="grid"><div class="grid-item"><div class="well">
          <p>eingestellt am {stamp} 08:00:00</p><h4>Nachrichten der Schulleitung</h4>
          <div><p>Liebe Eltern,<br>bitte beachten Sie:</p><p>Der Elternabend beginnt um 19 Uhr.</p></div>
          <div>Anhänge: <a href="aktuelles/get_file/?repo=17&amp;csrf=first">Info.pdf</a>
          <a href="aktuelles/get_file/?repo=18&amp;csrf=first" title="Programm.pdf herunterladen">📎</a>
          <a href="aktuelles/get_file/?repo=17&amp;csrf=first">Info.pdf</a></div>
          <a href="https://example.org/info">Weitere Informationen</a>
          <script>doNotIncludeThis()</script>
        </div></div></div></div>'''
        await portal.async_blackboard_parse(markup)
        item = portal._collect_items()[0]
        assert item.uid == portal._uid('schwarzes_brett', _stable_id(today, 'Nachrichten der Schulleitung'))
        assert 'Liebe Eltern,\nbitte beachten Sie:' in item.body
        assert 'Der Elternabend beginnt um 19 Uhr.' in item.body
        assert 'Weitere Informationen' in item.body
        assert 'doNotIncludeThis' not in item.body and 'eingestellt am' not in item.body
        assert len(item.attachments) == 2
        assert item.attachments[0].name == 'Info.pdf'
        await portal.async_blackboard_parse(markup.replace('csrf=first', 'csrf=second'))
        assert portal._collect_items()[0].version == item.version
        await portal.async_blackboard_parse(markup.replace('repo=17', 'repo=19'))
        assert portal._collect_items()[0].version != item.version
        # Die erkannten Anhänge gehen durch denselben Sitzungs-Download wie Elternbriefe.
        from unittest.mock import AsyncMock
        pdf = _pdf_bytes('Programm des Elternabends')
        response = AsyncMock()
        response.status = 200
        response.headers = {'Content-Type': 'application/pdf'}
        response.content_length = len(pdf)
        response.read.return_value = pdf
        context = AsyncMock()
        context.__aenter__.return_value = response
        with patch.object(session, 'get', return_value=context) as request:
            await portal._download_item(item)
        assert request.call_count == 2 and len(item.files) == 2
        assert all(f.content == pdf and f.content_type == 'application/pdf' for f in item.files)
        await portal.async_blackboard_parse('<div id="asam_content"></div>')
        assert not portal._collect_items()  # keine Aushänge vom vorigen Kind übernehmen


async def test_blackboard_original_layout_and_missing_date() -> None:
    import aiohttp
    from pyelternportal.student import Student
    from pyelternportal.demo import DEMO_HTML_BLACKBOARD
    from custom_components.eltern_portal_schulmanager.portal import SchulPortal

    async with aiohttp.ClientSession() as session:
        portal = SchulPortal(session, 'demo', '', '')
        portal._student = Student('1', 'Anna Muster (6c)')
        await portal.async_blackboard_parse(DEMO_HTML_BLACKBOARD)
        item = portal._collect_items()[0]
        assert item.body == 'Medienpädagogik'
        assert len(item.attachments) == 1
        await portal.async_blackboard_parse('''<div id="asam_content"><div class="grid"><div class="grid-item">
          <div class="well"><h4>Ohne Datum</h4><div>Wichtiger Text</div></div>
          <div class="well"><p>eingestellt am 01.01.2000 00:00:00</p><h4>Alt</h4><p>Archiv</p></div>
        </div></div></div>''')
        assert len(portal._collect_items()) == 1
        assert portal._collect_items()[0].sent is None
        assert portal._collect_items()[0].body == 'Wichtiger Text'


async def test_blackboard_recovers_content_and_analysis(hass: HomeAssistant, media_dir) -> None:
    """Ein gespeicherter leerer Aushang bekommt Text/PDF, bleibt gelesen und wird neu ausgewertet."""
    from custom_components.eltern_portal_schulmanager.manager import SchulManager
    from custom_components.eltern_portal_schulmanager.const import KIND_BLACKBOARD

    entry = MockConfigEntry(domain=DOMAIN, data={'portals': []}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    manager = SchulManager(hass, entry)
    await manager.async_load()
    item = PortalItem(uid='school-1-blackboard-test', kind=KIND_BLACKBOARD,
        title='Schulleitung', body='', sent=dt_util.now(), url='', version='empty')
    result = PortalResult(school='school', school_name='Demo', base_url='', children=[
        PortalChild(student_id='1', fullname='Anna Muster', firstname='Anna', classname='6c', items=[item])])
    await manager._merge(result)
    stored = manager.items[item.uid]
    stored.update(read=True, status='erledigt', analysis={'status': 'ok', 'summary': 'Reine Information'}, notify=False)
    item.body = 'Bitte lesen Sie den Elternbrief.'
    item.files = [PortalFile('Info.pdf', _pdf_bytes('Bitte bis 20.11.2026 25 EUR ueberweisen.'), 'application/pdf')]
    item.version = 'recovered'
    await manager._merge(result)
    assert stored['read'] and stored['status'] == 'erledigt' and not stored['notify']
    assert stored['analysis']['status'] == 'pending'
    assert stored['body'] == item.body and len(stored['files']) == 1
    assert pathlib.Path(manager.file_abspath(stored['files'][0]['path'])).read_bytes().startswith(b'%PDF')
    assert '25 EUR' in stored['text']
    context = manager._context(stored)
    assert item.body in context['body'] and '25 EUR' in context['body']
    await manager._analyze(stored)
    assert stored['analysis']['status'] == 'fertig'
    # Ein unveränderter Abruf startet keine erneute Auswertung und speichert keine Duplikate.
    analysis = stored['analysis'].copy()
    await manager._merge(result)
    assert stored['analysis'] == analysis and len(stored['files']) == 1


async def test_timetable_regular_teachers_from_child_table() -> None:
    """Use personal course memberships, without guessing intensive teachers."""
    from custom_components.eltern_portal_schulmanager.portal import parse_timetable

    html = """<div id="asam_content"><div class="table-responsive"><table>
      <tr><td>1.<br>08.00 - 08.45</td>
        <td><span><span>M<br>N115</span></span></td>
        <td>L/F<br>226/227</td><td>PhÜ/ChÜ<br>037/207</td>
        <td>MInt<br>N115</td><td>Unbekannt<br>123</td></tr>
      <tr><td>2.<br>08.45 - 09.30</td><td>Sm/Sw<br>TH/TH</td>
        <td>NuT<br>N115</td><td></td><td></td><td></td></tr>
    </table></div><table>
      <tr><td colspan="2"><b>Lehrkräfte von Anna Beispiel</b></td></tr>
      <tr><td colspan="2"><b>Ganze Klasse</b></td></tr>
      <tr><td>Mathematik</td><td>Maria Muster</td></tr>
      <tr><td>Latein</td><td>Lena Lang</td></tr>
      <tr><td>Französisch</td><td>Fritz Frei</td></tr>
      <tr><td>Sport</td><td>Sara Sommer</td></tr>
      <tr><td>Sport</td><td>Stefan Sport</td></tr>
      <tr><td>Natur und Technik</td><td>Nora Natur</td></tr>
      <tr><td>Natur und Technik</td><td>Ingo Info</td></tr>
      <tr><td colspan="2"><b>Geteilte Klassen</b></td></tr>
      <tr><td>8_L_8AB_LAN, Latein</td><td>Lena Lang</td></tr>
      <tr><td>8_PhÜ_8AB_KUR, Physik</td><td>Paul Probe</td></tr>
      <tr><td>8_ChÜ_8AB_CHE, Chemie</td><td>Clara Chemie</td></tr>
      <tr><td colspan="2"><b>Schülergruppen</b></td></tr>
      <tr><td>MInt</td><td>Falsche Zuordnung</td></tr>
    </table></div>"""
    plan = {(x["weekday"], x["lesson"]): x for x in parse_timetable(html)}
    assert plan[1, "1"]["teacher"] == "Maria Muster"
    assert plan[2, "1"]["teacher"] == "Lena Lang"
    assert plan[3, "1"]["teacher"] == "Paul Probe, Clara Chemie"
    assert "teacher" not in plan[4, "1"]  # no base-subject inference for MInt
    assert "teacher" not in plan[5, "1"]
    assert "teacher" not in plan[1, "2"]  # ambiguous whole-class sports list
    assert "teacher" not in plan[2, "2"]  # two teachers for the same subject
    # Exact course codes do support intensive lessons when supplied by the portal.
    html = html.replace("8_L_8AB_LAN, Latein", "8_MInt_8AB_LAN, Mathematik")
    plan = {(x["weekday"], x["lesson"]): x for x in parse_timetable(html)}
    assert plan[4, "1"]["teacher"] == "Lena Lang"
    assert plan[1, "1"]["teacher"] == "Maria Muster"
    # Without the child table, retain the original timetable fields unchanged.
    assert all("teacher" not in x for x in parse_timetable(html.split("</table></div>")[0] + "</table></div></div>"))


async def test_timetable_course_codes_resolve_teacher_initials() -> None:
    from custom_components.eltern_portal_schulmanager.portal import parse_timetable

    html = """<div id="asam_content"><div class="table-responsive"><table>
    <tr><td>1.<br>08.00 - 08.45</td><td>Inf<br>A1</td><td>NuT<br>A2</td><td></td><td></td><td></td></tr>
    </table></div><table>
    <tr><td colspan="2"><b>Lehrkräfte von Beispiel</b></td></tr>
    <tr><td colspan="2">Ganze Klasse</td></tr>
    <tr><td>Natur und Technik</td><td>Karla Kurz</td></tr>
    <tr><td>Natur und Technik</td><td>K. Kurz</td></tr>
    <tr><td colspan="2">Geteilte Klassen</td></tr>
    <tr><td>6_NuTBio_6A_KUR, Natur und Technik</td><td>Karla Kurz</td></tr>
    <tr><td>6_NuTInf_6A_KUR, Natur und Technik</td><td>K. Kurz</td></tr>
    </table></div>"""
    assert [l["teacher"] for l in parse_timetable(html)] == ["Karla Kurz", "Karla Kurz"]
    html = html.replace("6_NuTInf_6A_KUR", "6_NuTInf_6A_AND")
    assert [l["teacher"] for l in parse_timetable(html)] == ["K. Kurz", "Karla Kurz"]


async def test_personal_course_evidence_persists_and_reaches_card_and_sensor(hass, media_dir, hass_ws_client) -> None:
    from custom_components.eltern_portal_schulmanager.manager import school_year
    from custom_components.eltern_portal_schulmanager.sensor import TimetableSensor

    today = dt_util.now().date()
    year = today.year if today.month >= 8 else today.year - 1
    await async_setup_component(hass, "http", {})
    state = {"registrations": ["Int_M_6a"]}

    async def fake_fetch(self, need_download=None, teachers=False):
        result = _fake_result(today)
        child = result.children[0]
        child.classname = "6A"
        child.timetable = [
            {"subject":"M", "weekday":1, "lesson":"6", "end":"13:10"},
            {"subject":"MInt", "weekday":1, "lesson":"7", "end":"14:00"},
        ]
        child.course_registrations = state["registrations"]
        result.teachers = {"KUR":"Karla Kurz"}
        return result

    entry = MockConfigEntry(domain=DOMAIN,
        data={"portals":[{"school":"bspgym","school_name":"M","username":"x","password":"p"}]},
        unique_id=DOMAIN)
    entry.add_to_hass(hass)
    with patch("custom_components.eltern_portal_schulmanager.portal.SchulPortal.async_fetch", fake_fetch):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        manager = entry.runtime_data
        # Read the already-stored PDF text; a different child's letter cannot contribute.
        item = {**next(iter(manager.items.values())), "uid":"evidence", "child":"anna", "title":f"Förderangebote {year}/{year+1}",
                "sent":today.isoformat(), "text":"Freiwillige Intensivierungen Int_M_6a Mathe Mo 7. Std. in X101 KUR 1"}
        manager.items["evidence"] = item
        assert manager.child_timetable("anna")[1]["teacher"] == "Karla Kurz"
        assert manager.child_timetable("anna")[1]["participation"] == "registered"
        item["child"] = "other"
        assert "teacher" not in manager.child_timetable("anna")[1]
        item["child"] = "anna"
        # A failed optional-page read preserves the last confirmed registration.
        state["registrations"] = None
        await manager.async_refresh()
        assert manager.child_timetable("anna")[1]["participation"] == "registered"
        # A successful explicit empty list clears the previous registration.
        state["registrations"] = []
        await manager.async_refresh()
        assert manager.child_timetable("anna")[1]["participation"] == "not_registered"
        sensor = TimetableSensor(manager, "anna")
        assert [l["lesson"] for l in sensor._lessons()] == ["6"]
        client = await hass_ws_client(hass)
        await client.send_json({"id":1,"type":f"{DOMAIN}/data"})
        message = await client.receive_json()
        anna = next(c for c in message["result"]["children"] if c["key"] == "anna")
        assert anna["timetable"][1]["teacher_label"] == "Karla Kurz"
        assert anna["timetable"][1]["teacher_source"]["item_uid"] == "evidence"
        # Stale registrations must not determine next year's participation.
        manager.data["timetable"]["anna"]["registrations_year"] = f"{year-1}-{year%100:02d}"
        assert manager.child_timetable("anna")[1]["participation"] == "unknown"
        assert school_year(today) != manager.data["timetable"]["anna"]["registrations_year"]
