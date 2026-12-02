"""字节、比特和十六进制之间的严格转换。"""

from collections.abc import Sequence
from string import hexdigits
from typing import TypeAlias

Bit: TypeAlias = int
Bits: TypeAlias = list[Bit]


def bytes_to_bits(data: bytes) -> Bits:
    """将字节串转换为高位在前的位序列。"""
    return [(byte >> shift) & 1 for byte in data for shift in range(7, -1, -1)]


def bits_to_bytes(bits: Sequence[Bit]) -> bytes:
    """将高位在前的位序列转换为字节串；位数必须是 8 的整数倍。"""
    if len(bits) % 8 != 0:
        raise ValueError("位数必须是 8 的整数倍")
    if any(bit not in (0, 1) for bit in bits):
        raise ValueError("位序列只能包含 0 和 1")

    output = bytearray(len(bits) // 8)
    for offset in range(0, len(bits), 8):
        value = 0
        for bit in bits[offset : offset + 8]:
            value = (value << 1) | bit
        output[offset // 8] = value
    return bytes(output)


def bytes_to_hex(data: bytes, *, uppercase: bool = False) -> str:
    """将字节串转换为不带前缀的十六进制字符串。"""
    text = data.hex()
    return text.upper() if uppercase else text


def hex_to_bytes(text: str) -> bytes:
    """解析不带前缀的十六进制字符串，并检查长度与字符是否合法。"""
    if len(text) % 2 != 0:
        raise ValueError("十六进制字符串必须包含偶数个字符")
    if any(character not in hexdigits for character in text):
        raise ValueError("十六进制字符串包含非法字符")
    return bytes.fromhex(text)


def bits_to_hex(bits: Sequence[Bit], *, uppercase: bool = False) -> str:
    """将位序列转换为十六进制字符串；位数必须是 8 的整数倍。"""
    return bytes_to_hex(bits_to_bytes(bits), uppercase=uppercase)


def hex_to_bits(text: str) -> Bits:
    """将十六进制字符串转换为高位在前的位序列。"""
    return bytes_to_bits(hex_to_bytes(text))
