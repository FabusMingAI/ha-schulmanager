# Changelog

## Unreleased

## 0.22.1 – 2026-12-28

### English

- Recheck AI weekday dates against original evidence and the message date (#68). Contradictory or ambiguous appointments require confirmation; uncertain task deadlines are withheld with a review note. Date hints now include weekday and ISO date; the source text stays unchanged.
- Extract `.docx` body/table text locally and combine it with PDF text (#75). Filter unsupported attachments per file; retry readable text once if the AI provider rejects a media request. Show skipped-attachment warnings in the message dialog.
- Reanalysis also reads already stored Word attachments. Existing results are not automatically rewritten; reanalyse affected messages or explicitly rescan archived appointments. Tests use synthetic documents and mocked AI responses, not a live model.

### Deutsch

- KI-Wochentagsdaten gegen Originalbeleg und Mitteilungsdatum prüfen (#68). Widersprüchliche oder mehrdeutige Termine bleiben bestätigungspflichtig; unsichere Aufgabenfristen werden mit Prüfhinweis zurückgehalten. Datumshilfen nennen zusätzlich Wochentag und ISO-Datum; der Originaltext bleibt unverändert.
- `.docx`-Absätze und -Tabellen lokal auslesen und mit PDF-Text kombinieren (#75). Nicht unterstützte Anhänge einzeln ausfiltern; vorhandenen Text einmal erneut auswerten, wenn der KI-Anbieter den Medienaufruf ablehnt. Ausgelassene Anhänge im Mitteilungsdialog anzeigen.
- Erneute Auswertung liest auch bereits gespeicherte Word-Anhänge. Vorhandene Ergebnisse werden nicht automatisch verändert; betroffene Mitteilungen erneut auswerten oder archivierte Termine ausdrücklich erneut prüfen. Tests verwenden erfundene Dokumente und simulierte KI-Antworten, kein Live-Modell.

## 0.22.0 – 2026-12-19

### English

- Add an optional [Scriptable timetable](https://github.com/FabusMingAI/ha-schulmanager/tree/v0.22.0/extras/ios) for iPhone with separate weekly widgets per child, exam markers, substitutions and adjusted end times.
- Add an authenticated, read-only snapshot for accounts with access to the three required entities. The built-in dashboard now opens the requested child and week directly.
- Restart Home Assistant after updating. Install the iPhone script separately. Remove the prototype schulwoche-link.js resource if present.

### Deutsch

- Optionaler [iPhone-Stundenplan für Scriptable](https://github.com/FabusMingAI/ha-schulmanager/tree/v0.22.0/extras/ios) mit Wochenansicht je Kind, Prüfungsmarkierungen, Vertretungen und angepassten Schlusszeiten.
- Die neue Leseschnittstelle prüft die Berechtigungen für alle drei benötigten Entitäten. Das Dashboard öffnet direkt die gewählte Woche des Kindes.
- Home Assistant nach dem Update neu starten. Das Skript auf dem iPhone separat installieren. Die bisherige Testressource schulwoche-link.js gegebenenfalls entfernen.

## 0.21.0 – 2026-12-16

### English

- Import messages from **Kommunikation Eltern/Klassenleitung**, including their subject, timestamp, full text and portal attachments, alongside existing subject-teacher messages (#72).
- Keep class-teacher page timeouts, disconnects and HTTP errors isolated so the other portal sections continue to update. Preserve timestamp seconds to distinguish same-subject messages sent within one minute.
- Stop treating telephone, SMS and email links as downloadable attachments. Their visible text remains in the message, and existing non-web attachments no longer cause repeated download attempts.
- A big thank-you to **@olivermacholz** for the thoughtful suggestion, the helpful implementation and the practical feedback that made this improvement possible!

### Deutsch

- Nachrichten aus **Kommunikation Eltern/Klassenleitung** werden jetzt zusätzlich zu den Fachlehrer-Nachrichten importiert – mit Betreff, Zeitstempel, vollständigem Text und Portal-Anhängen (#72).
- Timeouts, Verbindungsabbrüche und HTTP-Fehler der Klassenleitungsseite beeinträchtigen die übrigen Portalbereiche nicht. Zeitstempel behalten die Sekunden, damit gleich betitelte Nachrichten innerhalb einer Minute getrennt bleiben.
- Telefon-, SMS- und E-Mail-Links werden nicht mehr als Anhänge heruntergeladen. Ihr sichtbarer Text bleibt erhalten; auch vorhandene Nicht-Web-Anhänge verursachen keine wiederholten Downloadversuche mehr.
- Ein herzliches Dankeschön an **@olivermacholz** für die nette Anregung, die hilfreiche Umsetzung und die Rückmeldungen aus der Praxis, die diese Verbesserung ermöglicht haben!

## 0.20.2 – 2026-12-15

- Skip greyed-out subject-teacher threads belonging to other children before fetching details (#69). Existing misassigned records are preserved; see the README for cleanup and re-setup implications.
- Ausgegraute Fachlehrer-Nachrichten anderer Kinder bereits vor dem Detailabruf überspringen (#69). Vorhandene Fehlzuordnungen bleiben gespeichert; Hinweise zu Bereinigung und Neueinrichtung stehen in der README.
- Give AI analysis message-relative weekday date hints without rewriting source text or evidence (#68). Respect explicit dates and leave ambiguous same-weekday references unresolved. Ask for dated volunteer calls as optional appointments; also retain them as local suggestions when AI is unavailable.
- Der KI Datumshinweise zu relativen Wochentagen ab dem Mitteilungsdatum geben, ohne Originaltext oder Belege umzuschreiben (#68). Ausdrückliche Daten beachten und mehrdeutige Angaben am selben Wochentag offenlassen. Datierte Helferaufrufe als optionale Termine erfassen lassen; ohne KI auch als lokale Vorschläge erhalten.

## 0.20.1 – 2026-12-09

- When AI archive analysis fails, show explicit dates found by local rules as suggestions if that message has no saved appointments. Preserve existing appointments and decisions, and show how many messages produced local suggestions. Retry previous AI failures once after upgrading.
- Wenn die KI-Archivprüfung scheitert, zeigen lokale Regeln ausdrücklich datierte Termine als Vorschläge an, sofern für die Mitteilung keine Termine gespeichert sind. Vorhandene Termine und Entscheidungen bleiben erhalten. Die Archivprüfung zeigt die Anzahl der Mitteilungen mit lokalen Vorschlägen. Frühere KI-Fehler werden nach dem Update einmal erneut geprüft.

## 0.20.0 – 2026-12-02

- New calendar `calendar.schule_<child>_hausaufgaben` for browsing all class-register homework, past and coming: every stored Klassenbuch entry (also ones already due at the first import) and older imported homework tasks on their due date, done ones marked ✅ and withdrawn ones marked. The open-only school calendar is unchanged. No dashboard tab or card is added automatically; display the calendar using Home Assistant’s calendar view or a manually configured calendar card. Without class-register homework the new calendar stays empty.
- Neuer Kalender `calendar.schule_<kind>_hausaufgaben` zum Blättern durch alle Klassenbuch-Hausaufgaben, vergangene und kommende: jeder gespeicherte Klassenbuch-Eintrag (auch beim ersten Import schon fällige) und ältere importierte Hausaufgaben-Aufgaben am Fälligkeitstag, erledigte mit ✅, zurückgezogene markiert. Der Schulkalender mit den offenen Fristen bleibt unverändert. Es wird kein Dashboard-Reiter und keine Karte automatisch hinzugefügt; zur Anzeige dienen die Home-Assistant-Kalenderansicht oder eine selbst konfigurierte Kalenderkarte. Ohne Klassenbuch-Hausaufgaben bleibt der neue Kalender leer.

- Add regression coverage for empty homework calendars and multiple lessons of the same subject. Keep the existing archive browser test in week view so its selectors cannot accidentally match active day-detail entries.
- Regressionstests für leere Hausaufgaben-Kalender und mehrere Stunden desselben Fachs ergänzen. Den vorhandenen Archiv-Browsertest ausdrücklich in der Wochenansicht ausführen, damit seine Selektoren keine aktiven Einträge der Tagesdetails erfassen.

## 0.19.0 – 2026-11-30

- Replace **Einträge verwalten** with a direct **Archiv** button; keep active entries in the timetable without a duplicate list. Show hidden/cancelled entries only through their last day; exclude past records from the archive without deleting stored data. Keep archived details/source links readable and restore hidden future entries and regular lessons through the existing persistent controls. Disable obsolete actions on expired/cancelled entries and keep current relevance prompts available above the timetable.
- **Einträge verwalten** durch einen direkten **Archiv**-Knopf ersetzen; aktive Einträge ausschließlich im Stundenplan anzeigen. Ausgeblendete/abgesagte Einträge nur bis einschließlich ihres letzten Tages im Archiv anzeigen; vergangene Einträge ausblenden, ohne gespeicherte Daten zu löschen. Archivdetails/Quellen lesbar halten und ausgeblendete künftige Einträge sowie reguläre Stunden über die bestehenden dauerhaften Aktionen wiederherstellen. Überholte Aktionen bei abgelaufenen/abgesagten Einträgen deaktivieren und aktuelle Relevanzvorschläge weiterhin direkt über dem Stundenplan anzeigen.

## 0.18.2 – 2026-11-29

- Limit dated entries in **Einträge verwalten** to an end date no more than 30 days ago, inclusive. Use the last occurrence for series and keep ongoing/future entries available. Preserve stored history and restoration of undated regular lessons. Applies to standalone and embedded timetables.
- Datierte Einträge unter **Einträge verwalten** nur bis einschließlich 30 Tage nach ihrem Ende anzeigen. Bei Serien zählt der letzte Termin; laufende/zukünftige Einträge bleiben verfügbar. Gespeicherte Historie und Wiederherstellen undatierter regulärer Stunden erhalten. Gilt für separate und eingebettete Stundenpläne.

## 0.18.1 – 2026-11-28

- Speed up dashboard loading and switching between children by reusing unchanged lesson-change evidence and avoiding subject scans for unrelated archive paragraphs. Invalidate cached evidence on message edits, timetable/class changes and date changes; keep returned results isolated.
- Laden und Wechsel zwischen Kindern beschleunigen: unveränderte Ausfallhinweise wiederverwenden und fachbezogene Suche in irrelevanten Archivabsätzen vermeiden. Änderungen an Mitteilungen, Stundenplan, Klasse und Datum berücksichtigen; zurückgegebene Daten unabhängig halten.

## 0.18.0 – 2026-11-28

- Import class-register homework as persistent, completable tasks with source links and deduplicated calendar deadlines. Preserve long-term/overdue tasks, comments and completion across text/date corrections. Recheck older sources at an opt-in configurable interval; preserve data on invalid pages and failures. Enable it under integration options → Abruf (disabled by default, 180-minute interval). Includes the original Klassenbuch parser/sensor contribution from #54 and additional backend/browser regression tests.
- Klassenbuch-Hausaufgaben als dauerhaft abhaktbare Aufgaben mit Quellenlinks und Kalenderfristen ohne Doubletten importieren. Langzeit-/überfällige Aufgaben, Kommentare und Erledigt-Status bei Korrekturen erhalten. Ältere Quellen in optionalem, konfigurierbarem Intervall erneut prüfen; Daten bei ungültigen Seiten und Fehlern erhalten. Einschalten unter Integrationsoptionen → Abruf (standardmäßig aus, Intervall 180 Minuten). Enthält Parser/Sensor aus #54 und zusätzliche Backend-/Browsertests.

- Update release documentation and fictional screenshots. Record the maintainer-confirmed successful WebUntis practical test (#17) and the regression-verified notice-board fix already released in v0.14.5 (#30).
- Release-Dokumentation und erfundene Screenshots aktualisieren. Erfolgreichen, vom Maintainer bestätigten WebUntis-Praxistest (#17) und die erneut getestete, bereits in v0.14.5 veröffentlichte Schwarzes-Brett-Korrektur (#30) dokumentieren.

## 0.17.0 – 2026-11-28

- Derive temporary lesson cancellations from original messages and attachments, scoped by child, class, subject and period. Keep intensification separate from regular lessons, preserve the portal timetable, show source links and support removal/restoration and newer resumptions. Require lesson/date confirmation for ambiguous proposals. Add service validation and desktop/mobile regression coverage.
- Befristeten Unterrichtsausfall aus Originalmitteilungen und Anhängen je Kind, Klasse, Fach und Zeitraum ableiten. Intensivierung von regulärem Unterricht trennen, Portal-Stundenplan erhalten, Quellen verlinken und Entfernen/Wiederherstellen sowie neuere Wiederaufnahmen berücksichtigen. Unklare Vorschläge erst nach Stunden-/Zeitraumbestätigung übernehmen; Service-Validierung und Desktop-/Mobiltests ergänzen.

## 0.16.2 – 2026-11-28

- Open the combined agenda on **Stundenplan** by default for both family and child views. Reopening/reloading starts with the timetable; normal data updates preserve a deliberately selected list filter.
- Die gemeinsame Übersicht für Familien und einzelne Kinder standardmäßig mit **Stundenplan** öffnen. Erneutes Öffnen/Neuladen startet im Stundenplan; normale Datenaktualisierungen behalten einen bewusst gewählten Listenfilter bei.

## 0.16.1 – 2026-11-28

- Add **Stundenplan** as the first tab in the combined agenda. Switch between family/child timetables and the list without losing week/day selection. Reuse the agenda’s live subscription; compact counters return directly to their list filter. Generated dashboards use the full-width card without duplicate timetable sections.
- **Stundenplan** als ersten Reiter der gemeinsamen Übersicht ergänzen. Zwischen Familien-/Kinderplänen und Liste wechseln, ohne gewählte Woche oder Tagesansicht zu verlieren. Die bestehende Datenaktualisierung mitnutzen; kompakte Zähler öffnen wieder den passenden Listenfilter. Erzeugte Dashboards nutzen die breite Karte ohne zusätzliche doppelte Stundenplanbereiche.

## 0.16.0 – 2026-11-28

- Combine tasks, appointments and messages in the new `custom:eltern-portal-schulmanager-agenda` card. Add compact clickable counters, child-scoped filters, unread/completed/hidden views and deadline deduplication. Keep existing detail dialogs, services, calendar links and notification links.
- Aufgaben, Termine und Mitteilungen in der neuen Karte `custom:eltern-portal-schulmanager-agenda` zusammenführen: kompakte klickbare Zähler, Filter je Kind, ungelesene/erledigte/ausgeblendete Einträge und Aufgabenfristen ohne Kalender-Doubletten. Detaildialoge, Aktionen, Kalenderlinks und Benachrichtigungslinks bleiben nutzbar.
- Use the combined list beside the timetables in generated overview, child and single-page dashboards. Remove redundant headings and descriptions, preserve hand-edited dashboards and retain the previous standalone cards. Refresh English/German documentation, YAML and fictional two-child screenshots.
- Die gemeinsame Liste in automatisch erzeugter Übersicht, Kinder-Reitern und Einseiten-Dashboard neben den Stundenplänen einsetzen. Zusätzliche Überschriften und Beschreibungen entfernen, eigene Dashboards schützen und bisherige Karten beibehalten. Deutsche/englische Dokumentation, YAML und erfundene Zwei-Kinder-Screenshots aktualisieren.

## 0.15.5 – 2026-11-28

- Refresh English/German documentation and fictional screenshots for v0.15.5, including relevance confirmation, shared breaks, return navigation and current verification results. Clarify Marketplace first installation versus updates.
- Deutsche und englische Dokumentation sowie Demo-Screenshots auf v0.15.5 aktualisieren: Relevanz-Abfrage, verbundene Pausen, Rücknavigation und aktuelle Prüfergebnisse. Marketplace-Erstinstallation und Updates unterscheiden.

## 0.15.4 – 2026-11-28

- Ask parents whether proposed message appointments are relevant before putting them in the timetable. Exchange and language trip invitations, including already stored entries, require an explicit answer. Keep confirmations and dismissals across rescans and restarts.
- Bei Terminvorschlägen aus Mitteilungen mit „Ja, relevant“ / „Nein, nicht relevant“ nachfragen, bevor sie im Stundenplan erscheinen. Austausch- und Sprachenfahrt-Angebote benötigen auch bei bereits gespeicherten Terminen eine ausdrückliche Entscheidung. Antworten bleiben nach erneuter Archivprüfung und Neustart erhalten.

- Merge adjacent days with identical timetable breaks, including a Monday–Thursday break when Friday lessons end earlier. Appointments and days without a break retain their own cells.
- Benachbarte Tage mit gleichen Pausen verbinden, auch bei einer Pause von Montag bis Donnerstag und früherem Unterrichtsende am Freitag. Termine und Tage ohne Pause behalten ihre eigenen Zellen.

## 0.15.3 – 2026-11-23

- Display gaps between lessons as subtle, theme-aware green break rows with time ranges and durations in minutes in day and week views. Longer breaks get more space. Keep additional appointments visible during breaks and omit break labels on holidays or days without adjacent lessons.
- Pausen zwischen Unterrichtsstunden als dezente grüne Zwischenzeilen mit Zeitraum und Minuten in Tages- und Wochenansicht darstellen, längere Pausen mit mehr Abstand. Die Farben passen sich dem Theme an. Zusatztermine in Pausen bleiben sichtbar; an Ferientagen und ohne angrenzende Stunden erscheinen keine Pausenbeschriftungen.

- Show start and end times in the timetable week grid. Add a sticky “Zur Wochenansicht” button to day details; returning restores the previous week, dashboard scroll position and keyboard focus for lessons and appointments.
- Anfangs- und Endzeiten im Wochenraster anzeigen. Ein beim Scrollen sichtbarer Button „Zur Wochenansicht“ führt aus Tagesdetails zur zuvor geöffneten Woche zurück und stellt Scrollposition und Tastaturfokus für Stunden und Termine wieder her.

## 0.15.2 – 2026-11-18

- Compact week timetable appointments to an icon and at most two title lines, with overflow truncated and a full accessible label. Selecting an appointment opens its date in the day view with details and editing actions.
- Termine im Wochenraster auf ein Symbol und höchstens zwei Titelzeilen mit Auslassungspunkten bei Überlänge verkleinern. Der vollständige Titel bleibt als Tooltip und für Screenreader verfügbar. Ein Klick öffnet den betreffenden Tag mit Details und Bearbeitung.

## 0.15.1 – 2026-11-18

- Emergency fix for v0.15.0. The initial full archive fetch incorrectly sent previously unseen historical messages through normal inbox processing, generating unwanted tasks and notifications. Archive sources now have a separate persistent store and cannot enter the inbox, task analysis or notification queue, including on subsequent regular fetches and rescans.
- Sofortkorrektur für v0.15.0. Der erste vollständige Archivabruf verarbeitete bisher unbekannte historische Mitteilungen als normale Posteingänge und erzeugte unerwünschte Aufgaben und Benachrichtigungen. Archivquellen haben jetzt eine getrennte dauerhafte Ablage und gelangen auch bei späteren regulären Abrufen und erneuten Prüfungen ausschließlich in die Terminverarbeitung.

- Reversibly quarantine identifiable historical messages first imported by v0.15.0 outside the configured normal lookback and their untouched generated open tasks. Keep the original records in a recovery journal. Pre-existing messages, completed tasks, manual tasks and tasks with user comments are preserved. Recovery runs once and is safe to repeat.
- Eindeutig zuordenbare historische Mitteilungen, die v0.15.0 erstmals außerhalb des normalen Abrufzeitraums importiert hat, und ihre unberührten automatisch erzeugten offenen Aufgaben reversibel aus dem Postfach nehmen. Die Originale bleiben in einer Wiederherstellungsablage erhalten. Vorhandene Mitteilungen, erledigte Aufgaben, manuelle Aufgaben und Aufgaben mit Benutzerkommentaren bleiben erhalten. Die Wiederherstellung erfolgt einmalig und ist bei Wiederholung sicher.

- Place additional appointments directly into the week timetable at their time, including extra rows outside regular lessons and an all-day row for holidays. Open details and editing actions only after selecting an entry. The day view places appointments in time order among lessons.
- Zusätzliche Termine direkt an ihrer Uhrzeit in das Wochenraster einordnen, einschließlich weiterer Zeitzeilen außerhalb der Unterrichtsstunden und einer Ganztagszeile für Ferien. Details und Bearbeitungsaktionen öffnen sich erst nach Auswahl eines Eintrags. Die Tagesansicht ordnet Termine zeitlich zwischen die Unterrichtsstunden ein.

## 0.15.0 – 2026-11-18

- Show appointments from messages and attachments in day and week timetables with source links and overlap indicators. Clearly evidenced appointments are included automatically. Uncertain dates and elective courses require confirmation.
- Termine aus Mitteilungen und Anhängen erscheinen im Tages- und Wochenstundenplan mit Quellenlinks und Überschneidungshinweisen. Eindeutig belegte Termine werden übernommen. Unsichere Angaben und Wahlkurse benötigen eine Bestätigung.

- Fetch the entire available portal archive once after upgrading and backfill appointments in a resumable background pass. Read stored PDFs in full and process long texts in chunks. Progress includes pending checks, failures and attachments without readable text. The configured AI provider is also called for older messages.
- Nach dem Update das gesamte verfügbare Portalarchiv einmalig abrufen und Termine im Hintergrund fortsetzbar nachtragen. Gespeicherte PDFs vollständig lesen und lange Texte abschnittsweise auswerten. Fortschritt, Fehler und Anhänge ohne auslesbaren Text anzeigen. Der konfigurierte KI-Dienst wird auch für ältere Mitteilungen aufgerufen.

- Add persistent per-child confirmation, removal and restoration of additional entries and optional lessons. Preserve these choices across reloads, source corrections and rescans. Support bounded weekly courses, explicit cancellations and rescheduling, duplicate sources and historical class context.
- Zusätzliche Einträge und optionale Unterrichtsstunden je Kind dauerhaft bestätigen, entfernen und wiederherstellen. Entscheidungen bleiben bei Neuladen, Quellenkorrekturen und erneuter Prüfung erhalten. Zeitlich begrenzte Wochenkurse, ausdrückliche Absagen und Verschiebungen, doppelte Quellen und historische Klassenzuordnung berücksichtigen.

- Bundle official Bavarian school holidays from summer 2024 through summer 2030 for offline display and pause regular lessons during displayed holidays. Add per-child display switches and automation actions `rescan_schedule`, `timetable_entry` and `timetable_options`.
- Amtliche bayerische Ferien von Sommer 2024 bis Sommer 2030 offline anzeigen und regulären Unterricht während eingeblendeter Ferien pausieren. Anzeige je Kind umschalten und die Aktionen `rescan_schedule`, `timetable_entry` und `timetable_options` für Automationen bereitstellen.

- Validation uses synthetic/demo data. All 211 Python tests pass in CI and on the isolated ARM64 Home Assistant 2026.10.1 / Python 3.14.6 environment, alongside desktop and mobile browser checks. Overall Python line coverage is 98%.
- Mit synthetischen Daten und Demo-Daten geprüft. Alle 211 Python-Tests bestehen in CI und in der isolierten ARM64-Testumgebung mit Home Assistant 2026.10.1 / Python 3.14.6, ebenso die Desktop- und Handy-Oberflächentests. Die gesamte Python-Zeilenabdeckung beträgt 98 %.

## 0.14.11 – 2026-11-14

- Fix: keep stored school content accessible after a Home Assistant restart/reload during portal connection or TLS certificate outages. Initialized schools with cached children load local messages, tasks, calendars and attachments; new schools still require live setup validation. Polling automatically retries and resumes updates when the portal recovers. TLS verification stays enabled.
- Behoben: Gespeicherte Schuldaten bleiben nach einem Home-Assistant-Neustart/Neuladen bei Verbindungs- oder Zertifikatsproblemen des Portals erreichbar. Eingerichtete Schulen mit gespeicherten Kindern laden lokale Mitteilungen, Aufgaben, Kalender und Anhänge; neue Schulen benötigen weiterhin die erfolgreiche Erstabfrage. Automatische Abrufe nehmen die Aktualisierung nach der Erholung wieder auf. Die Zertifikatsprüfung bleibt aktiv.

- Dashboard: mark retained data as possibly outdated and show the last complete successful update per school (unknown for older caches). Failed/partial fetches never advance this persisted timestamp. Label the footer timestamp as the last fetch attempt; portal-backed sensors remain unavailable during source failures.
- Dashboard: Gespeicherte Daten als möglicherweise veraltet kennzeichnen und den letzten vollständigen Erfolg je Schule anzeigen (bei älteren Speicherständen unbekannt). Fehlerhafte/teilweise Abrufe aktualisieren diesen gespeicherten Zeitstempel nicht. Die Statusleiste zeigt den letzten Abrufversuch; portalbezogene Sensoren bleiben bei Quellenausfällen nicht verfügbar.

## 0.14.10 – 2026-11-11

- Notification taps now open the referenced message or task directly in the Schule dashboard on iOS and Android, including after a cold app start. Substitution alerts open the child view; other notifications open the school overview. Portal action buttons remain available. Links are consumed after opening, so updates do not reopen closed dialogs; removed items show a clear message. Applies to newly sent notifications and generated dashboards with their standard paths.
- Notifications öffnen beim Antippen die betreffende Mitteilung oder Aufgabe direkt im Dashboard Schule auf iOS und Android, auch nach einem App-Neustart. Vertretungsmeldungen öffnen den Kinder-Reiter, andere Meldungen die Schulübersicht. Portal-Buttons bleiben erhalten. Nach dem Öffnen werden die Linkparameter entfernt, damit Aktualisierungen geschlossene Dialoge nicht erneut öffnen; für entfernte Einträge erscheint ein Hinweis. Gilt für neu versendete Notifications und erzeugte Dashboards mit Standardpfaden.

- Repository maintenance: remove the retired bridge-release workflow and duplicate documentation icons; separate historical test logs from current guidance and consolidate contributor instructions. / Repository-Pflege: Alten Brücken-Release-Workflow und doppelte Doku-Icons entfernen, historische Testprotokolle von aktuellen Anleitungen trennen und Hinweise für Mitwirkende bündeln.

## 0.14.9 – 2026-11-11

- Optional WebUntis calendars per child: install the separate WebUntis integration, enable JSON calendar descriptions and cancelled lessons, then assign the calendar under Configure → WebUntis calendar. Imports cancellations and teacher/room changes for the next 14 days into sensors, calendar, dashboard and notifications. Without a mapping, no WebUntis calendar is queried.
- Optionale WebUntis-Kalender pro Kind: Separate WebUntis-Integration einrichten, JSON-Beschreibungen und ausgefallene Stunden aktivieren und unter Konfigurieren → WebUntis-Kalender zuordnen. Ausfälle sowie Lehrer-/Raumwechsel der nächsten 14 Tage erscheinen in Sensoren, Kalender, Dashboard und Meldungen. Ohne Zuordnung erfolgt keine WebUntis-Abfrage.

- Both sources keep their data separate; failures preserve the previous records. Notifications group matching time slots across sources and avoid repeated alerts after delayed arrivals/restarts. The substitution sensor is available if either source was fetched successfully; records retained from a failed source can still be displayed. Existing portal reauthentication and availability handling remain in place.
- Quellen werden getrennt gespeichert; Fehler bewahren die letzten Daten. Meldungen gleicher Zeitfenster werden zusammengefasst und nach verzögertem Eintreffen/Neustart nicht erneut gesendet. Der Vertretungssensor ist verfügbar, wenn eine Quelle erfolgreich abgefragt wurde; gespeicherte Daten ausgefallener Quellen können weiterhin erscheinen. Portal-Wiederanmeldung und Verfügbarkeitsprüfung bleiben erhalten.

- Community-test limitation: no real WebUntis account has yet been exercised. Missing teacher fields prevent detection of teacher-only changes. Normal lessons and irregular/moved lessons without original data are not imported; a move may therefore show only its cancellation. Please compare against WebUntis and report anonymized examples with HA/WebUntis versions in #17. Do not share credentials or child/teacher names.
- Einschränkung des Community-Tests: Noch kein Test mit echtem WebUntis-Konto. Ohne Lehrerfelder sind reine Lehrerwechsel nicht erkennbar. Regulärer Unterricht und verlegte/zusätzliche Stunden ohne Originaldaten werden nicht importiert; bei Verlegungen kann nur der Ausfall erscheinen. Bitte mit WebUntis vergleichen und anonymisierte Beispiele samt HA-/WebUntis-Version in #17 melden, ohne Zugangsdaten oder Kinder-/Lehrernamen.

## 0.14.8 – 2026-11-08

- Bronze/Silver self-assessment: validate live connectivity on cached restarts; retain data but mark failed portal sections unavailable; report action/delivery errors and keep failed reminders retryable; preserve distinct child identities when first names coincide. CI now enforces >95% coverage in every module, 100% for configuration flow and diagnostics, and rejects missing/excluded runtime code. The integration remains Custom.
- Bronze-/Silber-Selbsteinschätzung: Verbindung auch bei Neustarts mit gespeicherten Daten prüfen; ausgefallene Portalbereiche als nicht verfügbar kennzeichnen; Aktions- und Zustellfehler melden; fehlgeschlagene Erinnerungen erneut ermöglichen; gleichnamige Kinder eindeutig und bei Namensänderungen stabil zuordnen. CI verlangt >95% je Modul und 100% für Einrichtung und Diagnose. Die Integration bleibt Custom.

- Quality foundations: test configuration-flow recovery, report coverage in CI, add privacy-preserving diagnostics and a credential reconfiguration flow. Runtime authentication failures request reauthentication; portal-backed sensors show unavailable during whole-school outages while local tasks remain usable. See docs/QUALITY_SCALE.md for the completed Bronze/Silver self-assessment and remaining Gold work.
- Qualitätsgrundlagen: Fehlerbehebung der Einrichtung testen, Testabdeckung in CI ausweisen, datensparsame Diagnose und Zugangsdatenänderung ergänzen. Anmeldefehler im Betrieb starten die erneute Anmeldung; portalbezogene Sensoren werden bei Schulausfällen nicht verfügbar, lokale Aufgaben bleiben nutzbar. Die abgeschlossene Bronze-/Silber-Selbsteinschätzung und offene Gold-Arbeit stehen in docs/QUALITY_SCALE.md.

- Availability: setup waits for a live fetch from every configured school; an unavailable school delays setup while Home Assistant retries. At runtime, other schools and local tasks remain usable. Retrying partially delivered push notifications can duplicate delivery to destinations that already succeeded.
- Verfügbarkeit: Die Einrichtung wartet auf eine aktuelle Abfrage aller konfigurierten Schulen; bei einem Ausfall versucht Home Assistant die Einrichtung später erneut. Im laufenden Betrieb bleiben andere Schulen und lokale Aufgaben nutzbar. Bei teilweise zugestellten Push-Mitteilungen kann der erneute Versuch bereits erfolgreiche Ziele nochmals benachrichtigen.

## 0.14.7 – 2026-11-06

- Timetable: resolve teacher initials through shared course codes and use explicit current-school-year course tables in stored notices/PDF text to fill missing intensive-course teachers. Show the source and personal registration status for optional class offers; unregistered offers do not extend the timetable sensor's personal end-of-school time. Unavailable registration pages preserve the last confirmed state for the current school year. No extra message downloads or booking submissions are triggered.
- Stundenplan: Lehrkraftinitialen über gemeinsame Kurskennungen auflösen und fehlende Intensivierungs-Lehrkräfte aus ausdrücklich zugeordneten Kurszeilen aktueller Mitteilungen/PDF-Texte ergänzen. Quelle und persönlicher Anmeldestatus werden bei optionalen Klassenangeboten angezeigt; nicht angemeldete Angebote verlängern den persönlichen Unterrichtsschluss im Sensor nicht. Bei nicht erreichbarer Anmeldeseite bleibt der letzte bestätigte Stand des laufenden Schuljahrs erhalten. Keine zusätzlichen Nachrichtendownloads oder Kursbuchungen.

## 0.14.6 – 2026-11-06

- Fix: read regular teachers from the child-specific teacher table below the portal timetable, including explicit course assignments for split classes. Ambiguous assignments remain empty. / Behoben: Reguläre Lehrkräfte aus der kindbezogenen Lehrkräftetabelle unter dem Portal-Stundenplan übernehmen, einschließlich expliziter Kurszuordnungen für geteilte Klassen. Mehrdeutige Zuordnungen bleiben leer.

## 0.14.5 – 2026-11-05

- Documentation: refresh German and English installation and calendar-export guidance; replace all README screenshots with current cards and fictional data. / Dokumentation: Deutsche und englische Installations- und Kalenderexport-Hinweise aktualisieren; alle README-Screenshots mit aktuellen Karten und erfundenen Daten neu aufnehmen.

- Metadata: classify the integration under Calendars & to-dos for discovery in Home Assistant and Marketplace; resolves the HACS missing-category warning. / Metadaten: Integration für Home Assistant und Marketplace unter Kalender und Aufgaben einordnen; behebt den HACS-Hinweis zur fehlenden Kategorie.

- Dashboard: replace the large header with a compact live footer in every view (#36); use a red × to archive appointments and a dedicated archive icon (#35).
- Timetable: select a lesson by mouse, touch or keyboard to open its actual date in the day view, highlight and focus the lesson, and read teacher, substitute, room and status details. Calendar export remains available (#37).

- Fix: read all text blocks and attachments from blackboard notices instead of relying on fixed HTML positions. Previously empty saved notices receive the recovered content and are analysed again while keeping their read/completion state and without sending a duplicate notification. Refs #30. / Behoben: Texte und Anhänge vom Schwarzen Brett werden unabhängig von ihrer HTML-Position gelesen; bisher leere Einträge werden ergänzt und neu ausgewertet, ohne Gelesen-/Erledigt-Status zurückzusetzen oder erneut zu benachrichtigen.

## 0.14.4 – 2026-11-04

- Fix: remove leftover card and icon copies from `www/eltern_portal_schulmanager` on startup after updates from 0.14.0–0.14.2, only when the folder contains the known files and no subdirectories or symlinks. Foreign contents are preserved. / Behoben: Alte Karten- und Icon-Kopien aus 0.14.0–0.14.2 werden beim Start entfernt, sofern der Ordner nur die bekannten Dateien enthält; fremde Inhalte bleiben erhalten.
- Fix: migrated dashboards now reference the integration’s static `ICON_URL` instead of the obsolete `/local/` icon. Completes the follow-up from hacs/default#12349. / Behoben: Übernommene Dashboards verwenden den statischen Icon-Pfad der Integration statt des veralteten `/local/`-Pfads.

## 0.14.3 – 2026-10-24

- Fix: serve the dashboard card and brand icon directly from the integration through Home Assistant static paths. No files are copied into `/config/www`; existing dashboard resources are updated to the static URL with a content hash, and duplicate resources are removed. / Behoben: Karte und Icon werden direkt aus der Integration ausgeliefert, ohne Kopien nach `/config/www`; vorhandene Dashboard-Ressourcen werden automatisch umgestellt.
- Fix: use Home Assistant’s cached time zone helper for Google Calendar links and resolve attachment paths (including containment and file checks) in the executor, avoiding blocking disk access in the event loop. / Behoben: Zeitzonen für Google-Kalender-Links aus dem Home-Assistant-Cache; alle Dateipfad-Prüfungen für Anhänge laufen im Executor.
- Docs: installation instructions in English and German lead with searching in HACS, with custom repository instructions retained until catalog inclusion. Addresses the review in hacs/default#12349. / Doku: Installation über die HACS-Suche zuerst, mit Hinweis zum benutzerdefinierten Repository bis zur Aufnahme.

## 0.14.2 – 2026-10-21

- **Still on 0.13?** This release no longer contains the bridge from 0.14.1. Install 0.14.1 first (HACS → *Eltern Portal Manager Bavaria* → ⋮ → *Redownload* → version **v0.14.1**, restart twice), then update to 0.14.2. Users of Schulmanager Online who skipped 0.14.1 can update straight to 0.14.2 – it installs into `custom_components/eltern_portal_schulmanager` again. / **Noch auf 0.13?** Diese Version enthält die Brücke aus 0.14.1 nicht mehr. Zuerst 0.14.1 installieren (HACS → ⋮ → *Erneut herunterladen* → Version **v0.14.1**, zweimal neu starten), dann auf 0.14.2 aktualisieren. Wer wegen Schulmanager Online 0.14.1 übersprungen hat, aktualisiert direkt auf 0.14.2.
- Fix: **HTML tags in portal appointments.** Eltern-Portal delivers the title of appointments that have a time as HTML (`14:00 - 16:00<br />5: Lernwerkstatt`); `pyelternportal` only cleans it up in some cases, so tags appeared in "Termine & Fristen", the calendar and the morning summary. Titles are now cleaned by the integration itself, and the time is used for start and end, so these appointments show up with their time instead of all day. Entries stored by older versions are cleaned as well. A date like "12.10" in front of the title is no longer mistaken for a time, and escaped tags (`&lt;b&gt;`) are removed too. Closes #24. / Behoben: **HTML-Tags in Terminen aus dem Portal.** Termine mit Uhrzeit zeigten Tags wie `<br />`; die Titel werden jetzt bereinigt, und die Uhrzeit wird für Beginn und Ende genutzt. Ein Datum wie „12.10“ vor dem Titel gilt nicht mehr als Uhrzeit.

## 0.14.1 – 2026-10-12 (bridge release)

- **Existing setups are now taken over automatically.** With 0.14.0, HACS installed the renamed integration next to the old folder, but Home Assistant kept running the old 0.13 code and nothing told users to click *Take over* – they stayed on 0.13 without noticing. 0.14.1 is released once more under the old domain `schulmanager`: HACS installs it over 0.13 as a normal update, it installs *Eltern Portal Manager Bavaria*, starts the takeover by itself and asks for one more restart. Entries of Schulmanager Online are never touched. If the automatic takeover fails, a repair notice explains the manual way. / **Bestehende Einrichtungen werden jetzt automatisch übernommen.** Mit 0.14.0 lief nach dem Update unbemerkt weiter 0.13. 0.14.1 kommt noch einmal unter der alten Domain, installiert Eltern Portal Manager Bavaria und übernimmt die Einrichtung selbst; danach einmal neu starten.
- Adding *Schulmanager* during this period installs *Eltern Portal Manager Bavaria* and points to it. / Wer jetzt „Schulmanager“ hinzufügt, bekommt Eltern Portal Manager Bavaria installiert und den Hinweis darauf.
- A leftover `custom_components/schulmanager` of this project is removed at startup once no old setup is left, so it never stands in the way of Schulmanager Online. / Ein übrig gebliebener Ordner `custom_components/schulmanager` dieses Projekts wird beim Start entfernt.
- **Note for users of Schulmanager Online:** if you already took over by hand with 0.14.0 and installed Schulmanager Online afterwards, skip 0.14.1 and wait for 0.14.2 (same folder). / **Hinweis für Nutzer von Schulmanager Online:** wer schon von Hand übernommen und danach Schulmanager Online installiert hat, überspringt 0.14.1.

## 0.14.0 – 2026-10-11

- **Renamed: Schulmanager is now "Eltern Portal Manager Bavaria"** (domain `eltern_portal_schulmanager`). The old domain `schulmanager` is also used by [Schulmanager Online](https://github.com/MrIcemanLE/Schulmanager-homeassistant), so the two could not be installed side by side; now they can. Closes #18. / **Umbenannt: Der Schulmanager heißt jetzt „Eltern Portal Manager Bavaria“** (Domain `eltern_portal_schulmanager`) und lässt sich neben Schulmanager Online installieren.
- **Taking over an existing setup:** update in HACS, restart, then *Settings → Devices & services → Add integration → Eltern Portal Manager Bavaria* and click **Take over** – credentials, settings, tasks, messages, archive, AI summaries, stored files (moved to `Media › eltern_portal_schulmanager`), entity IDs and history are kept; dashboards are switched to the new card types; the old entry, dashboard resource and folder `custom_components/schulmanager` (only if it is ours) are removed. Restart once more afterwards. / **Übernahme:** in HACS aktualisieren, neu starten, Integration „Eltern Portal Manager Bavaria“ hinzufügen und **Übernehmen** klicken – alles bleibt erhalten, danach noch einmal neu starten.
- **Breaking – automations and scripts:** actions are now `eltern_portal_schulmanager.*`, events `eltern_portal_schulmanager_new_item` / `_task_reminder` / `_substitution`, cards `custom:eltern-portal-schulmanager-*`. Automations and scripts are not changed automatically; a **repair notice** ("Automations still use the old Schulmanager names", *Settings → Repairs*) lists every automation and script that still uses an old name and disappears once they are changed. / **Achtung Automationen und Skripte:** neue Namen für Aktionen, Events und Karten; ein **Reparatur-Hinweis** unter *Einstellungen → Reparaturen* listet alles auf, was noch alte Namen nutzt.
- New installations name the diagnostics sensor `sensor.eltern_portal_manager_bavaria_letzter_abruf`; taken-over setups keep `sensor.schulmanager_letzter_abruf`. Buttons in push notifications sent before the update keep working; PDF and calendar links in them no longer open. / Neuinstallationen: neuer Name des Diagnose-Sensors; übernommene Einrichtungen behalten den alten. Buttons alter Push-Nachrichten funktionieren weiter, Links darin nicht mehr.
- Fix: **substitution plan empty at some schools.** Eltern-Portal shows the plan with 5 columns (no subject) at some schools and with 6 columns at others; only the 6-column layout was read. Columns are now taken from the header row; without a subject column the subject comes from the timetable when it is unambiguous. `pyelternportal` updated to 0.0.27. Closes #19. / Behoben: **Vertretungsplan an manchen Schulen leer** – jetzt werden beide Layouts (5 und 6 Spalten) gelesen; `pyelternportal` 0.0.27.

## 0.13.0 – 2026-10-10

- New: **📅 add a single entry to your own calendar** (iPhone, Android, Outlook). In "Termine & Fristen", in the day view of the timetable (exams, tests, substitutions) and in the task dialog of deadlines there is **📅 In Kalender eintragen** (signed `.ics` file, valid 24 h) and **Google Kalender**. You decide which entries go into your calendar; adding one again updates it instead of creating a duplicate. Closes #12 and #11. / Neu: Einzelnen Termin per `.ics` oder Google Kalender in den eigenen Kalender übernehmen.
- New: **change a task's status by tapping its icon** – circle or ⏳ → done, green check → open again; only tapping the text opens the details. Done tasks are no longer struck through. Closes #10. / Neu: Status per Antippen des Icons umschalten, kein Durchstreichen mehr.
- New: **"Alle als erledigt markieren"** below the messages (with confirmation), next to "Alle als gelesen markieren" – the old link only marked messages as read, so nothing moved to "Erledigt". `schulmanager.update_item` now accepts `child` instead of `item_id` for all messages. / Neu: Alle Mitteilungen auf einmal als erledigt markieren.
- Fix: **entries in "Termine & Fristen" can be expanded and collapsed by tapping**, including 📅 appointments from messages, which stayed open and could not be closed on phones. All entries behave the same now; the expanded state survives card updates, the hover tooltip only appears with a mouse. Closes #15. / Behoben: Termine aus Mitteilungen ließen sich am Handy nicht auf- und zuklappen.
- Fix: **messages no longer become unread again after an update** when they only look different (spaces/line breaks) or when most known messages change at once (e.g. different rendering in the portal); real edits by a teacher still mark them unread and are logged. Refs #14. / Behoben: Nach einem Update waren alle Mitteilungen wieder ungelesen.

## 0.12.1 – 2026-10-08

- Fix: **the `schulmanager_new_item` event was never fired**, and the first new message with a push stopped the background analysis. Since 0.5.3 the event call in `_notify_item()` passed three constants instead of one event name, which raised a `TypeError` after the push had been sent. As a result there was no voice announcement for urgent messages, no event for automations, and all further messages stayed unanalysed until Home Assistant was restarted. The event is fired correctly again, and an error in push/event/announcement can no longer stop the analysis worker. / Behoben: Das Event `schulmanager_new_item` kam nie an, und die erste neue Mitteilung mit Push hat die Auswertung angehalten (keine Sprachansage, keine weiteren Auswertungen bis zum Neustart).

## 0.12.0 – 2026-10-07

- New: **week navigation in the timetable's week view** – ‹ / › go one week back or forward, "Heute" jumps back; the header shows calendar week, dates and "diese/nächste Woche". The week view now always shows Monday to Friday of one calendar week (on weekends the next week). Exams and tests of the shown week are marked; substitutions are only available from today on. / Neu: In der Wochenansicht des Stundenplans wochenweise vor- und zurückblättern, mit KW und „Heute“.
- New: the **legend** in "Termine & Fristen" and in the week view is **collapsible and collapsed by default**; the open/closed state is kept while the card refreshes. / Neu: Legende ein- und ausklappbar, standardmäßig eingeklappt.
- New: **teacher names instead of bare abbreviations**. Schulmanager reads "Stundenplankürzel der Lehrkräfte" (*Service → Schulinformationen*) per school once a day and shows the names in the timetable, substitution plan, calendar, hover texts and push notifications. New setting in *Termine & Klassen*: abbreviation and name (default, e.g. "Mü (Maria Müller)"), name only or abbreviation only. Unknown abbreviations stay as they are; names are not sent to the AI service. New attributes `lehrkraft_name` and `vertretung_name` in `sensor.schule_<child>_vertretungen`. Closes #9. / Neu: Namen der Lehrkräfte statt nur Kürzel, mit Einstellung nur Kürzel / Kürzel + Name / nur Name.
- Fix: **"Server disconnected" on every fetch** – one of the two portals regularly failed. All schools shared Home Assistant's connection pool, and idle keep-alive connections closed by the portal were reused on the next fetch. Every fetch now uses its own fresh connection per school, and a dropped connection is retried once after 5 seconds. Closes #8. / Behoben: Bei jedem Abruf fiel ein Portal mit „Server disconnected“ aus; jetzt eigene Verbindung je Abruf und ein Wiederholversuch.

## 0.11.1 – 2026-10-07

- Fix: **substitutions no longer appear twice** in "Termine & Fristen", the calendar and the timetable. For split classes Eltern-Portal lists one row per group/teacher that differs only in the teacher; these rows are now merged into one entry and all teachers are shown in the hover text ("Lehrkräfte laut Plan: …"). Calendar UIDs are unique again; no new push for the merged rows. / Behoben: Vertretungen erschienen bei geteilten Klassen doppelt; gleiche Zeilen werden zusammengefasst, alle Lehrkräfte stehen im Hover-Text.

## 0.11.0 – 2026-10-06

- New: **archive in "Termine & Fristen"**. Every entry gets a **📦** button (on hover, always visible on phones); archived entries move to the new **📦 Archiv** view right of "Alle", where **↩️** brings them back. Works on the overview and on each child's tab, stored in Home Assistant (same on all devices). Deadlines stay open tasks with reminders; the calendar is unchanged. New actions `schulmanager.archive_event` and `schulmanager.unarchive_event`. Closes #6. / Neu: Archiv für Termine & Fristen mit Archivieren und Reaktivieren, auf der Übersicht und in den Kinder-Reitern.

## 0.10.1 – 2026-10-05

- Removed: the daily overview per child from 0.10.0 (new messages, deadlines, timetable changes … above the cards) is gone again. The header keeps the last fetch, the version with its GitHub link and "⚙️ Einstellungen"; the card is now called `custom:schulmanager-header` (the old name `custom:schulmanager-heute` still works). / Entfernt: der Tagesüberblick je Kind aus 0.10.0. Die Kopfzeile mit letztem Abruf, Version und Einstellungen bleibt.

## 0.10.0 – 2026-10-05

- New: **"Today" header** on the overview of the "Schule" dashboard (card `custom:schulmanager-heute`): per child the new messages, deadlines until the next school day, new tasks, timetable changes for today and the next school day, exams/tests and appointments – each entry opens its message, task or the list of changes. Children with nothing new show "✓ Nichts Neues". / Neu: Tagesüberblick je Kind oben auf der Übersicht, alle Einträge anklickbar.
- New: the header shows, right-aligned next to "⚙️ Einstellungen", **when Eltern-Portal was last fetched** (with ↻ to fetch now and a warning on fetch errors) and the **installed version** with a link to its release on GitHub. / Neu: letzter Abruf und Version mit Link zu GitHub in der Kopfzeile.
- Fix: text in the message and task dialogs can be **selected and copied** again. The dialog is no longer redrawn while text is selected or when nothing changed, releasing the mouse outside the dialog no longer closes it, and new "📋 kopieren" buttons copy the summary or the text (also without HTTPS). / Behoben: Text in den Dialogen lässt sich wieder markieren und kopieren; neue Kopieren-Knöpfe.

## 0.9.1 – 2026-10-04

- Fix: the settings dialog (sections, new in 0.9.0) showed empty fields instead of the stored settings, so saving it could overwrite them. Stored values are shown again; sections that are not sent keep their values. / Behoben: Das Einstellungsfenster zeigte in 0.9.0 leere Felder statt der gespeicherten Einstellungen – Speichern hätte sie überschrieben.

## 0.9.0 – 2026-10-04

- New: the **date a message appeared in Eltern-Portal** is shown in front of every task title – in the card lists, the message and task dialogs (with year), the morning summary and the to-do lists. Own tasks show the day they were added. Display only; stored titles stay unchanged. Closes #5. / Neu: Erscheinungsdatum im Portal vor jedem Aufgabentitel, in Dialogen, Tagesübersicht und To-do-Listen.
- New: **settings in collapsible sections** (AI & languages, notifications, appointments & classes open; voice announcements, fetching, dashboard collapsed) with a short explanation for every field. Stored options are unchanged. Closes #4. / Neu: Einstellungen in einklappbaren Abschnitten mit Erklärtexten.
- New: **translation progress** – a progress line in the card, a Home Assistant notification on start and finish (from 5 translations) and the sensor attribute `uebersetzung_ausstehend`. Closes #3. / Neu: Fortschritt der Übersetzung in Karte, Benachrichtigung und Sensor.
- Fix: a failed summary translation is retried after 6 hours, up to 3 attempts; changing the language selection starts over. Closes #2. / Behoben: Fehlgeschlagene Übersetzungen werden erneut versucht.

## 0.8.1 – 2026-10-04

- AI summary: missing languages are added by translating only the existing summary in the background – for messages analysed before 0.8.0 and whenever a language is added in the settings. Tasks, appointments, status and comments are never touched (a full re-analysis could reword task titles and create duplicates). / KI-Zusammenfassung: Fehlende Sprachen werden im Hintergrund nur übersetzt – ohne Aufgaben neu zu erzeugen.

## 0.8.0 – 2026-10-04

- New: messages have a status **open / in progress / done** like tasks (dialog in the card, action `schulmanager.update_item`). Done messages count as read and move to the "Erledigt" tab. / Neu: Mitteilungen mit Status Offen / In Arbeit / Erledigt; erledigte wandern in den Reiter „Erledigt“.
- New: PDF **full screen** ("Vollbild") and **print** ("Drucken") buttons in the message and task dialogs. / Neu: PDF im Vollbild und Drucken.
- New: **AI summary in several languages** – choose up to 4 of German, English, Spanish and Catalan in the settings (default German and English); the card shows one tab per language. / Neu: KI-Zusammenfassung in bis zu 4 Sprachen mit Reitern.
- New: setting **"Only appointments of the child's class"** (default on) hides portal and AI appointments that name only other classes or grades, e.g. "Schullandheim 5b+5c" or "Jgst. 10". The AI is also told to skip them. / Neu: Termine anderer Klassen werden ausgeblendet.
- Dashboard "Schule": "⚙️ Einstellungen" link to the integration settings in the overview header. / Link zu den Einstellungen auf der Übersicht.

## 0.7.3 – 2026-10-04

- Dashboard "Schule": all timetables (overview, child tabs, single page) start in the week view. / Alle Stundenpläne im Dashboard „Schule“ starten in der Wochenansicht.
- README: images left-aligned. / README: Bilder linksbündig.

## 0.7.2 – 2026-10-04

- Timetable card: the week view no longer needs horizontal scrolling in narrow cards (half a column on the *Overview* tab, child tabs, phones). Narrow cards use short subject names ("Mathe", "Engl.", "Reli/Eth") and short labels ("SA", "Vertr."). / Stundenplan: Wochenansicht ohne Querscrollen in schmalen Karten, mit abgekürzten Fächern.
- Timetable card: new option `view: week` to start in the week view. The *Overview* tab of the "Schule" dashboard uses it for both timetables. / Neue Option `view: week`; die Übersicht startet in der Wochenansicht.

## 0.7.1 – 2026-10-04

- Dashboard "Schule", tab *Overview*: the right-hand "Schulmanager" panel (last fetch, refresh, send summary) is replaced by **each child's timetable** with substitutions, exams and tests. Refresh and summary stay available as actions `schulmanager.refresh` / `schulmanager.send_digest`, and the last fetch as `sensor.schulmanager_letzter_abruf`. The dashboard updates by itself after the restart unless it was changed by hand (then: action `schulmanager.rebuild_dashboard`). / Dashboard „Schule“, Reiter *Übersicht*: Statt der Karte „Schulmanager“ steht rechts jetzt der **Stundenplan je Kind** mit Vertretungen, Schulaufgaben und Tests. Abrufen und Tagesübersicht bleiben als Aktionen erhalten.
- Docs: new screenshots with made-up demo data (timetable day/week view, appointments, task details), reproducible via `docs/screenshots/`. / Doku: neue Screenshots mit Demo-Daten.

## 0.7.0 – 2026-10-04

- New: portal appointments are classified like in Eltern-Portal – **exams** (*Schulaufgabe*, 📝), **tests** (*Test / Kurzarbeit / kl. Leistungsnachweis / Stegreifaufgabe*, ✏️) and **school appointments** (🏫). By default only exams and tests are shown; school appointments can be switched on under Configure → Settings → "Portal appointments to show". / Neu: Portal-Termine nach Art wie im Eltern-Portal; standardmäßig nur Schulaufgaben und Tests, Termine der Schule per Einstellung.
- New: exams and tests are highlighted in the timetable card (weekday buttons, day box, badge on the matching subject, week view) and tomorrow's exams/tests appear in the morning summary. / Neu: Schulaufgaben und Tests im Stundenplan hervorgehoben, morgige in der Tagesübersicht.

## 0.6.1 – 2026-10-04

- Fix: if a school does not offer the timetable, substitution plan or sick notes page and the portal drops the connection there, only that section is skipped – the rest of the portal (letters, messages, tasks) is still fetched. In 0.6.0 the whole fetch for that school was aborted. / Behoben: Bietet eine Schule Stundenplan, Vertretungsplan oder Krankmeldungen nicht an und trennt das Portal dort die Verbindung, wird nur dieser Bereich übersprungen. In 0.6.0 brach der ganze Abruf dieser Schule ab.

## 0.6.0 – 2026-10-04

- New: **sick notes** (*Krankmeldungen*) from Eltern-Portal (read only). Sensor `sensor.schule_<child>_krankmeldungen` with school days off sick in the current school year, sick notes in the calendar and in the appointments card (🤒, explained in the legend). An empty portal response keeps known sick notes. Closes #1. / Neu: **Krankmeldungen** aus dem Eltern-Portal (nur lesen) – Sensor mit Krankheitstagen im Schuljahr, Einträge im Kalender und in der Termin-Karte (🤒, in der Legende erklärt).

## 0.5.4 – 2026-10-04

- Timetable card: changes are written in plain words with full subject names (e.g. "Englisch entfällt", "Raumänderung: Raum N12"). README (English and German) updated with the new cards and screenshots. / Stundenplan-Karte: Änderungen in Klartext mit ausgeschriebenen Fächern; README (deutsch und englisch) mit den neuen Karten und Bildern.

## 0.5.3 – 2026-10-04

- More subject abbreviations (iF, iL, PhÜ, CÜ). / Weitere Fächerkürzel.

## 0.5.2 – 2026-10-04

- Timetable card shows full subject names in bold (e.g. "Biologie", "Mathematik (Intensivierung)", "Sport") instead of abbreviations. / Stundenplan zeigt Fächer ausgeschrieben statt Kürzeln.

## 0.5.1 – 2026-10-04

- Timetable card: lesson times no longer wrap. / Stundenplan-Karte: Uhrzeiten brechen nicht mehr um.

## 0.5.0 – 2026-10-04

- New: **timetable and substitution plan** from the Eltern-Portal. Sensors `sensor.schule_<child>_stundenplan` and `sensor.schule_<child>_vertretungen`, substitutions and cancelled lessons in the calendar (with lesson times) and in the morning summary, push notification when a new change appears. / Neu: **Stundenplan und Vertretungsplan** – Sensoren, Einträge im Kalender und in der Tagesübersicht, Push bei neuen Vertretungen oder Ausfällen.
- New cards `custom:schulmanager-termine` (appointments and deadlines; hovering shows the AI summary, legend of all categories at the bottom) and `custom:schulmanager-stundenplan` (day and week view with changes highlighted). / Neue Karten „Termine“ (Kurzbeschreibung beim Überfahren, Legende) und „Stundenplan“.
- Dashboard: the overview's Schulmanager card no longer lists one row per child; child tabs now show timetable and appointments. / Dashboard: keine Kinder-Zeilen mehr in der Schulmanager-Karte der Übersicht; Kinder-Reiter mit Stundenplan und Terminen.

## 0.4.0 – 2026-10-03

- New: the integration creates and maintains the **"Schule" dashboard**. Default layout on phones: tabs **Overview** (calendar + Schulmanager status with links) and **one tab per child**. Choose *Tabs*, *Single page* or *Do not manage* under Configure → Settings. / Neu: Dashboard „Schule“ wird automatisch angelegt – Reiter „Übersicht“ und je Kind, einstellbar unter Konfigurieren → Einstellungen.
- Dashboards you edited by hand are never overwritten silently; use the action `schulmanager.rebuild_dashboard` or pick a layout in the settings to regenerate. / Eigene Änderungen bleiben erhalten.

## 0.3.1 – 2026-10-03

- Fix: dashboard card sometimes showed "Konfigurationsfehler" (configuration error) when a client opened the dashboard while Home Assistant was still starting. The card is now published to `/local/schulmanager/` and registered as a dashboard resource, so it is available from the first second. / Behoben: Die Karte zeigte manchmal „Konfigurationsfehler“, wenn ein Gerät das Dashboard öffnete, während Home Assistant noch startete.
- The card retries automatically until the integration is ready. / Die Karte lädt die Daten automatisch nach, sobald der Schulmanager bereit ist.

## 0.3.0 – 2026-10-03

First public release. / Erste öffentliche Version.

- Eltern-Portal: parent letters, teacher messages, notice board, surveys and exam dates for several schools and children
- AI analysis via Home Assistant AI Task with rule-based fallback
- Tasks with status open / in progress / done and comments; to-do list, calendar, sensors, traffic light per child
- Push reminders with actions, daily summary, voice announcements
- Dashboard card `custom:schulmanager-card` with task and message details, PDF viewer and a mobile-friendly dialog
- Own brand icon (Home Assistant 2026.3+)
- English and German configuration dialogs
