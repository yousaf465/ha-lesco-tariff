"""Config and options flows."""
import math
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from .const import DOMAIN, PROFILES


def schema(settings):
    return vol.Schema({
        vol.Required("profile", default=settings.get("profile", "a1_tou")): selector.SelectSelector(
            selector.SelectSelectorConfig(options=[{"value": key, "label": row[0]} for key, row in PROFILES.items()], mode=selector.SelectSelectorMode.DROPDOWN)),
        vol.Required("auto_update", default=settings.get("auto_update", True)): bool,
        vol.Required("override_rates", default=settings.get("override_rates", False)): bool,
        vol.Required("peak_rate", default=settings.get("peak_rate", 46.85)): vol.All(vol.Coerce(float), vol.Range(min=0, max=10000)),
        vol.Required("off_peak_rate", default=settings.get("off_peak_rate", 34.53)): vol.All(vol.Coerce(float), vol.Range(min=0, max=10000)),
        vol.Required("adjustment", default=settings.get("adjustment", 0.0)): vol.All(vol.Coerce(float), vol.Range(min=-1000, max=10000)),
    })


def validate(data):
    if not all(math.isfinite(data[k]) for k in ("peak_rate", "off_peak_rate", "adjustment")):
        return {"base": "invalid_rate"}
    _, high, low = PROFILES[data["profile"]]
    if data["override_rates"] or data["profile"].startswith("custom_"):
        high = data["peak_rate"]
        if low is not None:
            low = data["off_peak_rate"]
    if min(high, low if low is not None else high) + data["adjustment"] < 0:
        return {"base": "invalid_rate"}
    return {}


class LescoConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        errors = validate(user_input) if user_input is not None else {}
        if user_input is not None and not errors:
            return self.async_create_entry(title="LESCO", data=user_input)
        return self.async_show_form(step_id="user", data_schema=schema(user_input or {}), errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return LescoOptionsFlow()


class LescoOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        errors = validate(user_input) if user_input is not None else {}
        if user_input is not None and not errors:
            return self.async_create_entry(title="", data=user_input)
        settings = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(step_id="init", data_schema=schema(user_input or settings), errors=errors)
