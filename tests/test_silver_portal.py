"""Portal protocol failures, optional pages and malformed server responses."""
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import aiohttp
import pytest

from custom_components.eltern_portal_schulmanager import portal as p


class Response:
    def __init__(self, *, body=b"PDF", text="", status=200, headers=None, length=None):
        self.status = status
        self.headers = headers or {"Content-Type": "application/pdf"}
        self.content_length = length
        self.read = AsyncMock(return_value=body)
        self.text = AsyncMock(return_value=text)
        self.raise_for_status = Mock()
    async def __aenter__(self):
        return self
    async def __aexit__(self, *args):
        return False


def test_download_filename_encoding_and_school_links():
    assert p.school_from_input("bspgym.eltern-portal.org/login") == "bspgym"
    assert p._filename_from_response(Response(headers={"Content-Disposition": "attachment; filename*=UTF-8''Gr%C3%BCn.pdf"}), "fallback") == "Grün.pdf"
    assert p._filename_from_response(Response(headers={"Content-Disposition": 'attachment; filename="GrÃ¼n.pdf"'}), "fallback") == "Grün.pdf"
    assert p._filename_from_response(Response(headers={"Content-Disposition": 'attachment; filename="普通.pdf"'}), "fallback") == "普通.pdf"


@pytest.mark.parametrize("response,expected", [
    (Response(status=503), 0),
    (Response(headers={"Content-Type": "text/html"}), 0),
    (Response(length=p.MAX_FILE_SIZE+1), 0),
    (Response(body=b"oversize"), 0),
    (Response(), 1),
])
async def test_attachment_validation(response, expected):
    client = p.SchulPortal(Mock(get=Mock(return_value=response)), "bspgym", "x", "p")
    item = p.PortalItem("id", "nachricht", "Title", "", None, "https://example.invalid", attachments=[p.PortalAttachment(None, "download")])
    limit = 2 if response.read.return_value == b"oversize" else p.MAX_FILE_SIZE
    with patch.object(p, "MAX_FILE_SIZE", limit):
        await client._download_item(item)
    assert len(item.files) == expected
    if expected:
        assert item.files[0].name == "anhang_1.pdf"


async def test_download_connection_failure_and_optional_sections():
    client = p.SchulPortal(Mock(get=Mock(side_effect=aiohttp.ClientConnectionError("offline"))), "bspgym", "x", "p")
    item = p.PortalItem("id", "nachricht", "Title", "", None, "", attachments=[p.PortalAttachment("file.pdf", "download")])
    await client._download_item(item)
    assert not item.files
    assert "nicht verfügbar" in await client._section("lesson", AsyncMock(side_effect=aiohttp.ClientConnectionError()))
    assert "changed layout" in await client._section("letter", AsyncMock(side_effect=ValueError("changed layout")))
    with pytest.raises(aiohttp.ClientConnectionError):
        await client._section("letter", AsyncMock(side_effect=aiohttp.ClientConnectionError()))


async def test_message_detail_missing_rows_and_external_links():
    client = p.SchulPortal(Mock(), "bspgym", "x", "p")
    assert client._parse_message_detail("<html></html>") == (None, "", [])
    markup = '''<div id="message-thread-grid"><div class="row"><div>single</div></div>
    <div class="row"><div>Author</div><div>no segment</div></div>
    <div class="row"><div>Author</div><div><div class="ui segment">Hello
    <a href="mailto:x@example.invalid">mail</a><a href="https://example.invalid/info">external</a>
    <a href="download/1">file.pdf</a></div></div></div></div>'''
    _, body, attachments = client._parse_message_detail(markup)
    assert 'https://example.invalid/info' in body
    assert len(attachments) == 1
    # Unknown rows and broken dates do not abort reading other messages.
    client._student = SimpleNamespace(student_id="7", messages=[])
    html = '''<table id="messages-fachlehrer-table"><tbody><tr class="message-row"><td>x</td></tr>
    <tr class="message-row" onclick="showMessageFachlehrer(1, 2)"><td>Author</td><td></td><td>Title</td><td>undated</td></tr></tbody></table>'''
    client._session = Mock(get=Mock(return_value=Response(text=markup)))
    await client.async_message_parse(html)
    assert len(client._extra_messages) == 1
    assert client._extra_messages[0].sent is None


async def test_messages_only_fetch_threads_for_selected_child():
    """A grey row is another child's thread, not another unread state (#69)."""
    session = Mock(get=Mock(return_value=Response(text='''<div id="message-thread-grid">
        <div class="row"><div>Lehrer:</div><div><div class="ui segment">Hallo</div></div></div>
        </div>''')))
    client = p.SchulPortal(session, "bspgym", "x", "p")
    row = (
        '<tr class="message-row {grey}" onclick="showMessageFachlehrer({thread}, 10)">'
        '<td>Lehrer</td><td></td><td>Kind {owner}</td><td>14.12.2026 10:00</td></tr>'
    )
    actual = []
    for selected in ("7", "8"):
        session.get.reset_mock()
        client._student = SimpleNamespace(student_id=selected, messages=[])
        html = '<table id="messages-fachlehrer-table"><tbody>' + ''.join(
            row.format(grey="unread" if owner == selected else "unread grey highlighted",
                       thread=thread, owner=owner)
            for owner, thread in (("7", 1234), ("8", 1235))
        ) + '</tbody></table>'
        await client.async_message_parse(html)
        assert len(client._extra_messages) == 1
        item = client._extra_messages[0]
        assert item.title == f"Kind {selected}"
        session.get.assert_called_once_with(item.url)
        actual.append(item.uid)
    assert actual == ["bspgym-7-nachricht-1234_10", "bspgym-8-nachricht-1235_10"]
    # A list containing only other children's threads must not load any detail.
    session.get.reset_mock()
    await client.async_message_parse(html.replace('message-row unread"', 'message-row unread grey"'))
    assert not client._extra_messages
    session.get.assert_not_called()


async def test_online_fetch_keeps_optional_errors_scoped():
    # Seed realistic student objects from the dependency's demo, then exercise
    # the online protocol with fully mocked HTTP; no live school is contacted.
    client = p.SchulPortal(Mock(), "demo", "x", "p")
    await client.async_base_demo()
    await client.async_login_demo()
    client._demo = False
    client.school = "bspgym"
    with patch.object(client, "async_base_online", new=AsyncMock()), patch.object(client, "async_login_online", new=AsyncMock()), patch.object(client, "async_set_child_online", new=AsyncMock()), patch.object(client, "async_teachers_online", new=AsyncMock(side_effect=ValueError("not enabled"))), patch.object(client, "async_course_registrations_online", new=AsyncMock(side_effect=ValueError("not enabled"))), patch.object(p.ElternPortalAPI, "async_logout_online", new=AsyncMock(side_effect=aiohttp.ClientError())):
        for section in ("appointment", "letter", "message", "blackboard", "poll", "lesson", "substitution", "sicknote"):
            setattr(client, f"async_{section}_online", AsyncMock(side_effect=ValueError("section unavailable")))
        result = await client.async_fetch(teachers=True)
    assert result.children
    assert result.errors and result.children[0].timetable is None
    assert not client._keep_session and client._student is None


async def test_teacher_and_registration_pages():
    session = Mock(get=Mock(return_value=Response(text="<html></html>")))
    client = p.SchulPortal(session, "bspgym", "x", "p")
    assert await client.async_teachers_online() == {}
    assert await client.async_course_registrations_online() is None
    assert session.get.call_count == 2


def test_teacher_table_and_missing_cells():
    html = '''<div><h3>Stundenplankürzel der Lehrkräfte</h3></div><div><span>empty row</span></div>
    <div><b>AB</b><span>Anna Example</span></div><h3>Other information</h3>'''
    result = p.parse_teachers(html)
    assert result.get("AB") == "Anna Example"


async def test_online_fetch_downloads_before_logout():
    client = p.SchulPortal(Mock(), "demo", "x", "p")
    await client.async_base_demo()
    await client.async_login_demo()
    client._demo = False
    client.school = "bspgym"
    with patch.object(client, "async_base_online", new=AsyncMock()), patch.object(client, "async_login_online", new=AsyncMock()), patch.object(client, "async_set_child_online", new=AsyncMock()), patch.object(client, "async_teachers_online", new=AsyncMock(return_value={"AB": "Example"})), patch.object(client, "async_course_registrations_online", new=AsyncMock(return_value=[])), patch.object(client, "_download_item", new=AsyncMock()) as download, patch.object(p.ElternPortalAPI, "async_logout_online", new=AsyncMock()) as logout:
        for section in ("appointment", "letter", "message", "blackboard", "poll", "lesson", "substitution", "sicknote"):
            setattr(client, f"async_{section}_online", getattr(client, f"async_{section}_demo"))
        result = await client.async_fetch(lambda _: True, teachers=True)
        assert result.children and result.teachers == {"AB": "Example"}
        assert download.called
        logout.assert_awaited_once()
        client._keep_session = True
        await client.async_logout_online()
        assert logout.await_count == 1
        client._keep_session = False
        await client.async_logout_online()
        assert logout.await_count == 2


async def test_blackboard_ignores_missing_heading_and_bad_dates():
    client = p.SchulPortal(Mock(), "demo", "x", "p")
    await client.async_base_demo()
    await client.async_login_demo()
    client._student = client.students[0]
    await client.async_blackboard_parse('''<div id="asam_content"><div class="grid">
    <div class="grid-item"><div class="well">no heading</div></div>
    <div class="grid-item"><div class="well"><h4>Old</h4>eingestellt am 01.01.2000</div></div>
    <div class="grid-item"><div class="well"><h4>Undated</h4>eingestellt am 31.02.2026<a href="https://external.example.invalid/file.pdf">link</a><a href="information">info</a></div></div>
    </div></div>''')
    assert len(client._blackboard_items) == 1
    assert client._blackboard_items[0].title == "Undated"
    assert client._blackboard_items[0].sent is None



CLASS_PAGE = """<h2>Kommunikation Eltern/Klassenleitung <small>(Erika Mustermann)</small></h2>
<a class="ui button" href="meldungen/kommunikation/neu">Neue Kontaktanfrage</a>
<div class='ui styled fluid accordion'>
    <div class='title' data-unread="512">
        <i class="dropdown icon"></i>
        <span class="ui text blue">
            Nachricht der Klassenleitung: Wichtelgeschenke            </span>
        <span class="pull-right">
            09.12.2026 21:32:05        </span>
    </div>
    <div class='content'>
        <p>Liebe Eltern,

bitte ein Geschenk bis 5&euro; besorgen.
&nbsp;
Die &Uuml;bergabe ist am 22.12.

Herzliche Gr&uuml;&szlig;e,
Frau Beispiel</p>
        <p><a href="download/77">Liste.pdf</a> <a href="https://example.invalid/info">Info</a></p>
    </div>
    <div class='title' >
        <i class="dropdown icon"></i>
        <span class="ui text ">Elternanfrage zum Wandertag</span>
        <span class="pull-right">23.09.2026 18:20:14</span>
    </div>
    <div class='content'><p>Treffpunkt 8:30 Uhr.</p></div>
</div>"""


async def test_class_messages_from_accordion():
    """Kommunikation Eltern/Klassenleitung: Text steht direkt auf der Seite."""
    session = Mock(get=Mock(return_value=Response(text=CLASS_PAGE)))
    client = p.SchulPortal(session, "bspgym", "x", "p")
    client._student = SimpleNamespace(student_id="7", messages=[])
    await client.async_class_message_online()
    session.get.assert_called_once_with("https://bspgym.eltern-portal.org/meldungen/kommunikation")
    first, second = client._class_messages
    assert first.title == "Wichtelgeschenke"
    assert first.sender == "Klassenleitung"
    assert first.sent == datetime(2026, 12, 9, 21, 32, 5)
    assert first.body.startswith("Liebe Eltern,\n\nbitte ein Geschenk bis 5€ besorgen.")
    assert "Übergabe ist am 22.12." in first.body and "\n\n\n" not in first.body
    assert "https://example.invalid/info" in first.body
    assert [a.href for a in first.attachments] == ["download/77"]
    assert first.meta == {"kanal": "klassenleitung", "ungelesen": True}
    assert first.uid.startswith("bspgym-7-nachricht-kl_")
    assert second.title == "Elternanfrage zum Wandertag"
    assert second.body == "Treffpunkt 8:30 Uhr."
    assert second.meta["ungelesen"] is False
    # Stabile IDs über Abrufe und Lesestatus hinweg, neue Version nur bei Textänderung
    uids = [i.uid for i in client._class_messages]
    versions = [i.version for i in client._class_messages]
    await client.async_class_message_parse(CLASS_PAGE.replace('data-unread="512"', ""))
    assert [i.uid for i in client._class_messages] == uids
    assert [i.version for i in client._class_messages] == versions
    await client.async_class_message_parse(CLASS_PAGE.replace("8:30", "9:00"))
    assert client._class_messages[1].uid == uids[1]
    assert client._class_messages[1].version != versions[1]
    # Keine Nachrichten: leere Liste, kein Fehler
    await client.async_class_message_parse("<html><h3>Kontaktanfragen</h3></html>")
    assert client._class_messages == []


async def test_class_messages_page_missing_is_silent():
    client = p.SchulPortal(Mock(get=Mock(return_value=Response(status=404))), "bspgym", "x", "p")
    client._student = SimpleNamespace(student_id="7", messages=[])
    await client.async_class_message_online()
    assert client._class_messages == []


async def test_phone_and_mail_links_are_not_attachments():
    """tel:-Links wurden als Anhang behandelt und bei jedem Abruf erneut geladen."""
    client = p.SchulPortal(Mock(), "bspgym", "x", "p")
    markup = '''<div id="message-thread-grid"><div class="row"><div>Lehrer:</div><div><div class="ui segment">
    Bitte anrufen: <a href="tel:0160/ 1234567">0160/ 1234567</a> oder
    <a href="TEL:+49891234">089 1234</a>, <a href="sms:0160">SMS</a>, <a href="mailto:x@example.invalid">Mail</a>
    <a href="download/1">file.pdf</a></div></div></div></div>'''
    _, body, attachments = client._parse_message_detail(markup)
    assert [a.href for a in attachments] == ["download/1"]
    assert "0160/ 1234567" in body and "089 1234" in body and "(tel:" not in body
    # Klassenleitung: gleiche Regel
    client._student = SimpleNamespace(student_id="7", messages=[])
    await client.async_class_message_parse(
        "<div class='ui accordion'><div class='title'><span class='ui text'>Info</span>"
        "<span class='pull-right'>01.12.2026 10:00:00</span></div><div class='content'>"
        "<p>Ruf an: <a href='tel:0160/ 1234567'>0160/ 1234567</a></p></div></div>"
    )
    item = client._class_messages[0]
    assert item.attachments == [] and item.body == "Ruf an: 0160/ 1234567"
    # Bereits gespeicherte tel:-Anhänge werden nicht mehr angefragt
    session = Mock(get=Mock())
    client = p.SchulPortal(session, "bspgym", "x", "p")
    stored = p.PortalItem("id", "nachricht", "T", "", None, "", attachments=[p.PortalAttachment("Tel", "tel:0160/ 1234567")])
    await client._download_item(stored)
    session.get.assert_not_called()
    assert not stored.files


@pytest.mark.parametrize("value,expected", [
    ("09.12.2026 21:32:05", datetime(2026, 12, 9, 21, 32, 5)),
    ("09.12.2026 21:32", datetime(2026, 12, 9, 21, 32)),
    ("09.12.2026", datetime(2026, 12, 9)),
    ("21:32:05 am 09.12.2026", datetime(2026, 12, 9, 21, 32, 5)),
    ("31.02.2026 21:32:05", None),
    ("09.12.2026 25:32:05", None),
    ("09.12.2026 21:32:99", None),
    (None, None),
    ("undated", None),
])
def test_class_message_datetime_precision_and_fallbacks(value, expected):
    assert p._parse_portal_datetime(value) == expected


async def test_same_subject_class_messages_keep_distinct_stable_ids():
    client = p.SchulPortal(Mock(), "bspgym", "x", "p")
    client._student = SimpleNamespace(student_id="7", messages=[])
    entries = [
        '<div class="title"><span class="text">Info</span>'
        f'<span class="pull-right">09.12.2026 21:32:{second}</span></div>'
        f'<div class="content"><p>{body}</p></div>'
        for second, body in (("05", "First message"), ("45", "Second message"))
    ]
    page = '<div class="ui accordion">' + ''.join(entries) + '</div>'
    await client.async_class_message_parse(page)
    ids = {item.body: item.uid for item in client._class_messages}
    assert len(set(ids.values())) == 2
    # Portal order and repeated fetches must not change either identity.
    await client.async_class_message_parse(
        '<div class="ui accordion">' + ''.join(reversed(entries)) + '</div>'
    )
    assert {item.body: item.uid for item in client._class_messages} == ids
    # Identical messages for another child must remain separate as well.
    client._student = SimpleNamespace(student_id="8", messages=[])
    await client.async_class_message_parse(page)
    assert not set(ids.values()) & {item.uid for item in client._class_messages}


@pytest.mark.parametrize("failure", ["timeout", "disconnect", 403, 500])
async def test_class_message_failure_does_not_abort_online_fetch(failure):
    """Exercise the full fetch, including later sections and every child."""
    response = Response()
    session = Mock(get=Mock(return_value=response))
    if failure == "timeout":
        session.get.side_effect = TimeoutError("class page timed out")
    elif failure == "disconnect":
        session.get.side_effect = aiohttp.ServerDisconnectedError()
    else:
        response.raise_for_status.side_effect = aiohttp.ClientResponseError(
            Mock(real_url="https://bspgym.eltern-portal.org/meldungen/kommunikation"),
            (), status=failure,
        )
    client = p.SchulPortal(session, "demo", "x", "p")
    await client.async_base_demo()
    await client.async_login_demo()
    child_ids = [str(student.student_id) for student in client.students]
    assert child_ids
    client._demo = False
    client.school = "bspgym"
    client.homework_fetch = False
    for section in ("appointment", "letter", "message", "blackboard", "poll", "lesson", "substitution", "sicknote"):
        setattr(client, f"async_{section}_online", AsyncMock())
    with patch.object(client, "async_base_online", new=AsyncMock()), \
         patch.object(client, "async_login_online", new=AsyncMock()), \
         patch.object(client, "async_set_child_online", new=AsyncMock()), \
         patch.object(client, "async_course_registrations_online", new=AsyncMock(return_value=[])), \
         patch.object(p.ElternPortalAPI, "async_logout_online", new=AsyncMock()) as logout:
        result = await client.async_fetch()
    assert [str(child.student_id) for child in result.children] == child_ids
    assert len(result.errors) == len(child_ids)
    assert all(error.startswith("class_message: nicht verfügbar") for error in result.errors)
    assert client.async_poll_online.await_count == len(child_ids)
    assert client.async_sicknote_online.await_count == len(child_ids)
    assert all(child.timetable == [] for child in result.children)
    assert all(child.course_registrations == [] for child in result.children)
    logout.assert_awaited_once()
    assert not client._keep_session and client._student is None
