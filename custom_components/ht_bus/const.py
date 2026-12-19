"""Constants for the ht bus integration."""

import socket

import netifaces

DOMAIN = "ht_bus"

# 定义单选选项的值
CONN_TYPE_TCP = "tcp"
CONN_TYPE_SERIAL = "serial"

# 常量定义
CONF_BUS_ID = "bus_id"
CONF_CONNECTION_TYPE = "connection_type"
CONF_TCP_IP = "ip"
CONF_TCP_PORT = "port"
# 串口端口
CONF_SERIAL_PORT = "serial_port"
# 校验位
CONF_CHECK_DIGIT = "check_digit"
# 数据位
CONF_DATA_BIT = "data_bit"
# 停止位
CONF_STOP_BIT = "stop_bit"
# 波特率
CONF_BAUD_RATE = "baud_rate"


# 集成类型:直流
DC_PLC_TYPE = 1
# 集成类型:交流
AC_PLC_TYPE = 2

HTBUS_MULTICAST_HOST = "224.0.1.11"
HTBUS_MULTICAST_PORT = 9529

TCP_SERVER_P0ORT = 9800

HTBUS_NOTYFIY_MANAGE_KEY = "ht_bus_notify_manage_key"
HTBUS_DEVICES_KEY = "ht_bus_devices_key"
HA_DEVICE_ENTRYS_KEY = "ha_device_entrys_key"

SERVICE_UNIQUE_ID = "bellavim_bus_id"

STORAGE_PATH = ".storage/ht_bus"

DEVICE_DATA_SAVE_DIR = f"{STORAGE_PATH}/device"

SUPPORT_HTBUS_DEVICES_TYPE = [
    "通断器",
    "华为集控器",
    "恒流驱动",
    "按键面板",
    "继电器",
    "恒压驱动",
    "场景触发器",
]

HTBUS_DEVICES_TYPE_DICT = {
    "华为集控器": 32,
    "恒流驱动": 64,
    "按键面板": 65,
    "继电器": 66,
    "恒压驱动": 68,
    "通断器": 69,
    "场景触发器": 70,
}


def get_local_ip():
    """通过s获取本地ip."""
    for interface in netifaces.interfaces():
        addrs = netifaces.ifaddresses(interface)
        if netifaces.AF_INET in addrs:
            for link in addrs[netifaces.AF_INET]:
                ip = link["addr"]
                if not ip.startswith("127."):
                    return ip
    return "0.0.0.0"


def get_local_ip_by_socket():
    """通过socket获取本地ip."""
    hostname = socket.gethostname()
    return socket.gethostbyname(hostname)
