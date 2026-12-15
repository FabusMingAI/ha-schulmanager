"""Message-relative date context without rewriting source evidence (#68)."""
from datetime import date

import pytest
from homeassistant.core import SupportsResponse

from custom_components.eltern_portal_schulmanager import analyzer
from custom_components.eltern_portal_schulmanager.schedule import rule_events


@pytest.mark.parametrize("sent,text,expected", [
    ("2026-12-14", "Bitte geben Sie bis Freitag 8 Euro mit.", '"bis Freitag": 18.12.2026'),
    ("2026-12-09", "Bitte geben Sie am Montag 4 Euro mit.", '"am Montag": 14.12.2026'),
    ("2026-12-10", "Anmeldung nächste Woche Mittwoch zurückgeben.", '"nächste Woche Mittwoch": 16.12.2026'),
    ("2026-12-18", "nächste Woche am Mittwoch", '"nächste Woche am Mittwoch": 23.12.2026'),
    ("2026-12-18", "Mittwoch nächster Woche", '"Mittwoch nächster Woche": 23.12.2026'),
    ("2026-12-18", "kommende Woche am Mittwoch", '"kommende Woche am Mittwoch": 23.12.2026'),
    ("2026-12-18", "Mittwoch kommender Woche", '"Mittwoch kommender Woche": 23.12.2026'),
    ("2026-12-18", "bis spätestens nächsten Dienstag", '"bis spätestens nächsten Dienstag": 22.12.2026'),
    ("2026-12-18", "bis kommenden Freitag", '"bis kommenden Freitag": 25.12.2026'),
    ("2026-12-17", "bis Freitagmittag", '"bis Freitagmittag": 18.12.2026'),
    ("2026-12-18", "am Samstagabend", '"am Samstagabend": 19.12.2026'),
    ("2026-12-18", "am Sonntag", '"am Sonntag": 20.12.2026'),
    (date(2026, 12, 31), "am Montag", '"am Montag": 04.01.2027'),
    ("2026-12-09T23:59:00+01:00", "AM MONTAG", '"AM MONTAG": 14.12.2026'),
])
def test_weekday_hints_are_relative_to_message_date(sent, text, expected):
    assert expected in analyzer._weekday_hints(text, sent)


@pytest.mark.parametrize("text,sent", [
    ("am Montag, den 21.12.", "2026-12-18"),
    ("am Donnerstag, den 14. Januar", "2026-12-14"),
    ("bis Freitag (18.12.)", "2026-12-17"),
    ("am Montag (den 21.12.)", "2026-12-18"),
    ("am Montag 2026-12-21", "2026-12-18"),
    ("nächste Woche Montag, den 21.12.", "2026-12-18"),
    ("Montag bis Freitag", "2026-12-14"),
    ("bis übernächsten Freitag", "2026-12-18"),
    ("am Montag übernächster Woche", "2026-12-18"),
    ("am Montag in der nächsten Woche", "2026-12-18"),
    ("bis Freitag", "2026-12-18"),
    ("bis diesen Freitag", "2026-12-18"),
    ("Information ohne Wochentag.", "2026-12-18"),
    ("am Montag", None),
    ("am Montag", "invalid"),
    ("am Montag", "2026-02-30"),
    ("am Montag", "9999-12-31"),
])
def test_ambiguous_explicit_or_invalid_dates_get_no_hint(text, sent):
    assert analyzer._weekday_hints(text, sent) == ""


def test_combined_hints_do_not_duplicate_overlapping_expressions():
    hints = analyzer._weekday_hints(
        "Nächste Woche am Mittwoch abgeben. Bis Freitag zahlen. Bis Freitag zahlen.", "2026-12-14")
    assert hints.count("23.12.2026") == 1
    assert hints.count("18.12.2026") == 1
    assert '"am Mittwoch"' not in hints


@pytest.mark.parametrize("today", ["2026-12-14", "2027-01-23"])
async def test_prompt_hints_preserve_original_evidence_and_helper_confirmation(hass, freezer, today):
    freezer.move_to(today)
    body = ("Am Donnerstag, den 14. Januar, gehen wir zum Eislaufen. "
            "Bitte geben Sie bis Freitag 8 Euro mit. "
            "Helfer für den Kuchenverkauf am 21.01. können sich freiwillig melden.")
    calls = []

    async def answer(call):
        calls.append(call.data)
        return {"data": {"termine": [
            {"titel": "Kuchenverkauf", "datum": "2027-01-21", "sicher": True,
             "optional": True, "beleg": "Helfer für den Kuchenverkauf am 21.01."},
            {"titel": "Frist", "datum": "2026-12-18", "sicher": True,
             "beleg": "Bitte geben Sie bis Freitag 8 Euro mit."},
            {"titel": "Erfundener Beleg", "datum": "2026-12-18", "sicher": True,
             "beleg": '"bis Freitag": 18.12.2026'},
        ]}}

    hass.services.async_register("ai_task", "generate_data", answer, supports_response=SupportsResponse.ONLY)
    ctx = {"sent": "2026-12-14", "body": body}
    result = await analyzer.async_analyze_ai(hass, "ai_task.test", ctx)
    prompt = calls[0]["instructions"]
    assert f"Heute ist {today}" in prompt
    assert '"bis Freitag": 18.12.2026' in prompt
    assert prompt.split("--- TEXT ---\n")[1].strip() == body
    assert ctx["body"] == body
    assert "nicht für Rückblicke" in prompt
    assert "Helferaufrufe und freiwillige Angebote mit Datum als Termin mit optional true" in prompt
    assert [e["status"] for e in result["events"]] == ["proposed", "confirmed", "proposed"]
    assert result["events"][1]["details"] == "Bitte geben Sie bis Freitag 8 Euro mit."


@pytest.mark.parametrize("body", [
    "Helfer für den Kuchenverkauf am 21.01. können sich freiwillig melden.",
    "Freiwillige Unterstützung am 21.01. gesucht.",
])
def test_dated_volunteer_calls_are_local_suggestions(body):
    events = rule_events({"body": body, "sent_date": date(2026, 12, 14)})
    assert len(events) == 1
    assert events[0]["date"] == "2027-01-21"
    assert events[0]["status"] == "proposed"
    assert events[0]["details"] == body
    assert not rule_events({"body": "Freiwillige Helfer gesucht."})
