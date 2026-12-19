"""Access checks and field allow-list for the optional Scriptable client."""

from datetime import date, datetime, timezone
import json
from types import SimpleNamespace
from unittest.mock import Mock, patch

from aiohttp import web
import pytest

from custom_components.eltern_portal_schulmanager import widget


def test_snapshot():
    m = Mock()
    m.child_timetable.return_value = [
        {"weekday": 1, "subject": "M", "teacher": "PRIVATE"},
        {"hidden": True}, {"participation": "not_registered"},
    ]
    m.substitution_plan.return_value = {"available": True, "days": [
        {"date": "2026-03-02", "entries": [{"lesson": "2", "kind": "entfall", "info": "PRIVATE"}]},
        {"date": "2028-03-02", "entries": []},
    ]}
    m.archived_events.return_value = {"hidden": "2026-03-01"}
    m.child_events.return_value = [
        {"uid": "1", "category": "schulaufgabe", "subject": "M", "start": date(2026, 3, 2), "title": "PRIVATE"},
        {"uid": "2", "category": "test", "title": "Ex", "start": datetime(2026, 3, 3, 12, tzinfo=timezone.utc)},
        {"uid": "3", "category": "termin", "title": "Kurzarbeit", "start": date(2026, 3, 3)},
        {"uid": "4", "category": "portal", "title": "Schulaufgabe entfällt"},
        {"uid": "5", "category": "termin", "title": "Weihnachtskonzert"},
        {"uid": "6", "category": "vertretung"},
        {"uid": "hidden", "category": "test"},
        {"uid": "7", "category": "test", "start": date(2028, 3, 3)},
    ]
    m.schedule_options.return_value = {"holidays": True}
    m.schedule_entries.return_value = [
        {"kind": "holiday", "date": "2026-03-04", "end": "2026-03-06"},
        {"kind": "holiday", "hidden": True}, {"kind": "lesson_change"},
    ]
    data = widget.snapshot(m, "demo", date(2026, 3, 2))
    assert len(data["lessons"]) == 1
    assert "PRIVATE" not in json.dumps(data)
    assert data["known"] == ["2026-03-02"]
    assert data["changes"][0]["kind"] == "entfall"
    assert [e.get("type") for e in data["events"]] == ["SA", "Ex", "Test", None]
    assert data["events"][-1]["end"] == "2026-03-07"


async def test_widget_access():
    view = widget.WidgetView()
    assert view.requires_auth
    hass, manager, user = Mock(), Mock(), Mock()
    manager.children = {"demo": {"name": "Alex", "classname": "7B"}}
    manager.notification_url.return_value = "/dashboard-schule/demo"
    entry = SimpleNamespace(runtime_data=manager)
    request = Mock(app={"hass": hass}, query={})
    request.get.return_value = user
    hass.config_entries.async_loaded_entries.return_value = []
    with pytest.raises(web.HTTPServiceUnavailable):
        await view.get(request)
    hass.config_entries.async_loaded_entries.return_value = [entry]
    with patch.object(widget.er, "async_get") as registry:
        registry.return_value.async_get_entity_id.side_effect = lambda d, _, uid: d + "." + uid
        request.get.return_value = None
        assert json.loads((await view.get(request)).text)["children"] == []
        request.get.return_value = user
        user.permissions.check_entity.side_effect = lambda eid, _: not eid.startswith("calendar.")
        assert json.loads((await view.get(request)).text)["children"] == []
        request.query = {"child": "demo"}
        with pytest.raises(web.HTTPNotFound):
            await view.get(request)
        user.permissions.check_entity.side_effect = None
        user.permissions.check_entity.return_value = True
        request.query = {}
        response = await view.get(request)
        assert "no-store" in response.headers["Cache-Control"]
        assert json.loads(response.text)["children"][0]["key"] == "demo"
        request.query = {"child": "demo"}
        with patch.object(widget, "snapshot", return_value={"lessons": []}):
            assert json.loads((await view.get(request)).text) == {"lessons": []}
