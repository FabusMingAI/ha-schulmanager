"""Einrichtung von „Eltern Portal Manager Bavaria“ in der Home-Assistant-Oberfläche."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector
from homeassistant.helpers import entity_registry as er

from .migration import CONF_MIGRATED_FROM, legacy_entries
from .const import (
    NAME,
    CONF_AI_ENTITY,
    CONF_ANALYZE_DAYS,
    CONF_AUTO_DOWNLOAD,
    CONF_APPOINTMENT_KINDS,
    CONF_OWN_CLASS_ONLY,
    CONF_TEACHER_NAMES,
    CONF_WEBUNTIS_CALENDARS,
    TEACHER_NAMES_MODES,
    CONF_SUMMARY_LANGUAGES,
    CONF_DASHBOARD,
    CONF_DIGEST_ENABLED,
    CONF_DIGEST_TIME,
    CONF_LOOKBACK_DAYS,
    CONF_NOTIFY,
    CONF_PORTALS,
    CONF_REMINDER_DAYS,
    CONF_REMINDER_TIME,
    CONF_HOMEWORK_ENABLED,
    CONF_HOMEWORK_INTERVAL,
    DEFAULT_HOMEWORK_INTERVAL,
    CONF_SCAN_INTERVAL,
    CONF_SCHOOL,
    CONF_SCHOOL_NAME,
    CONF_TTS_END,
    CONF_TTS_ENGINE,
    CONF_TTS_START,
    CONF_TTS_TARGETS,
    DEFAULT_ANALYZE_DAYS,
    DEFAULT_AUTO_DOWNLOAD,
    APPOINTMENT_KINDS,
    DEFAULT_APPOINTMENT_KINDS,
    DEFAULT_OWN_CLASS_ONLY,
    DEFAULT_TEACHER_NAMES,
    DEFAULT_SUMMARY_LANGUAGES,
    SUMMARY_LANGUAGES,
    DEFAULT_DASHBOARD,
    DEFAULT_DIGEST_ENABLED,
    DEFAULT_DIGEST_TIME,
    DEFAULT_LOOKBACK_DAYS,
    DEFAULT_REMINDER_DAYS,
    DEFAULT_REMINDER_TIME,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TTS_END,
    DEFAULT_TTS_START,
    DASHBOARD_MODES,
    DOMAIN,
    LOGGER,
)
from .portal import (
    PortalAuthError,
    PortalConnectionError,
    async_validate,
    school_from_input,
)


def _portal_schema(defaults: Mapping[str, Any] | None = None) -> vol.Schema:
    d = defaults or {}
    return vol.Schema(
        {
            vol.Required(CONF_SCHOOL, default=d.get(CONF_SCHOOL, "")): str,
            vol.Required(CONF_USERNAME, default=d.get(CONF_USERNAME, "")): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.EMAIL)
            ),
            vol.Required(CONF_PASSWORD): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
            ),
        }
    )


async def _check_portal(
    hass: HomeAssistant, user_input: dict[str, Any]
) -> tuple[dict[str, Any] | None, dict[str, str]]:
    school = school_from_input(user_input[CONF_SCHOOL])
    session = aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar())
    try:
        name = await async_validate(
            session, school, user_input[CONF_USERNAME], user_input[CONF_PASSWORD]
        )
    except PortalAuthError as err:
        LOGGER.debug("Anmeldung fehlgeschlagen: %s", err)
        if "school" in str(err):
            return None, {CONF_SCHOOL: "invalid_school"}
        return None, {"base": "invalid_auth"}
    except PortalConnectionError as err:
        LOGGER.debug("Portal nicht erreichbar: %s", err)
        return None, {CONF_SCHOOL: "cannot_connect"}
    except Exception:  # noqa: BLE001
        LOGGER.exception("Unerwarteter Fehler bei der Anmeldung")
        return None, {"base": "unknown"}
    finally:
        await session.close()
    return {
        CONF_SCHOOL: school,
        CONF_SCHOOL_NAME: name,
        CONF_USERNAME: user_input[CONF_USERNAME].strip().lower(),
        CONF_PASSWORD: user_input[CONF_PASSWORD],
    }, {}


class SchulmanagerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Erst-Einrichtung: ein oder mehrere Eltern-Portale."""

    VERSION = 1

    def __init__(self) -> None:
        self._portals: list[dict[str, Any]] = []
        self._last: dict[str, Any] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if not self._portals and legacy_entries(self.hass):
            return await self.async_step_migrate()
        errors: dict[str, str] = {}
        if user_input is not None:
            school = school_from_input(user_input[CONF_SCHOOL])
            if any(p[CONF_SCHOOL] == school for p in self._portals):
                errors[CONF_SCHOOL] = "already_added"
            else:
                portal, errors = await _check_portal(self.hass, user_input)
                if portal:
                    self._portals.append(portal)
                    self._last = {CONF_USERNAME: portal[CONF_USERNAME]}
                    return await self.async_step_more()
        return self.async_show_form(
            step_id="user",
            data_schema=_portal_schema(user_input or self._last),
            errors=errors,
            description_placeholders={
                "added": ", ".join(p[CONF_SCHOOL_NAME] for p in self._portals) or "–"
            },
        )

    async def async_step_migrate(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Bestehende Einrichtung von „Schulmanager“ (bis 0.13) übernehmen."""
        old = legacy_entries(self.hass)
        if not old:
            return await self.async_step_user()
        legacy = old[0]
        if user_input is not None:
            return self.async_create_entry(
                title=NAME,
                data={**legacy.data, CONF_MIGRATED_FROM: legacy.entry_id},
                options=dict(legacy.options),
            )
        return self.async_show_form(
            step_id="migrate",
            description_placeholders={
                "schools": ", ".join(
                    p.get(CONF_SCHOOL_NAME) or p.get(CONF_SCHOOL, "?")
                    for p in legacy.data.get(CONF_PORTALS, [])
                ),
                "title": legacy.title,
            },
        )

    async def async_step_import(self, import_data: dict[str, Any]) -> ConfigFlowResult:
        """Automatic takeover started by the bridge release (0.14.1, old domain)."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        old_id = import_data.get(CONF_MIGRATED_FROM)
        legacy = next((e for e in legacy_entries(self.hass) if e.entry_id == old_id), None)
        if legacy is None:
            return self.async_abort(reason="no_legacy_entry")
        LOGGER.info("Automatische Übernahme von „%s“ (%s)", legacy.title, legacy.entry_id)
        return self.async_create_entry(
            title=NAME,
            data={**legacy.data, CONF_MIGRATED_FROM: legacy.entry_id},
            options=dict(legacy.options),
        )

    async def async_step_more(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="more",
            menu_options=["user", "finish"],
            description_placeholders={
                "added": "\n".join(f"• {p[CONF_SCHOOL_NAME]}" for p in self._portals)
            },
        )

    async def async_step_finish(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_create_entry(
            title=NAME,
            data={CONF_PORTALS: self._portals},
            options={},
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._async_credentials(self._get_reauth_entry(), "reauth_confirm", user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change credentials without deleting local data or the config entry."""
        return await self._async_credentials(self._get_reconfigure_entry(), "reconfigure", user_input)

    async def _async_credentials(
        self, entry: ConfigEntry, step_id: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        portals = entry.data[CONF_PORTALS]
        errors: dict[str, str] = {}
        if user_input is not None:
            old = next(p for p in portals if p[CONF_SCHOOL] == user_input[CONF_SCHOOL])
            portal, errors = await _check_portal(
                self.hass,
                {
                    CONF_SCHOOL: old[CONF_SCHOOL],
                    CONF_USERNAME: user_input.get(CONF_USERNAME) or old[CONF_USERNAME],
                    CONF_PASSWORD: user_input[CONF_PASSWORD],
                },
            )
            if portal:
                new = [portal if p[CONF_SCHOOL] == portal[CONF_SCHOOL] else p for p in portals]
                return self.async_update_reload_and_abort(
                    entry, data={**entry.data, CONF_PORTALS: new},
                    reason="reauth_successful" if step_id == "reauth_confirm" else "reconfigure_successful",
                )
        return self.async_show_form(
            step_id=step_id,
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SCHOOL): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                {"value": p[CONF_SCHOOL], "label": p[CONF_SCHOOL_NAME]}
                                for p in portals
                            ]
                        )
                    ),
                    vol.Optional(CONF_USERNAME): str,
                    vol.Required(CONF_PASSWORD): selector.TextSelector(
                        selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                    ),
                }
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return SchulmanagerOptionsFlow()


class SchulmanagerOptionsFlow(OptionsFlow):
    """Einstellungen sowie Schulen hinzufügen/entfernen."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="init", menu_options=["settings", "webuntis", "add_portal", "remove_portal"]
        )

    async def async_step_webuntis(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose a child explicitly; no automatic calendar assignment."""
        manager = getattr(self.config_entry, "runtime_data", None)
        children = manager.children if manager is not None else {}
        if not children:
            return self.async_abort(reason="webuntis_no_children")
        errors = {}
        if user_input is not None:
            if user_input.get("child") in children:
                self._webuntis_child = user_input["child"]
                return await self.async_step_webuntis_calendar()
            errors["child"] = "webuntis_invalid_child"
        return self.async_show_form(
            step_id="webuntis",
            data_schema=vol.Schema({vol.Required("child"): selector.SelectSelector(
                selector.SelectSelectorConfig(options=[
                    {"value": key, "label": f"{info['name']} · {info.get('school_name', '')}"}
                    for key, info in children.items()
                ])
            )}),
            errors=errors,
        )

    async def async_step_webuntis_calendar(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """An empty selection removes the child's optional calendar mapping."""
        child = self._webuntis_child
        manager = self.config_entry.runtime_data
        registry = er.async_get(self.hass)
        own_calendars = [
            entity.entity_id for entity in registry.entities.values()
            if entity.domain == "calendar" and entity.platform == DOMAIN
        ]
        calendars = dict(self.config_entry.options.get(CONF_WEBUNTIS_CALENDARS, {}))
        errors = {}
        if user_input is not None:
            entity_id = user_input.get("calendar")
            if entity_id and (
                not entity_id.startswith("calendar.")
                or entity_id in own_calendars
                or self.hass.states.get(entity_id) is None
            ):
                errors["calendar"] = "webuntis_invalid_calendar"
            else:
                if entity_id:
                    calendars[child] = entity_id
                else:
                    calendars.pop(child, None)
                return self.async_create_entry(data={
                    **self.config_entry.options, CONF_WEBUNTIS_CALENDARS: calendars,
                })
        selected = (user_input or {}).get("calendar", calendars.get(child))
        return self.async_show_form(
            step_id="webuntis_calendar",
            description_placeholders={"child": manager.children[child]["name"]},
            data_schema=vol.Schema({
                vol.Optional("calendar", description={"suggested_value": selected}): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="calendar", exclude_entities=own_calendars)
                ),
            }),
            errors=errors,
        )

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            # Abschnitte liefern verschachtelte Werte; gespeichert wird weiterhin flach
            user_input = _flatten(user_input, dict(self.config_entry.options))
            langs = [x for x in SUMMARY_LANGUAGES if x in (user_input.get(CONF_SUMMARY_LANGUAGES) or [])]
            # The selector exposes exactly four supported languages. Normalize
            # order and duplicates before storing; an empty selection uses defaults.
            user_input[CONF_SUMMARY_LANGUAGES] = langs or list(DEFAULT_SUMMARY_LANGUAGES)
            return self.async_create_entry(data=user_input)
        o = {**self.config_entry.options, **(user_input or {})}
        notify_services = sorted(
            s
            for s in self.hass.services.async_services_for_domain("notify")
            if s not in ("send_message", "persistent_notification")
        )

        def opt(key: str, default: Any) -> dict[str, Any]:
            value = o.get(key, default)
            return {"default": value} if value not in (None, "") else {}

        schema = vol.Schema(
            {
                vol.Optional(CONF_AI_ENTITY, description={"suggested_value": o.get(CONF_AI_ENTITY)}): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="ai_task")
                ),
                vol.Optional(CONF_NOTIFY, **opt(CONF_NOTIFY, [])): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=notify_services,
                        multiple=True,
                        custom_value=True,
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Optional(CONF_DIGEST_ENABLED, **opt(CONF_DIGEST_ENABLED, DEFAULT_DIGEST_ENABLED)): bool,
                vol.Optional(CONF_DIGEST_TIME, **opt(CONF_DIGEST_TIME, DEFAULT_DIGEST_TIME)): selector.TimeSelector(),
                vol.Optional(CONF_REMINDER_TIME, **opt(CONF_REMINDER_TIME, DEFAULT_REMINDER_TIME)): selector.TimeSelector(),
                vol.Optional(CONF_REMINDER_DAYS, **opt(CONF_REMINDER_DAYS, DEFAULT_REMINDER_DAYS)): str,
                vol.Optional(CONF_TTS_TARGETS, **opt(CONF_TTS_TARGETS, [])): selector.EntitySelector(
                    selector.EntitySelectorConfig(
                        domain=["assist_satellite", "media_player"], multiple=True
                    )
                ),
                vol.Optional(CONF_TTS_ENGINE, description={"suggested_value": o.get(CONF_TTS_ENGINE)}): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="tts")
                ),
                vol.Optional(CONF_TTS_START, **opt(CONF_TTS_START, DEFAULT_TTS_START)): selector.TimeSelector(),
                vol.Optional(CONF_TTS_END, **opt(CONF_TTS_END, DEFAULT_TTS_END)): selector.TimeSelector(),
                vol.Optional(CONF_SCAN_INTERVAL, **opt(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=10, max=360, step=5, unit_of_measurement="min", mode=selector.NumberSelectorMode.BOX)
                ),
                vol.Optional(CONF_HOMEWORK_ENABLED, **opt(CONF_HOMEWORK_ENABLED, False)): bool,
                vol.Optional(CONF_HOMEWORK_INTERVAL, **opt(CONF_HOMEWORK_INTERVAL, DEFAULT_HOMEWORK_INTERVAL)): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=30, max=1440, step=30, unit_of_measurement="min", mode=selector.NumberSelectorMode.BOX)
                ),
                vol.Optional(CONF_AUTO_DOWNLOAD, **opt(CONF_AUTO_DOWNLOAD, DEFAULT_AUTO_DOWNLOAD)): bool,
                vol.Optional(CONF_ANALYZE_DAYS, **opt(CONF_ANALYZE_DAYS, DEFAULT_ANALYZE_DAYS)): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=0, max=365, unit_of_measurement="Tage", mode=selector.NumberSelectorMode.BOX)
                ),
                vol.Optional(CONF_LOOKBACK_DAYS, **opt(CONF_LOOKBACK_DAYS, DEFAULT_LOOKBACK_DAYS)): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=7, max=400, unit_of_measurement="Tage", mode=selector.NumberSelectorMode.BOX)
                ),
                vol.Optional(
                    CONF_APPOINTMENT_KINDS, **opt(CONF_APPOINTMENT_KINDS, DEFAULT_APPOINTMENT_KINDS)
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=APPOINTMENT_KINDS,
                        translation_key="appointment_kinds",
                        multiple=True,
                        mode=selector.SelectSelectorMode.LIST,
                    )
                ),
                vol.Optional(
                    CONF_SUMMARY_LANGUAGES, **opt(CONF_SUMMARY_LANGUAGES, DEFAULT_SUMMARY_LANGUAGES)
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=SUMMARY_LANGUAGES,
                        translation_key="summary_languages",
                        multiple=True,
                        mode=selector.SelectSelectorMode.LIST,
                    )
                ),
                vol.Optional(CONF_OWN_CLASS_ONLY, **opt(CONF_OWN_CLASS_ONLY, DEFAULT_OWN_CLASS_ONLY)): bool,
                vol.Optional(CONF_TEACHER_NAMES, **opt(CONF_TEACHER_NAMES, DEFAULT_TEACHER_NAMES)): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=TEACHER_NAMES_MODES,
                        translation_key="teacher_names",
                        mode=selector.SelectSelectorMode.LIST,
                    )
                ),
                vol.Optional(CONF_DASHBOARD, **opt(CONF_DASHBOARD, DEFAULT_DASHBOARD)): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=DASHBOARD_MODES,
                        translation_key="dashboard_mode",
                        mode=selector.SelectSelectorMode.LIST,
                    )
                ),
            }
        )
        return self.async_show_form(
            step_id="settings", data_schema=_sectioned(schema), errors=errors
        )

    async def async_step_add_portal(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        portals = list(self.config_entry.data.get(CONF_PORTALS, []))
        if user_input is not None:
            school = school_from_input(user_input[CONF_SCHOOL])
            if any(p[CONF_SCHOOL] == school for p in portals):
                errors[CONF_SCHOOL] = "already_added"
            else:
                portal, errors = await _check_portal(self.hass, user_input)
                if portal:
                    self.hass.config_entries.async_update_entry(
                        self.config_entry, data={**self.config_entry.data, CONF_PORTALS: [*portals, portal]}
                    )
                    return self.async_abort(reason="portal_added")
        defaults = user_input or (
            {CONF_USERNAME: portals[0][CONF_USERNAME]} if portals else {}
        )
        return self.async_show_form(
            step_id="add_portal", data_schema=_portal_schema(defaults), errors=errors
        )

    async def async_step_remove_portal(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        portals = list(self.config_entry.data.get(CONF_PORTALS, []))
        if user_input is not None:
            school = user_input[CONF_SCHOOL]
            if len(portals) <= 1:
                return self.async_abort(reason="last_portal")
            manager = getattr(self.config_entry, "runtime_data", None)
            if manager is not None:
                manager.remove_portal_data(school)
            self.hass.config_entries.async_update_entry(
                self.config_entry,
                data={**self.config_entry.data, CONF_PORTALS: [p for p in portals if p[CONF_SCHOOL] != school]},
            )
            return self.async_abort(reason="portal_removed")
        return self.async_show_form(
            step_id="remove_portal",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SCHOOL): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                {"value": p[CONF_SCHOOL], "label": p[CONF_SCHOOL_NAME]}
                                for p in portals
                            ]
                        )
                    )
                }
            ),
        )


# Einstellungen in einklappbaren Abschnitten: (Schlüssel, Felder, zugeklappt)
SETTINGS_SECTIONS: list[tuple[str, list[str], bool]] = [
    ("ki", [CONF_AI_ENTITY, CONF_SUMMARY_LANGUAGES], False),
    ("benachrichtigungen", [CONF_NOTIFY, CONF_DIGEST_ENABLED, CONF_DIGEST_TIME, CONF_REMINDER_TIME, CONF_REMINDER_DAYS], False),
    ("termine", [CONF_APPOINTMENT_KINDS, CONF_OWN_CLASS_ONLY, CONF_TEACHER_NAMES], False),
    ("sprachansagen", [CONF_TTS_TARGETS, CONF_TTS_ENGINE, CONF_TTS_START, CONF_TTS_END], True),
    ("abruf", [CONF_SCAN_INTERVAL, CONF_HOMEWORK_ENABLED, CONF_HOMEWORK_INTERVAL, CONF_AUTO_DOWNLOAD, CONF_ANALYZE_DAYS, CONF_LOOKBACK_DAYS], True),
    ("dashboard", [CONF_DASHBOARD], True),
]


def _sectioned(flat: vol.Schema) -> vol.Schema:
    """Flaches Schema in Abschnitte aufteilen (Felder ohne Abschnitt bleiben oben)."""
    fields = dict(flat.schema)
    out: dict[Any, Any] = {}
    used: set[str] = set()
    for name, keys, collapsed in SETTINGS_SECTIONS:
        part = {m: v for m, v in fields.items() if str(m.schema) in keys}
        if not part:
            continue
        used.update(str(m.schema) for m in part)
        # kein default am Abschnitt: sonst übernimmt die Oberfläche {} statt der
        # gespeicherten Werte der einzelnen Felder
        out[vol.Optional(name)] = section(vol.Schema(part), {"collapsed": collapsed})
    rest = {m: v for m, v in fields.items() if str(m.schema) not in used}
    return vol.Schema({**rest, **out})


def _flatten(user_input: dict[str, Any], current: dict[str, Any]) -> dict[str, Any]:
    """Abschnitte zu flachen Optionen zusammenführen.

    Mitgeschickte Abschnitte gelten so, wie sie kommen (ein geleertes Feld wird
    entfernt); nicht mitgeschickte Abschnitte behalten ihre bisherigen Werte.
    """
    flat = dict(current)
    for name, keys, _collapsed in SETTINGS_SECTIONS:
        if isinstance(user_input.get(name), dict):
            for key in keys:
                flat.pop(key, None)
            flat.update(user_input[name])
    names = {name for name, _keys, _c in SETTINGS_SECTIONS}
    flat.update({k: v for k, v in user_input.items() if k not in names})
    return flat
