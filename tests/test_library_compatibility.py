"""与 Crypto.Cipher.DES（PyCryptodome）标准库交叉验证测试。"""

import random
import unittest

from Crypto.Cipher import DES as LibDES
from Crypto.Util.Padding import pad as lib_pad

from des import (
    des_decrypt_block,
    des_decrypt_block_reference,
    des_ecb_decrypt,
    des_ecb_encrypt,
    des_encrypt_block,
    des_encrypt_block_reference,
)
from experiments.validation import cross_validate_with_library


class LibraryCompatibilityTest(unittest.TestCase):
    def test_single_block_cross_validation(self) -> None:
        rng = random.Random(2026)
        vectors = []
        for _ in range(50):
            key = rng.randbytes(8)
            pt = rng.randbytes(8)
            ct = LibDES.new(key, LibDES.MODE_ECB).encrypt(pt)
            vectors.append((pt, key, ct))

        ok = cross_validate_with_library(
            lambda data, key: LibDES.new(key, LibDES.MODE_ECB).encrypt(data),
            lambda data, key: LibDES.new(key, LibDES.MODE_ECB).decrypt(data),
            vectors,
        )
        self.assertTrue(ok)

        # 同时核对逐比特参考实现与标准库一致
        for pt, key, ct in vectors[:10]:
            self.assertEqual(des_encrypt_block_reference(pt, key), ct)
            self.assertEqual(des_decrypt_block_reference(ct, key), pt)
            self.assertEqual(des_encrypt_block(pt, key), ct)
            self.assertEqual(des_decrypt_block(ct, key), pt)

    def test_ecb_unpadded_matches_library_across_thresholds(self) -> None:
        """覆盖小消息（8表 SP 路径）和大消息（16×4 轮对表路径）与标准库的一致性。"""
        rng = random.Random(42)
        key = bytes.fromhex("133457799BBCDFF1")
        lib_cipher = LibDES.new(key, LibDES.MODE_ECB)

        # 覆盖 0B, 8B, 64B, 1024B (2^10), 4096B (2^12), 32768B (2^15), 65536B (2^16)
        for size in (0, 8, 64, 1024, 4096, 32768, 65536):
            plaintext = rng.randbytes(size)
            with self.subTest(size=size):
                my_ct = des_ecb_encrypt(plaintext, key, padding=False)
                lib_ct = lib_cipher.encrypt(plaintext) if size > 0 else b""
                self.assertEqual(my_ct, lib_ct)
                self.assertEqual(des_ecb_decrypt(my_ct, key, unpadding=False), plaintext)

    def test_ecb_padded_edge_cases_match_library(self) -> None:
        """覆盖空输入、奇数长度、重复模式和二进制数据等边界场景。"""
        key = bytes.fromhex("0123456789ABCDEF")
        lib_cipher = LibDES.new(key, LibDES.MODE_ECB)
        samples = (
            b"",
            b"A",
            b"odd-len",
            b"12345678",
            b"A" * 100,
            bytes(range(256)),
            b"\x00" * 4097,
        )
        for plaintext in samples:
            with self.subTest(length=len(plaintext)):
                my_ct = des_ecb_encrypt(plaintext, key, padding=True)
                lib_ct = lib_cipher.encrypt(lib_pad(plaintext, 8))
                self.assertEqual(my_ct, lib_ct)
                self.assertEqual(des_ecb_decrypt(my_ct, key, unpadding=True), plaintext)

    def test_fast_and_reference_ecb_match(self) -> None:
        """验证 fast 引擎与 reference 逐比特引擎在 ECB 模式下结果完全一致。"""
        key = bytes.fromhex("133457799BBCDFF1")
        plaintext = bytes((i * 37 + 11) & 0xFF for i in range(128))
        ct_fast = des_ecb_encrypt(plaintext, key, padding=False, engine="fast")
        ct_ref = des_ecb_encrypt(plaintext, key, padding=False, engine="reference")
        self.assertEqual(ct_fast, ct_ref)
        self.assertEqual(
            des_ecb_decrypt(ct_fast, key, unpadding=False, engine="reference"),
            plaintext,
        )


if __name__ == "__main__":
    unittest.main()
