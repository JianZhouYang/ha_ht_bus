"""."""


class HTProtocol:
    """协议类."""

    _bus_crc_table = [
        0x0000,
        0xCC01,
        0xD801,
        0x1400,
        0xF001,
        0x3C00,
        0x2800,
        0xE401,
        0xA001,
        0x6C00,
        0x7800,
        0xB401,
        0x5000,
        0x9C01,
        0x8801,
        0x4400,
    ]

    @staticmethod
    def _crc16(data) -> int:
        # CRC16算法的多项式为x16+x15+x2+1 (0x8005)
        crc = 0xFFFF
        ch = 0
        for byte in data:
            ch = byte
            crc = HTProtocol._bus_crc_table[(ch ^ crc) & 15] ^ (crc >> 4)
            crc = HTProtocol._bus_crc_table[((ch >> 4) ^ crc) & 15] ^ (crc >> 4)
        return crc

    def __init__(self) -> None:
        pass

    @staticmethod
    def get_dimming_data(
        id: int, speed: int, brightness: int, colorTemperature: int
    ) -> bytearray | None:
        """生成调光数据."""
        # "\x01\x20\x00\x03\x80\x31\x00\x00\xFF"
        # print(
        #     f"set light ID {id}  brightness--->{brightness}  colorTemperature--->{colorTemperature}"
        # )
        cmdByteArray = bytearray(b"\x01\x20\x00\x03\x80\x31\x00\x00\xff")
        if id < 1 or id > 254:
            return None

        if speed > 10:
            speed = 10
        elif speed < 0:
            speed = 0

        data = bytearray([speed, colorTemperature, brightness])
        crc16Data = HTProtocol._crc16(data)
        # print(f"crc16Data--->{hex(crc16Data)}")
        hex_string = format(crc16Data, "04x")
        # print(f"hex_string---->{hex_string}")
        byte_data = bytes.fromhex(hex_string)

        cmdByteArray[0] = id
        cmdByteArray[4] = byte_data[0]
        cmdByteArray[5] = byte_data[1]
        cmdByteArray[6] = speed
        cmdByteArray[7] = colorTemperature
        cmdByteArray[8] = brightness

        return cmdByteArray

    @staticmethod
    def get_group_dimming_data(
        id: int, speed: int, brightness: int, colorTemperature: int
    ) -> bytearray | None:
        """生成组调光数据."""
        # "\xFF\x27\x02\x04\x68\x00\x01\x00\xFF\xFF"
        #
        # print(
        #     f"set light group ID {id}  brightness--->{brightness}  colorTemperature--->{colorTemperature}"
        # )
        cmdByteArray = bytearray(b"\xff\x27\x02\x04\x68\x00\x01\x00\xff\xff")
        if id < 0 or id > 128:
            return None

        if speed > 10:
            speed = 10
        elif speed < 0:
            speed = 0

        data = bytearray([id, speed, colorTemperature, brightness])
        crc16Data = HTProtocol._crc16(data)
        # print(f"crc16Data--->{hex(crc16Data)}")
        hex_string = format(crc16Data, "04x")
        # print(f"hex_string---->{hex_string}")
        byte_data = bytes.fromhex(hex_string)

        cmdByteArray[4] = byte_data[0]
        cmdByteArray[5] = byte_data[1]
        cmdByteArray[6] = id
        cmdByteArray[7] = speed
        cmdByteArray[8] = colorTemperature
        cmdByteArray[9] = brightness

        return cmdByteArray

    @staticmethod
    def get_relay_status_data(addr: int, index: int, state: bool) -> bytearray | None:
        """生成继电器数据."""
        # \x01\x81\x00\x02\x70\xC0\x00\x01

        # print(f"set relay ID {addr} channel {index} state {state}")

        cmdByteArray = bytearray(b"\x01\x81\x00\x02\x70\xc0\x00\x01")
        if addr < 1 or addr > 254:
            return None

        channel_status = 1 if state else 0
        data = bytearray([index, channel_status])
        crc16Data = HTProtocol._crc16(data)
        hex_string = format(crc16Data, "04x")
        byte_data = bytes.fromhex(hex_string)

        cmdByteArray[0] = addr
        cmdByteArray[4] = byte_data[0]
        cmdByteArray[5] = byte_data[1]
        cmdByteArray[6] = index
        cmdByteArray[7] = channel_status
        return cmdByteArray
