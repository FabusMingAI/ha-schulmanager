# Schulwoche für iPhone

[English below](#iphone-weekly-timetable) · [Schulwoche.js](Schulwoche.js)

## Einrichtung

1. Installiere Eltern Portal Manager Bavaria ab **0.22.0** in Home Assistant. Starte Home Assistant neu. Prüfe den Stundenplan im Dashboard. Die bisherige externe Ressource schulwoche-link.js wird nicht mehr gebraucht. Entferne sie vor dem Test, falls du den Prototyp eingerichtet hast.
2. Installiere Scriptable und die Home-Assistant-App auf dem iPhone. Kopiere Schulwoche.js nach iCloud Drive → Scriptable oder füge den vollständigen Quelltext in ein neues Scriptable-Skript ein. HACS aktualisiert nur die Integration. Aktualisiere das Skript bei Bedarf separat.
3. Starte das Skript und wähle **Demo** für eine Vorschau mit fiktiven Daten. Für den Live-Betrieb wähle **Verbinden / neu einlesen**. Gib die HTTPS-Adresse deines eigenen Servers ohne Pfad und ein langlebiges Zugriffstoken aus deinem Home-Assistant-Profil ein. Bei mehreren Servern ergänze den Namen aus der Companion-App. Die ausgewählte Instanz muss zum Token passen.
4. Überprüfe die gefundenen Kinder. Damit ein Kind erscheint, müssen Stundenplan, Vertretungen und Schulkalender als Entitäten aktiv und für das verwendete Konto lesbar sein. Unter **Kinder und Vorschau** findest du die genauen Parameter. Unter **Farbe und Dashboard** kannst du je Kind die Akzentfarbe und den relativen Dashboard-Pfad anpassen. Eigene Dashboards benötigen die Agenda- oder Stundenplankarte.
5. Lege ein großes Scriptable-Widget auf dem Home-Bildschirm an. Wähle unter **Widget bearbeiten** das Skript und trage im Parameterfeld den angezeigten Wert ein. Für vier Wochen ziehst du vier gleich große Widgets desselben Kindes aufeinander. Sortiere sie wie unten und deaktiviere intelligente Reihenfolge und Widget-Vorschläge. Wische im Stapel vertikal und tippe für den Sprung ins Schul-Dashboard. Für weitere Kinder kannst du eigene Stapel anlegen.

| Beispiel für den Schlüssel alex | Woche | Week |
|---|---|---|
| alex:-1 | Vorwoche | Previous |
| alex:0 | Laufende Kalenderwoche | Current |
| alex:1 | Nächste Woche | Next |
| alex:2 | Übernächste Woche | In two weeks |

## Hinweise

- Rot steht für Schulaufgabe, Orange für Test, Gelb für Ex. Violett markiert Vertretung, Türkis einen Raumwechsel. Entfallene Stunden sind durchgestrichen. Der Strich unter dem Datum weist auch dann auf eine Prüfung hin, wenn sich keine Stunde zuordnen lässt.
- Die Anzeige nutzt den regulären Plan für Montag bis Freitag und die verfügbaren Änderungen. Die Vorwoche ist kein vollständiges Archiv. Ohne Endzeit oder Stundennummer kann der Schulschluss abweichen. Nicht angemeldete und ausgeblendete Kurse entfallen. Prüfungen werden über Kategorien und deutsche Titel erkannt. Einträge ohne Zeit werden dem passenden Fach zugeordnet, gegebenenfalls der ganzen Doppelstunde. Prüfe wichtige Termine im Portal.
- iOS entscheidet über den Aktualisierungszeitpunkt und die sichtbare Position im Stapel. Das Skript fordert nach 20 Minuten eine Aktualisierung an. Der Schlüsselbund enthält Zugang, Profile und eine reduzierte Kopie je Kind. Bei Verbindungsfehlern kann das Widget eine markierte Kopie desselben Tages anzeigen. iOS kann eine ältere Anzeige behalten.
- Das Token hat die Rechte des verwendeten Kontos. Nutze möglichst ein separates Konto mit eingeschränkten Rechten. Gib das Token nur im geschützten Eingabefeld ein. Installiere nur vertrauenswürdige Scriptable-Skripte. Mit **Zugang entfernen** löschst du die lokalen Einträge. Widerrufe zusätzlich das Token in Home Assistant. Auf dem Home-Bildschirm sind Stundenpläne sichtbar.

## iPhone weekly timetable

The Scriptable interface uses German labels. The demo works without a server.

1. Install Eltern Portal Manager Bavaria **0.22.0 or later**, restart Home Assistant and check the dashboard. Remove the prototype schulwoche-link.js resource if present. Install Scriptable and Home Assistant Companion on iPhone.
2. Copy [Schulwoche.js](Schulwoche.js) into iCloud Drive → Scriptable or paste the entire script into Scriptable. Update this script separately from HACS. Select **Demo** to preview fictional data.
3. Choose **Verbinden / neu einlesen**. Enter your own HTTPS server origin without a path and a long-lived token from your Home Assistant profile. Optionally enter the matching Companion server name. Only children with readable timetable, substitution and school calendar entities appear.
4. Choose **Kinder und Vorschau** to see each child's exact parameters. **Farbe und Dashboard** changes the accent and relative dashboard path. Custom dashboards need the agenda or timetable card.
5. Add a large Scriptable widget, select the script and enter a parameter from the table above, replacing alex with the displayed key. Stack four large widgets per child in that order. Disable Smart Rotate and widget suggestions. Swipe vertically to switch weeks. Tap to open the corresponding child and week.

Red, orange and yellow mark exams, tests and short quizzes. Purple indicates a substitute and teal a room change. Crossed-out lessons are cancelled. Exams without an exact match are marked under the weekday. The grid uses Monday through Friday, the regular timetable and available changes. Historical data, estimated end times and German title recognition can be incomplete. Confirm important dates in the portal.

The token carries the account's permissions. Prefer a dedicated restricted user. Enter the token only in the secure field and install only trusted scripts. Scriptable stores credentials, profiles and a limited snapshot in Keychain. The widget requests a refresh after 20 minutes. iOS controls actual timing and may retain old content. Same-day fallback data is marked offline. Use **Zugang entfernen** and revoke the token in Home Assistant to disconnect.
