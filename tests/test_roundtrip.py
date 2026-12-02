"""随机消息加解密往返测试。"""

import random
import unittest

from des import des_ecb_decrypt, des_ecb_encrypt


class RandomRoundtripTest(unittest.TestCase):
    def test_random_messages(self) -> None:
        rng = random.Random(0)
        for _ in range(1000):
            key = rng.randbytes(8)
            plaintext = rng.randbytes(rng.randrange(256))
            ciphertext = des_ecb_encrypt(plaintext, key)
            self.assertEqual(des_ecb_decrypt(ciphertext, key), plaintext)


if __name__ == "__main__":
    unittest.main()
