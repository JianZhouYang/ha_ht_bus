"""Platform for sensor integration."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    DOMAIN,
    HA_DEVICE_ENTRYS_KEY,
    HTBUS_DEVICES_KEY,
    HTBUS_NOTYFIY_MANAGE_KEY,
)
from .ht_device import HTBusDevice, HTBusDeviceType, HTBusHWSceneTrigger
from .notify import NotifyManager


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """实体类添加."""

    trigger_devices = []
    htbus_devices: list[HTBusDevice] = hass.data[DOMAIN][HTBUS_DEVICES_KEY][
        entry.entry_id
    ]
    for htbus_device_info in htbus_devices:
        if isinstance(htbus_device_info, HTBusHWSceneTrigger):
            trigger = HTBusHWSceneTriggerSensorEntiry(
                entry.entry_id,
                htbus_device_info,
            )
            trigger_devices.append(trigger)

    if len(trigger_devices) > 0:
        async_add_entities(trigger_devices)


class HTBusHWSceneTriggerSensorEntiry(SensorEntity):
    """."""

    def __init__(
        self,
        config_entry_id: str,
        device: HTBusHWSceneTrigger,
    ) -> None:
        self.__config_entry_id = config_entry_id
        self.__device = device
        self._attr_unique_id = device.uuid
        self._attr_name = f"[{self.__device.addr}]_{HTBusDeviceType.get_type_name(self.__device.type)}"
        self._attr_should_poll = False
        # 初始化自定义属性
        self.__custom_attributes = {
            "K": 2,  # 0-2(2是默认值，不使用)
            "L": 101,  # 1-101(101是默认值，不使用)
            "S": 6501,  # 2700-6501(6501是默认值，不使用)
        }

    @property
    def device_info(self) -> DeviceInfo:
        """返回信息."""
        pv = str(self.__device.protoVersion)
        return {
            "identifiers": {
                (DOMAIN, self.__device.uuid)
            },  # 必须与注册设备时的设备信息中的identifiers一致,才能与对应设备绑定
            "name": f"[{self.__device.addr}]_{HTBusDeviceType.get_type_name(self.__device.type)}",
            "model": self.__device.modeName,
            "manufacturer": self.__device.manufacturer,
            "serial_number": self.__device.uuid,
            "sw_version": f"{pv[0]}.{pv[1]}.{pv[2]}",
        }

    @property
    def extra_state_attributes(self) -> dict[str, int]:
        return self.__custom_attributes

    async def async_added_to_hass(self) -> None:
        """."""
        notifyManage: NotifyManager = self.hass.data[DOMAIN][HTBUS_NOTYFIY_MANAGE_KEY]
        notifyManage.add_hw_scene_trigger_callback(
            self.__config_entry_id, self.__device.addr, self.on_hw_scene_trigger
        )

    async def async_will_remove_from_hass(self) -> None:
        """."""
        notifyManage: NotifyManager = self.hass.data[DOMAIN][HTBUS_NOTYFIY_MANAGE_KEY]
        notifyManage.remove_hw_scene_trigger_callback(
            self.__config_entry_id, self.__device.addr
        )

    def on_hw_scene_trigger(self, type: int, value: int):
        """."""
        # type 0:K; 1:L; 2:S;
        # value K:(0,1); L:(1-100); S:(2700-6500);
        typeStr = ""
        if type == 0:
            typeStr = "K"
            if value > 1 or value < 0:
                return
        elif type == 1:
            typeStr = "L"
            if value > 100 or value < 1:
                return
        elif type == 2:
            typeStr = "S"
            if value > 6500 or value < 2700:
                return
        else:
            return

        self.__custom_attributes[typeStr] = value
        self.async_write_ha_state()
