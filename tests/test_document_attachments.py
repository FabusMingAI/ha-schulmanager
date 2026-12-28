"""Synthetic Word attachments and provider-independent text fallback (#75)."""
from io import BytesIO
from unittest.mock import patch
import zipfile

import pytest
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError

from custom_components.eltern_portal_schulmanager import analyzer
from custom_components.eltern_portal_schulmanager import manager as module
from custom_components.eltern_portal_schulmanager.portal import PortalFile
from tests.test_schedule import manager  # noqa: F401

XML = b'''<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>
<w:p><w:r><w:t>Einladung </w:t></w:r><w:r><w:t>Ausflug</w:t><w:tab/><w:t>21.01.2027</w:t><w:br/><w:t>Bitte anmelden.</w:t></w:r></w:p>
<w:tbl><w:tr><w:tc><w:p><w:r><w:t>8 Euro</w:t></w:r></w:p></w:tc></w:tr></w:tbl><w:p/>
</w:body></w:document>'''


def docx(xml=XML, member="word/document.xml"):
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(member, xml)
    return buffer.getvalue()


@pytest.mark.parametrize("contents,expected", [
    (docx(), "Einladung Ausflug\t21.01.2027\nBitte anmelden.\n8 Euro"),
    (b"not a zip", ""), (docx(b"<broken>"), ""),
    (docx(member="wrong.xml"), ""), (docx(b"x" * (module.MAX_DOCX_XML + 1)), ""),
    (docx(b'<!DOCTYPE x [<!ENTITY ext SYSTEM "file:///not-read">]><x>&ext;</x>'), ""),
])
def test_docx_body_tables_runs_and_invalid_files(tmp_path, contents, expected):
    file = tmp_path / "invitation.docx"
    file.write_bytes(contents)
    assert module._docx_text(str(file)) == expected


def test_docx_missing_and_bounded_stream(tmp_path):
    assert module._docx_text(str(tmp_path / "missing.docx")) == ""
    with patch.object(module, "MAX_DOCX_XML", 10), patch.object(module.zipfile, "ZipFile") as archive:
        archive.return_value.__enter__.return_value.getinfo.return_value.file_size = 1
        archive.return_value.__enter__.return_value.open.return_value = BytesIO(b"x" * 11)
        assert module._docx_text("dummy") == ""


async def test_store_and_reanalyze_mixed_word_pdf_and_images(manager):
    m = manager
    item = m.items["letter"]
    files = [PortalFile("Einladung.DOCX", docx(), "application/octet-stream"),
             PortalFile("Infoblatt.pdf", b"pdf", "application/pdf"),
             PortalFile("Bild.png", b"image", "image/png"),
             PortalFile("Alt.doc", b"old word", "application/msword")]
    with patch.object(module, "_pdf_text", return_value="PDF-Text"):
        await m._store_files(item, files)
        assert "Einladung Ausflug" in item["text"] and "PDF-Text" in item["text"]
        # Stored legacy documents are read again, even if they had no extracted text.
        item["text"] = ""
        ctx = await m._schedule_context(item)
    assert "Einladung Ausflug" in ctx["body"] and "PDF-Text" in ctx["body"]
    assert ctx["attachment_warnings"]
    assert [a["media_content_type"] for a in m._schedule_attachments(item, ctx)] == ["image/png"]
    assert [a["media_content_type"] for a in m._schedule_attachments(item)] == ["image/png"]
    with patch.object(module, "_pdf_text", return_value=""):
        ctx = await m._schedule_context(item)
    # Text in the Word file must not suppress a separate scanned PDF.
    assert [a["media_content_type"] for a in m._schedule_attachments(item, ctx)] == ["application/pdf", "image/png"]
    assert m._schedule_attachments({"files": [{"path": "unknown.bin"}]}) is None
    assert module._attachment_type("document", "APPLICATION/PDF; charset=binary") == "application/pdf"
    assert module._document_text("file.doc", "application/msword") == ""


@pytest.mark.parametrize("body,retry_fails", [("Lesbarer Brieftext", False), ("Lesbarer Brieftext", True), ("", False)])
async def test_rejected_attachment_retries_text_only_once(hass, body, retry_fails):
    calls = []
    async def answer(call):
        calls.append(dict(call.data))
        if "attachments" in call.data or retry_fails:
            raise HomeAssistantError("received non-image attachment")
        return {"data": {"zusammenfassung": "Text ausgewertet"}}
    hass.services.async_register("ai_task", "generate_data", answer, supports_response=SupportsResponse.ONLY)
    ctx = {"body": body}
    attachments = [{"media_content_id": "media-source://test/scanned.pdf", "media_content_type": "application/pdf"}]
    if not body or retry_fails:
        with pytest.raises(analyzer.AnalyzeError):
            await analyzer.async_analyze_ai(hass, "ai_task.test", ctx, attachments)
    else:
        result = await analyzer.async_analyze_ai(hass, "ai_task.test", ctx, attachments)
        assert result["summary"] == "Text ausgewertet" and result["warnings"]
        assert calls[0]["instructions"] == calls[1]["instructions"]
    assert len(calls) == (2 if body else 1)
    assert "attachments" in calls[0]
    if body:
        assert "attachments" not in calls[1]


async def test_unreadable_word_preserves_ai_and_warning_in_message(manager):
    m = manager
    from custom_components.eltern_portal_schulmanager.const import CONF_AI_ENTITY
    m.hass.config_entries.async_update_entry(m.entry, options={CONF_AI_ENTITY: "ai_task.test"})
    item = m.items["letter"]
    await m._store_files(item, [PortalFile("Kaputt.docx", b"bad", module.DOCX_MIME)])
    calls = []
    async def answer(call):
        calls.append(call.data)
        return {"data": {"zusammenfassung": "Lesbarer Brief"}}
    m.hass.services.async_register("ai_task", "generate_data", answer, supports_response=SupportsResponse.ONLY)
    await m._analyze(item)
    assert item["analysis"]["method"] == "ki"
    assert item["analysis"]["warnings"] and item["analysis"]["error"]
    assert "attachments" not in calls[0]


async def test_empty_unreadable_document_is_not_a_successful_ai_analysis(hass):
    with pytest.raises(analyzer.AnalyzeError, match="Kein lesbarer Inhalt"):
        await analyzer.async_analyze_ai(hass, "ai_task.test", {"body": "", "attachment_warnings": ["Unlesbar"]})


async def test_archive_reanalysis_recovers_word_and_preserves_warning(manager):
    m = manager
    from custom_components.eltern_portal_schulmanager.const import CONF_AI_ENTITY
    from custom_components.eltern_portal_schulmanager.websocket import _item_light
    m.hass.config_entries.async_update_entry(m.entry, options={CONF_AI_ENTITY: "ai_task.test"})
    item = m.items["letter"]
    await m._store_files(item, [PortalFile("Einladung.docx", docx(), module.DOCX_MIME),
                                PortalFile("Scan.pdf", b"pdf", "application/pdf")])
    item["text"] = ""  # Stored before Word extraction was available.
    calls = []
    async def answer(call):
        calls.append(dict(call.data))
        if call.data.get("attachments"):
            raise HomeAssistantError("unsupported media")
        return {"data": {"termine": [{"titel": "Ausflug", "datum": "2027-01-21",
                                     "beleg": "Einladung Ausflug", "sicher": False}]}}
    m.hass.services.async_register("ai_task", "generate_data", answer, supports_response=SupportsResponse.ONLY)
    with patch.object(module, "_pdf_text", return_value=""):
        await m._schedule_backfill()
    assert len(calls) == 2 and "Einladung Ausflug" in calls[1]["instructions"]
    assert "Einladung Ausflug" in item["text"]
    assert m._schedule_scan(item)["warnings"]
    assert _item_light(m, item)["analysis_warnings"]
    assert not m._schedule_needs_scan(item)
    assert item["analysis"]["status"] == "archiv" and item["read"] is True
    assert not m.tasks


async def test_regular_reanalysis_persists_word_text_and_clears_old_wrong_due(manager):
    m = manager
    from custom_components.eltern_portal_schulmanager.const import CONF_AI_ENTITY
    m.hass.config_entries.async_update_entry(m.entry, options={CONF_AI_ENTITY: "ai_task.test"})
    item = m.items["letter"]
    item.update(sent="2026-12-03T10:00:00", body="Bitte nächste Woche Mittwoch zurückgeben.")
    await m._store_files(item, [PortalFile("Einladung.docx", docx(), module.DOCX_MIME)])
    item["text"] = ""
    async def answer(call):
        return {"data": {"aufgaben": [{"titel": "Zurückgeben", "faellig": "2026-12-10", "beleg": item["body"]}],
                         "termine": [{"titel": "Abgabe", "datum": "2026-12-10", "beleg": item["body"], "sicher": True}]}}
    m.hass.services.async_register("ai_task", "generate_data", answer, supports_response=SupportsResponse.ONLY)
    await m._analyze(item)
    assert "Einladung Ausflug" in item["text"] and not m._schedule_needs_scan(item)
    task = next(iter(m.tasks.values()))
    assert task["due"] is None and "Frist prüfen" in task["details"]
    task["due"] = "2026-12-10"
    await m._analyze(item)
    assert task["due"] is None  # The withheld deadline replaces an existing incorrect one.
    assert next(iter(m.data["events"].values()))["status"] == "proposed"
