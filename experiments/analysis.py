"""密文字节频率和 S 盒密码学性质分析。"""

from collections import Counter
from collections.abc import Sequence

from des.constants import S_BOXES


def frequency_analysis(data: bytes) -> dict[int, float]:
    """统计 256 种字节的归一化频率，供明文与密文对比。"""
    if not data:
        raise ValueError("频率分析的消息不能为空")
    counts = Counter(data)
    return {value: counts[value] / len(data) for value in range(256)}


def _sbox_value(box: Sequence[int], value: int) -> int:
    row = ((value & 0b100000) >> 4) | (value & 1)
    column = (value >> 1) & 0b1111
    return box[row * 16 + column]


def _boolean_nonlinearity(box: Sequence[int], output_bit: int) -> int:
    walsh = [
        1 if (_sbox_value(box, value) >> output_bit) & 1 else -1
        for value in range(64)
    ]
    step = 1
    while step < 64:
        for offset in range(0, 64, step * 2):
            for index in range(step):
                left = walsh[offset + index]
                right = walsh[offset + index + step]
                walsh[offset + index] = left + right
                walsh[offset + index + step] = left - right
        step *= 2
    return (64 - max(abs(value) for value in walsh)) // 2


def sbox_cryptographic_analysis() -> dict[str, object]:
    """计算 8 个 S 盒的非线性、严格雪崩概率矩阵和差分分布表。"""
    nonlinearity = []
    avalanche_probabilities = []
    differential_distributions = []

    for box in S_BOXES:
        nonlinearity.append([_boolean_nonlinearity(box, bit) for bit in range(4)])

        avalanche = []
        for input_bit in range(6):
            mask = 1 << (5 - input_bit)
            probabilities = []
            for output_bit in range(4):
                changes = sum(
                    ((_sbox_value(box, value) ^ _sbox_value(box, value ^ mask))
                     >> output_bit) & 1
                    for value in range(64)
                )
                probabilities.append(changes / 64)
            avalanche.append(probabilities)
        avalanche_probabilities.append(avalanche)

        distribution = []
        for input_difference in range(64):
            row = [0] * 64
            for value in range(64):
                output_difference = _sbox_value(box, value) ^ _sbox_value(
                    box, value ^ input_difference
                )
                row[output_difference] += 1
            distribution.append(row)
        differential_distributions.append(distribution)

    return {
        "nonlinearity": nonlinearity,
        "avalanche_probabilities": avalanche_probabilities,
        "differential_distributions": differential_distributions,
    }
