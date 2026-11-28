# Dashboard performance (v0.18.1)

## Symptom and cause

Opening the school dashboard or switching between child views could leave the
content blank for tens of seconds. The data handler indirectly evaluated the
same archived messages repeatedly while assembling schedules, substitutions and
calendar entries. This synchronous work also delayed other Home Assistant work.
A browser refresh could make the page appear again without removing the cause.

## Change

Temporary lesson-change extraction now uses a bounded, in-memory LRU cache with
at most eight entries. Its key contains the original source ID, date, title,
HTML body, extracted attachment text and URL, the timetable, class and current
date. Source corrections invalidate the result even when the portal keeps the
same message ID or version. New/deleted messages and timetable changes also
invalidate it. The cache disappears on restart; no cache files are written.
Returned results are deep copies so that choices and derived view changes cannot
modify cached evidence. Unrelated archive paragraphs skip subject matching, and
subject patterns are compiled once per extraction.

No portal fetch or AI request is needed to reuse a result. The existing rules for
class scope, intensification, uncertain periods, cancellations and resumptions
remain in effect. Existing tasks, completion state and raw timetables are kept.

## Verification

- Regression tests cover repeated requests over a synthetic 267-message archive,
  invalidation after source/timetable/class/date changes, independent returned
  data and the eight-entry cache limit.
- A private before/after comparison returned identical complete family data.
  No private account data is included in this repository.
- On the affected installation on 28 November 2026, the family data request took
  about 31.9 seconds before the fix. After restarting with the fix, measured
  requests took 0.4–1.0 seconds; child/family view requests during navigation took
  about 1.3–1.4 seconds. These are observations on one installation, not universal
  performance guarantees. The actual child-to-child and overview navigation was
  checked in the live browser.
- Run the Python suite and its per-module coverage gate, plus the desktop/mobile
  browser suites, as described in the repository workflows.

## Updating

Install v0.18.1 and restart Home Assistant. If the browser offers a frontend
update, accept it or reload the dashboard. No settings migration or archive
rescan is required for this fix.
