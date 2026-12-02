"""基础运算和子密钥调度测试。"""

import unittest

from des import generate_subkeys, left_rotate, permute


class OperationTest(unittest.TestCase):
    def test_permute(self) -> None:
        self.assertEqual(permute([1, 0, 1, 1], [4, 1, 1, 2]), [1, 1, 1, 0])
        with self.assertRaises(ValueError):
            permute([0, 1], [3])
        with self.assertRaises(ValueError):
            permute([0, 2], [1])

    def test_left_rotate(self) -> None:
        self.assertEqual(left_rotate(0b1101, 4, 1), 0b1011)
        self.assertEqual(left_rotate(0b1101, 4, 4), 0b1101)
        with self.assertRaises(ValueError):
            left_rotate(16, 4, 1)

    def test_standard_subkeys(self) -> None:
        subkeys = generate_subkeys(bytes.fromhex("133457799BBCDFF1"))
        self.assertEqual(len(subkeys), 16)
        self.assertEqual(subkeys[0], 0x1B02EFFC7072)
        self.assertEqual(subkeys[-1], 0xCB3D8B0E17F5)


if __name__ == "__main__":
    unittest.main()
