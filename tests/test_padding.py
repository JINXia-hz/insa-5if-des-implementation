"""消息分组和 PKCS#7 填充测试。"""

import unittest

from des import pad_pkcs7, split_blocks, unpad_pkcs7


class PaddingTest(unittest.TestCase):
    def test_padding_roundtrip(self) -> None:
        for size in range(33):
            data = bytes(range(size))
            with self.subTest(size=size):
                padded = pad_pkcs7(data)
                self.assertEqual(len(padded) % 8, 0)
                self.assertEqual(unpad_pkcs7(padded), data)

    def test_aligned_message_adds_full_block(self) -> None:
        self.assertEqual(pad_pkcs7(b"12345678"), b"12345678" + b"\x08" * 8)

    def test_split_blocks(self) -> None:
        self.assertEqual(split_blocks(b"12345678ABCDEFGH"), [b"12345678", b"ABCDEFGH"])
        self.assertEqual(split_blocks(b""), [])

    def test_invalid_padding_and_blocks(self) -> None:
        for data in (b"", b"1234567", b"12345678", b"1234567\x00", b"123456\x02\x03"):
            with self.subTest(data=data), self.assertRaises(ValueError):
                unpad_pkcs7(data)
        with self.assertRaises(ValueError):
            split_blocks(b"1234567")


if __name__ == "__main__":
    unittest.main()
