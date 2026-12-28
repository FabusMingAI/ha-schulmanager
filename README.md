# Eltern Portal Manager Bavaria for Home Assistant

[![HACS](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://github.com/hacs/default/pull/12349)
[![Validate](https://github.com/FabusMingAI/ha-schulmanager/actions/workflows/validate.yml/badge.svg)](https://github.com/FabusMingAI/ha-schulmanager/actions/workflows/validate.yml)
[![Tests](https://github.com/FabusMingAI/ha-schulmanager/actions/workflows/tests.yml/badge.svg)](https://github.com/FabusMingAI/ha-schulmanager/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**Deutsch:** [README.de.md](README.de.md)

**Eltern Portal Manager Bavaria** (formerly *Schulmanager*) turns the flood of school messages from **[Eltern-Portal](https://www.eltern-portal.org)** (used by many schools in Bavaria and other German states) into tasks, deadlines and reminders in Home Assistant – for all your children and schools in one place.

It signs in to the portal itself, stores parent letters and attachments per child, lets an AI read out what you actually have to do (sign, pay, return, bring along …) and reminds you in time.

**Fixed in 0.22.1** · AI weekday date validation and Word attachment extraction. Restart Home Assistant after updating, then explicitly reanalyse affected messages; use **Archiv erneut prüfen** for archived appointments. [Release notes](CHANGELOG.md#0221--2026-12-28).

**New in 0.22.0** · [iPhone timetable for Scriptable](extras/ios/README.md#iphone-weekly-timetable) with child discovery, exams, substitutions and direct navigation to a selected week.

![Dashboard](docs/images/dashboard.png)

> Documentation updated for **v0.20.2 (15 December 2026)**. The local-suggestions preview is from **v0.20.1**; other dashboard screenshots remain from **v0.19.0**. The screenshots render the included cards with fictional data; they do not show a live school account. [Latest release](https://github.com/FabusMingAI/ha-schulmanager/releases/latest)

> [!NOTE]
> Eltern Portal Manager Bavaria is a private hobby project and is not affiliated with the provider of Eltern-Portal. It reads the portal's web pages because there is no official API, so changes to the portal can break single features at any time. Use at your own risk, without warranty. Bug reports and ideas are welcome as [issues](https://github.com/FabusMingAI/ha-schulmanager/issues) – answers come when time allows.

> [!IMPORTANT]
> **Formerly "Schulmanager".** Up to version 0.13 this integration was called *Schulmanager* and used the domain `schulmanager`. The same domain is used by **[Schulmanager Online](https://github.com/MrIcemanLE/Schulmanager-homeassistant)** – a different integration for schools that use *schulmanager-online.de* – so the two could not be installed side by side. Since 0.14 this integration is **Eltern Portal Manager Bavaria** (domain `eltern_portal_schulmanager`) and both work together, e.g. one child at an Eltern-Portal school and the other at a Schulmanager Online school. Updating from 0.13 or older? See [Renamed from Schulmanager](#renamed-from-schulmanager) – the bridge release 0.14.1 can take over your existing setup automatically.


[Quality work (Bronze → Gold), diagnostics, troubleshooting and removal](docs/QUALITY_SCALE.md)

## Message appointments in the timetable

**Correction from v0.15.1.** Archive sources use a separate store exclusively for timetable extraction. Backfilling preserves existing messages, tasks, read state and comments. Identifiable historical imports from v0.15.0 and their untouched generated open tasks are reversibly quarantined. Original records are retained, along with user comments and completed tasks. Additional appointments appear at their time inside the week grid. From v0.15.2, compact appointments show an icon and at most two title lines, with longer titles truncated with an ellipsis. Selecting it opens the corresponding day with full details and editing actions.


The timetable card shows appointments from messages and attachments in day and week views with source links. Clearly evidenced appointments are included automatically. Uncertain dates and elective offers appear under **Relevanz bestätigen**, outside the timetable grid. Choose **Ja, relevant** to include an offer in the timetable and calendar, or **Nein, nicht relevant** to hide it. Exchange and language trip invitations require this answer even when their dates are certain: a class letter does not establish personal participation. These answers survive restarts and rescans. Without AI, explicitly dated events become proposals. Weekly courses require an evidenced start and end and pause during the bundled holidays.

For relative weekdays such as “bis Freitag” or “nächste Woche Mittwoch”, AI analysis receives separate date hints calculated from the message date, including archived messages. Original text and quoted evidence stay unchanged; explicit dates take precedence and hints apply only to future requests or announcements. An unqualified weekday matching the message's own weekday remains ambiguous; “kommenden/nächsten” explicitly means the following occurrence. Dated volunteer calls are optional appointments requiring confirmation; local rules also recognise them as suggestions. Model results still need checking, and the rule-based task fallback does not resolve weekday-only deadlines.

AI results are also checked against original weekday evidence. Contradictory or ambiguous dates remain appointment proposals; uncertain task deadlines are left empty with a “Frist prüfen” note in the task details. This is a conservative check for supported weekday expressions, not a general language/date validator. Existing results are not changed automatically: reanalyse affected messages; use **Archiv erneut prüfen** for archived appointment extraction.

Word attachments (`.docx`) are read locally (body paragraphs and tables, up to 5 MB of document XML), alongside PDF text. Legacy `.doc` files, embedded images in Word and other unsupported content are not converted. Unsupported/unreadable files are skipped with a note in the message dialog. Remaining images/scanned PDFs depend on the AI provider; if the media request fails, readable text is retried once without attachments. No text-only success is claimed for a completely empty message.

<p align="left"><img src="docs/images/stundenplan-relevanz.png" width="540" alt="Relevance confirmation for an optional exchange offer, with Ja, relevant and Nein, nicht relevant buttons"></p>

The first start after upgrading fetches the entire available portal archive independently of the normal lookback setting. Appointment extraction runs in the background and resumes after restarts. Backfilling preserves tasks and read state and does not send old notifications. Normal lookback resumes afterwards. Only content still available from the portal can be fetched.

**Archiv** opens hidden and cancelled entries whose period has not ended. Past entries are excluded from this view; series remain until their last day. Active entries remain in the timetable; unresolved current proposals appear above it for relevance confirmation. Open archived entries to read their original details and source links. Hidden future entries and hidden regular lessons can be restored; cancelled entries are read-only. Restored entries leave the archive and return to the timetable or the relevance confirmation prompts. This timetable archive is separate from the agenda’s manually hidden appointments. No stored data is deleted. Upcoming proposals are shown directly above the timetable. **Wiederherstellen** brings a declined proposal back for another relevance check. **Entfernen**, **Serie entfernen** and **Wiederherstellen** apply per child and survive restarts and rescans. Optional timetable lessons can also be hidden. Message appointments and holidays can be switched off per child. Day and week navigation provide access to past dates. Time overlaps are indicated.

<img src="docs/images/stundenplan-archiv.png" width="400" alt="Archivierte Stundenplaneinträge">

Bavarian school holidays from summer 2024 through summer 2030 are bundled offline from the official holiday order. Regular lessons pause during displayed holidays. School-specific exceptions can be accommodated by hiding entries. Dates outside this range require an update. [Official holiday order](https://www.gesetze-bayern.de/Content/Document/BayVV_2230_1_1_0_K_13479/true)

Progress includes pending checks, failures, messages with local date suggestions and messages with attachments lacking readable text. If AI archive analysis fails and the message has no saved appointments, local rules retain explicitly dated events as suggestions for relevance confirmation. Saved appointments and user decisions are preserved. After upgrading, old AI failures are retried once automatically; further retries use **Archiv erneut prüfen**.

<img src="docs/images/stundenplan-fallback.png" width="540" alt="Archive progress with local date suggestions after an AI failure, shown with fictional data">

Stored PDFs are read in full and long texts in chunks. Image attachments require a suitable AI provider. If automatic downloads are disabled, existing text and files are checked. **Archiv erneut prüfen** fetches the available archive again and repeats extraction, including failed checks. The configured AI provider is also invoked for older messages.

Automation actions are `eltern_portal_schulmanager.rescan_schedule`, `timetable_entry` with `child`, `event_id`, `action` (`hide`, `restore`, `confirm`), and `timetable_options` with `child`, `messages`, `holidays`.

## Temporary lesson cancellations from messages (v0.17.0)

<img src="docs/images/stundenplan-unterrichtsausfall.png" width="540" alt="Befristeter Unterrichtsausfall mit Zeitraum-Bestätigung">

Original message and attachment text can now mark matching timetable lessons as cancelled for a limited period. For example, “Latin intensification in class 9d is paused until the Christmas holidays” cancels intensification only, through the day before the bundled holidays. Ordinary Latin and the original portal timetable remain unchanged. The day details show the source; **Unterrichtsänderung entfernen** and **Archiv → Wiederherstellen** allow corrections per child. A newer explicit resumption ends the cancellation.

Detection uses conservative German wording and subject aliases, without additional AI calls. It checks available current-school-year messages, including read/completed and archived sources, without reopening tasks or sending historical notifications. Missing class, ambiguous wording, multiple subjects or an unknown period produce a proposal outside the timetable. Confirm the matching lessons and a bounded period before applying it; “until further notice” requires an end date. Unsupported wording may remain undetected. Disabling message entries also disables these overlays.

For automation, `timetable_entry` accepts optional `start` and `end` (ISO dates) and `lesson_uids` when confirming a lesson change. Periods longer than one year and unrelated lesson IDs are rejected. Restoring an uncertain change clears its manually confirmed period and asks again.

## Homework from the class register (v0.18.0)

<img src="docs/images/hausaufgaben.png" width="540" alt="Hausaufgaben für zwei Kinder in der gemeinsamen Aufgabenansicht">

Enable **Read class register homework** under the integration options → **Abruf**. The separate interval defaults to 180 minutes (30–1440 configurable), checked on normal portal fetches. Disabled by default; disabling it later stops fetching and retains imported tasks. The normal portal interval is the minimum effective frequency.

Homework appears as normal, child-scoped tasks in **Aufgaben** and **Alle**, with subject, source date, original text and a link to the class register. Complete or reopen it and add comments using the existing controls and Home Assistant to-do list. Explicit due dates produce one linked calendar deadline; the combined list suppresses that duplicate. Undated homework receives no invented deadline. Imported tasks stay open after their due date until you complete them.

Text and due-date edits update the existing lesson's task while preserving completion and comments. A changed deadline resets its reminder stages. Withdrawn homework stays visible with a source-removal notice, rather than being marked completed automatically. The first import skips historical overdue entries and sends no new-homework events; subsequent new entries emit `eltern_portal_schulmanager_new_homework`. Regular task reminders follow the existing reminder settings.

Each homework fetch rechecks the previous 30 days, the coming 7 days and older days with still-open homework (excluding Sundays): approximately 33 page requests per child, plus older open days, at the separate interval. This detects late corrections. Raw days normally expire after 30 days, but days with open tasks and the tasks themselves are retained. Login pages, mismatched dates and failed sections preserve stored data; the homework sensor becomes unavailable on a section failure. The sensor counts manually uncompleted tasks, including overdue ones.

## Features

- **Reads the portal directly** – parent letters (*Elternbriefe*), messages from subject teachers and the class teacher, notice board, surveys, **exams and tests** (*Schulaufgaben, Stegreifaufgaben* …), **timetable**, **substitution plan** (*Vertretungsplan*) and **sick notes** (*Krankmeldungen*). Several schools and children with one installation.
- **Files per child** – PDFs and attachments go to `Media › eltern_portal_schulmanager › <child> › <school year>`.
- **AI analysis** via Home Assistant's [AI Task](https://www.home-assistant.io/integrations/ai_task/) (Anthropic, OpenAI, Google, Ollama …): summary, urgency, tasks, deadlines, amounts, IBAN and payment reference, appointments. Without AI a simple rule-based detection is used.
- **Portal tasks** – open surveys become "Umfrage beantworten" and unconfirmed letters become "Empfang im Portal bestätigen"; those tasks complete when the portal reports them as done.
- **Tasks with status** *open / in progress / done*, comments, due dates – as a to-do list, calendar and sensors.
- **Reminders** by push notification (with *Done* and *Remind me tomorrow* buttons), a daily morning summary and optional voice announcements.
- **Exams and tests in the timetable** – exams (*Schulaufgaben*) and tests (*Tests, Kurzarbeiten, Stegreifaufgaben*) from the portal's appointments are highlighted in the timetable and appear in the calendar; the morning summary mentions tomorrow's exams. Other school appointments (holidays, office hours …) are hidden by default and can be switched on in the settings. Portal appointments that come with a time (e.g. "14:00 - 16:00") get that time in the calendar, all others are all-day entries.
- **Timetable & substitutions** – cancelled lessons, substitute teachers and room changes appear in the timetable card, the calendar (with lesson times) and the morning summary; a new change triggers a push notification.
- **Configurable defaults:** fetch every 30 minutes; task reminders at 18:30, 3 days before, the day before and on the due date (overdue tasks daily); morning summary at 06:45 when something is due or pending.
- **Traffic light per child** – red / yellow / green for dashboards and automations.
- **Four dashboard cards included**, set up automatically in the "Schule" dashboard – see [The cards](#the-cards).

> Cards and notification controls use German text. AI summaries can be shown in German, English, Spanish and Catalan; configuration dialogs are available in English and German.

## The cards

The integration loads five cards automatically and places them in the "Schule" dashboard; no separate frontend installation is needed. Since 0.14.3, the card and icon are served from the integration’s own static paths, and the dashboard resource is registered automatically. The four content cards accept an optional `child: <name>`; without it they show all children. The footer displays the integration-wide fetch status.

### Footer – `custom:eltern-portal-schulmanager-header`

<p align="left"><img src="docs/images/footer.png" width="640" alt="Compact footer with last fetch, refresh, version and settings"></p>

A compact footer at the end of every generated dashboard view shows the live fetch time, refresh button, installed version with release link and settings link. The existing card type remains valid. Option: `settings_path`.

### Combined overview – `custom:eltern-portal-schulmanager-agenda`

<p align="left"><img src="docs/images/agenda.png" width="360" alt="Tasks, appointments and messages in one list"></p>

The generated "Schule" dashboard shows tasks, appointments and messages in one compact list. **Stundenplan** is the first tab before **Alle / Aufgaben / Termine / Mitteilungen** and switches directly to the timetables. The overview covers all children; each child's tab limits the list to that child. Large welcome headings and extra descriptions are omitted.

- The small counter row is clickable: **offene Aufgaben** (open tasks), **Termine** (appointments in the next 14 days) and **ungelesene Mitteilungen** (unread messages) select their respective filters.
- **Stundenplan** shows all children’s timetables in the family overview, or only the selected child’s plan on their tab. Filters remain visible for returning to the list. The selected week and day view survive tab switches and data updates. **Stundenplan** is the initial view whenever the card is opened or reloaded. A list filter chosen during use remains selected across data updates.
- Filters **Alle / Aufgaben / Termine / Mitteilungen** and views **Aktuell / Ungelesene Mitteilungen / Erledigt / Ausgeblendete Termine** select the content. Overdue tasks and tasks without a deadline stay visible; **Spätere Einträge** extends the two-week horizon. Messages remain in the current list until completed, including messages received on earlier days.
- A task deadline appears once as its task; its calendar copy is omitted from the list. Tap the status icon to complete/reopen the task, or its text to open the existing dialog with comments, due date, source and PDF.
- Opening a message shows its text, attachments and tasks and marks it as read. The dialog can change status and read state. Completed messages and tasks remain available under **Erledigt**.
- Appointments expand to details, source and calendar links. **Termin ausblenden** hides one under **Ausgeblendete Termine**; **Wieder anzeigen** restores it. This does not change participation, calendars or task deadlines.

Option: `child: anna` for one child; omit it for all children. No extra resource is needed. Unmodified generated dashboards update after restart. Hand-edited dashboards remain protected: add the new card yourself or deliberately run `eltern_portal_schulmanager.rebuild_dashboard` (replaces the dashboard with the standard layout). The previous cards remain available for custom dashboards.

### Previous tasks & messages – `custom:eltern-portal-schulmanager-card`

Shows the tabs **Aufgaben** (tasks), **Mitteilungen** (messages) and **Erledigt** (done) per child.

<p align="left"><img src="docs/images/task-dialog.png" width="320" alt="Task details"> <img src="docs/images/item-dialog.png" width="320" alt="Message details with status and summary tabs"></p>

- Every task shows the **date its message appeared in Eltern-Portal** in front of the title (`29.09. · Skilager anzahlen`; own tasks: the day you added them) – also in the dialogs (with year), the morning summary and the to-do lists.
- While AI summaries are being translated (e.g. after adding a language), a progress line "🌐 Zusammenfassungen werden übersetzt …: 34 von 90" appears at the top of the card.
- **Tap the status icon** of a task to change it right in the list: the circle (open) or ⏳ (in progress) marks it **done**, the green check reopens it. Done tasks are no longer struck through – the check and the **Erledigt** tab already say so.
- **Tap a task's text** to open its details: status **open / in progress / done**, change the due date, add your own **comment**, payment details with "copy" for IBAN and payment reference, plus the **source** with AI summary, original text, PDF and a link to Eltern-Portal.
- **Tap a message** to see its text, the PDF and the tasks created from it; it is marked as read. Messages also have the status **open / in progress / done**: done messages move to the **Erledigt** tab (and count as read), messages in progress show ⏳.
- Below the **Mitteilungen** tab: **Alle als gelesen markieren** (mark all as read) and **Alle als erledigt markieren** (mark all as done, after a confirmation – they move to **Erledigt**).
- Deadlines in the task dialog have **📅 In Kalender eintragen** and **Google Kalender** (see below).
- The **AI summary** has one tab per language chosen in the settings (German, English, Spanish, Catalan).
- **Copy text:** everything in the dialogs can be selected; "📋 … kopieren" copies the AI summary or the message/PDF text, "kopieren" next to IBAN and payment reference copies just that value.
- **PDFs:** "Drucken" opens the browser's print dialog, "Vollbild" shows the PDF full screen (on phones without full-screen support it opens in a new tab).
- "In progress" still counts as open: the task stays in the traffic light and reminders and shows up in the to-do list with ⏳.

### Appointments & deadlines – `custom:eltern-portal-schulmanager-termine`

<p align="left"><img src="docs/images/termine.png" width="320" alt="Appointments with AI summary on hover"></p>

- All appointments, deadlines and substitution plan changes, grouped by day, overdue items on top. Switch between **next 2 weeks**, **all** and **🗃️ Archiv**.
- **Archive entries you no longer need:** hover an entry (on phones the button is always shown) and click the **red ×** ("Ins Archiv verschieben"). It disappears from the list and moves to **🗃️ Archiv** (right of **Alle**, with the number of archived entries). There, **↩️** brings it back. Works on the overview and on every child's tab; the archive is stored in Home Assistant, so it is the same on all devices. Archiving only hides the entry in the card – deadlines stay open tasks and keep their reminders, the calendar is unchanged. Entries that no longer exist are removed from the archive automatically.
- **Tap or click an entry** to expand it and again to collapse it – the same for every kind of entry. Expanded, it shows the AI's short summary, location and source, **Aufgabe öffnen › / Mitteilung öffnen ›** for deadlines and appointments from a letter, and **📅 In Kalender eintragen**. With a mouse, hovering shows the short summary as a tooltip.
- **📅 In Kalender eintragen** puts exactly this one entry into your own calendar – you decide which ones. It opens an `.ics` file: iPhone/iPad (Safari) offers "Add to Calendar", Outlook and most calendar apps open it as an event to save. **Google Kalender** opens the event in Google Calendar (handy on Android, where `.ics` files are not always imported). The `.ics` file uses a stable `UID`; whether importing it again updates an existing event depends on your calendar app. The Google link opens a prefilled event form; saving it repeatedly can create duplicates. The `.ics` file includes a reminder at 6 pm the day before for all-day entries, or one hour before for timed entries. Only the `.ics` links are signed and valid for 24 hours. In the Home Assistant Companion app the link opens in the browser.
- A **collapsible legend** at the bottom explains the icons: 📝 exam (*Schulaufgabe*), ✏️ test / short test / pop quiz, 🏫 school appointment, 📅 appointment from a message, ❌ lesson cancelled, 🔁 substitution, 🚪 room change, 🤒 sick note, and deadlines by type (💶 payment, ✍️ signature, ↩️ reply, 🎒 bring along, 📖 read, ✅ task). With several children each one gets its own colour.

### Timetable & substitutions – `custom:eltern-portal-schulmanager-stundenplan`

<p align="left"><img src="docs/images/stundenplan.png" width="320" alt="Timetable with substitutions"></p>

<p align="left"><img src="docs/images/stundenplan-woche.png" width="560" alt="Week view with substitutions and exams"></p>

<p align="left"><sub>Screenshots show made-up demo data (`docs/screenshots/demo.html`, [regeneration instructions](docs/screenshots/README.md)).</sub></p>

- Day view with times and rooms, switchable to the whole **week**. The week grid shows both start and end times. Gaps between lessons appear as subtle green break rows with their time range and duration in minutes, in both day and week views. Adjacent days with the same break share one cell, including a Monday–Thursday break when Friday lessons end earlier. Appointments during a break retain their own day cell. In the morning it shows today; after the last lesson and at weekends it shows the next school day. With `view: week` the card starts in the week view; the "Schule" dashboard uses this for all timetables.
- **Week navigation:** use ‹ / › to go back or forward one week and **Heute** to return to the starting week. The heading shows the calendar week and Monday–Friday dates; at weekends the starting week is the following week. The week-view legend can be expanded or collapsed.
- The week view fits narrow cards (e.g. half a column or a phone) without horizontal scrolling: subjects are shortened there ("Mathe", "Engl.", "Reli/Eth", "SA" for exam).
- Subjects are **written out** ("Biologie" instead of "B", "Mathematik (Intensivierung)" instead of "MInt", "Sport" instead of "Sm/Sw"); hover a subject to see the original abbreviation.
- Changes from the substitution plan are highlighted: red = cancelled, orange = substitution or room change. The number on a weekday shows how many changes are coming up.
- Click or tap a lesson in the timetable week view to open its date and focus that lesson. The day view shows available regular and substitute teachers, rooms, status and notes; use the sticky **← Zur Wochenansicht** button to return to the previous week and scroll position, with keyboard focus restored to the selected lesson or appointment.
- Tap an exam/test box or a substitution in the day view for **📅 In Kalender eintragen** / **Google Kalender**.
- **Exams and tests** are marked: 📝 / ✏️ on the weekday buttons, a box above the lessons of that day and a badge on the matching subject (purple = exam, blue = test). Upcoming ones for the next two weeks are listed above the timetable.

## Requirements

- Home Assistant **2025.8** or newer (custom brand icon from 2026.3)
- An Eltern-Portal parent account (`https://<school>.eltern-portal.org`)
- Optional: an AI Task entity for the analysis

## Installation

### HACS / Marketplace (recommended)

1. On **Home Assistant 2026.11 or newer**, open **Settings → Marketplace**. On **2026.10 or older**, open **HACS**. Search for **Eltern Portal Manager Bavaria**.
2. Install the integration. Marketplace opens its setup flow directly; with HACS on older Home Assistant versions, restart and then add the integration under **Settings → Devices & services**. Updates still require a restart.

The integration is included in the default catalog; adding a custom repository is no longer necessary. In HACS, check the country filter if the integration does not appear: this repository is listed for **Germany (DE)**.

Starting with Home Assistant 2026.11, Marketplace replaces HACS and takes over existing installations automatically. Do not install HACS separately on those versions. See the [official Marketplace announcement](https://www.home-assistant.io/blog/2026/11/04/release-202611/#welcome-to-the-marketplace).

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=FabusMingAI&repository=ha-schulmanager&category=integration)

### Manual

Download the source archive of the [latest release](https://github.com/FabusMingAI/ha-schulmanager/releases/latest), extract it, copy `custom_components/eltern_portal_schulmanager` to `/config/custom_components/eltern_portal_schulmanager` and restart Home Assistant.

## Releases and updates

**v0.20.2** fixes subject-teacher message assignment for accounts with multiple children (#69), adds message-relative weekday hints for AI analysis and optional volunteer appointments (#68). Existing misassigned records are not automatically deleted. Update and restart Home Assistant; see [the release notes](CHANGELOG.md#0202--2026-12-15).

**v0.18.1** fixes long dashboard loads and stalls when switching between children. Temporary lesson-change analysis reuses unchanged original evidence in a cache limited to eight entries. Source edits, timetable changes, class changes and date changes automatically trigger a fresh calculation. Task completion and timetable contents are preserved. Restart Home Assistant after updating. [Performance details and verification](docs/DASHBOARD_PERFORMANCE.md).

**v0.20.0** adds a separate homework calendar per child for browsing past and coming class-register homework, including completed and withdrawn assignments. It adds no dashboard tab or card automatically. Use Home Assistant’s calendar view or add a calendar card yourself; without class-register homework the calendar stays empty. The timetable archive from v0.19.0 remains unchanged. Optional class-register homework can be enabled under integration options → **Abruf**. The combined overview continues to open on **Stundenplan** by default. Custom dashboards and the previous cards remain supported. See the latest release page for the published version and the changelog for release history and unreleased changes. [Latest release](https://github.com/FabusMingAI/ha-schulmanager/releases/latest), [Changelog](CHANGELOG.md)

Since v0.14.8, the integration includes the Bronze/Silver technical self-assessment with live setup validation, reauthentication, credential changes, availability reporting, retryable reminders, privacy-preserving diagnostics and enforced test coverage. The integration retains its Custom classification.

Install updates through HACS or Marketplace and restart Home Assistant. The version displayed in the "Schule" status bar is the running integration’s version; the downloaded version only becomes active after a restart.

**Notice-board recovery:** Version 0.14.5 includes the fix for missing notice-board text and attachments ([#33](https://github.com/FabusMingAI/ha-schulmanager/pull/33)). Previously empty notices are supplemented and analysed again on the next regular fetch, keeping their read/completion state and without an additional notification. See the [changelog](CHANGELOG.md#0145--2026-11-05) for this release.

## Renamed from Schulmanager

Existing installations are taken over completely: credentials, settings, tasks, messages with status and comments, the archive, AI summaries, stored files, entity IDs and their history.

**The bridge release 0.14.1 handles this automatically.** It is a one-off release: it arrives once more under the old name *Schulmanager*, installs *Eltern Portal Manager Bavaria* and takes over your setup by itself. A notification confirms it – then **restart Home Assistant once more**. That's all.

**Still on 0.13 or older?** Newer releases (0.14.2 and later) no longer contain the bridge, so install 0.14.1 first: in HACS, use *Eltern Portal Manager Bavaria* → ⋮ → **Redownload** → version **v0.14.1** → *Download*. In Marketplace (Home Assistant 2026.11+), open the repository page → ⋮ → **Install another version** and select **v0.14.1**. Then restart Home Assistant (twice, as above). Afterwards install the latest update as usual. (If Home Assistant still shows version 0.13 in the header of the "Schule" dashboard after updating to 0.14.2 or later, this is the reason.)

> **Using [Schulmanager Online](https://github.com/MrIcemanLE/Schulmanager-homeassistant) as well?** It uses the same folder `custom_components/schulmanager`. If you already took over by hand with 0.14.0 *and* installed Schulmanager Online afterwards, skip 0.14.1 and update straight to 0.14.2 or later – those install into `custom_components/eltern_portal_schulmanager` again and never touch Schulmanager Online's folder.

If the automatic takeover fails, *Settings → Repairs* shows **"Schulmanager could not be moved to Eltern Portal Manager Bavaria"**. Restart once; if the notice stays, take over by hand:

1. **Settings → Devices & services → Add integration → Eltern Portal Manager Bavaria** (or open [this link](https://my.home-assistant.io/redirect/config_flow_start/?domain=eltern_portal_schulmanager)). It finds the old setup and offers **Take over** – no need to enter passwords again.
2. **Restart Home Assistant** once more. A notification confirms the takeover.

[![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=eltern_portal_schulmanager)

What changes:

| Up to 0.13 | From 0.14 |
|---|---|
| Integration *Schulmanager*, domain `schulmanager` | *Eltern Portal Manager Bavaria*, domain `eltern_portal_schulmanager` |
| Actions `schulmanager.refresh`, `schulmanager.mark_read`, … | `eltern_portal_schulmanager.refresh`, `eltern_portal_schulmanager.mark_read`, … |
| Events `schulmanager_new_item`, `schulmanager_task_reminder`, `schulmanager_substitution` | `eltern_portal_schulmanager_new_item` (with `child`, `item_uid`, `title`, `summary`, `urgency`, `tasks`), `eltern_portal_schulmanager_task_reminder`, `eltern_portal_schulmanager_substitution` |
| Cards `custom:schulmanager-card`, `-termine`, `-stundenplan`, `-header` | `custom:eltern-portal-schulmanager-card`, `-termine`, `-stundenplan`, `-header` |
| Files in `Media › schulmanager › …` | `Media › eltern_portal_schulmanager › …` |

Done automatically during the takeover:

- **Dashboards** – the "Schule" dashboard and your own dashboards are switched to the new card types; buttons calling `schulmanager.*` actions are changed too.
- **Entity IDs stay the same** (`sensor.schule_<child>_…`, `todo.schule_<child>_aufgaben`, `calendar.schule_<child>_kalender`, `sensor.schulmanager_letzter_abruf`), so history, areas and existing cards keep working.
- **Stored files** are moved to the new media folder.
- **Buttons in push notifications** sent before the update (*Gelesen*, *Erledigt*, *Morgen erinnern*) keep working.
- The old dashboard resource, `/config/www/schulmanager` and the old folder `custom_components/schulmanager` are removed – the folder only if it belongs to this project, never the one of Schulmanager Online.

### Repair notice for automations and scripts

Automations and scripts are never changed automatically. If any of them still call a `schulmanager.…` action or listen to a `schulmanager_…` event, Home Assistant shows **"Automations still use the old Schulmanager names"** under **Settings → Repairs**, listing each automation and script by name. Change them to the new names from the table above – the notice disappears by itself once no old name is left (checked at every start and whenever automations or scripts are reloaded). If Schulmanager Online is installed as well, `schulmanager.refresh` could belong to it and is therefore not reported.

Not carried over: PDF and calendar links in push notifications sent before the update no longer open – open the message in the dashboard instead.

## Setup


1. **Settings → Devices & services → Add integration → Eltern Portal Manager Bavaria**
2. Enter the school code (the part before `.eltern-portal.org`) – or simply paste the link from a portal notification e-mail – plus e-mail and password. Add more schools in the same dialog.
3. **Configure → Settings** – grouped into collapsible sections (*KI & Sprachen*, *Benachrichtigungen & Erinnerungen*, *Termine & Klassen* open; *Sprachansagen*, *Abruf & Ablage*, *Dashboard* collapsed), every field with a short explanation: choose the AI Task entity, the phones for push notifications (`notify.mobile_app_…`), reminder days and times, optionally speakers or Assist satellites for announcements, **which portal appointments to show** (default: exams and tests; optionally also school appointments), **only appointments of the child's class** (default on: hides entries such as "Schullandheim 5b+5c" or "Jgst. 10" that name only other classes or grades), **how teachers are shown** in timetable and substitution plan (default *abbreviation and name*, e.g. "Mü (Maria Müller)"; or *name only*, or *abbreviation only*) and the **languages of the AI summary** (checkboxes for German, English, Spanish, Catalan, up to 4; default German and English; the first selected language in the fixed order German → English → Spanish → Catalan is used for push summaries). If an already analysed message lacks a language – also after you add one – the AI translates just the summary in the background; tasks, appointments and status stay untouched. With 5 or more translations you get a Home Assistant notification when they start (with an estimated duration) and when they are done; a failed translation is retried after 6 hours, up to 3 attempts.
4. **Dashboard**: the integration creates the **"Schule"** dashboard in the sidebar by itself – tabs **Overview** (a combined list for all children and a timetable tab, with a compact footer in every view for the last fetch, version and a "⚙️ Einstellungen" link) plus **one tab per child** (combined list and timetable tab for that child), ideal on phones. Under **Configure → Settings → "Schule" dashboard** you can switch to *Single page* or *Do not manage*. Dashboards you change by hand are left alone (regenerate with the action `eltern_portal_schulmanager.rebuild_dashboard`). The YAML in [`dashboard/`](dashboard/eltern_portal_schulmanager_dashboard.yaml) is only an example for your own dashboards.

On the first run the last 120 days are imported; recent messages from the last 21 days, unconfirmed letters and surveys whose closing date has not passed are analysed and marked unread, older items are stored as read without automatic analysis. A single setup notification replaces individual notifications for the initial import.

### Optional WebUntis calendar

If your school uses WebUntis, first install and configure the separate
[WebUntis integration](https://github.com/JonasJoKuJonas/homeassistant-WebUntis).
Enable **JSON calendar descriptions** and **show cancelled lessons**
there. Its **room changes** option only controls the calendar title prefix;
it is not required for reading room changes from JSON.
Then open this integration's **Configure → WebUntis calendar (optional)**,
choose the child and select their calendar. Repeat for other children as needed.
Clear a child's calendar field to remove the assignment. Without an assignment,
no WebUntis calendar is queried and WebUntis does not need to be installed.
Changes from the next 14 days are combined with the Eltern-Portal substitution
plan. A failed source retains its last results and is reported in diagnostics.
Normal lessons are not imported as a separate WebUntis timetable.

Teacher data depends on account permissions, backend and WebUntis version. If
teacher fields are absent or excluded through `exclude_data`, teacher changes
cannot be recognized; cancellations and room changes still work. A calendar
that has not supplied a `teachers` field is reported in diagnostics. Upstream
has a teacher-data fallback, but its JSON serializer can persistently add
`teachers` to `exclude_data` when it encounters `no right for getTeachers()`.
Check those options if teacher data is missing, especially with parent/student
accounts. This limitation is conditional; lacking that permission alone does
not prove that the current fallback will fail.
See [compatibility notes and open decisions](docs/WEBUNTIS_COMPATIBILITY.md).

**Community testing:** The maintainer confirmed a successful practical test on 28 November 2026; [issue #17](https://github.com/FabusMingAI/ha-schulmanager/issues/17) is closed. Automated tests also cover the integration. Moved/additional lessons marked `irregular` without original teacher/room data are not imported; for a moved lesson only the cancellation may appear. Please compare with WebUntis and report new problems in a [new issue](https://github.com/FabusMingAI/ha-schulmanager/issues/new/choose), including HA/WebUntis versions and anonymized examples, without credentials or child/teacher names. The substitution sensor remains available while either source responds successfully; retained records from a failed source may still be displayed.


## Entities (per child)

| Entity | Description |
|---|---|
| `sensor.schule_<child>_status` | Traffic light `rot` / `gelb` / `gruen`; attributes contain open tasks and recent messages |
| `todo.schule_<child>_aufgaben` | Task list – complete, reschedule, add your own tasks |
| `calendar.schule_<child>_kalender` | Deadlines, appointments from letters, exams and tests (school appointments if enabled; with their time if the portal gives one), substitutions, cancelled lessons and sick notes |
| `sensor.schule_<child>_offene_zahlungen` | Open payments in € |
| `sensor.schule_<child>_nachste_frist`, `…_uberfallig`, `…_offene_aufgaben`, `…_ungelesene_mitteilungen` | Counters and next deadline |
| `sensor.schule_<child>_stundenplan` | Timetable: lessons today; day and week plan as attributes |
| `sensor.schule_<child>_vertretungen` | Substitution plan: changes from today (cancelled lessons, substitutes, room changes); new entries are pushed and shown in calendar and morning summary. Each entry also carries `lehrkraft_name` and `vertretung_name` when the teacher abbreviation is known |
| `sensor.schule_<child>_krankmeldungen` | Sick notes: school days off sick in the current school year; list of sick notes (from, to, days, comment) and the latest one as attributes |
| `calendar.schule_<child>_hausaufgaben` | All homework from the class register for browsing, past and coming: every entry of the stored Klassenbuch days (30 days back, 7 ahead, plus days with open homework) and older imported homework tasks, on the due date (without one: the next school day). Done ones are marked ✅, withdrawn ones "(nicht mehr eingetragen)"; the description has the text, teacher, the day it was given and the link to the Klassenbuch page. Needs "Read class register homework" in the options. |
| `sensor.schule_<child>_hausaufgaben` | Homework from the class register (Klassenbuch): number of open assignments; list (subject, teacher, assignment, given, due, substitute) and the ones due tomorrow as attributes. Also in the calendar on the due date. |
| `sensor.eltern_portal_manager_bavaria_letzter_abruf` (taken over from 0.13: `sensor.schulmanager_letzter_abruf`) | Diagnostics: last update, errors, pending analyses (`auswertung_ausstehend`) and pending translations (`uebersetzung_ausstehend`) |

Entity IDs follow your Home Assistant language (shown here for German).

## Actions

| Action | Purpose |
|---|---|
| `eltern_portal_schulmanager.refresh` | Fetch all portals now |
| `eltern_portal_schulmanager.mark_read` | `item_id` or `child`, without either: all messages; optional `read: false` marks them unread |
| `eltern_portal_schulmanager.complete_task` | `task_id`, optional `done` (default `true`); complete or reopen a task |
| `eltern_portal_schulmanager.update_task` | `task_id` and `status`, `comment`, `due`, `title` or `details` |
| `eltern_portal_schulmanager.update_item` | `status` (`offen`, `in_arbeit`, `erledigt`) of a message (`item_id`); without `item_id` for all messages of `child` (or of all children), returns `changed` |
| `eltern_portal_schulmanager.add_task` | `child`, `title`; optional `due`, `amount`, `details`, `type` |
| `eltern_portal_schulmanager.reanalyze` | `item_id`; analyse a message again using the configured AI service or rules |
| `eltern_portal_schulmanager.rescan_schedule` | Fetch the available archive again and repeat appointment extraction, including failed checks |
| `eltern_portal_schulmanager.timetable_entry` | `child`, `event_id`, `action` (`hide`, `restore`, `confirm`); manage an additional timetable entry |
| `eltern_portal_schulmanager.timetable_options` | `child`, `messages`, `holidays`; show or hide message appointments and Bavarian holidays |
| `eltern_portal_schulmanager.archive_event` / `eltern_portal_schulmanager.unarchive_event` | `child` and `event_id` (uid of an entry in "Termine & Fristen"): move it to the archive or bring it back |
| `eltern_portal_schulmanager.send_digest` / `eltern_portal_schulmanager.send_reminders` | Send summary or reminders now |
| `eltern_portal_schulmanager.rebuild_dashboard` | Regenerate the "Schule" dashboard |
| `eltern_portal_schulmanager.get_overview` | Returns everything as a response – e.g. for an Assist script "What's up at school?" |

Events for your own automations: `eltern_portal_schulmanager_new_item` (with `child`, `item_uid`, `title`, `summary`, `urgency`, `tasks`), `eltern_portal_schulmanager_task_reminder`, `eltern_portal_schulmanager_substitution` (new substitution plan entries, with `child` and `entries`) and `eltern_portal_schulmanager_new_homework` (new homework in the class register, with `child`, `uid`, `subject`, `teacher`, `text`, `given`, `due`).

### Opening notifications

Tapping a new message notification opens its detail dialog in the **Schule**
dashboard, including the message text, summaries, tasks and attachment links.
Task reminders open the relevant task; substitution alerts open the child's
view, and daily summaries open the overview. Both iOS and Android Companion
Apps receive a relative Home Assistant link, using the app's configured server.
The separate **Im Portal öffnen** action still opens the external Eltern-Portal.

This uses the generated dashboard (`dashboard-schule`) and supports both tabs
and single-page layouts. If you disable dashboard management or change its URL,
view paths or remove the task/message card, the generated links may no longer
reach the content. Existing notifications keep their old links; the new behavior
applies to notifications sent after updating and restarting Home Assistant.
Deleted items show a message instead of an empty detail dialog.

### Portal outages and saved data

Messages, tasks, appointments, timetables and attachment metadata are persisted
in Home Assistant's local integration storage; downloaded PDFs stay in the media
folder. An unavailable portal does not delete these records. From v0.14.11,
already initialized schools with cached children also load after a Home Assistant
restart/reload while the portal has a connection or certificate problem.

The dashboard continues to show retained content with a **stored data / possibly
outdated** warning and the last complete successful update per school. Older
caches without that timestamp show an unknown age. The footer's **Abrufversuch**
is the most recent attempt, including failures; it is not the data's age.
Portal-backed timetable, substitution and sick-note sensors remain unavailable
until their source recovers; local tasks and the calendar remain usable.

The integration retries on its normal polling schedule. New schools without
matching initialized cache still require a successful setup fetch. Certificate
verification stays enabled. Do not remove/re-add the integration to resolve an
outage: removing it can discard local records. Previously stored files still
open locally, but links that lead to the external portal may not work.

## Good to know

- **Receipt confirmation:** Eltern-Portal counts downloading a parent letter as *receipt confirmed*. With automatic file storage enabled, the integration therefore confirms new letters when it fetches the PDF. Turn off "Store attachments/PDFs automatically" if you do not want that – you then get a task "confirm receipt in the portal" instead.
- **Privacy:** school data and downloaded files are stored locally in Home Assistant. If you select an AI service, the text and PDF content of a message is sent to that provider for analysis. File links in the dashboard are signed and expire after 30 days; calendar (`.ics`) links after 24 hours. An `.ics` file contains the entry as shown in the card (teacher names as set in *Termine & Klassen*) and is passed to your browser/calendar app when opened. Opening **Google Kalender** sends the event’s title, times, description and location to Google.
- **Substitution plan layouts:** depending on the school, Eltern-Portal shows the substitution plan with 6 columns (with *Fach*, a replaced subject struck through) or with 5 columns without a subject. Both are read; without a subject column the subject is taken from the timetable when it is unambiguous.
- **Timetable, substitution plan and sick notes** are only available if the school has enabled them in Eltern-Portal. If such a page is missing or the portal drops the connection there, only that section is skipped (noted in `sensor.eltern_portal_manager_bavaria_letzter_abruf`); everything else is still fetched. If the portal briefly returns an empty page, the last known data is kept.
- **Unofficial:** Eltern-Portal has no public API. Access uses the library [pyelternportal](https://github.com/michull/pyelternportal), which reads the web pages. If the portal layout changes, single sections may stop working until an update; the error shows up in `sensor.eltern_portal_manager_bavaria_letzter_abruf`.
- **Teacher names:** Eltern-Portal lists the timetable abbreviations of all teachers under *Service → Schulinformationen* ("Stundenplankürzel der Lehrkräfte"). The integration reads this list per school once a day and shows the names next to the abbreviations in the timetable, substitution plan, calendar, hover texts and push notifications – as set in *Termine & Klassen*. Each school has its own list; unknown abbreviations stay as they are. The separately fetched abbreviation-to-name list is not sent to the AI service. Sender names and names within message text can still be included in the analysis.
- **Changed messages:** if a teacher edits a message in the portal, it is analysed again and shown as unread. Pure formatting differences (spaces, line breaks) are ignored, and if most known messages look different at once (e.g. after a portal or integration update), they are updated quietly instead of all becoming unread again.
- **Multiple children in one parent account:** greyed-out subject-teacher threads belong to another child and are skipped before loading their details. Previously imported misassigned messages, tasks and appointments remain stored; an update does not automatically clean them up. Review affected records manually. A complete removal and re-setup, as reported in [#69](https://github.com/FabusMingAI/ha-schulmanager/issues/69), resets the integration's stored state; back it up first if choosing this route.
- **Connection:** every fetch uses its own fresh connection per school. If the portal drops it ("Server disconnected"), the integration tries once more after a few seconds before keeping the last known data.
- **Sick notes** are only read, never submitted – report sickness in the portal as usual.
- **Class register (Klassenbuch):** opt-in homework import with its own interval; see [Homework](#homework-from-the-class-register-v0180).
- **Class-teacher messages** (*Kommunikation Eltern/Klassenleitung*) are read in addition to subject-teacher threads. The portal shows them as one list without IDs or detail pages, so each entry is identified by its timestamp (including seconds when provided) and subject and stored with the sender "Klassenleitung". If the page is not enabled for a school, it is skipped silently. Phone and e-mail links in messages stay in the text and are never downloaded as attachments.
- If you also use the HACS integration `elternportal`, keep both on the same `pyelternportal` version (here 0.0.27).
- This project is not affiliated with Eltern-Portal or its operator.

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md) for the repository layout, Python/coverage
checks, browser tests, screenshot generation and release process. The
[quality assessment](docs/QUALITY_SCALE.md) records implemented criteria and
remaining milestones. The v0.14.1 bridge is historical; its migration fixtures
remain covered by tests.

Issues and pull requests are welcome.

## License

[MIT](LICENSE)
