"""Tariff price and schedule sensors."""
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from .const import SOURCE, SCHEDULE_DATE
from .entity import LescoEntity

PRICE_KEYS = ("current_rate", "base_rate", "peak_rate", "off_peak_rate", "flat_rate")
TIME_KEYS = ("peak_start", "peak_end", "next_change", "last_attempt", "last_success")
KEYS = PRICE_KEYS + TIME_KEYS + ("period", "active_tariff", "profile", "data_source", "effective_date", "source_error")


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([LescoSensor(entry, key) for key in KEYS])


class LescoSensor(LescoEntity, SensorEntity):
    def __init__(self, entry, key):
        super().__init__(entry, key)
        if key in PRICE_KEYS:
            self._attr_native_unit_of_measurement = "PKR/kWh"
            self._attr_suggested_display_precision = 2
            self._attr_state_class = SensorStateClass.MEASUREMENT
            self._attr_icon = "mdi:cash"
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
        if self.key not in PRICE_KEYS:
            return None
        return {"source": self.coordinator.data["source_url"], "bundled_schedule_date": SCHEDULE_DATE,
                "data_source": self.coordinator.data["data_source"],
                "effective_date": self.coordinator.data["effective_date"],
                "manual_rates": self.coordinator.data["manual_rates"],
                "review_due": self.coordinator.data["review_due"],
                "includes_taxes": False}
