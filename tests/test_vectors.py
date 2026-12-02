"""DES 标准测试向量、密码学性质及双引擎一致性测试。"""

import unittest

from des import (
    des_decrypt_block,
    des_decrypt_block_reference,
    des_encrypt_block,
    des_encrypt_block_reference,
)


class StandardVectorTest(unittest.TestCase):
    # (plaintext, key, expected_ciphertext)
    # 来源：FIPS 46-3 / NBS Special Publication 500-20 标准验证向量
    VECTORS = (
        (
            bytes.fromhex("0123456789ABCDEF"),
            bytes.fromhex("133457799BBCDFF1"),
            bytes.fromhex("85E813540F0AB405"),
        ),
        (
            bytes.fromhex("0000000000000000"),
            bytes.fromhex("0000000000000000"),
            bytes.fromhex("8CA64DE9C1B123A7"),
        ),
        (
            bytes.fromhex("FFFFFFFFFFFFFFFF"),
            bytes.fromhex("FFFFFFFFFFFFFFFF"),
            bytes.fromhex("7359B2163E4EDC58"),
        ),
        (
            bytes.fromhex("8787878787878787"),
            bytes.fromhex("0E329232EA6D0D73"),
            bytes.fromhex("0000000000000000"),
        ),
        (
            bytes.fromhex("4E6F772069732074"),  # b"Now is t"
            bytes.fromhex("0123456789ABCDEF"),
            bytes.fromhex("3FA40E8A984D4815"),
        ),
        (
            bytes.fromhex("8000000000000000"),
            bytes.fromhex("0101010101010101"),
            bytes.fromhex("95F8A5E5DD31D900"),
        ),
        (
            bytes.fromhex("0000000000000001"),
            bytes.fromhex("0101010101010101"),
            bytes.fromhex("166B40B44ABA4BD6"),
        ),
    )

    def test_standard_vectors_fast_and_reference(self) -> None:
        for plaintext, key, ciphertext in self.VECTORS:
            with self.subTest(plaintext=plaintext.hex(), key=key.hex()):
                self.assertEqual(des_encrypt_block(plaintext, key), ciphertext)
                self.assertEqual(des_decrypt_block(ciphertext, key), plaintext)
                self.assertEqual(des_encrypt_block_reference(plaintext, key), ciphertext)
                self.assertEqual(des_decrypt_block_reference(ciphertext, key), plaintext)

    def test_complementation_property(self) -> None:
        """验证 DES 经典补码性质：E(~K, ~P) == ~E(K, P)。"""
        plaintext = bytes.fromhex("0123456789ABCDEF")
        key = bytes.fromhex("133457799BBCDFF1")
        inv_plaintext = bytes(b ^ 0xFF for b in plaintext)
        inv_key = bytes(b ^ 0xFF for b in key)

        ciphertext = des_encrypt_block(plaintext, key)
        inv_ciphertext = bytes(b ^ 0xFF for b in ciphertext)
        self.assertEqual(des_encrypt_block(inv_plaintext, inv_key), inv_ciphertext)

    def test_weak_key_involution(self) -> None:
        """验证弱密钥满足对合性质：E(K, E(K, P)) == P。"""
        weak_keys = (
            bytes.fromhex("0101010101010101"),
            bytes.fromhex("FEFEFEFEFEFEFEFE"),
            bytes.fromhex("1F1F1F1F0E0E0E0E"),
            bytes.fromhex("E0E0E0E0F1F1F1F1"),
        )
        plaintext = bytes.fromhex("0123456789ABCDEF")
        for key in weak_keys:
            with self.subTest(weak_key=key.hex()):
                once = des_encrypt_block(plaintext, key)
                twice = des_encrypt_block(once, key)
                self.assertEqual(twice, plaintext)

    def test_parity_bits_ignored(self) -> None:
        """验证 DES 主密钥每字节最低位（奇偶校验位）不影响加密结果。"""
        plaintext = bytes.fromhex("0123456789ABCDEF")
        key_a = bytes.fromhex("133457799BBCDFF1")
        key_b = bytes(b ^ 0x01 for b in key_a)  # 翻转每字节最低有效位
        self.assertEqual(
            des_encrypt_block(plaintext, key_a),
            des_encrypt_block(plaintext, key_b),
        )


if __name__ == "__main__":
    unittest.main()
