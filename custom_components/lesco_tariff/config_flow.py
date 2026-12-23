"""Config and options flows."""
import math
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from .const import DOMAIN, PROFILES
from .billing import DEFAULTS, validate_settings


from .schedule_parse import AREAS, selections


def schema(settings, billing=False):
    fields = {
        vol.Required("profile", default=settings.get("profile", "a1_tou")): selector.SelectSelector(
            selector.SelectSelectorConfig(options=[{"value": key, "label": row[0]} for key, row in PROFILES.items()], mode=selector.SelectSelectorMode.DROPDOWN)),
        vol.Required("auto_update", default=settings.get("auto_update", True)): bool,
        vol.Required("override_rates", default=settings.get("override_rates", False)): bool,
        vol.Required("peak_rate", default=settings.get("peak_rate", 46.85)): vol.All(vol.Coerce(float), vol.Range(min=0, max=10000)),
        vol.Required("off_peak_rate", default=settings.get("off_peak_rate", 34.53)): vol.All(vol.Coerce(float), vol.Range(min=0, max=10000)),
        vol.Required("adjustment", default=settings.get("adjustment", 0.0)): vol.All(vol.Coerce(float), vol.Range(min=-1000, max=10000)),
    }
    fields[vol.Optional("schedule_areas", default=settings.get("schedule_areas", []))] = selector.SelectSelector(
        selector.SelectSelectorConfig(options=sorted(AREAS), multiple=True, custom_value=True,
                                      mode=selector.SelectSelectorMode.DROPDOWN))
    if billing:
        for key, default in DEFAULTS.items():
            marker = vol.Optional(key, default=settings.get(key, default))
            if isinstance(default, bool):
                fields[marker] = bool
            elif isinstance(default, str):
                choices = {"demand_basis": ["auto","none","sanctioned","half_mdi","quarter_mdi","mdi"], "phase":["single","three"], "income_tax_mode":["auto","none","domestic","commercial","industrial"]}
                fields[marker] = selector.SelectSelector(selector.SelectSelectorConfig(options=choices[key], mode=selector.SelectSelectorMode.DROPDOWN))
            else:
                lo = -1 if default == -1.0 else (-1000 if key in ("fca_per_kwh", "qta_per_kwh") else (-1000000 if key in ("other_bill_amount","other_taxable_amount") else 0))
                hi = 100 if key.endswith("_pct") else 1000000
                fields[marker] = vol.All(vol.Coerce(float), vol.Range(min=lo, max=hi))
    return vol.Schema(fields)


def validate(data):
    try:
        selections(data.get("schedule_areas", []))
    except ValueError:
        return {"base": "invalid_area"}
    if not validate_settings(data) or (-1 < data.get("fca_kwh", -1) < 0):
        return {"base": "invalid_rate"}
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
        return self.async_show_form(step_id="init", data_schema=schema(user_input or settings, billing=True), errors=errors)
