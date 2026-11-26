"""Shared entities for Gremlin tanks."""

from __future__ import annotations

from gauger.models import TankStatus
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import GremlinDataUpdateCoordinator


class GremlinTankEntity(CoordinatorEntity[GremlinDataUpdateCoordinator]):
    """Base class for entities belonging to one tank."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: GremlinDataUpdateCoordinator,
        tank_key: str,
    ) -> None:
        """Initialize the tank entity."""
        super().__init__(coordinator)
        self._tank_key = tank_key
        account_id = coordinator.config_entry.unique_id or coordinator.config_entry.entry_id
        self._account_id = account_id

    @property
    def device_info(self) -> DeviceInfo:
        """Return current device information for this tank."""
        return _device_info(self.coordinator, self._tank_key)

    @property
    def tank(self) -> TankStatus | None:
        """Return this tank's current data."""
        return next(
            (tank for tank in self.coordinator.data.tanks if tank.key == self._tank_key),
            None,
        )

    @property
    def available(self) -> bool:
        """Return whether the coordinator and this tank are available."""
        return super().available and self.tank is not None


def _device_info(coordinator: GremlinDataUpdateCoordinator, tank_key: str) -> DeviceInfo:
    """Return stable device information for a tank."""
    tank = next(
        (item for item in coordinator.data.tanks if item.key == tank_key),
        None,
    )
    account_id = coordinator.config_entry.unique_id or coordinator.config_entry.entry_id
    return DeviceInfo(
        identifiers={(DOMAIN, f"{account_id}:{tank_key}")},
        manufacturer="Angus Energy",
        model="GREMLIN Tank Monitor",
        name=tank.display_name if tank is not None else f"Tank {tank_key}",
    )
