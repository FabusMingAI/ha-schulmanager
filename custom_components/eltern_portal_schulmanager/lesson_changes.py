"""Conservative, source-backed temporary changes to regular timetable lessons.

Never overwrite the portal timetable. Derive an overlay from original messages;
AI summaries and senders are deliberately not evidence for a cancellation.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import date, timedelta
from functools import lru_cache
import json
import re
from typing import Any

from bs4 import BeautifulSoup

from .classes import concerns_class
from .schedule import HOLIDAYS, identity, in_holidays, lesson_uid

_SUBJECTS = {
    "d": "deutsch", "m": "mathematik|mathe", "e": "englisch", "l": "latein",
    "f": "französisch", "s": "spanisch", "ph": "physik", "c": "chemie",
    "b": "biologie", "g": "geschichte", "geo": "geographie|geografie", "inf": "informatik",
    "mu": "musik", "ku": "kunst", "sp": "sport", "eth": "ethik", "reli": "religion",
}
_DATE = r"(\d{1,2})\.(\d{1,2})\.(\d{4})?"
_CANCEL = re.compile(r"\b(?:pausiert|ausgesetzt|entfällt|entfallen|ausfallen)\b|\bfällt\b.{0,100}\baus\b|\b(?:findet|finden)\b.{0,100}\bnicht\s+statt\b", re.I)
_NO_SUBJECT = re.compile(r"\bkein(?:e|en|er)?\s+", re.I)
_RESUME = re.compile(r"\b(?:wieder\s+(?:statt|aufgenommen)|wiederaufgenommen)\b", re.I)
_UNCERTAIN = re.compile(r"\b(?:vielleicht|möglicherweise|eventuell|voraussichtlich|könnte|könnten|falls|ob)\b|\?", re.I)


def subject_key(subject: str) -> tuple[str, bool]:
    """Keep intensification separate from the regular subject, including iL/LInt."""
    code = re.sub(r"[^a-zäöüß]", "", subject.casefold())
    intensive = "int" in code or bool(re.fullmatch(r"i[dmelfs]", code))
    if re.fullmatch(r"i[dmelfs]", code):
        code = code[1:]
    code = re.sub(r"intensivierungsunterricht|intensivierungskurs|intensivierung|int", "", code)
    for key, aliases in _SUBJECTS.items():
        if code == key or re.fullmatch(aliases, code):
            return key, intensive
    return code, intensive


def _day(match: re.Match, sent: date) -> date | None:
    try:
        value = date(int(match[3] or sent.year), int(match[2]), int(match[1]))
        if not match[3] and (value - sent).days < -120:
            value = value.replace(year=value.year + 1)
        return value
    except ValueError:
        return None


def _period(text: str, sent: date, resume: bool) -> tuple[str, str | None, bool]:
    start = sent
    begin = re.search(r"\b(?:ab|vom|von|am)\s+(?:dem\s+)?" + _DATE, text, re.I)
    if begin:
        start = _day(begin, sent)
    elif re.search(r"\bab\s+morgen\b", text, re.I):
        start += timedelta(days=1)
    end = None
    until = re.search(r"\bbis\s+(?:(?:einschließlich|zum)\s+)?" + _DATE, text, re.I)
    if until:
        end = _day(until, sent)
    else:
        holiday = re.search(r"\bbis\s+(?:(?:zu|vor)\s+)?(?:(?:den|die|zu den)\s+)?(Weihnachtsferien|Osterferien|Pfingstferien|Sommerferien|Herbstferien|Frühjahrsferien)\b", text, re.I)
        if holiday:
            ranges = [date.fromisoformat(a) for name, a, _b in HOLIDAYS
                      if name.casefold() == holiday[1].casefold() and sent <= date.fromisoformat(a) <= sent + timedelta(days=366)]
            end = min(ranges) - timedelta(days=1) if ranges else None
        elif re.search(r"\bbis\s+(?:zum\s+)?(?:Ende\s+(?:des|dieses)\s+Jahres|Jahresende)\b", text, re.I):
            end = date(sent.year, 12, 31)
        elif begin and re.match(r"am\b", begin[0], re.I):
            end = start
    valid = bool(start and (resume or end) and (not end or start <= end <= start + timedelta(days=366)))
    # Unknown relative beginnings need a decision instead of inventing a date.
    if re.search(r"\bab\s+(?!sofort\b|heute\b|morgen\b|dem\s+\d|\d)\w+", text, re.I):
        valid = False
    return (start or sent).isoformat(), end.isoformat() if end else None, valid


def lesson_changes(items: list[dict[str, Any]], lessons: list[dict[str, Any]],
                   classname: str, today: date) -> list[dict[str, Any]]:
    """Reuse unchanged source evidence; callers receive independent results.

    Key the cache by actual content, not just message IDs or portal versions:
    edits, timetable changes, class changes and the date must all take effect.
    """
    sources = [{key: item.get(key) for key in ("uid", "sent", "title", "body", "text", "url")}
               for item in items]
    return deepcopy(_cached_lesson_changes(
        json.dumps(sources, sort_keys=True), json.dumps(lessons, sort_keys=True), classname, today,
    ))


@lru_cache(maxsize=8)
def _cached_lesson_changes(sources: str, timetable: str, classname: str, today: date) -> list[dict[str, Any]]:
    return _extract_lesson_changes(json.loads(sources), json.loads(timetable), classname, today)


def _extract_lesson_changes(items: list[dict[str, Any]], lessons: list[dict[str, Any]],
                            classname: str, today: date) -> list[dict[str, Any]]:
    """Extract current-school-year directives; ambiguous details stay proposals."""
    year = today.year if today.month >= 8 else today.year - 1
    subjects = {subject_key(l.get("subject") or "") for l in lessons}
    # Compile each subject once, rather than for every paragraph in the archive.
    patterns = {}
    for key, intensive in subjects:
        names = _SUBJECTS.get(key, re.escape(key) if len(key) >= 3 else r"(?!)")
        base = rf"(?:{names})"
        int_pattern = rf"\b{base}[\s-]*(?:intensivierung\w*|int\b)|\bintensivierung\w*(?:\s+(?:in|im\s+Fach))?[\s-]+{base}\b|\b{re.escape(key)}Int\b"
        patterns[(key, intensive)] = re.compile(int_pattern if intensive else rf"\b{base}(?:unterricht)?\b", re.I)
    out = []
    for item in items:
        try:
            sent = date.fromisoformat((item.get("sent") or "")[:10])
        except ValueError:
            continue
        if not date(year, 8, 1) <= sent <= today:
            continue
        raw = BeautifulSoup(item.get("body") or "", "html.parser").get_text(" ", strip=True)
        text = "\n".join((raw, item.get("text") or ""))
        if concerns_class(" ".join((item.get("title") or "", text)), classname) is False:
            continue
        # Body/PDF evidence has priority; a short title alone often omits the class.
        paragraphs = [p.strip() for p in re.split(r"\n+|(?<=[a-zäöüß])\.\s+(?=[A-ZÄÖÜ])", text) if p.strip()]
        paragraphs.append(item.get("title") or "")
        seen = set()
        for paragraph in paragraphs:
            # Most archive paragraphs contain no timetable directive at all.
            # Test this before matching every subject against each paragraph.
            resume = bool(_RESUME.search(paragraph))
            cancelled = bool(_CANCEL.search(paragraph))
            if not resume and not cancelled and not _NO_SUBJECT.search(paragraph):
                continue
            matched = {subject for subject, pattern in patterns.items() if pattern.search(paragraph)}
            # 'Latein-Intensivierung' must never cancel ordinary Latein as well.
            matched = {s for s in matched if s[1] or (s[0], True) not in matched}
            if not matched:
                continue
            no_subject = any(re.search(rf"\bkein(?:e|en|er)?\s+(?:{_SUBJECTS.get(key, re.escape(key))})", paragraph, re.I) for key, _i in matched)
            if not resume and not cancelled and not no_subject:
                continue
            if re.search(r"\bnicht\s+(?:pausiert|ausgesetzt|entfällt|entfallen)|\bentfällt\s+nicht|\bkeinesfalls\b", paragraph, re.I):
                continue
            scope = concerns_class(paragraph, classname)
            if scope is False:
                continue
            start, end, certain_period = _period(paragraph, sent, resume)
            candidates = [l for l in lessons if subject_key(l.get("subject") or "") in matched]
            # An explicit weekday or lesson number narrows the directive.
            slot = re.search(r"\b(Montag|Dienstag|Mittwoch|Donnerstag|Freitag)(?:s)?\b", paragraph, re.I)
            if slot and not re.search(r"\bab\s+(?:nächsten\s+)?$", paragraph[:slot.start()], re.I):
                wd = ["montag", "dienstag", "mittwoch", "donnerstag", "freitag"].index(slot[1].casefold()) + 1
                candidates = [l for l in candidates if l.get("weekday") == wd]
            number = re.search(r"\b(\d{1,2})\.\s*(?:Stunde|Std\.)", paragraph, re.I)
            if number:
                candidates = [l for l in candidates if str(l.get("lesson")) == str(int(number[1]))]
            if not candidates:
                continue
            uids = sorted({lesson_uid(l) for l in candidates})
            semantic = (tuple(uids), start, end, resume)
            if semantic in seen:
                continue
            seen.add(semantic)
            certain = certain_period and scope is True and len(matched) == 1 and not _UNCERTAIN.search(paragraph)
            out.append({
                "uid": "lesson-change-" + identity(item.get("uid"), paragraph), "kind": "lesson_change",
                "effect": "resume" if resume else "cancel", "date": start, "end": end,
                "title": "Unterricht wieder regulär" if resume else "Befristeter Unterrichtsausfall",
                "status": "confirmed" if certain else "proposed", "needs_period": not certain_period,
                "lesson_uids": uids, "subjects": sorted({l["subject"] for l in candidates}),
                "details": paragraph[:1400], "published": item.get("sent") or "",
                "sources": [{"item_uid": item.get("uid"), "title": item.get("title"),
                             "url": item.get("url"), "sent": item.get("sent")}],
            })
    return out


def substitutions(changes: list[dict[str, Any]], lessons: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Expand only confirmed directives to dated cancellations, without mutation."""
    active = [e for e in changes if e.get("status") == "confirmed" and not e.get("hidden")]
    slots: dict[tuple[str, str], dict[str, Any]] = {}
    for change in active:
        if change["effect"] != "cancel" or not change.get("end"):
            continue
        begin = date.fromisoformat(change["date"])
        finish = min(date.fromisoformat(change["end"]), begin + timedelta(days=366))
        for offset in range((finish - begin).days + 1):
            day = begin + timedelta(days=offset)
            if in_holidays(day):
                continue
            for lesson in lessons:
                uid = lesson_uid(lesson)
                if lesson.get("hidden") or day.isoweekday() != lesson.get("weekday") or uid not in change["lesson_uids"]:
                    continue
                candidates = [e for e in active if uid in e["lesson_uids"] and e["date"] <= day.isoformat()
                              and (not e.get("end") or day.isoformat() <= e["end"])]
                stamp = max(e["published"] for e in candidates)
                latest = [e for e in candidates if e["published"] == stamp]
                if any(e["effect"] != "cancel" for e in latest):
                    continue
                winner = sorted(latest, key=lambda e: e["uid"])[0]
                slots[(day.isoformat(), uid)] = {
                    "date": day.isoformat(), "uid": "message-" + identity(day, uid, winner["uid"]),
                    "lesson": str(lesson["lesson"]), "lesson_uid": uid, "subject": lesson["subject"],
                    "kind": "entfall", "source": "message", "lesson_change_uid": winner["uid"],
                    "sources": winner["sources"], "info": "Unterrichtspause bis " + date.fromisoformat(winner["end"]).strftime("%d.%m.%Y"),
                }
    return list(slots.values())
