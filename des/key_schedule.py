"""DES 子密钥生成。"""

from des.constants import LS, PC1, PC2
from des.conversions import bytes_to_bits
from des.operations import left_rotate, permute


def _bits_to_int(bits: list[int]) -> int:
    value = 0
    for bit in bits:
        value = (value << 1) | bit
    return value


def generate_subkeys(key: bytes) -> list[int]:
    """由 64 位主密钥生成 16 个 48 位子密钥。

    流程为 PC1、C0/D0 划分、16 轮循环左移以及每轮 PC2。
    """
    if len(key) != 8:
        raise ValueError("DES 主密钥必须是 8 字节")

    permuted_key = permute(bytes_to_bits(key), PC1, input_width=64)
    c = _bits_to_int(permuted_key[:28])
    d = _bits_to_int(permuted_key[28:])
    subkeys = []

    for shift in LS:
        c = left_rotate(c, 28, shift)
        d = left_rotate(d, 28, shift)
        combined = (c << 28) | d
        combined_bits = bytes_to_bits(combined.to_bytes(7, "big"))
        subkeys.append(_bits_to_int(permute(combined_bits, PC2, input_width=56)))
    return subkeys
