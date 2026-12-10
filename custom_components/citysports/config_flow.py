"""UI and Bluetooth discovery configuration."""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.components import bluetooth
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import callback

from .const import (
    CONF_ENABLE_START, CONF_ENABLE_STOP, CONF_ENABLE_SPEED, CONF_REMOTE_SPEED_LIMIT,
    DEFAULT_REMOTE_SPEED_LIMIT, DOMAIN, matches_device,
)


class CitysportsConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return CitysportsOptionsFlow()

    async def async_step_bluetooth(self, discovery_info):
        if not matches_device(discovery_info.name, discovery_info.service_uuids):
            return self.async_abort(reason="not_supported")
        self._address = discovery_info.address
        await self.async_set_unique_id(self._address)
        self._abort_if_unique_id_configured()
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(
                title="CITYSPORTS Treadmill", data={CONF_ADDRESS: self._address}
            )
        return self.async_show_form(step_id="confirm")

    async def async_step_user(self, user_input=None):
        configured = {entry.unique_id for entry in self._async_current_entries()}
        devices = {
            info.address: f"{info.name or 'CITYSPORTS'} ({info.address})"
            for info in bluetooth.async_discovered_service_info(self.hass, connectable=True)
            if info.address not in configured
            and matches_device(info.name, info.service_uuids)
        }
        if not devices:
            return self.async_abort(reason="no_devices_found")
        errors = {}
        if user_input is not None:
            address = user_input[CONF_ADDRESS]
            if address in devices:
                await self.async_set_unique_id(address)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title="CITYSPORTS Treadmill", data={CONF_ADDRESS: address}
                )
            errors["base"] = "device_unavailable"
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_ADDRESS): vol.In(devices)}),
            errors=errors,
        )


class CitysportsOptionsFlow(config_entries.OptionsFlowWithReload):
    """Explicitly opt in to each experimental control."""

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data={**self.config_entry.options, **user_input})
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Required(CONF_ENABLE_STOP, default=self.config_entry.options.get(CONF_ENABLE_STOP, False)): bool,
                vol.Required(CONF_ENABLE_START, default=self.config_entry.options.get(CONF_ENABLE_START, False)): bool,
                vol.Required(CONF_ENABLE_SPEED, default=self.config_entry.options.get(CONF_ENABLE_SPEED, False)): bool,
                vol.Required(CONF_REMOTE_SPEED_LIMIT, default=self.config_entry.options.get(
                    CONF_REMOTE_SPEED_LIMIT, DEFAULT_REMOTE_SPEED_LIMIT)): vol.All(vol.Coerce(float), vol.Range(min=1, max=12)),
            }),
        )
