# Pure-Python DES Implementation, Performance Evaluation & Library Comparison

> **Course**: Cryptography & Blockchain – 5IF, INSA Lyon  
> **Scope**: Sections 3 (DES Implementation), 4 (Performance Evaluation across $2^{10}\text{–}2^{26}$ bytes), and 5 (Comparison with `Crypto.Cipher.DES`)  
> **Report PDF**: [`results/DES_Sections_3_to_5_Report.pdf`](results/DES_Sections_3_to_5_Report.pdf)

## Repository Structure

```text
.
├── des/                                 # Pure-Python DES package (FIPS 46-3)
│   ├── constants.py                     # Standard IP, IP^-1, E, P, PC1, PC2, LS, S-boxes
│   ├── conversions.py                   # Strict bytes/bits/hex conversions
│   ├── operations.py                    # permute, sbox_substitution, left_rotate
│   ├── key_schedule.py                  # 16-round subkey schedule (PC1, LS, PC2)
│   ├── round_function.py                # Textbook Feistel round function F(R, K)
│   ├── block_cipher.py                  # Single-block encrypt/decrypt (fast + reference)
│   ├── fast_engine.py                   # Pure-Python lookup-table engine derived from constants
│   ├── padding.py                       # 8-byte block splitting and strict PKCS#7 padding
│   └── modes.py                         # ECB mode wrapper (fast & reference engines)
├── tests/                               # Unit tests (19 tests, all passing)
│   ├── test_conversions.py
│   ├── test_operations.py
│   ├── test_padding.py
│   ├── test_roundtrip.py
│   ├── test_vectors.py                  # FIPS 46-3 vectors, weak keys, complementation, parity
│   └── test_library_compatibility.py    # Byte-exact cross-validation vs Crypto.Cipher.DES
├── experiments/
│   ├── performance.py                   # Section 4 & 5 benchmark suite (2^10..2^26 bytes)
│   ├── plot_results.py                  # Generates 300 DPI plots from benchmark JSON
│   ├── build_pdf.py                     # Compiles results/DES_Sections_3_to_5_Report.pdf
│   ├── validation.py                    # External library cross-validation helper
│   └── analysis.py                      # Frequency & S-box cryptographic analysis helpers
└── results/
    ├── DES_Sections_3_to_5_Report.pdf   # Exported PDF report (Sections 3–5)
    ├── report_sections_3_to_5.md        # Markdown version of the report
    ├── benchmark_results.csv            # Raw 17-size benchmark data (CSV)
    ├── benchmark_results.json           # Full benchmark metadata & metrics (JSON)
    ├── fig1_des_performance.png         # Section 4 scaling & throughput plots
    ├── fig2_des_vs_library.png          # Section 5 runtime, throughput & speedup comparison
    └── fig3_implementation_tiers.png    # Bit-list Python vs Table Python vs C library
```

## Quick Start

```bash
# Install dependencies for benchmarking, plotting, and PDF export
pip install pycryptodome matplotlib numpy reportlab

# 1. Run all 19 unit tests (including FIPS 46-3 vectors and Crypto.Cipher.DES checks)
python -m unittest discover -s tests -v

# 2. Run the full 2^10 to 2^26 bytes benchmark & byte-exact library comparison
python -m experiments.performance --min-exp 10 --max-exp 26 --output-dir results

# 3. Regenerate plots and PDF report
python -m experiments.plot_results --input results/benchmark_results.json --output-dir results
python -m experiments.build_pdf
```

## Key Results Summary

- **Correctness**: 19/19 unit tests pass; **17/17 exact byte-for-byte ciphertext matches** against `Crypto.Cipher.DES` from $2^{10}$ B (1 KiB) to $2^{26}$ B (64 MiB), covering 16,777,088 encrypted 64-bit blocks.
- **Custom Pure-Python DES**: Steady-state throughput **0.342–0.353 MiB/s** (**21.6–22.3 µs/block**), scaling linearly ($O(N)$) with message size (~60–130× faster than the naive bit-list reference engine).
- **`Crypto.Cipher.DES` (PyCryptodome C)**: Steady-state throughput **11.5–13.3 MiB/s** (**0.57–0.66 µs/block**), achieving a **~36.3×** median speedup over the optimized pure-Python engine.
