"""Status count sensors for activity pages and profile tiles."""

from typing import TYPE_CHECKING

from const import RemoteConfig
from integration_status import get_integration_status
from ucapi import EntityTypes, sensor
from ucapi_framework import SensorEntity, create_entity_id

if TYPE_CHECKING:
    from device import IntegrationManagerDevice


class IntegrationCountSensor(SensorEntity):
    """Read status produced by the manager's existing background checks."""

    count_key: str
    label: str

    def __init__(
        self, config_device: RemoteConfig, device: "IntegrationManagerDevice"
    ) -> None:
        self._device = device
        super().__init__(
            create_entity_id(
                EntityTypes.SENSOR, config_device.identifier, self.count_key
            ),
            self.label,
            features=[],
            attributes={sensor.Attributes.STATE: sensor.States.UNKNOWN},
            device_class=sensor.DeviceClasses.CUSTOM,
            options={
                sensor.Options.CUSTOM_LABEL: self.label,
                sensor.Options.DECIMALS: 0,
            },
        )
        self.subscribe_to_device(device)

    async def sync_state(self) -> None:
        """Push a fresh attribute mapping so the framework can filter changes."""
        status = get_integration_status(self._device.identifier)
        state = status.state if self._device.is_connected else sensor.States.UNAVAILABLE
        attributes = {sensor.Attributes.STATE: state}
        if state == sensor.States.ON:
            attributes[sensor.Attributes.VALUE] = getattr(status, self.count_key)
        self.update(attributes)


class UpdatesAvailableSensor(IntegrationCountSensor):
    """Number of installed integrations with a known available update."""

    count_key = "updates_available"
    label = "Updates available"


class IntegrationsWithErrorsSensor(IntegrationCountSensor):
    """Number of integrations in an error or disconnected state."""

    count_key = "integrations_with_errors"
    label = "Integrations with errors"
