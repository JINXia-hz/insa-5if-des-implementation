"""输入输出转换的边界与往返测试。"""

import unittest

from des import (
    bits_to_bytes,
    bits_to_hex,
    bytes_to_bits,
    bytes_to_hex,
    hex_to_bits,
    hex_to_bytes,
)


class ConversionTest(unittest.TestCase):
    def test_bytes_and_bits_roundtrip(self) -> None:
        for data in (b"", b"\x00", b"\x80\x01\xff"):
            with self.subTest(data=data):
                self.assertEqual(bits_to_bytes(bytes_to_bits(data)), data)

    def test_hex_conversions(self) -> None:
        data = bytes.fromhex("00ABff")
        self.assertEqual(bytes_to_hex(data), "00abff")
        self.assertEqual(bytes_to_hex(data, uppercase=True), "00ABFF")
        self.assertEqual(hex_to_bytes("00ABff"), data)
        self.assertEqual(hex_to_bits("80"), [1, 0, 0, 0, 0, 0, 0, 0])
        self.assertEqual(bits_to_hex([1, 0, 1, 0, 0, 1, 0, 1]), "a5")

    def test_invalid_input(self) -> None:
        with self.assertRaises(ValueError):
            bits_to_bytes([0, 1])
        with self.assertRaises(ValueError):
            bits_to_bytes([0, 1, 2, 0, 0, 0, 0, 0])
        with self.assertRaises(ValueError):
            hex_to_bytes("ABC")
        with self.assertRaises(ValueError):
            hex_to_bytes("00 01")


if __name__ == "__main__":
    unittest.main()
