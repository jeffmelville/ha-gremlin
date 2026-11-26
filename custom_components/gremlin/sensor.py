"""Sensor platform for Gremlin tanks."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from gauger.models import TankStatus
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfVolume
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import GremlinDataUpdateCoordinator
from .entity import GremlinTankEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class GremlinSensorEntityDescription(SensorEntityDescription):
    """Description of a Gremlin tank sensor."""

    value_fn: Callable[[TankStatus], float | int | date | None]


SENSOR_TYPES: tuple[GremlinSensorEntityDescription, ...] = (
    GremlinSensorEntityDescription(
        key="fill_level",
        translation_key="fill_level",
        icon="mdi:gauge",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda tank: tank.percent,
    ),
    GremlinSensorEntityDescription(
        key="remaining_oil",
        translation_key="remaining_oil",
        icon="mdi:oil",
        device_class=SensorDeviceClass.VOLUME_STORAGE,
        native_unit_of_measurement=UnitOfVolume.GALLONS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda tank: tank.volume_gallons,
    ),
    GremlinSensorEntityDescription(
        key="last_reading",
        translation_key="last_reading",
        device_class=SensorDeviceClass.DATE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda tank: tank.latest.reading_date if tank.latest else None,
    ),
    GremlinSensorEntityDescription(
        key="last_delivery",
        translation_key="last_delivery",
        device_class=SensorDeviceClass.DATE,
        value_fn=lambda tank: tank.last_delivery,
    ),
    GremlinSensorEntityDescription(
        key="next_delivery",
        translation_key="next_delivery",
        device_class=SensorDeviceClass.DATE,
        value_fn=lambda tank: tank.next_delivery if tank.next_delivery_active else None,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[GremlinDataUpdateCoordinator],
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Gremlin sensors and add tanks discovered on later refreshes."""
    coordinator: GremlinDataUpdateCoordinator = entry.runtime_data
    known_tanks: set[str] = set()

    @callback
    def add_new_tanks() -> None:
        """Add entities for tanks that were not present at startup."""
        new_entities: list[GremlinTankSensor] = []
        for tank in coordinator.data.tanks:
            if tank.key in known_tanks:
                continue
            known_tanks.add(tank.key)
            new_entities.extend(
                GremlinTankSensor(coordinator, tank.key, description)
                for description in SENSOR_TYPES
            )
        if new_entities:
            async_add_entities(new_entities)

    add_new_tanks()
    entry.async_on_unload(coordinator.async_add_listener(add_new_tanks))


class GremlinTankSensor(GremlinTankEntity, SensorEntity):
    """A value reported for one Gremlin tank."""

    entity_description: GremlinSensorEntityDescription

    def __init__(
        self,
        coordinator: GremlinDataUpdateCoordinator,
        tank_key: str,
        description: GremlinSensorEntityDescription,
    ) -> None:
        """Initialize the tank sensor."""
        super().__init__(coordinator, tank_key)
        self.entity_description = description
        self._attr_unique_id = f"{DOMAIN}:{self._account_id}:{tank_key}:{description.key}"

    @property
    def native_value(self) -> float | int | date | None:
        """Return the current sensor value."""
        if (tank := self.tank) is None:
            return None
        return self.entity_description.value_fn(tank)
