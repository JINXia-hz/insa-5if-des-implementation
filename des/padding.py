"""消息分组与 PKCS#7 填充。"""

from des.constants import BLOCK_SIZE


def _validate_block_size(block_size: int) -> None:
    if not 1 <= block_size <= 255:
        raise ValueError("分组长度必须位于 1 到 255 字节之间")


def split_blocks(data: bytes, block_size: int = BLOCK_SIZE) -> list[bytes]:
    """将消息划分为定长分组；存在不完整分组时抛出异常。"""
    _validate_block_size(block_size)
    if len(data) % block_size != 0:
        raise ValueError("消息长度必须是分组长度的整数倍")
    return [
        data[offset : offset + block_size]
        for offset in range(0, len(data), block_size)
    ]


def pad_pkcs7(data: bytes, block_size: int = BLOCK_SIZE) -> bytes:
    """将任意长度消息填充到分组长度的整数倍。"""
    _validate_block_size(block_size)
    padding_length = block_size - len(data) % block_size
    return data + bytes([padding_length]) * padding_length


def unpad_pkcs7(data: bytes, block_size: int = BLOCK_SIZE) -> bytes:
    """移除并严格校验 PKCS#7 填充。"""
    _validate_block_size(block_size)
    if not data or len(data) % block_size != 0:
        raise ValueError("填充消息必须非空且长度是分组长度的整数倍")

    padding_length = data[-1]
    if not 1 <= padding_length <= block_size:
        raise ValueError("无效的 PKCS#7 填充长度")
    if data[-padding_length:] != bytes([padding_length]) * padding_length:
        raise ValueError("无效的 PKCS#7 填充内容")
    return data[:-padding_length]
