"""通过外部密码库交叉验证 DES 实现。"""

from collections.abc import Callable, Iterable
from typing import TypeAlias

from des import des_decrypt_block, des_encrypt_block

BlockVector: TypeAlias = tuple[bytes, bytes, bytes]


def cross_validate_with_library(
    reference_encrypt: Callable[[bytes, bytes], bytes],
    reference_decrypt: Callable[[bytes, bytes], bytes],
    vectors: Iterable[BlockVector],
) -> bool:
    """参考接口接收数据和密钥；测试向量顺序为明文、密钥、密文。"""
    for plaintext, key, ciphertext in vectors:
        if des_encrypt_block(plaintext, key) != reference_encrypt(plaintext, key):
            return False
        if des_decrypt_block(ciphertext, key) != reference_decrypt(ciphertext, key):
            return False
    return True
