"""Config flow for ht bus integration."""

from __future__ import annotations

from collections.abc import Mapping
import logging
import re
from typing import Any

import probatio

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import AbortFlow, Required
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import selector

from .const import (
    CONF_BAUD_RATE,
    CONF_BUS_ID,
    CONF_CHECK_DIGIT,
    CONF_CONNECTION_TYPE,
    CONF_DATA_BIT,
    CONF_PC_IP,
    CONF_SERIAL_PORT,
    CONF_STOP_BIT,
    CONF_TCP_IP,
    CONF_TCP_PORT,
    CONN_TYPE_SERIAL,
    CONN_TYPE_TCP,
    DOMAIN,
    parse_pc_ips,
)
from .ht_serial import HTSerialManager

_LOGGER = logging.getLogger(__name__)


def __validate_ip(ip) -> bool:
    pattern = r"^(\d{1,3}\.){3}\d{1,3}$"
    if re.match(pattern, ip):
        octets = ip.split(".")
        if all(0 <= int(octet) <= 255 for octet in octets):
            return True
    return False


def _config_changed_except_pc_ip(
    data: dict[str, Any], entry_data: Mapping[str, Any]
) -> bool:
    """判断除 pc_ip 外的配置是否有变动."""
    keys = (set(data) | set(entry_data)) - {CONF_PC_IP}
    return any(data.get(key) != entry_data.get(key) for key in keys)


def _get_title_status(title: str) -> str | None:
    """从条目标题中提取连接状态."""
    prefix, sep, suffix = title.rpartition("  ")
    if not sep or "[" not in prefix:
        return None
    if suffix.endswith("]"):
        suffix = suffix[:-1]
    return suffix or None


async def validate_input(
    hass: HomeAssistant,
    data: dict[str, Any],
    current_entry: ConfigEntry | None = None,
) -> dict[str, Any]:
    """验证输入的数据."""

    pc_ips = parse_pc_ips(data.get(CONF_PC_IP))
    if any(not __validate_ip(ip) for ip in pc_ips):
        raise InvalidPCIP
    if CONF_PC_IP in data:
        data[CONF_PC_IP] = ",".join(sorted(pc_ips))

    connection_type = data[CONF_CONNECTION_TYPE]
    if connection_type == CONN_TYPE_TCP:
        ip: str = data[CONF_TCP_IP]
        if ip == "" or (not __validate_ip(ip)):
            raise InvalidIP

        port: int = 0
        try:
            port = int(data[CONF_TCP_PORT])
        except Exception as err:
            raise InvalidPort from err
        if port == 0:
            raise InvalidPort

        data[CONF_TCP_PORT] = port
        uniqueid = f"{ip}:{port}"
    else:
        if data[CONF_SERIAL_PORT] == "NONE":
            raise SerialError

        data[CONF_DATA_BIT] = int(data[CONF_DATA_BIT])
        data[CONF_STOP_BIT] = int(data[CONF_STOP_BIT])
        data[CONF_BAUD_RATE] = int(data[CONF_BAUD_RATE])
        uniqueid = f"serial:{data[CONF_SERIAL_PORT]}"

    skip_entry_id: str | None = None
    check_duplicate = True
    if current_entry is not None:
        if _config_changed_except_pc_ip(data, current_entry.data):
            skip_entry_id = current_entry.entry_id
        elif parse_pc_ips(data.get(CONF_PC_IP)) != parse_pc_ips(
            current_entry.data.get(CONF_PC_IP)
        ):
            check_duplicate = False

    if check_duplicate:
        for entity in hass.config_entries.async_entries(DOMAIN):
            if entity.entry_id == skip_entry_id:
                continue
            if connection_type == CONN_TYPE_TCP:
                if entity.unique_id == uniqueid:
                    raise AbortFlow(reason=f"{uniqueid}已经存在")
            elif entity.unique_id.startswith("serial:"):
                raise SerialExists

    if connection_type == CONN_TYPE_TCP:
        title = f"{data['sname']}[{data[CONF_TCP_IP]}:{data[CONF_TCP_PORT]}  未连接]"
    else:
        title = f"{data['sname']}[{data[CONF_SERIAL_PORT]}  未打开]"

    return {"title": title}


# ExampleConfigFlow
class HTBusConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for ht bus."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""

        errors = {}
        if user_input is not None:
            try:
                info = await validate_input(self.hass, user_input)

                # 将设备ID设备为唯一值,进行是否已有的检查
                connection_type = user_input[CONF_CONNECTION_TYPE]
                if connection_type == CONN_TYPE_TCP:
                    uniqueid = f"{user_input[CONF_TCP_IP]}:{user_input[CONF_TCP_PORT]}"
                else:
                    uniqueid = f"serial:{user_input[CONF_SERIAL_PORT]}"

                await self.async_set_unique_id(uniqueid)
                self._abort_if_unique_id_configured()

                return self.async_create_entry(title=info["title"], data=user_input)
            except InvalidIP:
                errors[CONF_TCP_IP] = "ip地址不正确"
            except InvalidPort:
                errors[CONF_TCP_PORT] = "端口号不正确"
            except InvalidPCIP:
                errors[CONF_PC_IP] = "允许的电脑IP不正确"
            except AbortFlow as e:
                errors[CONF_TCP_IP] = f"{e}"
            except SerialError:
                errors[CONF_SERIAL_PORT] = "没有选择正确的串口"
            except SerialExists:
                errors[CONF_SERIAL_PORT] = "串口已经存在"
            except Exception:  # pylint: disable=broad-except
                _LOGGER.warning("Unexpected exception")
                errors[CONF_TCP_IP] = "unknown"

        serial_port_options = sorted(
            port.device for port in await HTSerialManager.async_list_ports()
        )
        if not serial_port_options:
            # 没有检测到串口时保留占位值，避免下拉框无法选择导致表单无法提交
            serial_port_options = ["NONE"]

        DATA_SCHEMA = probatio.Schema(
            {
                # 1. 单选控件,决定后续显示哪一组
                probatio.Required(
                    CONF_CONNECTION_TYPE, default=CONN_TYPE_TCP, description="通信方式"
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[
                            {"value": CONN_TYPE_TCP, "label": "TCP 网络"},
                            {"value": CONN_TYPE_SERIAL, "label": "串口"},
                        ],
                        mode=selector.SelectSelectorMode.DROPDOWN,  # 或 DROPDOWN
                    )
                ),
                # TCP 专属字段:仅当 connection_type 等于 "tcp" 时显示
                Required(
                    CONF_TCP_IP,
                    visible={"field": CONF_CONNECTION_TYPE, "value": CONN_TYPE_TCP},
                ): selector.TextSelector(),
                Required(
                    CONF_TCP_PORT,
                    visible={"field": CONF_CONNECTION_TYPE, "value": CONN_TYPE_TCP},
                ): selector.TextSelector(),
                # 串口专属字段:仅当 connection_type 等于 "serial" 时显示
                Required(
                    CONF_SERIAL_PORT,
                    default=serial_port_options[0],
                    visible={"field": CONF_CONNECTION_TYPE, "value": CONN_TYPE_SERIAL},
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=serial_port_options,
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                Required(
                    CONF_CHECK_DIGIT,
                    default="NONE",
                    visible={"field": CONF_CONNECTION_TYPE, "value": CONN_TYPE_SERIAL},
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=["NONE", "ODD", "EVEN", "MARK", "SPACE"],
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                Required(
                    CONF_DATA_BIT,
                    default="8",
                    visible={"field": CONF_CONNECTION_TYPE, "value": CONN_TYPE_SERIAL},
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=["5", "6", "7", "8"],
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                Required(
                    CONF_STOP_BIT,
                    default="1",
                    visible={"field": CONF_CONNECTION_TYPE, "value": CONN_TYPE_SERIAL},
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=["1", "2"],
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                Required(
                    CONF_BAUD_RATE,
                    default="9600",  # 默认选中 9600
                    visible={"field": CONF_CONNECTION_TYPE, "value": CONN_TYPE_SERIAL},
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[
                            "600",
                            "1200",
                            "2400",
                            "4800",
                            "9600",
                            "14400",
                            "19200",
                            "38400",
                            "57600",
                            "115200",
                            "230400",
                            "256000",
                            "460800",
                            "921600",
                        ],
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                #########################
                #########################
                probatio.Required(
                    CONF_BUS_ID,
                    description="总线ID",
                ): int,
                probatio.Optional(
                    "sname",
                    default="Bellavim",
                    description="名称",
                ): str,
                probatio.Optional(
                    CONF_PC_IP,
                    default="",
                    description="允许的电脑IP(多个用逗号分隔,留空则拒绝)",
                ): str,
            }
        )

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(DATA_SCHEMA, user_input),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> OptionsFlow:
        """Get options flow for this handler."""
        return HTBusOptionsFlowHandler(config_entry)


class InvalidPort(HomeAssistantError):
    """无效端口."""


class InvalidIP(HomeAssistantError):
    """无效的IP."""


class InvalidPCIP(HomeAssistantError):
    """无效的电脑IP白名单."""


class SerialError(HomeAssistantError):
    """串口错误."""


class SerialExists(HomeAssistantError):
    """串口已存在."""


class HTBusOptionsFlowHandler(OptionsFlow):
    """Handle Axis device options."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        self.__config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the Axis device options."""
        connection_type = self.__config_entry.data[CONF_CONNECTION_TYPE]
        errors = {}
        if user_input is not None:
            try:
                data = {**user_input, CONF_CONNECTION_TYPE: connection_type}
                info = await validate_input(self.hass, data, self.__config_entry)
                if connection_type == CONN_TYPE_TCP:
                    uniqueid = f"{data[CONF_TCP_IP]}:{data[CONF_TCP_PORT]}"
                    connection_keys = (CONF_TCP_IP, CONF_TCP_PORT)
                else:
                    uniqueid = f"serial:{data[CONF_SERIAL_PORT]}"
                    connection_keys = (
                        CONF_SERIAL_PORT,
                        CONF_CHECK_DIGIT,
                        CONF_DATA_BIT,
                        CONF_STOP_BIT,
                        CONF_BAUD_RATE,
                    )

                title = info["title"]
                connection_changed = any(
                    data.get(key) != self.__config_entry.data.get(key)
                    for key in connection_keys
                )
                if not connection_changed and "  " in title:
                    status = _get_title_status(self.__config_entry.title)
                    if status is not None:
                        if connection_type == CONN_TYPE_TCP:
                            title = (
                                f"{data['sname']}[{data[CONF_TCP_IP]}:"
                                f"{data[CONF_TCP_PORT]}  {status}]"
                            )
                        else:
                            title = (
                                f"{data['sname']}[{data[CONF_SERIAL_PORT]}  {status}]"
                            )

                self.hass.config_entries.async_update_entry(
                    self.__config_entry,
                    title=title,
                    data=data,
                    unique_id=uniqueid,
                )
                return self.async_abort(reason="数据更新成功")
            except InvalidIP:
                errors[CONF_TCP_IP] = "ip地址不正确"
            except InvalidPort:
                errors[CONF_TCP_PORT] = "端口号不正确"
            except InvalidPCIP:
                errors[CONF_PC_IP] = "允许的电脑IP不正确"
            except AbortFlow as e:
                errors[CONF_TCP_IP] = f"{e}"
            except SerialError:
                errors[CONF_SERIAL_PORT] = "没有选择正确的串口"
            except SerialExists:
                errors[CONF_SERIAL_PORT] = "串口已经存在"
            except Exception:  # pylint: disable=broad-except
                _LOGGER.warning("Unexpected exception")
                errors["base"] = "unknown"

        schema_fields: dict[Any, Any] = {}
        if connection_type == CONN_TYPE_TCP:
            schema_fields[probatio.Required(CONF_TCP_IP, description="HTBus服务IP")] = (
                str
            )
            schema_fields[
                probatio.Required(CONF_TCP_PORT, description="HTBus服务端口")
            ] = int
        else:
            serial_port_options = sorted(
                port.device for port in await HTSerialManager.async_list_ports()
            )
            current_data = user_input or self.__config_entry.data
            current_serial_port = current_data.get(CONF_SERIAL_PORT)
            if current_serial_port and current_serial_port not in serial_port_options:
                serial_port_options.insert(0, current_serial_port)
            if not serial_port_options:
                serial_port_options = ["NONE"]

            schema_fields[
                probatio.Required(CONF_SERIAL_PORT, description="串口端口")
            ] = selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=serial_port_options,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            )
            schema_fields[probatio.Required(CONF_CHECK_DIGIT, description="校验位")] = (
                selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=["NONE", "ODD", "EVEN", "MARK", "SPACE"],
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                )
            )
            schema_fields[probatio.Required(CONF_DATA_BIT, description="数据位")] = (
                selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=["5", "6", "7", "8"],
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                )
            )
            schema_fields[probatio.Required(CONF_STOP_BIT, description="停止位")] = (
                selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=["1", "2"],
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                )
            )
            schema_fields[probatio.Required(CONF_BAUD_RATE, description="波特率")] = (
                selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[
                            "600",
                            "1200",
                            "2400",
                            "4800",
                            "9600",
                            "14400",
                            "19200",
                            "38400",
                            "57600",
                            "115200",
                            "230400",
                            "256000",
                            "460800",
                            "921600",
                        ],
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                )
            )

        schema_fields[probatio.Required(CONF_BUS_ID, description="HTBus总线ID")] = int
        schema_fields[
            probatio.Optional("sname", default="Bellavim", description="名称")
        ] = str
        schema_fields[
            probatio.Optional(
                CONF_PC_IP,
                default="",
                description="允许的电脑IP(多个用逗号分隔,留空则拒绝)",
            )
        ] = str

        DATA_SCHEMA = probatio.Schema(schema_fields)

        suggested_values = dict(user_input or self.__config_entry.data)
        if connection_type == CONN_TYPE_SERIAL:
            for key in (CONF_DATA_BIT, CONF_STOP_BIT, CONF_BAUD_RATE):
                if key in suggested_values:
                    suggested_values[key] = str(suggested_values[key])

        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                DATA_SCHEMA, suggested_values
            ),
            errors=errors,
        )
