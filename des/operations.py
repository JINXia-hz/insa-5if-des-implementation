"""DES 的通用置换、S 盒代替与循环移位运算。"""

from collections.abc import Sequence

from des.constants import S_BOXES
from des.conversions import Bit, Bits


def permute(
    input_bits: Sequence[Bit],
    table: Sequence[int],
    *,
    input_width: int | None = None,
) -> Bits:
    """按照从 1 开始的表编号执行置换，并校验索引和输入位值。"""
    width = len(input_bits)
    if input_width is not None and input_width != width:
        raise ValueError("输入位序列长度与 input_width 不一致")
    if any(bit not in (0, 1) for bit in input_bits):
        raise ValueError("位序列只能包含 0 和 1")
    if any(not isinstance(index, int) or not 1 <= index <= width for index in table):
        raise ValueError("置换表包含越界索引")
    return [input_bits[index - 1] for index in table]


def sbox_substitution(
    input_bits: Sequence[Bit],
    sboxes: Sequence[Sequence[int]] | None = None,
) -> Bits:
    """将 48 位输入划分为 8 组 6 位，经 8 个 S 盒得到 32 位输出。"""
    if len(input_bits) != 48:
        raise ValueError("S 盒代替的输入必须是 48 位")
    if any(bit not in (0, 1) for bit in input_bits):
        raise ValueError("位序列只能包含 0 和 1")

    boxes = S_BOXES if sboxes is None else sboxes
    if len(boxes) != 8 or any(len(box) != 64 for box in boxes):
        raise ValueError("必须提供 8 个各含 64 项的 S 盒")

    output: Bits = []
    for box, offset in zip(boxes, range(0, 48, 6), strict=True):
        chunk = input_bits[offset : offset + 6]
        row = (chunk[0] << 1) | chunk[5]
        column = (chunk[1] << 3) | (chunk[2] << 2) | (chunk[3] << 1) | chunk[4]
        value = box[row * 16 + column]
        if not 0 <= value <= 15:
            raise ValueError("S 盒输出必须位于 0 到 15 之间")
        output.extend((value >> shift) & 1 for shift in range(3, -1, -1))
    return output


def left_rotate(value: int, width: int, shift: int) -> int:
    """对指定宽度的非负整数执行循环左移。"""
    if width <= 0:
        raise ValueError("位宽必须为正整数")
    if not 0 <= value < 1 << width:
        raise ValueError("待移位数值超出指定位宽")
    if shift < 0:
        raise ValueError("循环左移位数不能为负数")

    shift %= width
    mask = (1 << width) - 1
    return ((value << shift) | (value >> (width - shift))) & mask
