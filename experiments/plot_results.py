"""根据 benchmark_results.json 生成 Section 4 & 5 论文级图表。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def _configure_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10.5,
            "axes.titlesize": 12,
            "axes.titleweight": "bold",
            "axes.labelsize": 10.5,
            "axes.grid": True,
            "grid.alpha": 0.3,
            "grid.linestyle": "--",
            "legend.frameon": True,
            "legend.framealpha": 0.92,
            "figure.dpi": 150,
            "savefig.dpi": 300,
            "savefig.bbox": "tight",
        }
    )


def generate_plots(results_json: Path, output_dir: Path) -> list[Path]:
    _configure_style()
    payload = json.loads(results_json.read_text(encoding="utf-8"))
    rows = payload["results"]
    ref_rows = payload.get("reference_baseline", [])

    exps = np.array([r["exponent"] for r in rows], dtype=int)
    sizes = np.array([r["size_bytes"] for r in rows], dtype=float)
    custom_t = np.array([r["custom_time_s"] for r in rows], dtype=float)
    custom_mib = np.array([r["custom_throughput_mib_s"] for r in rows], dtype=float)
    custom_us = np.array([r["custom_time_per_block_us"] for r in rows], dtype=float)

    lib_t = np.array([r["lib_time_s"] for r in rows], dtype=float)
    lib_mib = np.array([r["lib_throughput_mib_s"] for r in rows], dtype=float)
    lib_us = np.array([r["lib_time_per_block_us"] for r in rows], dtype=float)
    speedup = np.array([r["speedup_lib_over_custom"] for r in rows], dtype=float)

    tick_exps = exps[::2]
    tick_labels = [f"$2^{{{e}}}$" for e in tick_exps]
    tick_bytes = [float(1 << int(e)) for e in tick_exps]

    output_dir.mkdir(parents=True, exist_ok=True)
    generated: list[Path] = []

    # ------------------------------------------------------------------
    # Figure 1 (Section 4): Custom DES Performance Evaluation
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.6))

    # (a) Encryption Time vs Message Size (log-log) + O(N) reference slope
    ax = axes[0]
    ax.loglog(sizes, custom_t, "o-", color="#1f77b4", linewidth=2.0, markersize=5, label="Custom DES (measured)")
    # O(N) linear reference anchored at 2^22
    anchor_idx = int(np.where(exps == min(22, int(exps[-1])))[0][0])
    linear_ref = custom_t[anchor_idx] * (sizes / sizes[anchor_idx])
    ax.loglog(sizes, linear_ref, "--", color="#7f7f7f", linewidth=1.3, label="$O(N)$ linear reference")
    ax.set_title("(a) Encryption Time vs. Message Size")
    ax.set_xlabel("Message Size (bytes)")
    ax.set_ylabel("Encryption Time (s)")
    ax.set_xticks(tick_bytes)
    ax.set_xticklabels(tick_labels)
    ax.legend(loc="upper left")

    # (b) Throughput (MiB/s) vs Message Size
    ax = axes[1]
    ax.plot(exps, custom_mib, "s-", color="#2ca02c", linewidth=2.0, markersize=5, label="Throughput (MiB/s)")
    steady_mib = float(np.median(custom_mib[-5:]))
    ax.axhline(steady_mib, color="#d62728", linestyle="--", linewidth=1.3, label=f"Steady-state ≈ {steady_mib:.3f} MiB/s")
    ax.set_title("(b) Encryption Throughput")
    ax.set_xlabel("Message Size (bytes)")
    ax.set_ylabel("Throughput (MiB/s)")
    ax.set_xticks(tick_exps)
    ax.set_xticklabels(tick_labels)
    ax.set_ylim(bottom=0, top=max(custom_mib) * 1.18)
    ax.legend(loc="lower right")

    # (c) Average Time per 64-bit Block (us/block)
    ax = axes[2]
    ax.plot(exps, custom_us, "^-", color="#ff7f0e", linewidth=2.0, markersize=5.5, label="Avg. time / 64-bit block")
    steady_us = float(np.median(custom_us[-5:]))
    ax.axhline(steady_us, color="#9467bd", linestyle="--", linewidth=1.3, label=f"Steady-state ≈ {steady_us:.2f} µs/block")
    ax.set_title("(c) Average Time per 64-bit Block")
    ax.set_xlabel("Message Size (bytes)")
    ax.set_ylabel("Time per Block (µs)")
    ax.set_xticks(tick_exps)
    ax.set_xticklabels(tick_labels)
    ax.set_ylim(bottom=0, top=max(custom_us) * 1.18)
    ax.legend(loc="upper right")

    fig.suptitle(
        "Section 4: Performance Evaluation of Custom Pure-Python DES Implementation ($2^{10}$ to $2^{26}$ bytes)",
        fontsize=13,
        fontweight="bold",
        y=1.03,
    )
    fig.tight_layout()
    fig1_path = output_dir / "fig1_des_performance.png"
    fig.savefig(fig1_path)
    plt.close(fig)
    generated.append(fig1_path)

    # ------------------------------------------------------------------
    # Figure 2 (Section 5): Custom DES vs Crypto.Cipher.DES (PyCryptodome)
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.6))

    # (a) Runtime comparison (log-log)
    ax = axes[0]
    ax.loglog(sizes, custom_t, "o-", color="#1f77b4", linewidth=2.0, markersize=5, label="Custom DES (Pure Python)")
    ax.loglog(sizes, lib_t, "D-", color="#d62728", linewidth=2.0, markersize=5, label="Crypto.Cipher.DES (C)")
    ax.set_title("(a) Encryption Runtime Comparison")
    ax.set_xlabel("Message Size (bytes)")
    ax.set_ylabel("Encryption Time (s)")
    ax.set_xticks(tick_bytes)
    ax.set_xticklabels(tick_labels)
    ax.legend(loc="upper left")

    # (b) Throughput comparison (log-y)
    ax = axes[1]
    ax.semilogy(exps, lib_mib, "D-", color="#d62728", linewidth=2.0, markersize=5, label="Crypto.Cipher.DES (C)")
    ax.semilogy(exps, custom_mib, "o-", color="#1f77b4", linewidth=2.0, markersize=5, label="Custom DES (Pure Python)")
    ax.set_title("(b) Throughput Comparison (Log Scale)")
    ax.set_xlabel("Message Size (bytes)")
    ax.set_ylabel("Throughput (MiB/s)")
    ax.set_xticks(tick_exps)
    ax.set_xticklabels(tick_labels)
    ax.legend(loc="center right")

    # (c) Speedup Factor (Library / Custom)
    ax = axes[2]
    ax.plot(exps, speedup, "s-", color="#9467bd", linewidth=2.0, markersize=5.5, label="$t_{\\mathrm{custom}} / t_{\\mathrm{library}}$")
    steady_speedup = float(np.median(speedup[-5:]))
    ax.axhline(
        steady_speedup,
        color="#2ca02c",
        linestyle="--",
        linewidth=1.3,
        label=f"Large-input median ≈ {steady_speedup:.1f}×",
    )
    ax.set_title("(c) Library Speedup Factor vs. Custom DES")
    ax.set_xlabel("Message Size (bytes)")
    ax.set_ylabel("Speedup Ratio (×)")
    ax.set_xticks(tick_exps)
    ax.set_xticklabels(tick_labels)
    ax.set_ylim(bottom=0, top=max(speedup) * 1.18)
    ax.legend(loc="upper right")

    fig.suptitle(
        "Section 5: Custom Pure-Python DES vs. PyCryptodome Crypto.Cipher.DES (100% Ciphertext Match Verified)",
        fontsize=13,
        fontweight="bold",
        y=1.03,
    )
    fig.tight_layout()
    fig2_path = output_dir / "fig2_des_vs_library.png"
    fig.savefig(fig2_path)
    plt.close(fig)
    generated.append(fig2_path)

    # ------------------------------------------------------------------
    # Figure 3 (Bonus Engineering Analysis): Three-Tier Throughput & Latency
    # ------------------------------------------------------------------
    if ref_rows:
        ref_kib_s = float(np.median([r["reference_throughput_kib_s"] for r in ref_rows[-2:]]))
        ref_us_blk = float(np.median([r["reference_time_per_block_us"] for r in ref_rows[-2:]]))
        fast_kib_s = float(np.median([r["custom_throughput_kib_s"] for r in rows[-5:]]))
        fast_us_blk = float(np.median(custom_us[-5:]))
        lib_kib_s = float(np.median([r["lib_throughput_kib_s"] for r in rows[-5:]]))
        lib_us_blk = float(np.median(lib_us[-5:]))

        labels = [
            "Bit-List Reference\n(Pure Python)",
            "Table-Driven Engine\n(Pure Python)",
            "Crypto.Cipher.DES\n(Compiled C)",
        ]
        colors = ["#7f7f7f", "#1f77b4", "#d62728"]

        fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4))

        # Throughput bar chart (log scale)
        ax = axes[0]
        vals = [ref_kib_s, fast_kib_s, lib_kib_s]
        bars = ax.bar(labels, vals, color=colors, width=0.55, edgecolor="black", linewidth=0.8)
        ax.set_yscale("log")
        ax.set_ylabel("Steady-State Throughput (KiB/s, log scale)")
        ax.set_title("(a) Throughput Across Implementation Tiers")
        ax.set_ylim(top=max(vals) * 4.5)
        for bar, val in zip(bars, vals):
            text = f"{val/1024:.2f} MiB/s" if val >= 1024 else f"{val:.1f} KiB/s"
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                val * 1.25,
                text,
                ha="center",
                va="bottom",
                fontweight="bold",
                fontsize=9.5,
            )

        # Average time per block bar chart (log scale)
        ax = axes[1]
        vals2 = [ref_us_blk, fast_us_blk, lib_us_blk]
        bars2 = ax.bar(labels, vals2, color=colors, width=0.55, edgecolor="black", linewidth=0.8)
        ax.set_yscale("log")
        ax.set_ylabel("Average Time per 64-bit Block (µs, log scale)")
        ax.set_title("(b) Per-Block Latency Across Implementation Tiers")
        ax.set_ylim(top=max(vals2) * 4.5)
        for bar, val in zip(bars2, vals2):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                val * 1.25,
                f"{val:.2f} µs",
                ha="center",
                va="bottom",
                fontweight="bold",
                fontsize=9.5,
            )

        fig.suptitle(
            "Implementation Efficiency Comparison: Algorithmic Optimization vs. Native C Library",
            fontsize=12.5,
            fontweight="bold",
            y=1.03,
        )
        fig.tight_layout()
        fig3_path = output_dir / "fig3_implementation_tiers.png"
        fig.savefig(fig3_path)
        plt.close(fig)
        generated.append(fig3_path)

    return generated


def main() -> None:
    parser = argparse.ArgumentParser(description="Plot DES benchmark results.")
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("results/benchmark_results.json"),
        help="Path to benchmark_results.json",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("results"),
        help="Directory to save plots",
    )
    args = parser.parse_args()
    paths = generate_plots(args.input, args.output_dir)
    for path in paths:
        print(f"Generated plot: {path}")


if __name__ == "__main__":
    main()
