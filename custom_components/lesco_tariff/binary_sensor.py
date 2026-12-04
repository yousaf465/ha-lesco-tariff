"""Peak-hours and tariff-review binary sensors."""
from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorDeviceClass
from .entity import LescoEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([LescoBinarySensor(entry, key) for key in ("peak", "review_due")])


class LescoBinarySensor(LescoEntity, BinarySensorEntity):
    def __init__(self, entry, key):
        super().__init__(entry, key)
        self._attr_icon = "mdi:flash" if key == "peak" else "mdi:calendar-alert"
        if key == "review_due":
            self._attr_device_class = BinarySensorDeviceClass.PROBLEM

    @property
    def is_on(self):
        return self.coordinator.data[self.key]
