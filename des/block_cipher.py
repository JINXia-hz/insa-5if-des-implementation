"""DES 单分组加密与解密。"""

from collections.abc import Sequence
from typing import TypeAlias

from des.constants import IP, IP_INVERSE, ROUND_COUNT
from des.conversions import bits_to_bytes, bytes_to_bits
from des.fast_engine import crypt_block_fast
from des.key_schedule import generate_subkeys
from des.operations import permute
from des.round_function import round_function

KeyMaterial: TypeAlias = bytes | Sequence[int]


def _normalize_subkeys(key: KeyMaterial) -> list[int]:
    if isinstance(key, bytes):
        return generate_subkeys(key)

    subkeys = list(key)
    if len(subkeys) != ROUND_COUNT:
        raise ValueError("必须提供 16 个子密钥")
    if any(not isinstance(subkey, int) or not 0 <= subkey < 1 << 48 for subkey in subkeys):
        raise ValueError("每个子密钥都必须是 48 位非负整数")
    return subkeys


def _crypt_block_reference(block: bytes, subkeys: Sequence[int]) -> bytes:
    """逐比特执行的参考实现，直接对应 FIPS 46-3 规范步骤。"""
    if len(block) != 8:
        raise ValueError("DES 分组必须是 8 字节")

    initial = permute(bytes_to_bits(block), IP, input_width=64)
    left = int.from_bytes(bits_to_bytes(initial[:32]), "big")
    right = int.from_bytes(bits_to_bytes(initial[32:]), "big")

    for subkey in subkeys:
        left, right = right, left ^ round_function(right, subkey)

    preoutput = (right << 32) | left
    preoutput_bits = bytes_to_bits(preoutput.to_bytes(8, "big"))
    return bits_to_bytes(permute(preoutput_bits, IP_INVERSE, input_width=64))


def des_encrypt_block_reference(block: bytes, key: KeyMaterial) -> bytes:
    """使用逐比特参考实现加密一个 64 位分组。"""
    return _crypt_block_reference(block, _normalize_subkeys(key))


def des_decrypt_block_reference(block: bytes, key: KeyMaterial) -> bytes:
    """使用逐比特参考实现解密一个 64 位分组（逆序使用子密钥）。"""
    subkeys = _normalize_subkeys(key)
    return _crypt_block_reference(block, list(reversed(subkeys)))


def des_encrypt_block(block: bytes, key: KeyMaterial) -> bytes:
    """加密一个 64 位分组；key 可为主密钥或预生成的 16 轮子密钥。"""
    return crypt_block_fast(block, _normalize_subkeys(key))


def des_decrypt_block(block: bytes, key: KeyMaterial) -> bytes:
    """解密一个 64 位分组，并逆序使用子密钥。"""
    subkeys = _normalize_subkeys(key)
    return crypt_block_fast(block, list(reversed(subkeys)))
