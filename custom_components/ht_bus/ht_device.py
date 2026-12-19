"""数据对象类."""

import json

from .ht_protocol import HTProtocol


class HTBusDeviceType:
    """."""

    GATE = 16
    KNX_ADAPTER = 17
    RS485_ADAPTER = 18
    HM_DIMMER = 32
    TUYA_DIMMER = 33
    DIMMER = 64
    PANEL = 65
    RELAY_SWITCH = 66
    SILICON_CONTROLLER = 67
    BELT = 68
    ON_OFF_SWITCH = 69
    HW_SCENE_TRIGGER = 70
    INVALID = 255

    @staticmethod
    def get_type_name(type: int) -> str:
        """获取设备类型名称."""
        ty_name = "未知类型"
        match type:
            case 16:
                ty_name = "网关设备"
            case 17:
                ty_name = "KNX适配器"
            case 18:
                ty_name = "RS485适配器"
            case 32:
                ty_name = "华为集控器"
            case 33:
                ty_name = "涂鸦集控器"
            case 64:
                ty_name = "恒流驱动"
            case 65:
                ty_name = "按键面板"
            case 66:
                ty_name = "继电器"
            case 67:
                ty_name = "硅控制器"
            case 68:
                ty_name = "恒压驱动"
            case 69:
                ty_name = "通断器"
            case 70:
                ty_name = "场景触发器"
            case 255:
                ty_name = "未知类型"
        return ty_name


class HTBusDevice:
    """设备基类."""

    def __init__(
        self,
        uuid: str,
        addr: int,
        type: int,
        gidStr: str,
        protoVersion: int,
        modeName: str,
        remark: str,
        manufacturer="Bellavim",
        panel_key_count: int = 0,
    ) -> None:
        self.__uuid = uuid
        self.__addr = addr
        self.__type = type
        self.__gidStr = gidStr
        self.__protoVersion = protoVersion
        self.__modeName = modeName
        self.__remark = remark
        self.__manufacturer = manufacturer
        self.__panel_key_count = panel_key_count
        self.__entity_id = ""
        self.__callback = None
        self._bus_id = 0

    @property
    def uuid(self) -> str:
        """."""
        return self.__uuid

    @property
    def addr(self) -> int:
        """."""
        return self.__addr

    @property
    def type(self) -> int:
        """."""
        return self.__type

    @property
    def gidStr(self) -> str:
        """."""
        return self.__gidStr

    @property
    def protoVersion(self) -> int:
        """."""
        return self.__protoVersion

    @property
    def modeName(self) -> str:
        """."""
        return self.__modeName

    @property
    def remark(self) -> str:
        """."""
        return self.__remark

    @remark.setter
    def remark(self, value):
        self._remark = value

    @property
    def manufacturer(self) -> str:
        """."""
        return self.__manufacturer

    @property
    def panel_key_count(self) -> int:
        """."""
        return self.__panel_key_count

    def release(self):
        """."""
        self.__callback = None

    def set_callback(self, bus_id: int, entity_id: str, callback):
        """设置发送数据callback."""
        self._bus_id = bus_id
        self.__entity_id = entity_id
        self.__callback = callback

    def _protected_send_data(self, buf: bytearray):
        # print(f"buf--->{buf.hex()}")
        if self.__callback is not None:
            self.__callback(self.__entity_id, buf)


class LightDevice(HTBusDevice):
    """灯."""

    __brightness: int = 255
    __temperature: int = 0

    def __dimming(self, id: int, speed: int, brightness: int, colorTemperature: int):
        # "\x01\x20\x00\x03\x80\x31\x00\x00\xFF"
        # print(
        #     f"set light ID {id}  brightness--->{brightness}  colorTemperature--->{colorTemperature}"
        # )
        cmd_byte_array = HTProtocol.get_dimming_data(
            id, speed, brightness, colorTemperature
        )
        if cmd_byte_array is None:
            return False
        super()._protected_send_data(cmd_byte_array)
        return True

    def turn_on(
        self,
        brightness: int | None,
        color_temp_kelvin: int | None,
    ):
        """调节灯光亮度及色温 brightness:0-255; color_temp_kelvin:6535-2000;."""
        if brightness is not None:
            self.__brightness = brightness
        if color_temp_kelvin is not None:
            t = int((color_temp_kelvin - 2700) * 255 / 3800 + 0.5)
            self.__temperature = t

        return self.__dimming(self.addr, 3, self.__brightness, self.__temperature)

    def turn_off(self):
        """关闭灯."""
        self.__brightness = 0
        return self.__dimming(self.addr, 3, self.__brightness, self.__temperature)

    def on_changed(self, brightness: int, temperature: int):
        """同步亮度及色温."""
        self.__brightness = brightness
        self.__temperature = temperature

    def switch_255_to_6500(self, value: int):
        """."""
        return int(0.5 + 2700 + 3800 / 255.0 * value)


class LightGroupDevice(HTBusDevice):
    """灯组."""

    __brightness: int = 255
    __temperature: int = 0

    def __dimming(self, id: int, speed: int, brightness: int, colorTemperature: int):
        # "\xFF\x27\x02\x04\x68\x00\x01\x00\xFF\xFF"
        #
        # print(
        #     f"set light group ID {id}  brightness--->{brightness}  colorTemperature--->{colorTemperature}"
        # )
        cmd_byte_array = HTProtocol.get_group_dimming_data(
            id, speed, brightness, colorTemperature
        )
        if cmd_byte_array is None:
            return False
        super()._protected_send_data(cmd_byte_array)
        return True

    def turn_on(
        self,
        brightness: int | None,
        color_temp_kelvin: int | None,
    ):
        """调节灯光亮度及色温 brightness:0-255; color_temp_kelvin:6535-2000;."""
        if brightness is not None:
            self.__brightness = brightness
        if color_temp_kelvin is not None:
            t = int((color_temp_kelvin - 2700) * 255 / 3800 + 0.5)
            self.__temperature = t

        return self.__dimming(self.addr, 3, self.__brightness, self.__temperature)

    def turn_off(self):
        """关闭灯."""
        self.__brightness = 0
        return self.__dimming(self.addr, 3, self.__brightness, self.__temperature)

    def on_changed(self, brightness: int, temperature: int):
        """同步亮度及色温."""
        self.__brightness = brightness
        self.__temperature = temperature

    def switch_255_to_6500(self, value: int):
        """."""
        return int(0.5 + 2700 + 3800 / 255.0 * value)


class HTBusRelay(HTBusDevice):
    """继电器."""

    def __set_status(self, addr: int, index: int, state: bool):
        # \x01\x81\x00\x02\x70\xC0\x00\x01

        # print(f"set relay ID {addr} channel {index} state {state}")

        cmd_byte_array = HTProtocol.get_relay_status_data(addr, index, state)
        if cmd_byte_array is None:
            return
        super()._protected_send_data(cmd_byte_array)

    def get_channel_count(self) -> int:
        """获取继电器通道数."""
        if self.type == HTBusDeviceType.ON_OFF_SWITCH:
            return 1
        else:
            return 8

    def set_channel_status(self, index: int, state: bool):
        """设置继电器通道状态."""
        self.__set_status(self.addr, index, state)


class HTBusHWSceneTrigger(HTBusDevice):
    """华为场景触发器."""


class HTBusPanel(HTBusDevice):
    """面板."""

    def get_key_count(self) -> int:
        """获取面板按键数量."""
        return self.panel_key_count


def jsonstr_to_htbus_devices(jsonStr: str) -> list[HTBusDevice]:
    """json字串转成设备集合."""
    deviceList = []
    try:
        jsonList = json.loads(jsonStr)
        if isinstance(jsonList, list):
            for obj in jsonList:
                match obj["type"]:
                    case HTBusDeviceType.DIMMER:
                        device = LightGroupDevice(
                            obj["uuid"],
                            obj["addr"],
                            obj["type"],
                            obj["gidStr"],
                            obj["pv"],
                            obj["modeName"],
                            obj["remark"],
                        )
                    case HTBusDeviceType.BELT:
                        device = LightDevice(
                            obj["uuid"],
                            obj["addr"],
                            obj["type"],
                            obj["gidStr"],
                            obj["pv"],
                            obj["modeName"],
                            obj["remark"],
                        )
                    case HTBusDeviceType.RELAY_SWITCH | HTBusDeviceType.ON_OFF_SWITCH:
                        device = HTBusRelay(
                            obj["uuid"],
                            obj["addr"],
                            obj["type"],
                            obj["gidStr"],
                            obj["pv"],
                            obj["modeName"],
                            obj["remark"],
                        )
                    case HTBusDeviceType.HW_SCENE_TRIGGER:
                        device = HTBusHWSceneTrigger(
                            obj["uuid"],
                            obj["addr"],
                            obj["type"],
                            obj["gidStr"],
                            obj["pv"],
                            obj["modeName"],
                            obj["remark"],
                        )
                    case HTBusDeviceType.PANEL:
                        count: int = 0
                        attribute = obj.get("attributeBean")
                        if attribute is not None:
                            count = attribute["count"]
                        else:
                            count = obj["panel_key_count"]
                        device = HTBusPanel(
                            obj["uuid"],
                            obj["addr"],
                            obj["type"],
                            obj["gidStr"],
                            obj["pv"],
                            obj["modeName"],
                            obj["remark"],
                            panel_key_count=count,
                        )
                    case _:
                        device = HTBusDevice(
                            obj["uuid"],
                            obj["addr"],
                            obj["type"],
                            obj["gidStr"],
                            obj["pv"],
                            obj["modeName"],
                            obj["remark"],
                        )

                deviceList.append(device)
        else:
            device = HTBusDevice(
                obj["uuid"],
                obj["addr"],
                obj["type"],
                obj["gidStr"],
                obj["pv"],
                obj["modeName"],
                obj["remark"],
            )
            deviceList.append(device)
    except Exception as e:
        print(str(e))

    return deviceList


def htbus_devices_to_jsonstr(devices: list[HTBusDevice]) -> str:
    """将设备转成json字串."""
    data_lists = []
    for device in devices:
        data = {
            "uuid": device.uuid,
            "addr": device.addr,
            "type": device.type,
            "gidStr": device.gidStr,
            "pv": device.protoVersion,
            "modeName": device.modeName,
            "remark": device.remark,
            "panel_key_count": device.panel_key_count,
        }
        data_lists.append(data)

    jsonStr = ""
    try:
        jsonStr = json.dumps(data_lists)
    except Exception as e:
        print(str(e))

    # print(f"jsonStr--->{jsonStr}")
    return jsonStr
