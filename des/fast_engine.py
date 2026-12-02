"""DES 纯 Python 查表加速引擎。

所有查找表均在模块加载时由标准 FIPS 46-3 常量表（IP、IP_INVERSE、S_BOXES、P）
程序化推导，避免硬编码魔数，并保持与逐比特参考实现完全一致的密码学语义：

1. 将 32 位左右半块预循环右移 1 位（使第 32 位位于最高位，第 1~31 位连续排列），
   从而将 E 扩展中相邻两个 S 盒的 10 位公共输入直接切片取出；
2. 将相邻的 8 个 S 盒与 P 盒置换融合为 4 组 10 位输入查表，并按 16 轮子密钥预异或，
   使每轮 Feistel 函数只需 4 次查表与 3 次按位或；
3. 将 IP 与 IP^-1 分别拆分为 8 字节查表并直接输出两个 32 位字，消除逐比特转换与
   64 位大整数拼接开销。
"""

from __future__ import annotations

import struct
from collections.abc import Sequence

from des.constants import IP, IP_INVERSE, P, ROUND_COUNT, S_BOXES

_STRUCT_8B = struct.Struct("8B")
_STRUCT_2I = struct.Struct(">II")


def _ror1_32(value: int) -> int:
    """将 32 位无符号整数循环右移 1 位。"""
    return ((value & 1) << 31) | (value >> 1)


def _build_ip_rotated_tables() -> tuple[
    tuple[tuple[int, ...], ...],
    tuple[tuple[int, ...], ...],
]:
    """由标准 IP 表构建 8 字节查表，并直接输出预右移 1 位的 32 位 L0 与 R0。"""
    left_tables = [[0] * 256 for _ in range(8)]
    right_tables = [[0] * 256 for _ in range(8)]

    for out_pos, in_pos in enumerate(IP):
        in_index = in_pos - 1
        byte_index = in_index // 8
        bit_in_byte = 7 - (in_index % 8)

        if out_pos < 32:
            out_bit = 1 << (31 - out_pos)
            target = left_tables[byte_index]
        else:
            out_bit = 1 << (63 - out_pos)
            target = right_tables[byte_index]

        for byte_val in range(256):
            if (byte_val >> bit_in_byte) & 1:
                target[byte_val] |= out_bit

    return (
        tuple(tuple(_ror1_32(v) for v in table) for table in left_tables),
        tuple(tuple(_ror1_32(v) for v in table) for table in right_tables),
    )


def _build_fp_rotated_tables() -> tuple[
    tuple[tuple[int, ...], ...],
    tuple[tuple[int, ...], ...],
]:
    """由标准 IP_INVERSE 表构建接收预右移 1 位 (R16 || L16) 的 8 字节终置换表。"""
    hi_tables = [[0] * 256 for _ in range(8)]
    lo_tables = [[0] * 256 for _ in range(8)]

    for out_pos, in_pos in enumerate(IP_INVERSE):
        # in_pos ∈ [1, 64] 对应 (R16 || L16) 的 1-based 位序。
        # 当 R16 和 L16 各自循环右移 1 位后，原 0-based 位置 p 移动到 (p + 1) % 32。
        if in_pos <= 32:
            rotated_index = in_pos % 32
        else:
            rotated_index = 32 + ((in_pos - 32) % 32)

        byte_index = rotated_index // 8
        bit_in_byte = 7 - (rotated_index % 8)

        if out_pos < 32:
            out_bit = 1 << (31 - out_pos)
            target = hi_tables[byte_index]
        else:
            out_bit = 1 << (63 - out_pos)
            target = lo_tables[byte_index]

        for byte_val in range(256):
            if (byte_val >> bit_in_byte) & 1:
                target[byte_val] |= out_bit

    return (
        tuple(tuple(table) for table in hi_tables),
        tuple(tuple(table) for table in lo_tables),
    )


def _build_sp_rotated_tables() -> tuple[tuple[int, ...], ...]:
    """由标准 S_BOXES 与 P 表构建 8 个融合 S-P 查找表（输出预右移 1 位）。"""
    tables: list[tuple[int, ...]] = []
    for s_index, box in enumerate(S_BOXES):
        shift_in_32 = 28 - s_index * 4
        table = [0] * 64
        for value in range(64):
            row = ((value & 0x20) >> 4) | (value & 1)
            column = (value >> 1) & 0x0F
            s_out = box[row * 16 + column] << shift_in_32
            p_out = 0
            for out_pos, in_pos in enumerate(P):
                if (s_out >> (32 - in_pos)) & 1:
                    p_out |= 1 << (31 - out_pos)
            table[value] = _ror1_32(p_out)
        tables.append(tuple(table))
    return tuple(tables)


IP_L_TABLES, IP_R_TABLES = _build_ip_rotated_tables()
FP_HI_TABLES, FP_LO_TABLES = _build_fp_rotated_tables()
SP_TABLES = _build_sp_rotated_tables()

RoundPairTables = tuple[
    tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...], tuple[int, ...]],
    ...,
]


def build_round_pair_tables(subkeys: Sequence[int]) -> RoundPairTables:
    """将 16 轮 48 位子密钥与 S-P 表预融合为 16×4 组 1024 项查表。"""
    if len(subkeys) != ROUND_COUNT:
        raise ValueError("必须提供 16 个子密钥")

    rounds: list[
        tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...], tuple[int, ...]]
    ] = []
    for subkey in subkeys:
        ks = [(subkey >> (42 - 6 * i)) & 0x3F for i in range(8)]
        pair_tables = []
        for pair in range(4):
            sp_a = SP_TABLES[2 * pair]
            sp_b = SP_TABLES[2 * pair + 1]
            ka = ks[2 * pair]
            kb = ks[2 * pair + 1]
            # 相邻两个 S 盒共享中间 2 位，共依赖 10 位输入：高 6 位进 S_{2p}，低 6 位进 S_{2p+1}
            tbl = tuple(
                sp_a[(x >> 4) ^ ka] | sp_b[(x & 0x3F) ^ kb] for x in range(1024)
            )
            pair_tables.append(tbl)
        rounds.append(
            (pair_tables[0], pair_tables[1], pair_tables[2], pair_tables[3])
        )
    return tuple(rounds)


def crypt_block_fast(block: bytes, subkeys: Sequence[int]) -> bytes:
    """使用预计算 IP / SP / FP 表加密或解密单个 64 位分组。"""
    if len(block) != 8:
        raise ValueError("DES 分组必须是 8 字节")

    il0, il1, il2, il3, il4, il5, il6, il7 = IP_L_TABLES
    ir0, ir1, ir2, ir3, ir4, ir5, ir6, ir7 = IP_R_TABLES
    fh0, fh1, fh2, fh3, fh4, fh5, fh6, fh7 = FP_HI_TABLES
    fl0, fl1, fl2, fl3, fl4, fl5, fl6, fl7 = FP_LO_TABLES
    sp0, sp1, sp2, sp3, sp4, sp5, sp6, sp7 = SP_TABLES

    b0, b1, b2, b3, b4, b5, b6, b7 = block
    left = il0[b0] | il1[b1] | il2[b2] | il3[b3] | il4[b4] | il5[b5] | il6[b6] | il7[b7]
    right = ir0[b0] | ir1[b1] | ir2[b2] | ir3[b3] | ir4[b4] | ir5[b5] | ir6[b6] | ir7[b7]

    for k in subkeys:
        f = (
            sp0[(right >> 26) ^ ((k >> 42) & 0x3F)]
            | sp1[((right >> 22) ^ (k >> 36)) & 0x3F]
            | sp2[((right >> 18) ^ (k >> 30)) & 0x3F]
            | sp3[((right >> 14) ^ (k >> 24)) & 0x3F]
            | sp4[((right >> 10) ^ (k >> 18)) & 0x3F]
            | sp5[((right >> 6) ^ (k >> 12)) & 0x3F]
            | sp6[((right >> 2) ^ (k >> 6)) & 0x3F]
            | sp7[((((right & 0x0F) << 2) | (right >> 30)) ^ k) & 0x3F]
        )
        left, right = right, left ^ f

    # 16 轮结束后左右交换形成 (R16 || L16)
    r0, r1, r2, r3 = right >> 24, (right >> 16) & 0xFF, (right >> 8) & 0xFF, right & 0xFF
    l0, l1, l2, l3 = left >> 24, (left >> 16) & 0xFF, (left >> 8) & 0xFF, left & 0xFF
    hi = fh0[r0] | fh1[r1] | fh2[r2] | fh3[r3] | fh4[l0] | fh5[l1] | fh6[l2] | fh7[l3]
    lo = fl0[r0] | fl1[r1] | fl2[r2] | fl3[r3] | fl4[l0] | fl5[l1] | fl6[l2] | fl7[l3]
    return _STRUCT_2I.pack(hi, lo)


def crypt_ecb_fast(data: bytes, subkeys: Sequence[int]) -> bytes:
    """以 ECB 模式批量加解密定长消息（输入长度必须为 8 的整数倍）。"""
    length = len(data)
    if length % 8 != 0:
        raise ValueError("消息长度必须是分组长度的整数倍")
    if length == 0:
        return b""

    # 小消息（< 32768 字节 / 4096 分组）直接使用 8 表 SP 引擎，避免构建 16×4×1024 轮表的固定开销
    if length < 32768:
        il0, il1, il2, il3, il4, il5, il6, il7 = IP_L_TABLES
        ir0, ir1, ir2, ir3, ir4, ir5, ir6, ir7 = IP_R_TABLES
        fh0, fh1, fh2, fh3, fh4, fh5, fh6, fh7 = FP_HI_TABLES
        fl0, fl1, fl2, fl3, fl4, fl5, fl6, fl7 = FP_LO_TABLES
        sp0, sp1, sp2, sp3, sp4, sp5, sp6, sp7 = SP_TABLES
        split_keys = tuple(
            (
                (k >> 42) & 0x3F,
                (k >> 36) & 0x3F,
                (k >> 30) & 0x3F,
                (k >> 24) & 0x3F,
                (k >> 18) & 0x3F,
                (k >> 12) & 0x3F,
                (k >> 6) & 0x3F,
                k & 0x3F,
            )
            for k in subkeys
        )
        out = bytearray(length)
        pack_into = _STRUCT_2I.pack_into
        off = 0
        for b0, b1, b2, b3, b4, b5, b6, b7 in _STRUCT_8B.iter_unpack(data):
            l = il0[b0] | il1[b1] | il2[b2] | il3[b3] | il4[b4] | il5[b5] | il6[b6] | il7[b7]
            r = ir0[b0] | ir1[b1] | ir2[b2] | ir3[b3] | ir4[b4] | ir5[b5] | ir6[b6] | ir7[b7]
            for k0, k1, k2, k3, k4, k5, k6, k7 in split_keys:
                f = (
                    sp0[(r >> 26) ^ k0]
                    | sp1[((r >> 22) & 0x3F) ^ k1]
                    | sp2[((r >> 18) & 0x3F) ^ k2]
                    | sp3[((r >> 14) & 0x3F) ^ k3]
                    | sp4[((r >> 10) & 0x3F) ^ k4]
                    | sp5[((r >> 6) & 0x3F) ^ k5]
                    | sp6[((r >> 2) & 0x3F) ^ k6]
                    | sp7[((((r & 0x0F) << 2) | (r >> 30)) ^ k7)]
                )
                l, r = r, l ^ f
            r0 = r >> 24
            r1 = (r >> 16) & 0xFF
            r2 = (r >> 8) & 0xFF
            r3 = r & 0xFF
            l0 = l >> 24
            l1 = (l >> 16) & 0xFF
            l2 = (l >> 8) & 0xFF
            l3 = l & 0xFF
            hi = fh0[r0] | fh1[r1] | fh2[r2] | fh3[r3] | fh4[l0] | fh5[l1] | fh6[l2] | fh7[l3]
            lo = fl0[r0] | fl1[r1] | fl2[r2] | fl3[r3] | fl4[l0] | fl5[l1] | fl6[l2] | fl7[l3]
            pack_into(out, off, hi, lo)
            off += 8
        return bytes(out)

    il0, il1, il2, il3, il4, il5, il6, il7 = IP_L_TABLES
    ir0, ir1, ir2, ir3, ir4, ir5, ir6, ir7 = IP_R_TABLES
    fh0, fh1, fh2, fh3, fh4, fh5, fh6, fh7 = FP_HI_TABLES
    fl0, fl1, fl2, fl3, fl4, fl5, fl6, fl7 = FP_LO_TABLES

    (
        (t00, t01, t02, t03),
        (t10, t11, t12, t13),
        (t20, t21, t22, t23),
        (t30, t31, t32, t33),
        (t40, t41, t42, t43),
        (t50, t51, t52, t53),
        (t60, t61, t62, t63),
        (t70, t71, t72, t73),
        (t80, t81, t82, t83),
        (t90, t91, t92, t93),
        (ta0, ta1, ta2, ta3),
        (tb0, tb1, tb2, tb3),
        (tc0, tc1, tc2, tc3),
        (td0, td1, td2, td3),
        (te0, te1, te2, te3),
        (tf0, tf1, tf2, tf3),
    ) = build_round_pair_tables(subkeys)

    out = bytearray(length)
    pack_into = _STRUCT_2I.pack_into
    off = 0

    for b0, b1, b2, b3, b4, b5, b6, b7 in _STRUCT_8B.iter_unpack(data):
        l = il0[b0] | il1[b1] | il2[b2] | il3[b3] | il4[b4] | il5[b5] | il6[b6] | il7[b7]
        r = ir0[b0] | ir1[b1] | ir2[b2] | ir3[b3] | ir4[b4] | ir5[b5] | ir6[b6] | ir7[b7]

        # 展开的 16 轮 Feistel 交替更新（奇数轮更新 l，偶数轮更新 r），省去每轮变量交换
        l ^= t00[r >> 22] | t01[(r >> 14) & 0x3FF] | t02[(r >> 6) & 0x3FF] | t03[((r & 0xFF) << 2) | (r >> 30)]
        r ^= t10[l >> 22] | t11[(l >> 14) & 0x3FF] | t12[(l >> 6) & 0x3FF] | t13[((l & 0xFF) << 2) | (l >> 30)]
        l ^= t20[r >> 22] | t21[(r >> 14) & 0x3FF] | t22[(r >> 6) & 0x3FF] | t23[((r & 0xFF) << 2) | (r >> 30)]
        r ^= t30[l >> 22] | t31[(l >> 14) & 0x3FF] | t32[(l >> 6) & 0x3FF] | t33[((l & 0xFF) << 2) | (l >> 30)]
        l ^= t40[r >> 22] | t41[(r >> 14) & 0x3FF] | t42[(r >> 6) & 0x3FF] | t43[((r & 0xFF) << 2) | (r >> 30)]
        r ^= t50[l >> 22] | t51[(l >> 14) & 0x3FF] | t52[(l >> 6) & 0x3FF] | t53[((l & 0xFF) << 2) | (l >> 30)]
        l ^= t60[r >> 22] | t61[(r >> 14) & 0x3FF] | t62[(r >> 6) & 0x3FF] | t63[((r & 0xFF) << 2) | (r >> 30)]
        r ^= t70[l >> 22] | t71[(l >> 14) & 0x3FF] | t72[(l >> 6) & 0x3FF] | t73[((l & 0xFF) << 2) | (l >> 30)]
        l ^= t80[r >> 22] | t81[(r >> 14) & 0x3FF] | t82[(r >> 6) & 0x3FF] | t83[((r & 0xFF) << 2) | (r >> 30)]
        r ^= t90[l >> 22] | t91[(l >> 14) & 0x3FF] | t92[(l >> 6) & 0x3FF] | t93[((l & 0xFF) << 2) | (l >> 30)]
        l ^= ta0[r >> 22] | ta1[(r >> 14) & 0x3FF] | ta2[(r >> 6) & 0x3FF] | ta3[((r & 0xFF) << 2) | (r >> 30)]
        r ^= tb0[l >> 22] | tb1[(l >> 14) & 0x3FF] | tb2[(l >> 6) & 0x3FF] | tb3[((l & 0xFF) << 2) | (l >> 30)]
        l ^= tc0[r >> 22] | tc1[(r >> 14) & 0x3FF] | tc2[(r >> 6) & 0x3FF] | tc3[((r & 0xFF) << 2) | (r >> 30)]
        r ^= td0[l >> 22] | td1[(l >> 14) & 0x3FF] | td2[(l >> 6) & 0x3FF] | td3[((l & 0xFF) << 2) | (l >> 30)]
        l ^= te0[r >> 22] | te1[(r >> 14) & 0x3FF] | te2[(r >> 6) & 0x3FF] | te3[((r & 0xFF) << 2) | (r >> 30)]
        r ^= tf0[l >> 22] | tf1[(l >> 14) & 0x3FF] | tf2[(l >> 6) & 0x3FF] | tf3[((l & 0xFF) << 2) | (l >> 30)]

        # 交替更新 16 轮后 r = R16、l = L16，直接按 (R16 || L16) 执行终置换 IP^-1
        r0 = r >> 24
        r1 = (r >> 16) & 0xFF
        r2 = (r >> 8) & 0xFF
        r3 = r & 0xFF
        l0 = l >> 24
        l1 = (l >> 16) & 0xFF
        l2 = (l >> 8) & 0xFF
        l3 = l & 0xFF
        hi = fh0[r0] | fh1[r1] | fh2[r2] | fh3[r3] | fh4[l0] | fh5[l1] | fh6[l2] | fh7[l3]
        lo = fl0[r0] | fl1[r1] | fl2[r2] | fl3[r3] | fl4[l0] | fl5[l1] | fl6[l2] | fl7[l3]
        pack_into(out, off, hi, lo)
        off += 8

    return bytes(out)
