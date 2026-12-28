# Eltern Portal Manager Bavaria für Home Assistant

[![HACS](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://github.com/hacs/default/pull/12349)
[![Validate](https://github.com/FabusMingAI/ha-schulmanager/actions/workflows/validate.yml/badge.svg)](https://github.com/FabusMingAI/ha-schulmanager/actions/workflows/validate.yml)
[![Tests](https://github.com/FabusMingAI/ha-schulmanager/actions/workflows/tests.yml/badge.svg)](https://github.com/FabusMingAI/ha-schulmanager/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**English:** [README.md](README.md)

**Eltern Portal Manager Bavaria** (früher *Schulmanager*) holt alle Mitteilungen aus dem **[Eltern-Portal](https://www.eltern-portal.org)** selbst ab, legt Elternbriefe und Anhänge pro Kind ab, lässt eine KI daraus Aufgaben, Fristen, Zahlungen und Termine herauslesen und erinnert euch rechtzeitig: per Push aufs Handy, morgens als Tagesübersicht, per Sprachansage und als Ampel im Dashboard. Mehrere Kinder und Schulen laufen in einer Installation.

**Behoben in 0.22.1** · KI-Wochentagsprüfung und Auswertung von Word-Anhängen. Nach dem Update Home Assistant neu starten und betroffene Mitteilungen ausdrücklich neu auswerten; für archivierte Termine **Archiv erneut prüfen** verwenden. [Release-Hinweise](CHANGELOG.md#0221--2026-12-28).

**Neu ab 0.22.0** · [iPhone-Wochenstundenplan mit Scriptable](extras/ios/README.md) mit Kindererkennung, Prüfungen, Vertretungen und direktem Sprung zur gewählten Woche.

![Dashboard](docs/images/dashboard.png)

> Dokumentation für **v0.20.2 (15. Dezember 2026)** aktualisiert. Die Vorschau der lokalen Terminvorschläge stammt aus **v0.20.1**, die übrigen Dashboard-Screenshots weiterhin aus **v0.19.0**. Die Screenshots zeigen die enthaltenen Karten mit erfundenen Daten, ohne Verbindung zu einem echten Schulkonto. [Aktuelles Release](https://github.com/FabusMingAI/ha-schulmanager/releases/latest)

> [!NOTE]
> Eltern Portal Manager Bavaria ist ein privates Hobbyprojekt und steht in keiner Verbindung zum Anbieter des Eltern-Portals. Die Integration liest die Webseiten des Portals aus, weil es keine offizielle Schnittstelle gibt; Änderungen am Portal können einzelne Funktionen jederzeit stören. Nutzung auf eigene Verantwortung, ohne Gewähr. Fehler und Wünsche gerne als [Issue](https://github.com/FabusMingAI/ha-schulmanager/issues) – Antworten kommen, wenn Zeit ist.

> [!IMPORTANT]
> **Früher „Schulmanager“.** Bis Version 0.13 hieß diese Integration *Schulmanager* und nutzte die Domain `schulmanager`. Dieselbe Domain nutzt **[Schulmanager Online](https://github.com/MrIcemanLE/Schulmanager-homeassistant)** – eine andere Integration für Schulen mit *schulmanager-online.de* –, deshalb ließen sich beide nicht gleichzeitig installieren. Seit 0.14 heißt diese Integration **Eltern Portal Manager Bavaria** (Domain `eltern_portal_schulmanager`), und beide laufen nebeneinander, z. B. ein Kind an einer Schule mit Eltern-Portal und eines an einer Schule mit Schulmanager Online. Update von 0.13 oder älter? Siehe [Umbenannt: früher Schulmanager](#umbenannt-früher-schulmanager) – das Brücken-Release 0.14.1 kann die bestehende Einrichtung automatisch übernehmen.


[Qualitätsarbeit (Bronze → Gold), Diagnose, Fehlerbehebung und Entfernen](docs/QUALITY_SCALE.md)

## Termine aus Mitteilungen im Stundenplan

**Korrektur ab v0.15.1.** Archivquellen werden ausschließlich für den Stundenplan in einer eigenen Ablage verarbeitet. Der Nachtrag verändert vorhandene Mitteilungen, Aufgaben, Lesestatus und Kommentare nicht. Eindeutig zuordenbare historische Fehlimporte aus v0.15.0 werden mit ihren unberührten erzeugten offenen Aufgaben reversibel aus dem Postfach genommen. Die Originale bleiben gesichert, Benutzerkommentare und erledigte Aufgaben bleiben erhalten. Zusätzliche Termine stehen im Wochenraster an ihrer Uhrzeit. Ab v0.15.2 zeigen kompakte Termine ein Symbol und höchstens zwei Titelzeilen; längere Titel werden mit Auslassungspunkten abgeschnitten. Ein Klick öffnet den betreffenden Tag mit vollständigen Details und Bearbeitung.


Die Stundenplankarte zeigt Termine aus Mitteilungen und Anhängen in der Tages- und Wochenansicht mit Quellenangabe. Eindeutig belegte Termine werden übernommen. Unsichere Angaben und Wahlangebote erscheinen unter **Relevanz bestätigen** außerhalb des Stundenrasters. Mit **Ja, relevant** wird ein Angebot in Stundenplan und Kalender aufgenommen; **Nein, nicht relevant** blendet es aus. Austausch- und Sprachenfahrt-Angebote benötigen diese Entscheidung auch bei eindeutigem Datum: Ein Klassenbrief belegt keine persönliche Teilnahme. Die Antworten bleiben nach Neustarts und erneuter Archivprüfung erhalten. Ohne KI werden ausdrücklich datierte Veranstaltungen als Vorschläge erkannt. Wöchentliche Kurse benötigen einen belegten Beginn und ein Ende und pausieren in den hinterlegten Ferien.

Bei relativen Wochentagen wie „bis Freitag“ oder „nächste Woche Mittwoch“ erhält die KI getrennte Datumshinweise, berechnet ab dem Datum der Mitteilung, auch im Archiv. Originaltext und wörtliche Belege bleiben unverändert; ausdrückliche Daten gehen vor und die Hinweise gelten nur für zukünftige Aufforderungen oder Ankündigungen. Ein Wochentag ohne Zusatz, der dem Sendetag entspricht, bleibt mehrdeutig; „kommenden/nächsten“ meint ausdrücklich das nächste Auftreten. Datierte Helferaufrufe werden als optionale Termine zur Bestätigung erfasst; lokale Regeln erkennen sie ebenfalls als Vorschläge. KI-Ergebnisse weiterhin prüfen; der Regelfallback für Aufgaben löst reine Wochentagsfristen nicht auf.

KI-Ergebnisse werden zusätzlich gegen die ursprünglichen Wochentagsbelege geprüft. Widersprüchliche oder mehrdeutige Daten bleiben Terminvorschläge; unsichere Aufgabenfristen bleiben leer und erhalten in den Aufgabendetails den Hinweis „Frist prüfen“. Das ist eine vorsichtige Prüfung unterstützter Wochentagsformulierungen, keine allgemeine Sprach- oder Datumsprüfung. Vorhandene Ergebnisse ändern sich nicht automatisch: betroffene Mitteilungen erneut auswerten; für archivierte Termine **Archiv erneut prüfen** verwenden.

Word-Anhänge (`.docx`) werden lokal ausgelesen (Absätze und Tabellen im Dokumentkörper, bis zu 5 MB Dokument-XML), gemeinsam mit PDF-Text. Alte `.doc`-Dateien, eingebettete Bilder in Word und andere nicht unterstützte Inhalte werden nicht konvertiert. Nicht unterstützte oder unlesbare Dateien werden mit einem Hinweis im Mitteilungsdialog ausgelassen. Verbleibende Bilder/gescannte PDFs hängen vom KI-Anbieter ab; scheitert der Aufruf mit Anhängen, wird vorhandener Text einmal ohne Anhänge ausgewertet. Für eine vollständig leere Mitteilung wird kein Erfolg ohne Inhalt behauptet.

<p align="left"><img src="docs/images/stundenplan-relevanz.png" width="540" alt="Relevanz-Abfrage für ein optionales Austausch-Angebot mit den Buttons Ja, relevant und Nein, nicht relevant"></p>

Beim ersten Start nach dem Update wird das gesamte verfügbare Portalarchiv unabhängig vom normalen Abrufzeitraum geladen. Die Terminprüfung läuft im Hintergrund und setzt nach einem Neustart fort. Der Nachtrag erzeugt keine alten Aufgaben oder Benachrichtigungen und erhält den Lesestatus. Anschließend gilt wieder der normale Abrufzeitraum. Das Portal kann nur dort noch verfügbare Inhalte liefern.

**Archiv** öffnet direkt ausgeblendete und abgesagte Einträge, deren Zeitraum noch nicht vorbei ist. Vergangene Einträge werden ausgeblendet; bei Serien zählt der letzte Tag. Aktive Einträge bleiben ausschließlich im Stundenplan; ungeklärte aktuelle Vorschläge erscheinen direkt darüber zur Relevanzprüfung. Archivierte Einträge lassen sich mit Originaldetails und Quellen öffnen. Ausgeblendete künftige Einträge und reguläre Stunden können wiederhergestellt werden; abgesagte Einträge sind nur lesbar. Wiederhergestellte Einträge verschwinden aus dem Archiv und erscheinen wieder im Stundenplan oder als Vorschlag zur Bestätigung. Dieses Stundenplanarchiv ist von den manuell ausgeblendeten Terminen der gemeinsamen Übersicht getrennt. Es werden keine gespeicherten Daten gelöscht. Anstehende Vorschläge erscheinen direkt über dem Stundenplan. **Wiederherstellen** legt einen abgelehnten Vorschlag erneut zur Relevanzprüfung vor. **Entfernen**, **Serie entfernen** und **Wiederherstellen** gelten je Kind und bleiben über Neustarts und erneute Prüfungen erhalten. Auch optionale Unterrichtseinträge lassen sich entfernen. Mitteilungstermine und Ferien lassen sich je Kind ausschalten. Tages- und Wochenwechsel machen vergangene Termine erreichbar. Zeitliche Überschneidungen werden angezeigt.

<img src="docs/images/stundenplan-archiv.png" width="400" alt="Archivierte Stundenplaneinträge">

Die bayerischen Ferien von Sommer 2024 bis Sommer 2030 sind offline anhand der amtlichen Ferienordnung hinterlegt. Regulärer Unterricht pausiert während eingeblendeter Ferien. Schulbezogene Abweichungen können durch Ausblenden angepasst werden. Außerhalb dieses Zeitraums ist ein Update erforderlich. [Amtliche Ferienordnung](https://www.gesetze-bayern.de/Content/Document/BayVV_2230_1_1_0_K_13479/true)

Der Fortschritt zeigt ausstehende Prüfungen, Fehler, Mitteilungen mit lokalen Terminvorschlägen und Mitteilungen mit Anhängen ohne auslesbaren Text. Scheitert die KI-Archivprüfung und sind für die Mitteilung keine Termine gespeichert, bleiben ausdrücklich datierte Termine aus lokalen Regeln als Vorschläge zur Relevanzbestätigung erhalten. Gespeicherte Termine und Benutzerentscheidungen bleiben erhalten. Nach dem Update werden alte KI-Fehler einmal automatisch erneut geprüft; weitere Versuche lassen sich mit **Archiv erneut prüfen** starten.

<img src="docs/images/stundenplan-fallback.png" width="540" alt="Archivfortschritt mit lokalen Terminvorschlägen nach einem KI-Fehler, mit erfundenen Daten">

Gespeicherte PDFs werden vollständig gelesen, lange Texte abschnittsweise ausgewertet. Bildanhänge benötigen einen geeigneten KI-Dienst. Bei ausgeschaltetem automatischem Download werden vorhandene Texte und Dateien geprüft. **Archiv erneut prüfen** lädt das verfügbare Archiv erneut und wiederholt auch fehlgeschlagene Auswertungen. Der konfigurierte KI-Dienst wird hierfür auch für ältere Mitteilungen aufgerufen.

Aktionen für Automationen sind `eltern_portal_schulmanager.rescan_schedule`, `timetable_entry` mit `child`, `event_id`, `action` (`hide`, `restore`, `confirm`) und `timetable_options` mit `child`, `messages`, `holidays`.

## Befristeter Unterrichtsausfall aus Mitteilungen (v0.17.0)

<img src="docs/images/stundenplan-unterrichtsausfall.png" width="540" alt="Befristeter Unterrichtsausfall mit Zeitraum-Bestätigung">

Originaltexte von Mitteilungen und Anhängen können passende Stunden befristet als entfallen markieren. Beispiel: „Die Lateinintensivierung in der 9d wird bis zu den Weihnachtsferien pausiert“ betrifft nur die Intensivierung, bis zum Tag vor den hinterlegten Ferien. Reguläres Latein und der ursprüngliche Portal-Stundenplan bleiben erhalten. Die Tagesdetails zeigen die Quelle; **Unterrichtsänderung entfernen** und **Archiv → Wiederherstellen** erlauben Korrekturen je Kind. Eine neuere ausdrückliche Wiederaufnahme beendet den Ausfall.

Die Erkennung prüft konservativ deutsche Formulierungen und Fachkürzel ohne zusätzliche KI-Aufrufe. Sie berücksichtigt vorhandene Mitteilungen des laufenden Schuljahres einschließlich gelesener, erledigter und archivierter Quellen, ohne Aufgaben wieder zu öffnen oder historische Benachrichtigungen auszulösen. Fehlende Klassenangabe, unklare Formulierungen, mehrere Fächer oder ein unbekannter Zeitraum führen zu einem Vorschlag außerhalb des Plans. Vor der Übernahme müssen passende Stunden und ein begrenzter Zeitraum bestätigt werden; „bis auf Weiteres“ benötigt ein Enddatum. Nicht unterstützte Formulierungen können unerkannt bleiben. Das Ausschalten von Mitteilungseinträgen deaktiviert auch diese Überlagerungen.

Für Automationen akzeptiert `timetable_entry` beim Bestätigen einer Unterrichtsänderung optional `start` und `end` (ISO-Daten) sowie `lesson_uids`. Zeiträume über einem Jahr und unpassende Stunden-IDs werden abgelehnt. Wiederherstellen einer unklaren Änderung verwirft den manuell bestätigten Zeitraum und fragt erneut nach.

## Hausaufgaben aus dem Klassenbuch (v0.18.0)

<img src="docs/images/hausaufgaben.png" width="540" alt="Hausaufgaben für zwei Kinder in der gemeinsamen Aufgabenansicht">

In den Integrationsoptionen unter **Abruf → Hausaufgaben aus dem Klassenbuch lesen** einschalten. Das eigene Intervall beträgt standardmäßig 180 Minuten (einstellbar 30–1440); geprüft wird beim normalen Portalabruf. Standardmäßig ausgeschaltet. Späteres Ausschalten beendet den Abruf und behält importierte Aufgaben. Das normale Portalintervall begrenzt die tatsächliche Häufigkeit.

Hausaufgaben erscheinen je Kind als normale Aufgaben unter **Aufgaben** und **Alle**: mit Fach, Quelldatum, Originaltext und Link zum Klassenbuch. Abhaken, wieder öffnen und kommentieren funktioniert über die vorhandenen Bedienelemente und die Home-Assistant-To-do-Liste. Explizite Fälligkeiten erzeugen eine verknüpfte Kalenderfrist; die gemeinsame Liste unterdrückt diese Doublette. Ohne Datum wird keine Frist erfunden. Importierte Aufgaben bleiben auch nach der Fälligkeit offen, bis sie abgehakt werden.

Text- und Datumsänderungen aktualisieren die Aufgabe derselben Unterrichtseinheit und erhalten Erledigt-Status und Kommentare. Eine geänderte Frist setzt ihre Erinnerungsstufen zurück. Zurückgezogene Hausaufgaben bleiben mit einem Hinweis auf den entfernten Quelleintrag sichtbar und werden nicht automatisch erledigt. Der Erstimport überspringt historische überfällige Einträge und löst keine Neu-Ereignisse aus; spätere neue Aufgaben senden `eltern_portal_schulmanager_new_homework`. Reguläre Aufgabenerinnerungen folgen den vorhandenen Erinnerungseinstellungen.

Jeder Klassenbuchabruf prüft die letzten 30 Tage, die kommenden 7 Tage und ältere Tage mit noch offenen Hausaufgaben erneut (ohne Sonntage): ungefähr 33 Seiten je Kind zuzüglich älterer offener Tage, im eigenen Intervall. Dadurch werden spätere Korrekturen erkannt. Rohdaten verfallen normalerweise nach 30 Tagen; Tage mit offenen Aufgaben und die Aufgaben selbst bleiben erhalten. Loginseiten, abweichende Seitendaten und Bereichsfehler erhalten gespeicherte Daten; bei einem Bereichsfehler wird der Hausaufgabensensor nicht verfügbar. Er zählt nicht abgehakte Aufgaben einschließlich überfälliger Aufgaben.

## Was passiert automatisch

| Schritt | Was die Integration tut |
|---|---|
| Abruf (alle 30 min) | Elternbriefe, Nachrichten der Fachlehrkräfte und der Klassenleitung, Schwarzes Brett, Umfragen, **Schulaufgaben und Tests**, **Stundenplan**, **Vertretungsplan** und **Krankmeldungen** aus allen Portalen lesen |
| Ablage | PDFs und Anhänge unter `Medien › eltern_portal_schulmanager › <Kind> › <Schuljahr>` speichern, z. B. `Anna/2026-27/2026-09-30 Elternbrief - Wandertag.pdf` |
| Auswertung | Text und PDF-Inhalt an den KI-Dienst von Home Assistant ([AI Task](https://www.home-assistant.io/integrations/ai_task/)) geben: Zusammenfassung, Dringlichkeit, Aufgaben (zahlen, unterschreiben, zurückgeben, mitbringen …), Fälligkeiten, Beträge, IBAN und Verwendungszweck, Termine. Ohne KI gibt es eine einfache Erkennung von Datum und Betrag. |
| Portal-Aufgaben | Offene Umfragen werden zu „Umfrage beantworten“, Briefe ohne Datei zu „Empfang im Portal bestätigen“. Beide haken sich von selbst ab, sobald das im Portal erledigt ist. |
| Push | Pro neuer Mitteilung eine Nachricht an die gewählten Handys, mit **Gelesen** und **Im Portal öffnen**; **Erledigt** wird angeboten, wenn genau eine offene Aufgabe dazugehört |
| Vertretungen | Neue Vertretungen, Ausfälle und Raumänderungen ab heute kommen als Push, z. B. „🔁 Vertretungsplan Anna – Morgen: 6. Std. E entfällt“. Beim allerersten Abruf gibt es keine Push. |
| Erinnerung (18:30) | Standardmäßig 3 Tage vorher, am Vortag und am Tag selbst, Überfälliges täglich. Buttons **Erledigt** und **Morgen erinnern**. |
| Tagesübersicht (06:45) | Nur wenn etwas ansteht: Ampel pro Kind, Fristen, Ungelesenes, heutige Termine, heutige Vertretungen und Schulaufgaben/Tests von morgen |
| Sprachansage | Bei dringenden neuen Mitteilungen und bei Fristen heute/morgen, nur im eingestellten Zeitfenster |

## Die Karten

Die Integration lädt fünf Karten automatisch und baut sie ins Dashboard „Schule“ ein. Eine separate Frontend-Installation ist nicht nötig. Seit 0.14.3 werden Karte und Icon über eigene statische Pfade der Integration ausgeliefert; die Dashboard-Ressource wird automatisch eingetragen. Die vier Inhaltskarten nehmen optional `child: <kind>` entgegen; ohne Angabe zeigen sie alle Kinder. Die Fußzeile zeigt den Abrufstatus der gesamten Integration.

### Fußzeile – `custom:eltern-portal-schulmanager-header`

<p align="left"><img src="docs/images/footer.png" width="640" alt="Kompakte Fußzeile mit letztem Abruf, Aktualisierung, Version und Einstellungen"></p>

Am Ende jeder erzeugten Dashboard-Ansicht stehen der aktuelle Datenstand, die Aktualisierungsfunktion, die installierte Version mit Release-Link und „⚙️ Einstellungen“. Der bisherige Kartentyp bleibt gültig. Option: `settings_path`.

### Gemeinsame Übersicht – `custom:eltern-portal-schulmanager-agenda`

<p align="left"><img src="docs/images/agenda.png" width="360" alt="Aufgaben, Termine und Mitteilungen in einer gemeinsamen Liste"></p>

Das Dashboard „Schule“ zeigt Aufgaben, Termine und Mitteilungen in einer kompakten Liste. **Stundenplan** steht als erster Reiter vor **Alle / Aufgaben / Termine / Mitteilungen** und schaltet direkt zu den Plänen um. Die Übersicht enthält alle Kinder; im Kinder-Reiter bleibt die Liste auf dieses Kind beschränkt. Große Begrüßungen und zusätzliche Beschreibungstexte entfallen.

- Die kleine Zählerzeile ist klickbar: **offene Aufgaben**, **Termine** (nächste 14 Tage) und **ungelesene Mitteilungen** öffnen den jeweiligen Filter.
- **Stundenplan** zeigt in der Familienübersicht die Pläne aller Kinder, im Kinder-Reiter nur den zugehörigen Plan. Die Filter bleiben zum Zurückwechseln sichtbar. Gewählte Woche und Tagesansicht bleiben beim Umschalten und bei Datenaktualisierungen erhalten. **Stundenplan** ist bei jedem Öffnen bzw. Neuladen die Startansicht. Ein während der Nutzung gewählter Listenfilter bleibt bei Datenaktualisierungen erhalten.
- Filter **Alle / Aufgaben / Termine / Mitteilungen** und die Ansichten **Aktuell / Ungelesene Mitteilungen / Erledigt / Ausgeblendete Termine** wählen den Inhalt. Überfällige Aufgaben und Aufgaben ohne Frist bleiben sichtbar; **Spätere Einträge** erweitert den Zeitraum über zwei Wochen hinaus. Mitteilungen bleiben bis zum Erledigen in der aktuellen Liste, auch wenn ihr Empfangsdatum zurückliegt.
- Aufgabenfristen erscheinen einmal als Aufgabe; ihre Kalenderkopie wird nicht als zweite Zeile angezeigt. Das Statussymbol erledigt eine Aufgabe oder öffnet sie wieder. Ein Klick auf den Text öffnet den bestehenden Detaildialog mit Kommentar, Frist, Quelle und PDF.
- Mitteilungen öffnen Text, Anhänge und Aufgaben und werden dabei als gelesen markiert. Im Dialog lassen sich Status und Lesestatus ändern. Erledigte Mitteilungen und Aufgaben bleiben unter **Erledigt** erreichbar.
- Termine klappen Details, Quelle und Kalenderlinks auf. **Termin ausblenden** verschiebt sie nach **Ausgeblendete Termine**; **Wieder anzeigen** holt sie zurück. Das verändert weder die Teilnahme noch den Kalender oder eine Aufgabenfrist.

Option: `child: anna` für ein einzelnes Kind, sonst alle Kinder. Keine zusätzliche Ressource nötig. Unveränderte, automatisch erzeugte Dashboards aktualisieren sich nach dem Neustart. Von Hand angepasste Dashboards bleiben geschützt: Dort die neue Karte selbst hinzufügen oder bewusst `eltern_portal_schulmanager.rebuild_dashboard` ausführen (ersetzt das Dashboard durch die Standardansicht). Die bisherigen Karten bleiben für eigene Dashboards verfügbar.

### Bisherige Aufgaben & Mitteilungen – `custom:eltern-portal-schulmanager-card`

Zeigt pro Kind die Reiter **Aufgaben**, **Mitteilungen** und **Erledigt**.

<p align="left"><img src="docs/images/task-dialog.png" width="320" alt="Aufgabe im Detail"> <img src="docs/images/item-dialog.png" width="320" alt="Mitteilung mit Status und Sprach-Reitern"></p>

- Jede Aufgabe trägt vor dem Titel das **Erscheinungsdatum der Mitteilung im Eltern-Portal** (`29.09. · Skilager anzahlen`; eigene Aufgaben: der Tag, an dem sie angelegt wurden) – ebenso in den Dialogen (mit Jahr), in der Tagesübersicht und in den To-do-Listen.
- Während KI-Zusammenfassungen übersetzt werden (z. B. nach dem Hinzufügen einer Sprache), zeigt die Karte oben „🌐 Zusammenfassungen werden übersetzt …: 34 von 90“.
- **Status-Icon einer Aufgabe antippen** ändert den Status direkt in der Liste: Kreis (offen) oder ⏳ (in Arbeit) setzt sie auf **erledigt**, der grüne Haken öffnet sie wieder. Erledigte Aufgaben sind nicht mehr durchgestrichen – Haken und Reiter **Erledigt** sagen das schon.
- **Text einer Aufgabe antippen** öffnet die Details: Status **Offen / In Arbeit / Erledigt**, Fälligkeit ändern, eigener **Kommentar**, Zahlungsdaten mit „kopieren“ für IBAN und Verwendungszweck, dazu die **Quelle** mit KI-Zusammenfassung, Originaltext, PDF und Link ins Eltern-Portal.
- **Mitteilung antippen** zeigt Text, PDF und die daraus entstandenen Aufgaben und markiert die Mitteilung als gelesen. Auch Mitteilungen haben den Status **Offen / In Arbeit / Erledigt**: Erledigte wandern in den Reiter **Erledigt** (und gelten als gelesen), Mitteilungen in Arbeit tragen ⏳.
- Unter dem Reiter **Mitteilungen**: **Alle als gelesen markieren** und **Alle als erledigt markieren** (mit Rückfrage; sie wandern nach **Erledigt**).
- Fristen haben im Aufgaben-Dialog **📅 In Kalender eintragen** und **Google Kalender** (siehe unten).
- Die **KI-Zusammenfassung** hat einen Reiter je Sprache, die in den Einstellungen gewählt ist (Deutsch, Englisch, Spanisch, Katalanisch).
- **Text kopieren:** Alles in den Dialogen lässt sich markieren; „📋 … kopieren“ kopiert die KI-Zusammenfassung oder den Text der Mitteilung bzw. PDF, „kopieren“ neben IBAN und Verwendungszweck nur diesen Wert.
- **PDFs:** „Drucken“ öffnet den Druckdialog des Browsers, „Vollbild“ zeigt das PDF bildschirmfüllend (am Handy ohne Vollbild-Unterstützung öffnet es sich in einem neuen Tab).
- „In Arbeit“ zählt weiter als offen: Die Aufgabe bleibt in Ampel und Erinnerungen und steht in der To-do-Liste mit ⏳.

### Termine & Fristen – `custom:eltern-portal-schulmanager-termine`

<p align="left"><img src="docs/images/termine.png" width="320" alt="Termine mit Kurzbeschreibung"></p>

- Alle Termine, Fristen und Änderungen aus dem Vertretungsplan nach Tagen sortiert, Überfälliges oben. Umschalten zwischen **Nächste 2 Wochen**, **Alle** und **🗃️ Archiv**.
- **Erledigtes archivieren:** Maus auf einen Eintrag (am Handy ist der Knopf immer sichtbar) und auf das **rote ×** („Ins Archiv verschieben“) klicken. Der Eintrag verschwindet aus der Liste und landet im **🗃️ Archiv** (rechts neben **Alle**, mit Anzahl). Dort holt **↩️** ihn zurück. Funktioniert auf der Übersicht und in jedem Kinder-Reiter; das Archiv liegt in Home Assistant und ist auf allen Geräten gleich. Archivieren blendet nur in der Karte aus – Fristen bleiben offene Aufgaben mit Erinnerung, der Kalender bleibt unverändert. Einträge, die es nicht mehr gibt, verschwinden automatisch aus dem Archiv.
- **Eintrag antippen bzw. anklicken** klappt ihn auf, erneutes Antippen klappt ihn zu – bei allen Arten gleich. Aufgeklappt stehen dort Kurzbeschreibung der KI, Ort und Quelle, bei Fristen und Terminen aus einem Brief **Aufgabe öffnen › / Mitteilung öffnen ›** und **📅 In Kalender eintragen**. Mit der Maus zeigt schon das Darüberfahren die Kurzbeschreibung.
- **📅 In Kalender eintragen** übernimmt genau diesen einen Eintrag in den eigenen Kalender – ihr entscheidet selbst, welche. Es öffnet eine `.ics`-Datei: iPhone/iPad (Safari) bietet „Zum Kalender hinzufügen“ an, Outlook und die meisten Kalender-Apps öffnen sie als Termin zum Speichern. **Google Kalender** öffnet ein vorausgefülltes Terminformular (praktisch auf Android, wo `.ics` nicht immer direkt importiert wird). Die `.ics`-Datei hat eine stabile `UID`; ob ein erneuter Import einen bestehenden Termin aktualisiert, hängt von der Kalender-App ab. Wiederholtes Speichern über den Google-Link kann Duplikate erzeugen. Die `.ics`-Datei enthält eine Erinnerung für ganztägige Einträge am Vortag um 18 Uhr, bei Terminen mit Uhrzeit eine Stunde vorher. Nur die `.ics`-Links sind signiert und 24 Stunden gültig. In der Home-Assistant-App öffnet sich der Link im Browser.
- Unten erklärt eine **einklappbare Legende** die Icons: 📝 Schulaufgabe, ✏️ Test / Kurzarbeit / Stegreifaufgabe, 🏫 Termin der Schule, 📅 Termin aus einer Mitteilung, ❌ Stunde entfällt, 🔁 Vertretung, 🚪 Raumänderung, 🤒 Krankmeldung und die Fristen nach Art (💶 Zahlung, ✍️ Unterschrift, ↩️ Rückmeldung, 🎒 Mitbringen, 📖 Lesen, ✅ Aufgabe). Bei mehreren Kindern hat jedes eine eigene Farbe.

### Stundenplan & Vertretungen – `custom:eltern-portal-schulmanager-stundenplan`

<p align="left"><img src="docs/images/stundenplan.png" width="320" alt="Stundenplan mit Vertretungen"></p>

<p align="left"><img src="docs/images/stundenplan-woche.png" width="560" alt="Wochenansicht mit Vertretungen und Leistungsnachweisen"></p>

<p align="left"><sub>Die Screenshots zeigen erfundene Demo-Daten (`docs/screenshots/demo.html`, [Anleitung zum Neuerzeugen](docs/screenshots/README.md)).</sub></p>

- Tagesansicht mit Uhrzeit und Raum, umschaltbar auf die **Woche**. Das Wochenraster zeigt Anfangs- und Endzeiten. Pausen erscheinen in beiden Ansichten als dezente grüne Zeilen mit Zeitraum und Minuten. Benachbarte Tage mit gleicher Pause teilen sich eine Zelle, auch bei einer Pause von Montag bis Donnerstag und früherem Unterrichtsende am Freitag. Termine in einer Pause behalten ihre eigene Tageszelle. Vormittags zeigt sie den heutigen Tag, nach Schulschluss und am Wochenende den nächsten Schultag. Mit `view: week` startet die Karte in der Wochenansicht; das Dashboard „Schule“ nutzt das für alle Stundenpläne.
- **Wochen blättern:** Mit ‹ / › eine Woche zurück oder vor und mit **Heute** zur Ausgangswoche. Die Kopfzeile zeigt Kalenderwoche und Datum von Montag bis Freitag; am Wochenende ist die folgende Woche die Ausgangswoche. Die Legende der Wochenansicht lässt sich auf- und zuklappen.
- Die Wochenansicht passt auch in schmale Karten (halbe Spalte, Handy), ohne dass man seitlich scrollen muss: Fächer werden dort abgekürzt („Mathe“, „Engl.“, „Reli/Eth“, „SA“ für Schulaufgabe).
- Fächer stehen **ausgeschrieben** da („Biologie“ statt „B“, „Mathematik (Intensivierung)“ statt „MInt“, „Sport“ statt „Sm/Sw“). Das Original-Kürzel erscheint, wenn man mit der Maus darauf zeigt.
- Änderungen aus dem Vertretungsplan sind farbig markiert: rot = entfällt, orange = Vertretung oder Raumänderung. Die Zahl an den Wochentagen zeigt, wie viele Änderungen anstehen.
- Klick oder Tipp auf eine Stunde in der Wochenansicht öffnet ihr Datum und markiert die gewählte Stunde. Die Tagesansicht zeigt verfügbare reguläre Lehrkräfte, Vertretungslehrkräfte, Räume, Status und Hinweise. Der beim Scrollen sichtbare Button **← Zur Wochenansicht** führt zur vorherigen Woche und Scrollposition zurück; der Tastaturfokus kehrt zur gewählten Stunde oder zum Termin zurück.
- In der Tagesansicht zeigt Antippen eines Schulaufgaben-/Test-Kastens oder einer Vertretung **📅 In Kalender eintragen** / **Google Kalender**.
- **Schulaufgaben und Tests** aus den Portal-Terminen sind hervorgehoben: 📝 / ✏️ an den Wochentagen, ein Kasten über den Stunden des Tages und eine Markierung am passenden Fach (lila = Schulaufgabe, blau = Test). Was in den nächsten zwei Wochen ansteht, steht über dem Stundenplan.

## Voraussetzungen

- Home Assistant **2025.8** oder neuer (eigenes Integrations-Icon ab 2026.3)
- Ein Eltern-Zugang zum Eltern-Portal (`https://<schule>.eltern-portal.org`)
- Optional: eine AI-Task-Entität (z. B. aus der Anthropic-, OpenAI-, Google- oder Ollama-Integration)

## Installation

### Über HACS / Marketplace (empfohlen)

1. Ab **Home Assistant 2026.11** **Einstellungen → Marketplace** öffnen; unter **2026.10 oder älter** **HACS** öffnen. Nach **Eltern Portal Manager Bavaria** suchen.
2. Die Integration installieren. Marketplace öffnet direkt die Einrichtung. Bei HACS auf älteren Home-Assistant-Versionen zuerst neu starten und die Integration dann unter **Einstellungen → Geräte & Dienste** hinzufügen. Updates benötigen weiterhin einen Neustart.

Die Integration ist im Standardkatalog enthalten; ein benutzerdefiniertes Repository ist nicht mehr nötig. Falls sie in HACS nicht erscheint, den Länderfilter prüfen: Dieses Repository ist für **Deutschland (DE)** gelistet.

Ab Home Assistant 2026.11 ersetzt Marketplace HACS und übernimmt vorhandene Installationen automatisch. HACS auf diesen Versionen nicht zusätzlich installieren. Siehe die [offizielle Marketplace-Ankündigung](https://www.home-assistant.io/blog/2026/11/04/release-202611/#welcome-to-the-marketplace).

[![In HACS öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=FabusMingAI&repository=ha-schulmanager&category=integration)

### Von Hand

Das Quellcode-Archiv des [neuesten Releases](https://github.com/FabusMingAI/ha-schulmanager/releases/latest) herunterladen und entpacken, dann den Ordner `custom_components/eltern_portal_schulmanager` nach `/config/custom_components/eltern_portal_schulmanager` kopieren (Samba, Add-on „File editor“ oder Studio Code Server) und Home Assistant neu starten.

## Releases und Updates

**v0.20.2** korrigiert die Zuordnung von Fachlehrer-Nachrichten bei mehreren Kindern (#69), ergänzt Wochentags-Datumshinweise für die KI ab dem Mitteilungsdatum und optionale Helfertermine (#68). Bereits gespeicherte Fehlzuordnungen werden nicht automatisch gelöscht. Nach dem Update Home Assistant neu starten; siehe [Release-Hinweise](CHANGELOG.md#0202--2026-12-15).

**v0.18.1** behebt lange Ladezeiten und Hänger beim Wechsel zwischen Kindern. Die Auswertung befristeter Unterrichtsänderungen verwendet unveränderte Originalmitteilungen erneut. Der auf acht Einträge begrenzte Speicher wird bei Änderungen an Quellen, Stundenplan, Klasse oder Datum automatisch neu berechnet. Erledigt-Status und Stundenpläne bleiben erhalten. Nach dem Update Home Assistant neu starten. [Technische Details und Prüfung](docs/DASHBOARD_PERFORMANCE.md).

**v0.20.0** ergänzt je Kind einen separaten Hausaufgaben-Kalender zum Blättern durch vergangene und kommende Klassenbuch-Hausaufgaben, einschließlich erledigter und zurückgezogener Aufgaben. Es wird kein Dashboard-Reiter und keine Karte automatisch hinzugefügt. Verwende die Kalenderansicht von Home Assistant oder füge selbst eine Kalenderkarte hinzu; ohne Klassenbuch-Hausaufgaben bleibt der Kalender leer. Das Stundenplan-Archiv aus v0.19.0 bleibt unverändert. Optionale Klassenbuch-Hausaufgaben lassen sich unter Integrationsoptionen → **Abruf** einschalten. Die gemeinsame Übersicht öffnet weiterhin standardmäßig im Reiter **Stundenplan**. Eigene Dashboards und bisherige Karten bleiben erhalten. Die veröffentlichte Version steht auf der Release-Seite; Versionshistorie und noch unveröffentlichte Änderungen stehen im Changelog. [Aktuelles Release](https://github.com/FabusMingAI/ha-schulmanager/releases/latest), [Changelog](CHANGELOG.md)

Seit v0.14.8 enthält die Integration die technische Bronze-/Silber-Selbsteinschätzung mit Verbindungsprüfung bei der Einrichtung, erneuter Anmeldung, Zugangsdatenänderung, Verfügbarkeitsanzeige, erneut zustellbaren Erinnerungen, datensparsamer Diagnose und verbindlicher Testabdeckung. Die Integration hat weiterhin die Einstufung Custom.

Updates über HACS oder Marketplace installieren und Home Assistant neu starten. Die Versionsanzeige in der Statusleiste von „Schule“ zeigt die tatsächlich laufende Integration; eine heruntergeladene Version wird erst nach dem Neustart aktiv.

**Schwarzes Brett:** Version 0.14.5 enthält die Korrektur für fehlende Texte und Anhänge ([#33](https://github.com/FabusMingAI/ha-schulmanager/pull/33)). Bisher leere Einträge werden beim nächsten regulären Abruf ergänzt und neu ausgewertet, ohne Gelesen-/Erledigt-Status zurückzusetzen oder erneut zu benachrichtigen. Weitere Änderungen stehen im [Changelog](CHANGELOG.md#0145--2026-11-05).

## Umbenannt: früher Schulmanager

Bestehende Installationen werden vollständig übernommen: Zugangsdaten, Einstellungen, Aufgaben, Mitteilungen mit Status und Kommentaren, das Archiv, KI-Zusammenfassungen, abgelegte Dateien, Entity-IDs und deren Verlauf.

**Das Brücken-Release 0.14.1 erledigt das automatisch.** Es ist eine einmalige Brücken-Version: Sie kommt noch einmal unter dem alten Namen *Schulmanager*, installiert *Eltern Portal Manager Bavaria* und übernimmt die Einrichtung von selbst. Eine Benachrichtigung bestätigt das – danach **Home Assistant noch einmal neu starten**. Fertig.

**Noch auf 0.13 oder älter?** Neuere Versionen (ab 0.14.2) enthalten die Brücke nicht mehr, deshalb zuerst 0.14.1 installieren: in HACS über *Eltern Portal Manager Bavaria* → ⋮ → **Erneut herunterladen** → Version **v0.14.1** → *Herunterladen*. Im Marketplace (Home Assistant ab 2026.11) die Repository-Seite öffnen → ⋮ → **Install another version** (andere Version installieren) → **v0.14.1**. Danach Home Assistant neu starten (wie oben zweimal). Danach das neueste Update wie gewohnt installieren. (Zeigt die Kopfzeile des Dashboards „Schule“ nach dem Update auf 0.14.2 oder neuer noch Version 0.13, liegt es daran.)

> **Zusätzlich [Schulmanager Online](https://github.com/MrIcemanLE/Schulmanager-homeassistant) im Einsatz?** Er nutzt denselben Ordner `custom_components/schulmanager`. Wer schon mit 0.14.0 von Hand übernommen *und* danach Schulmanager Online installiert hat, überspringt 0.14.1 und aktualisiert direkt auf 0.14.2 oder neuer – diese Versionen installieren wieder nach `custom_components/eltern_portal_schulmanager` und lassen den Ordner von Schulmanager Online in Ruhe.

Klappt die automatische Übernahme nicht, steht unter *Einstellungen → Reparaturen* **„Schulmanager konnte nicht zu Eltern Portal Manager Bavaria umziehen“**. Einmal neu starten; bleibt der Hinweis, von Hand übernehmen:

1. **Einstellungen → Geräte & Dienste → Integration hinzufügen → Eltern Portal Manager Bavaria** (oder [diesen Link](https://my.home-assistant.io/redirect/config_flow_start/?domain=eltern_portal_schulmanager) öffnen). Die Einrichtung findet die alte und bietet **Übernehmen** an – Passwörter müssen nicht neu eingegeben werden.
2. **Home Assistant noch einmal neu starten.** Eine Benachrichtigung bestätigt die Übernahme.

[![Integration hinzufügen](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=eltern_portal_schulmanager)

Was sich ändert:

| Bis 0.13 | Ab 0.14 |
|---|---|
| Integration *Schulmanager*, Domain `schulmanager` | *Eltern Portal Manager Bavaria*, Domain `eltern_portal_schulmanager` |
| Aktionen `schulmanager.refresh`, `schulmanager.mark_read`, … | `eltern_portal_schulmanager.refresh`, `eltern_portal_schulmanager.mark_read`, … |
| Events `schulmanager_new_item`, `schulmanager_task_reminder`, `schulmanager_substitution` | `eltern_portal_schulmanager_new_item`, `eltern_portal_schulmanager_task_reminder`, `eltern_portal_schulmanager_substitution` |
| Karten `custom:schulmanager-card`, `-termine`, `-stundenplan`, `-header` | `custom:eltern-portal-schulmanager-card`, `-termine`, `-stundenplan`, `-header` |
| Dateien unter `Medien › schulmanager › …` | `Medien › eltern_portal_schulmanager › …` |

Das passiert bei der Übernahme automatisch:

- **Dashboards** – das Dashboard „Schule“ und eigene Dashboards werden auf die neuen Kartentypen umgestellt, Knöpfe mit `schulmanager.*`-Aktionen ebenfalls.
- **Entity-IDs bleiben gleich** (`sensor.schule_<kind>_…`, `todo.schule_<kind>_aufgaben`, `calendar.schule_<kind>_kalender`, `sensor.schulmanager_letzter_abruf`) – Verlauf, Räume und bestehende Karten funktionieren weiter.
- **Abgelegte Dateien** wandern in den neuen Medienordner.
- **Buttons in Push-Nachrichten** von vor dem Update (*Gelesen*, *Erledigt*, *Morgen erinnern*) funktionieren weiter.
- Die alte Dashboard-Ressource, `/config/www/schulmanager` und der alte Ordner `custom_components/schulmanager` werden entfernt – der Ordner nur, wenn er zu diesem Projekt gehört, nie der von Schulmanager Online.

### Reparatur-Hinweis für Automationen und Skripte

Automationen und Skripte werden nie automatisch geändert. Rufen welche noch eine Aktion `schulmanager.…` auf oder reagieren auf ein Event `schulmanager_…`, zeigt Home Assistant unter **Einstellungen → Reparaturen** den Hinweis **„Automationen nutzen noch die alten Schulmanager-Namen“** mit dem Namen jeder betroffenen Automation bzw. jedes Skripts. Einfach auf die neuen Namen aus der Tabelle oben umstellen – der Hinweis verschwindet von selbst, sobald kein alter Name mehr vorkommt (geprüft bei jedem Start und nach jedem Neuladen von Automationen oder Skripten). Ist zusätzlich Schulmanager Online installiert, könnte `schulmanager.refresh` zu ihm gehören und wird deshalb nicht gemeldet.

Nicht übernommen: PDF- und Kalender-Links in Push-Nachrichten von vor dem Update öffnen sich nicht mehr – die Mitteilung dann im Dashboard öffnen.

## Einrichtung


1. **Einstellungen → Geräte & Dienste → Integration hinzufügen → „Eltern Portal Manager Bavaria“**
2. Schulkennung eingeben (der Teil vor `.eltern-portal.org`) oder einfach den Link aus einer Benachrichtigungs-Mail des Portals einfügen, dazu E-Mail und Passwort. Weitere Schulen direkt im selben Dialog hinzufügen.
3. **Integration → Konfigurieren → Einstellungen** – in einklappbaren Abschnitten: *KI & Sprachen*, *Benachrichtigungen & Erinnerungen* und *Termine & Klassen* stehen offen, *Sprachansagen*, *Abruf & Ablage* und *Dashboard* sind zugeklappt. Jedes Feld hat einen kurzen Erklärtext.
   - **KI-Dienst**: eure AI-Task-Entität. Ohne KI greift nur die einfache Regel-Erkennung.
   - **Push an**: z. B. `mobile_app_<handy_1>` und `mobile_app_<handy_2>`
   - **Sprachansagen auf**: Assist-Satelliten (Ansage direkt) oder Lautsprecher (dafür zusätzlich einen TTS-Dienst wählen)
   - **Termine aus dem Portal anzeigen**: Standard sind nur Schulaufgaben und Tests (Test / Kurzarbeit / kl. Leistungsnachweis / Stegreifaufgabe). „Termine der Schule“ (Ferien, Sekretariat, Veranstaltungen …) lassen sich dazuschalten. Gibt das Portal eine Uhrzeit an (z. B. „14:00 - 16:00“), steht der Termin mit dieser Uhrzeit im Kalender, sonst ganztägig.
   - **Nur Termine der eigenen Klasse** (Standard: an): blendet Einträge aus, die ausdrücklich nur andere Klassen oder Jahrgangsstufen nennen, z. B. „Schullandheim 5b+5c“ oder „Grundwissenstest Jgst. 10“. Termine ohne Klassenangabe bleiben sichtbar.
   - **Lehrkräfte im Stunden- und Vertretungsplan**: Standard *Kürzel und Name*, z. B. „Mü (Maria Müller)“; alternativ *Nur Name* oder *Nur Kürzel*.
   - **Sprachen der KI-Zusammenfassung**: Häkchen bei Deutsch, Englisch, Spanisch und/oder Katalanisch (bis zu 4, Standard Deutsch und Englisch). Jede Sprache wird ein eigener Reiter in der Zusammenfassung; die erste gewählte Sprache in der festen Reihenfolge Deutsch → Englisch → Spanisch → Katalanisch gilt für die Push-Zusammenfassung. Fehlt bei schon ausgewerteten Mitteilungen eine Sprache (auch nach dem Hinzufügen einer Sprache), übersetzt die KI im Hintergrund nur die Zusammenfassung – Aufgaben, Termine und Status bleiben unverändert. Ab 5 Übersetzungen kommt eine Benachrichtigung in Home Assistant beim Start (mit geschätzter Dauer) und am Ende; eine fehlgeschlagene Übersetzung wird nach 6 Stunden erneut versucht, höchstens dreimal.
4. **Dashboard**: Die Integration legt das Dashboard **„Schule“** in der Seitenleiste selbst an – mit den Reitern **Übersicht** (gemeinsame Liste aller Kinder und umschaltbarer Stundenplan-Reiter, mit einer kompakten Fußzeile in jeder Ansicht für letzten Abruf, Version und Link „⚙️ Einstellungen“) und **einem Reiter pro Kind** (gemeinsame Liste und Stundenplan-Reiter dieses Kindes), ideal fürs Handy. Unter **Konfigurieren → Einstellungen → Dashboard „Schule“** lässt sich auf *Eine Seite* oder *Nicht verwalten* umstellen. Von Hand geänderte Dashboards bleiben unangetastet (neu erzeugen mit der Aktion `eltern_portal_schulmanager.rebuild_dashboard`). Die YAML-Datei unter [`dashboard/`](dashboard/eltern_portal_schulmanager_dashboard.yaml) ist nur noch ein Beispiel für eigene Dashboards.

Beim ersten Abruf werden die Mitteilungen der letzten 120 Tage übernommen. Mitteilungen der letzten 21 Tage, noch unbestätigte Briefe und Umfragen mit noch nicht abgelaufenem Enddatum werden ausgewertet und als ungelesen markiert, ältere Mitteilungen werden als gelesen ohne automatische Auswertung gespeichert. Es gibt einmalig einen kurzen Einrichtungs-Push statt einer Flut.

### Optionaler WebUntis-Kalender

Nutzt die Schule WebUntis, zuerst die separate
[WebUntis-Integration](https://github.com/JonasJoKuJonas/homeassistant-WebUntis)
installieren und einrichten. Dort **Kalender-Beschreibung: JSON** sowie
**ausfallende Stunden anzeigen** einschalten. Die Option **Raumwechsel** steuert
dort nur das Präfix des Kalendertitels; zum Lesen von Raumwechseln aus JSON ist
sie nicht erforderlich. Anschließend hier unter
**Konfigurieren → WebUntis-Kalender (optional)** das Kind und seinen Kalender
auswählen. Für weitere Kinder wiederholen. Ein leeres Kalenderfeld entfernt die
Zuordnung. Ohne Auswahl ist WebUntis nicht erforderlich und wird nicht abgefragt.
Änderungen der nächsten 14 Tage werden mit dem Vertretungsplan des Eltern-Portals
zusammengeführt. Bei Fehlern bleiben die letzten Daten erhalten; der Fehler
erscheint im Diagnose-Sensor. Normale Stunden werden nicht als eigener
WebUntis-Stundenplan importiert.

Lehrerdaten hängen von Kontorechten, Backend und WebUntis-Version ab. Fehlen die
Lehrerfelder oder sind sie über `exclude_data` ausgeschlossen, können keine
Lehrerwechsel erkannt werden; Ausfälle und Raumwechsel funktionieren weiter.
Ein Kalender, der bisher kein Feld `teachers` geliefert hat, erscheint in der
Diagnose. Upstream besitzt einen Fallback für Lehrerdaten; die JSON-Ausgabe kann
bei `no right for getTeachers()` aber `teachers` dauerhaft zu `exclude_data`
hinzufügen. Bei fehlenden Lehrerdaten diese Optionen prüfen, insbesondere bei
Eltern-/Schülerkonten. Das fehlende Recht allein bedeutet nicht, dass der aktuelle
Fallback scheitert.
Siehe [Kompatibilitätsprüfung und offene Entscheidungen](docs/WEBUNTIS_COMPATIBILITY.md).

**Community-Test:** Der Maintainer hat am 28. November 2026 einen erfolgreichen Praxistest bestätigt; [Issue #17](https://github.com/FabusMingAI/ha-schulmanager/issues/17) ist geschlossen. Die Anbindung ist zusätzlich automatisiert getestet. Verlegte/zusätzliche Stunden mit `irregular` ohne ursprüngliche Lehrer-/Raumdaten werden nicht importiert; bei einer Verlegung erscheint gegebenenfalls nur der Ausfall. Bitte mit WebUntis vergleichen und neue Probleme als [neues Issue](https://github.com/FabusMingAI/ha-schulmanager/issues/new/choose) mit HA-/WebUntis-Version und anonymisierten Beispielen melden, ohne Zugangsdaten oder Kinder-/Lehrernamen. Der Vertretungssensor bleibt verfügbar, solange eine der beiden Quellen erfolgreich antwortet; gespeicherte Einträge der ausgefallenen Quelle können weiterhin angezeigt werden.


## Was in Home Assistant entsteht (pro Kind)

- `sensor.schule_<kind>_status`: Ampel `rot` / `gelb` / `gruen`. In den Attributen stehen alle offenen Aufgaben und die letzten 25 Mitteilungen mit Zusammenfassung, PDF-Link und Portal-Link.
  - **rot**: etwas ist überfällig, heute oder morgen fällig, oder eine dringende Mitteilung ist ungelesen
  - **gelb**: etwas ist offen oder ungelesen
  - **grün**: alles erledigt
- `todo.schule_<kind>_aufgaben`: Aufgabenliste. Abhaken, Datum ändern und eigene Aufgaben ergänzen geht ganz normal, auch per Sprachassistent.
- `calendar.schule_<kind>_kalender`: Fristen, Termine aus den Briefen, Schulaufgaben und Tests aus dem Portal (Termine der Schule, wenn eingeschaltet; mit Uhrzeit, wenn das Portal eine angibt), Vertretungen und Ausfälle (mit Uhrzeit laut Stundenplan) sowie Krankmeldungen
- `sensor.schule_<kind>_offene_zahlungen` (€), `…_nachste_frist`, `…_uberfallig`, `…_offene_aufgaben`, `…_ungelesene_mitteilungen`
- `sensor.schule_<kind>_stundenplan`: Zahl der Stunden heute; Tages-, Folgetags- und Wochenplan als Attribute
- `sensor.schule_<kind>_vertretungen`: Zahl der Änderungen ab heute; Attribute `heute`, `morgen` und alle Einträge (Stunde, Fach, Vertretung, Raum, Info, Art: `entfall`/`vertretung`/`raum`, dazu `lehrkraft_name` und `vertretung_name`, wenn das Kürzel bekannt ist). Neue Einträge kommen als Push, heutige stehen in der Tagesübersicht, alle im Kalender.
- `sensor.schule_<kind>_krankmeldungen`: Krankheitstage (Schultage) im laufenden Schuljahr; Liste der Krankmeldungen (von, bis, Tage, Kommentar) und die letzte als Attribute
- `calendar.schule_<kind>_hausaufgaben`: alle Hausaufgaben aus dem Klassenbuch zum Blättern, vergangene und kommende: jeder Eintrag der gespeicherten Klassenbuch-Tage (30 Tage zurück, 7 voraus, dazu Tage mit offenen Hausaufgaben) und ältere importierte Hausaufgaben-Aufgaben, am Fälligkeitstag (ohne Datum: nächster Schultag). Erledigte mit ✅, zurückgezogene mit „(nicht mehr eingetragen)“; in der Beschreibung Text, Lehrkraft, Tag der Eintragung und Link zur Klassenbuch-Seite. Setzt „Hausaufgaben aus dem Klassenbuch lesen“ in den Optionen voraus.
- `sensor.schule_<kind>_hausaufgaben`: Hausaufgaben aus dem Klassenbuch: Zahl der offenen; Liste (Fach, Lehrkraft, Aufgabe, aufgegeben, fällig, Vertretung) und die für morgen als Attribute. Auch im Kalender am Fälligkeitstag.
- `sensor.eltern_portal_manager_bavaria_letzter_abruf` (bei Übernahme aus 0.13: `sensor.schulmanager_letzter_abruf`): Diagnose, mit Fehlern und Anzahl noch ausstehender Auswertungen (`auswertung_ausstehend`) und Übersetzungen (`uebersetzung_ausstehend`)

Entity-IDs richten sich nach der Sprache von Home Assistant; die Beispiele zeigen deutsche IDs.

## Aktionen (für Automationen, Skripte, Assist)

| Aktion | Zweck |
|---|---|
| `eltern_portal_schulmanager.refresh` | Portale sofort abrufen |
| `eltern_portal_schulmanager.mark_read` | `child: anna` oder `item_id: …`, ohne Angabe: alle Mitteilungen; optional `read: false` setzt sie auf ungelesen |
| `eltern_portal_schulmanager.complete_task` | `task_id`, optional `done` (Standard `true`); Aufgabe erledigen oder wieder öffnen |
| `eltern_portal_schulmanager.update_task` | `task_id` und `status`, `comment`, `due`, `title` oder `details` |
| `eltern_portal_schulmanager.update_item` | `status` (`offen`, `in_arbeit`, `erledigt`) einer Mitteilung (`item_id`); ohne `item_id` für alle Mitteilungen von `child` (bzw. aller Kinder), liefert `changed` |
| `eltern_portal_schulmanager.add_task` | `child`, `title`, optional `due`, `amount`, `details`, `type` |
| `eltern_portal_schulmanager.reanalyze` | `item_id`; Mitteilung mit dem eingestellten KI-Dienst oder Regeln neu auswerten |
| `eltern_portal_schulmanager.rescan_schedule` | Verfügbares Archiv erneut abrufen und die Terminprüfung einschließlich fehlgeschlagener Auswertungen wiederholen |
| `eltern_portal_schulmanager.timetable_entry` | `child`, `event_id`, `action` (`hide`, `restore`, `confirm`); zusätzlichen Stundenplaneintrag verwalten |
| `eltern_portal_schulmanager.timetable_options` | `child`, `messages`, `holidays`; Mitteilungstermine und bayerische Ferien ein- oder ausblenden |
| `eltern_portal_schulmanager.archive_event` / `eltern_portal_schulmanager.unarchive_event` | `child` und `event_id` (uid eines Eintrags in „Termine & Fristen“): ins Archiv schieben bzw. zurückholen |
| `eltern_portal_schulmanager.send_digest` / `eltern_portal_schulmanager.send_reminders` | Übersicht oder Erinnerungen sofort schicken |
| `eltern_portal_schulmanager.rebuild_dashboard` | Dashboard „Schule“ neu erzeugen |
| `eltern_portal_schulmanager.get_overview` | liefert alles als Antwort, z. B. für ein Assist-Skript „Was ist für die Schule zu tun?“ |

Events für eigene Automationen: `eltern_portal_schulmanager_new_item` (mit `child`, `item_uid`, `title`, `summary`, `urgency`, `tasks`), `eltern_portal_schulmanager_task_reminder`, `eltern_portal_schulmanager_substitution` (neue Vertretungen, mit `child` und `entries`) und `eltern_portal_schulmanager_new_homework` (neue Hausaufgabe im Klassenbuch, mit `child`, `uid`, `subject`, `teacher`, `text`, `given`, `due`). Damit lässt sich z. B. bei einer dringenden Mitteilung das Flurlicht kurz orange blinken lassen.

### Benachrichtigungen öffnen

Ein Tipp auf eine neue Mitteilungs-Notification öffnet den Detaildialog im
Dashboard **Schule**, einschließlich Text, Zusammenfassungen, Aufgaben und
Anhangslinks. Erinnerungen öffnen die betreffende Aufgabe, Vertretungsmeldungen
den Reiter des Kindes und Tagesübersichten die Übersicht. iOS und Android
bekommen einen relativen Home-Assistant-Link und verwenden den in der App
konfigurierten Server. **Im Portal öffnen** führt weiterhin ins externe Eltern-Portal.

Die Links verwenden das erzeugte Dashboard (`dashboard-schule`) und unterstützen
Reiter und Einzelseite. Bei deaktivierter Dashboard-Verwaltung, geänderter URL,
geänderten Ansichtspfaden oder entfernter Aufgaben-/Mitteilungskarte bzw. gemeinsamer Übersicht können sie
ihr Ziel nicht mehr erreichen. Bereits versendete Notifications behalten ihre
alten Links; die Verbesserung gilt für neue Notifications nach Update und
Neustart von Home Assistant. Für gelöschte Einträge erscheint ein Hinweis.

### Portal-Ausfälle und gespeicherte Daten

Mitteilungen, Aufgaben, Termine, Stundenpläne und Anhangs-Metadaten werden im
lokalen Integrationsspeicher von Home Assistant persistiert; heruntergeladene
PDFs bleiben im Medienordner. Ein Portal-Ausfall löscht diese Daten nicht. Seit
v0.14.11 laden bereits eingerichtete Schulen mit gespeicherten Kindern auch nach
einem Neustart/Neuladen, wenn das Portal Verbindungs- oder Zertifikatsprobleme hat.

Das Dashboard zeigt die vorhandenen Inhalte mit einem deutlichen Hinweis auf
**gespeicherte, möglicherweise veraltete Daten** und der letzten vollständig
erfolgreichen Aktualisierung je Schule. Bei älteren Speicherständen ohne diesen
Zeitstempel ist das Alter als unbekannt gekennzeichnet. **Abrufversuch** in der
Statusleiste bezeichnet den letzten Versuch, auch bei Fehlern, nicht das Datenalter.
Portalbezogene Stundenplan-, Vertretungs- und Krankmeldungs-Sensoren bleiben bis
zur Erholung der Quelle nicht verfügbar; lokale Aufgaben und der Kalender bleiben nutzbar.

Die Integration versucht den Abruf im normalen Intervall erneut. Neue Schulen
ohne passenden initialisierten Speicherstand benötigen weiterhin eine erfolgreiche
Erstabfrage. Die Zertifikatsprüfung bleibt aktiv. Bei einem Ausfall die Integration
nicht löschen und neu anlegen, da dabei lokale Daten verloren gehen können.
Bereits abgelegte Dateien sind lokal erreichbar; Links ins externe Portal können
währenddessen ausfallen.

## Gut zu wissen

- **Empfangsbestätigung:** Das Eltern-Portal zählt das Herunterladen eines Elternbriefs als „Empfang bestätigt“. Mit aktivierter automatischer Ablage bestätigt die Integration deshalb neue Briefe, sobald sie die PDF holt. Wer das nicht will, schaltet „Anhänge/PDFs automatisch ablegen“ aus. Dann entsteht je Brief die Aufgabe „Empfang im Portal bestätigen“.
- **Datenschutz:** Schuldaten und heruntergeladene Dateien werden lokal in Home Assistant gespeichert. Ist ein KI-Dienst gewählt, gehen Text und PDF-Inhalt der Mitteilung zur Auswertung an dessen Anbieter. PDF-Links im Dashboard sind signiert (30 Tage gültig) und ohne Anmeldung bzw. Signatur nicht abrufbar. Kalender-Links (`.ics`) sind 24 Stunden gültig. Eine `.ics`-Datei enthält den Eintrag so, wie ihn die Karte zeigt (Namen der Lehrkräfte wie unter *Termine & Klassen* eingestellt), und wird beim Öffnen an euren Browser bzw. eure Kalender-App übergeben. Beim Öffnen von **Google Kalender** gehen Titel, Zeiten, Beschreibung und Ort des Termins an Google.
- **Inoffiziell:** Das Portal hat keine offizielle Schnittstelle. Der Zugriff läuft über die Bibliothek [pyelternportal](https://github.com/michull/pyelternportal), die das HTML ausliest. Ändert der Anbieter das Layout, kann ein Bereich vorübergehend ausfallen. Der Fehler steht dann in `sensor.eltern_portal_manager_bavaria_letzter_abruf`, die übrigen Bereiche laufen weiter.
- **Aufbau des Vertretungsplans:** Je nach Schule zeigt das Eltern-Portal den Vertretungsplan mit 6 Spalten (mit *Fach*, ein ersetztes Fach durchgestrichen) oder mit 5 Spalten ohne Fach. Beides wird gelesen; ohne Fach-Spalte kommt das Fach aus dem Stundenplan, wenn es eindeutig ist.
- **Stundenplan, Vertretungsplan und Krankmeldungen** gibt es nur, wenn die Schule sie im Eltern-Portal freigeschaltet hat. Fehlt eine dieser Seiten oder trennt das Portal dort die Verbindung, wird nur dieser Bereich übersprungen (Hinweis in `sensor.eltern_portal_manager_bavaria_letzter_abruf`), alles andere wird weiter abgerufen. Liefert das Portal kurzzeitig eine leere Seite, bleiben die zuletzt gelesenen Daten stehen.
- **Namen der Lehrkräfte:** Das Eltern-Portal führt unter *Service → Schulinformationen* die „Stundenplankürzel der Lehrkräfte“. Die Integration liest diese Liste je Schule einmal am Tag und zeigt die Namen neben den Kürzeln in Stundenplan, Vertretungsplan, Kalender, Hover-Texten und Push-Nachrichten – wie unter *Termine & Klassen* eingestellt. Jede Schule hat ihre eigene Liste; unbekannte Kürzel bleiben stehen. Die separat abgerufene Liste aus Kürzeln und Namen wird nicht an den KI-Dienst geschickt. Absendernamen und Namen im Mitteilungstext können weiterhin in die Auswertung eingehen.
- **Geänderte Mitteilungen:** Ändert eine Lehrkraft eine Mitteilung im Portal, wird sie neu ausgewertet und als ungelesen angezeigt. Reine Unterschiede in Leerzeichen oder Zeilenumbrüchen zählen nicht, und sehen die meisten bekannten Mitteilungen auf einmal anders aus (z. B. nach einem Update von Portal oder Integration), werden sie still aktualisiert, statt alle wieder ungelesen zu werden.
- **Mehrere Kinder in einem Elternkonto:** Ausgegraute Fachlehrer-Nachrichten gehören zu einem anderen Kind und werden bereits vor dem Detailabruf übersprungen. Früher falsch zugeordnete Mitteilungen, Aufgaben und Termine bleiben gespeichert; ein Update bereinigt sie nicht automatisch. Betroffene Einträge bitte manuell prüfen. Vollständiges Entfernen und Neueinrichten, wie in [#69](https://github.com/FabusMingAI/ha-schulmanager/issues/69) beschrieben, setzt den gespeicherten Zustand der Integration zurück; wer diesen Weg wählt, sollte vorher sichern.
- **Verbindung:** Jeder Abruf nutzt je Schule eine eigene, frische Verbindung. Trennt das Portal sie („Server disconnected“), versucht die Integration es nach ein paar Sekunden noch einmal, bevor sie die zuletzt gelesenen Daten behält.
- **Krankmeldungen** werden nur gelesen, nie abgeschickt – krankmelden wie gewohnt im Portal.
- **Klassenbuch:** optionaler Hausaufgabenimport mit eigenem Intervall; siehe [Hausaufgaben](#hausaufgaben-aus-dem-klassenbuch-v0180).
- **Nachrichten der Klassenleitung** („Kommunikation Eltern/Klassenleitung“) werden zusätzlich zu den Fachlehrer-Nachrichten gelesen. Das Portal zeigt sie als Liste ohne IDs und Detailseiten; jeder Eintrag wird daher über den Zeitstempel (einschließlich Sekunden, sofern vorhanden) und Betreff erkannt und mit dem Absender „Klassenleitung“ gespeichert. Ist die Seite bei einer Schule nicht freigeschaltet, wird sie still übersprungen. Telefon- und E-Mail-Links in Nachrichten bleiben im Text und werden nie als Anhang heruntergeladen.
- Wer zusätzlich die HACS-Integration `elternportal` nutzt, sollte auf dieselbe `pyelternportal`-Version achten (hier 0.0.27).
- Dieses Projekt steht in keiner Verbindung zum Eltern-Portal oder dessen Betreiber.

## Entwicklung

[CONTRIBUTING.md](CONTRIBUTING.md) beschreibt den Repository-Aufbau, Python- und
Coverage-Prüfungen, Browsertests, Screenshots und Veröffentlichungen (Englisch).
Die [Qualitätsbewertung](docs/QUALITY_SCALE.md) dokumentiert umgesetzte Kriterien
und offene Meilensteine. Die Brücke v0.14.1 ist historisch; ihre
Migrations-Testdaten werden weiterhin geprüft.

Issues und Pull-Requests sind willkommen.

## Lizenz

[MIT](LICENSE)
