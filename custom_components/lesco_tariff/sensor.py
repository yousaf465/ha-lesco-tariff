"""Tariff price and schedule sensors."""
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from .const import SCHEDULE_DATE
from .billing import PRICE_FIELDS, MONEY_FIELDS
from .entity import LescoEntity

PRICE_KEYS = ("current_rate", "base_rate", "peak_rate", "off_peak_rate", "flat_rate")
ESTIMATE_KEYS = PRICE_FIELDS + MONEY_FIELDS + ("estimated_average_rate", "billable_kw")
TIME_KEYS = ("peak_start", "peak_end", "next_change", "last_attempt", "last_success")
KEYS = PRICE_KEYS + TIME_KEYS + ESTIMATE_KEYS + ("period", "active_tariff", "profile", "data_source", "effective_date", "source_error")


async def async_setup_entry(hass, entry, async_add_entities):
    settings = {**entry.data, **entry.options}
    keys = KEYS if settings["profile"] == "a1_tou" else tuple(k for k in KEYS if k not in ESTIMATE_KEYS)
    async_add_entities([LescoSensor(entry, key) for key in keys])


class LescoSensor(LescoEntity, SensorEntity):
    def __init__(self, entry, key):
        super().__init__(entry, key)
        if key in PRICE_KEYS + PRICE_FIELDS + ("estimated_average_rate",):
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
        if self.key in ESTIMATE_KEYS:
            return {"estimate": True, "includes_taxes": self.key in PRICE_FIELDS + ("estimated_average_rate", "estimated_monthly_bill"),
                    "monthly_inputs": "manual", "adjustments_source": "manual",
                    "fixed_and_income_tax_in_unit_price": False if self.key in PRICE_FIELDS else None}
        if self.key not in PRICE_KEYS:
            return None
        return {"source": self.coordinator.data["source_url"], "bundled_schedule_date": SCHEDULE_DATE,
                "data_source": self.coordinator.data["data_source"],
                "effective_date": self.coordinator.data["effective_date"],
                "manual_rates": self.coordinator.data["manual_rates"],
                "review_due": self.coordinator.data["review_due"],
                "includes_taxes": False}
