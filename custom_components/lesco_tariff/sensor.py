"""Tariff price and schedule sensors."""
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from .const import SCHEDULE_DATE
from .billing import PRICE_FIELDS, MONEY_FIELDS
from .adjustments import FFCA_SOURCE, FFCA_SRO, FFCA_START, FFCA_END
from .entity import LescoEntity
from .load_schedule import Schedule
from .schedule_parse import selections

from datetime import timedelta

SCAN_INTERVAL = timedelta(hours=1)
PRICE_KEYS = ("current_rate", "base_rate", "peak_rate", "off_peak_rate", "flat_rate")
ESTIMATE_KEYS = PRICE_FIELDS + MONEY_FIELDS + ("estimated_average_rate", "billable_kw", "billing_status", "ffca_rate")
TIME_KEYS = ("peak_start", "peak_end", "next_change", "last_attempt", "last_success", "next_tariff_check")
KEYS = PRICE_KEYS + TIME_KEYS + ESTIMATE_KEYS + ("period", "active_tariff", "profile", "data_source", "effective_date", "source_error", "reviewed_feed_revision", "nepra_check_status", "reviewed_feed_status")


async def async_setup_entry(hass, entry, async_add_entities):

    settings = {**entry.data, **entry.options}
    entities = [LescoSensor(entry, key) for key in KEYS]
    entities.extend(Schedule(entry, area, feeder)
                    for area, feeder in selections(settings.get("schedule_areas", [])))
    async_add_entities(entities)


class LescoSensor(LescoEntity, SensorEntity):
    def __init__(self, entry, key):
        super().__init__(entry, key)
        if key in PRICE_KEYS + PRICE_FIELDS + ("estimated_average_rate", "ffca_rate"):
            self._attr_native_unit_of_measurement = "PKR/kWh"
            self._attr_suggested_display_precision = 2
            self._attr_state_class = SensorStateClass.MEASUREMENT
            self._attr_icon = "mdi:cash"
        elif key in MONEY_FIELDS:
            self._attr_native_unit_of_measurement = "PKR"
            self._attr_device_class = SensorDeviceClass.MONETARY
            self._attr_suggested_display_precision = 2
            self._attr_icon = "mdi:cash"
        elif key == "billable_kw":
            self._attr_native_unit_of_measurement = "kW"
            self._attr_icon = "mdi:flash"
        elif key in TIME_KEYS:
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
        else:
            self._attr_icon = "mdi:calendar-clock"

    @property
    def available(self):
        return super().available and self.coordinator.data[self.key] is not None

    @property
    def native_value(self):
        return self.coordinator.data[self.key]

    @property
    def extra_state_attributes(self):
        if self.key in ("ffca_rate", "estimated_ffca_charge"):
            rule = self.coordinator.data.get("reviewed_ffca") or {}
            return {"source": rule.get("source", FFCA_SOURCE), "notification": rule.get("order", FFCA_SRO),
                    "billing_start": rule.get("start", FFCA_START.isoformat()), "billing_end_exclusive": rule.get("end", FFCA_END.isoformat()),
                    "ordinary_fca_replaced": True, "includes_taxes": False}
        if self.key in ESTIMATE_KEYS:
            return {"estimate": True, "includes_taxes": self.key in PRICE_FIELDS + ("estimated_average_rate", "estimated_monthly_bill"),
                    "monthly_inputs": "manual", "adjustments_source": "reviewed dated rules and manual inputs",
                    "reviewed_sources": self.coordinator.data.get("reviewed_rule_sources", {}),
                    "fixed_and_income_tax_in_unit_price": False if self.key in PRICE_FIELDS else None}
        if self.key not in PRICE_KEYS:
            return None
        return {"source": self.coordinator.data["source_url"], "bundled_schedule_date": SCHEDULE_DATE,
                "data_source": self.coordinator.data["data_source"],
                "effective_date": self.coordinator.data["effective_date"],
                "manual_rates": self.coordinator.data["manual_rates"],
                "review_due": self.coordinator.data["review_due"],
                "includes_taxes": False}
