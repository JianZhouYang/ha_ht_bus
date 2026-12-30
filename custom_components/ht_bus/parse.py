import logging
import struct
import threading

from .models import BUS_MESSAGE_FIXED_SIZE, PC_MESSAGE_FIXED_SIZE, BusMessage, PCMessage

_LOGGER = logging.getLogger(__name__)


class HTBusDataParser:
    def __init__(self) -> None:
        self.__data = bytearray()

    def parse_data_from_tcp(self, data: bytes) -> list[BusMessage]:
        """解析tcp收到的数据."""
        messageList = []
        self.__data.extend(data)
        array = self.__data

        # 95 27 00 00
        while True:
            dataSize = len(array)
            if dataSize < 4:
                # _LOGGER.info(f"数据长度为{dataSize},小于数据定义，停止解析")
                break
            head_a = array[0]
            head_b = array[1]
            if (
                format(head_a, "02x").upper() == "95"
                and format(head_b, "02x").upper() == "27"
            ):
                busId = array[2]
                payload = array[3]
                # print(f"busId--->{busId}  payload--->{payload}")
                totalSize = 4 + payload
                if dataSize < totalSize:
                    break
                data_buf = array[4:totalSize]

                if payload >= BUS_MESSAGE_FIXED_SIZE:
                    msg = BusMessage.parse(data_buf)
                    messageList.append(msg)

                del array[0:totalSize]
            else:
                _LOGGER.info("第一个字节不是AA,删除")
                array.pop(0)
        return messageList

    def parse_data_from_serial(self, data: bytes) -> list[BusMessage]:
        """解析serial收到的数据."""
        message_list = []
        self.__data.extend(data)
        array = self.__data

        while True:
            data_size = len(array)
            if data_size < BUS_MESSAGE_FIXED_SIZE:
                # _LOGGER.info(f"数据长度为{data_size},小于数据定义，停止解析")
                break
            payload = array[3]
            msg_total_size = BUS_MESSAGE_FIXED_SIZE + payload
            if data_size < msg_total_size:
                break
            msg = BusMessage.parse(array[0:msg_total_size])
            message_list.append(msg)
            del array[0:msg_total_size]
        return message_list


class ParseHelp:
    def __init__(self) -> None:
        """."""
        self.__data_from_pc = bytearray()
        self.__lock_from_pc_data = threading.Lock()
        self.__htbus_data_parser_map: dict[str, HTBusDataParser] = {}

    def parse_data_from_pc_client(self, data: bytes) -> list[PCMessage]:
        """."""
        with self.__lock_from_pc_data:
            messagegList = []
            self.__data_from_pc.extend(data)
            buf = self.__data_from_pc
            # print(f"buf---->{buf.hex()}")

            # AA BB 00 01 00 00 00 80 00 00 00 01
            while True:
                dataSize = len(buf)
                if dataSize < PC_MESSAGE_FIXED_SIZE:
                    # _LOGGER.info(f"数据长度为{dataSize},小于数据定义，停止解析")
                    break
                head_a = buf[0]
                head_b = buf[1]
                if (
                    format(head_a, "02x").upper() == "AA"
                    and format(head_b, "02x").upper() == "BB"
                ):
                    packed_data = struct.unpack("!H", buf[6:8])
                    # _LOGGER.info(packed_data)
                    payload = packed_data[0]
                    # _LOGGER.info(f"payload---->{payload}")
                    total = PC_MESSAGE_FIXED_SIZE + payload
                    if dataSize < total:
                        # _LOGGER.info(
                        #     f"当前数据长度{dataSize}小于实际需要的长度{total},数据没有接收完，待接收完在处理"
                        # )
                        break

                    msg = PCMessage.parse(buf[0:total])
                    messagegList.append(msg)

                    del buf[0:total]
                else:
                    _LOGGER.info("第一个字节不是AA,删除")
                    buf.pop(0)

            # _LOGGER.info(f"messagegList size--->{len(messagegList)}")
            return messagegList

    def parse_data_from_tcp_htbus(self, entry_id: str, data: bytes) -> list[BusMessage]:
        """."""
        parser = self.__htbus_data_parser_map.get(entry_id)
        if parser is None:
            parser = HTBusDataParser()
            self.__htbus_data_parser_map[entry_id] = parser
        return parser.parse_data_from_tcp(data)

    def parse_data_from_serial_htbus(
        self, entry_id: str, data: bytes
    ) -> list[BusMessage]:
        """."""
        parser = self.__htbus_data_parser_map.get(entry_id)
        if parser is None:
            parser = HTBusDataParser()
            self.__htbus_data_parser_map[entry_id] = parser
        return parser.parse_data_from_serial(data)

    def package_htbus_data(self, busId: int, buf: bytes) -> bytearray:
        head_buf = struct.pack("!HBB", 0x9527, busId, len(buf))
        data = bytearray(head_buf)
        data.extend(buf)
        return data
