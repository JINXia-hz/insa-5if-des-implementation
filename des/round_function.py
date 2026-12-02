"""DES Feistel 网络的轮函数。"""

from des.constants import E, P
from des.conversions import bits_to_bytes, bytes_to_bits
from des.operations import permute, sbox_substitution


def round_function(right: int, subkey: int) -> int:
    """执行 E 扩展、子密钥异或、8 个 S 盒代替和 P 盒置换。"""
    if not 0 <= right < 1 << 32:
        raise ValueError("轮函数右半部分必须是 32 位非负整数")
    if not 0 <= subkey < 1 << 48:
        raise ValueError("子密钥必须是 48 位非负整数")

    right_bits = bytes_to_bits(right.to_bytes(4, "big"))
    expanded = permute(right_bits, E, input_width=32)
    expanded_value = int.from_bytes(bits_to_bytes(expanded), "big")
    mixed = expanded_value ^ subkey
    mixed_bits = bytes_to_bits(mixed.to_bytes(6, "big"))
    substituted = sbox_substitution(mixed_bits)
    permuted = permute(substituted, P, input_width=32)
    return int.from_bytes(bits_to_bytes(permuted), "big")
