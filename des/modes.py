"""面向任意长度消息的工作模式封装。"""

from typing import Literal

from des.block_cipher import des_decrypt_block_reference, des_encrypt_block_reference
from des.fast_engine import crypt_ecb_fast
from des.key_schedule import generate_subkeys
from des.padding import pad_pkcs7, split_blocks, unpad_pkcs7

EngineType = Literal["fast", "reference"]


def des_ecb_encrypt(
    data: bytes,
    key: bytes,
    *,
    padding: bool = True,
    engine: EngineType = "fast",
) -> bytes:
    """以 ECB 模式加密消息，可选择是否自动执行 PKCS#7 填充。"""
    prepared = pad_pkcs7(data) if padding else data
    subkeys = generate_subkeys(key)
    if engine == "fast":
        return crypt_ecb_fast(prepared, subkeys)
    if engine == "reference":
        return b"".join(
            des_encrypt_block_reference(block, subkeys)
            for block in split_blocks(prepared)
        )
    raise ValueError(f"不支持的引擎类型: {engine!r}")


def des_ecb_decrypt(
    data: bytes,
    key: bytes,
    *,
    unpadding: bool = True,
    engine: EngineType = "fast",
) -> bytes:
    """以 ECB 模式解密消息，可选择是否自动移除并校验填充。"""
    subkeys = generate_subkeys(key)
    if engine == "fast":
        plaintext = crypt_ecb_fast(data, list(reversed(subkeys)))
    elif engine == "reference":
        plaintext = b"".join(
            des_decrypt_block_reference(block, subkeys)
            for block in split_blocks(data)
        )
    else:
        raise ValueError(f"不支持的引擎类型: {engine!r}")
    return unpad_pkcs7(plaintext) if unpadding else plaintext
