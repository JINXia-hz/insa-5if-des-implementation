"""DES 性能评估（Section 4）与 Crypto.Cipher.DES 库对比实验（Section 5）。"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import random
import statistics
import sys
from pathlib import Path
from time import perf_counter
from typing import Any

from Crypto.Cipher import DES as LibDES

from des import des_ecb_decrypt, des_ecb_encrypt

DEFAULT_KEY = bytes.fromhex("133457799BBCDFF1")
DEFAULT_EXPONENTS = tuple(range(10, 27))  # 2^10 (1 KiB) .. 2^26 (64 MiB)
REFERENCE_EXPONENTS = (10, 11, 12, 13, 14)  # 逐比特参考引擎采样点


def benchmark(
    *,
    message_size: int = 1024 * 1024,
    iterations: int = 5,
) -> dict[str, float]:
    """保留原有单规模性能接口：测量 ECB 加解密耗时与吞吐量。"""
    if message_size < 0:
        raise ValueError("消息长度不能为负数")
    if iterations <= 0:
        raise ValueError("测试轮数必须为正整数")

    key = DEFAULT_KEY
    message = bytes(index % 256 for index in range(message_size))

    start = perf_counter()
    for _ in range(iterations):
        ciphertext = des_ecb_encrypt(message, key)
    encryption_seconds = perf_counter() - start

    start = perf_counter()
    for _ in range(iterations):
        plaintext = des_ecb_decrypt(ciphertext, key)
    decryption_seconds = perf_counter() - start

    if plaintext != message:
        raise RuntimeError("性能测试中的加解密往返结果不一致")

    total_size = message_size * iterations
    return {
        "message_size_bytes": float(message_size),
        "iterations": float(iterations),
        "encryption_seconds_total": encryption_seconds,
        "decryption_seconds_total": decryption_seconds,
        "encryption_seconds_per_iteration": encryption_seconds / iterations,
        "decryption_seconds_per_iteration": decryption_seconds / iterations,
        "encryption_mib_per_second": total_size / (1024 * 1024) / encryption_seconds,
        "decryption_mib_per_second": total_size / (1024 * 1024) / decryption_seconds,
    }


def _custom_repeats_for_exponent(exp: int) -> int:
    if exp <= 13:
        return 5
    if exp <= 17:
        return 3
    return 1


def _lib_repeats_for_exponent(exp: int) -> int:
    if exp <= 17:
        return 20
    if exp <= 22:
        return 5
    return 3


def _format_size(size_bytes: int) -> str:
    if size_bytes >= 1 << 20:
        return f"{size_bytes // (1 << 20)} MiB"
    return f"{size_bytes // (1 << 10)} KiB"


def run_scaling_and_library_benchmark(
    *,
    exponents: tuple[int, ...] = DEFAULT_EXPONENTS,
    reference_exponents: tuple[int, ...] = REFERENCE_EXPONENTS,
    key: bytes = DEFAULT_KEY,
    seed: int = 2026,
    output_dir: Path | None = None,
    verbose: bool = True,
) -> dict[str, Any]:
    """执行 Section 4 & 5 全量实验（2^10..2^26 字节）并验证密文一致性。"""
    max_size = 1 << max(exponents)
    rng = random.Random(seed)
    master_plaintext = rng.randbytes(max_size)

    # 预热两种实现，减少首次调用缓存冷启动噪声
    warmup = master_plaintext[:1024]
    _ = des_ecb_encrypt(warmup, key, padding=False)
    _ = LibDES.new(key, LibDES.MODE_ECB).encrypt(warmup)

    records: list[dict[str, Any]] = []

    if verbose:
        print(
            f"{'Size':>10} | {'Blocks':>10} | {'Custom (s)':>11} | "
            f"{'Custom MiB/s':>12} | {'Custom us/blk':>13} | "
            f"{'Lib (s)':>10} | {'Lib MiB/s':>10} | {'Speedup':>8} | {'Match':>5}",
            flush=True,
        )
        print("-" * 112, flush=True)

    for exp in exponents:
        size = 1 << exp
        num_blocks = size // 8
        plaintext = master_plaintext[:size]

        # 1. 自研 DES（纯 Python 查表引擎）计时
        c_repeats = _custom_repeats_for_exponent(exp)
        c_times: list[float] = []
        custom_ct = b""
        for _ in range(c_repeats):
            t0 = perf_counter()
            custom_ct = des_ecb_encrypt(plaintext, key, padding=False, engine="fast")
            c_times.append(perf_counter() - t0)
        c_mean = statistics.mean(c_times)
        c_std = statistics.stdev(c_times) if len(c_times) > 1 else 0.0

        # 2. PyCryptodome Crypto.Cipher.DES 计时
        l_repeats = _lib_repeats_for_exponent(exp)
        l_times: list[float] = []
        lib_ct = b""
        for _ in range(l_repeats):
            t0 = perf_counter()
            lib_ct = LibDES.new(key, LibDES.MODE_ECB).encrypt(plaintext)
            l_times.append(perf_counter() - t0)
        l_mean = statistics.mean(l_times)
        l_std = statistics.stdev(l_times) if len(l_times) > 1 else 0.0

        # 3. 逐字节密文一致性验证（Section 5 核心要求）
        ciphertext_match = custom_ct == lib_ct
        if not ciphertext_match:
            raise RuntimeError(f"在消息大小 2^{exp} 字节处，自研实现与库实现密文不一致！")

        # 对较小规模额外验证自研解密往返（大规模已由全量字节匹配与单元测试覆盖）
        decrypt_verified = False
        if exp <= 18:
            recovered = des_ecb_decrypt(custom_ct, key, unpadding=False, engine="fast")
            if recovered != plaintext:
                raise RuntimeError(f"在消息大小 2^{exp} 字节处，自研解密往返失败！")
            decrypt_verified = True

        ct_sha256 = hashlib.sha256(custom_ct).hexdigest()[:16]

        c_mib_s = (size / (1 << 20)) / c_mean
        c_kib_s = (size / (1 << 10)) / c_mean
        c_us_per_block = (c_mean / num_blocks) * 1e6

        l_mib_s = (size / (1 << 20)) / l_mean
        l_kib_s = (size / (1 << 10)) / l_mean
        l_us_per_block = (l_mean / num_blocks) * 1e6

        speedup = c_mean / l_mean

        row = {
            "exponent": exp,
            "size_label": f"2^{exp}",
            "size_human": _format_size(size),
            "size_bytes": size,
            "num_blocks": num_blocks,
            "custom_repeats": c_repeats,
            "custom_time_s": c_mean,
            "custom_time_std_s": c_std,
            "custom_throughput_kib_s": c_kib_s,
            "custom_throughput_mib_s": c_mib_s,
            "custom_time_per_block_us": c_us_per_block,
            "lib_repeats": l_repeats,
            "lib_time_s": l_mean,
            "lib_time_std_s": l_std,
            "lib_throughput_kib_s": l_kib_s,
            "lib_throughput_mib_s": l_mib_s,
            "lib_time_per_block_us": l_us_per_block,
            "speedup_lib_over_custom": speedup,
            "ciphertext_match": ciphertext_match,
            "decrypt_roundtrip_verified": decrypt_verified,
            "ciphertext_sha256_prefix": ct_sha256,
        }
        records.append(row)

        if verbose:
            print(
                f"{row['size_human']:>10} | {num_blocks:>10,d} | {c_mean:>11.6f} | "
                f"{c_mib_s:>12.4f} | {c_us_per_block:>13.3f} | "
                f"{l_mean:>10.6f} | {l_mib_s:>10.2f} | {speedup:>7.1f}x | "
                f"{'PASS' if ciphertext_match else 'FAIL':>5}",
                flush=True,
            )

    # 4. 逐比特参考实现（原始算法）采样对照，用于量化纯 Python 查表优化的收益
    reference_records: list[dict[str, Any]] = []
    if reference_exponents:
        if verbose:
            print("\nBenchmarking bit-level reference engine (baseline)...", flush=True)
        for exp in reference_exponents:
            size = 1 << exp
            num_blocks = size // 8
            plaintext = master_plaintext[:size]
            t0 = perf_counter()
            ref_ct = des_ecb_encrypt(plaintext, key, padding=False, engine="reference")
            ref_time = perf_counter() - t0
            lib_ct = LibDES.new(key, LibDES.MODE_ECB).encrypt(plaintext)
            if ref_ct != lib_ct:
                raise RuntimeError(f"逐比特参考引擎在 2^{exp} 字节处与库实现不一致！")
            ref_row = {
                "exponent": exp,
                "size_human": _format_size(size),
                "size_bytes": size,
                "num_blocks": num_blocks,
                "reference_time_s": ref_time,
                "reference_throughput_kib_s": (size / 1024) / ref_time,
                "reference_throughput_mib_s": (size / (1 << 20)) / ref_time,
                "reference_time_per_block_us": (ref_time / num_blocks) * 1e6,
            }
            reference_records.append(ref_row)
            if verbose:
                print(
                    f"  ref 2^{exp} ({ref_row['size_human']}): {ref_time:.4f}s | "
                    f"{ref_row['reference_throughput_kib_s']:.2f} KiB/s | "
                    f"{ref_row['reference_time_per_block_us']:.1f} us/blk",
                    flush=True,
                )

    result = {
        "metadata": {
            "python_version": sys.version.split()[0],
            "platform": platform.platform(),
            "processor": platform.processor(),
            "key_hex": key.hex().upper(),
            "mode": "ECB (no padding, exact 8-byte multiples)",
            "seed": seed,
            "exponents": list(exponents),
        },
        "results": records,
        "reference_baseline": reference_records,
    }

    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        json_path = output_dir / "benchmark_results.json"
        csv_path = output_dir / "benchmark_results.csv"

        json_path.write_text(
            json.dumps(result, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

        fieldnames = list(records[0].keys())
        with csv_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(records)

        if verbose:
            print(f"\nSaved JSON to: {json_path}", flush=True)
            print(f"Saved CSV  to: {csv_path}", flush=True)

    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Run DES Section 4 & 5 benchmarks.")
    parser.add_argument("--min-exp", type=int, default=10, help="Minimum log2 size (default: 10)")
    parser.add_argument("--max-exp", type=int, default=26, help="Maximum log2 size (default: 26)")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("results"),
        help="Directory to write JSON/CSV outputs (default: results)",
    )
    parser.add_argument(
        "--skip-reference",
        action="store_true",
        help="Skip bit-level reference baseline sampling",
    )
    args = parser.parse_args()

    exponents = tuple(range(args.min_exp, args.max_exp + 1))
    ref_exps = () if args.skip_reference else tuple(e for e in REFERENCE_EXPONENTS if e <= args.max_exp)

    run_scaling_and_library_benchmark(
        exponents=exponents,
        reference_exponents=ref_exps,
        output_dir=args.output_dir,
        verbose=True,
    )


if __name__ == "__main__":
    main()
