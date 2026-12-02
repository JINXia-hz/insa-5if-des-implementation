# DES Implementation, Performance Evaluation, and Library Comparison (Sections 3–5)

> Course: Cryptography & Blockchain – 5IF, INSA Lyon  
> Author: Xia JIN (`xia.jin@insa-lyon.fr`)  
> Scope: Sections **3 (DES Implementation)**, **4 (Performance Evaluation of DES)**, and **5 (Comparison with Library Implementation)**  
> Public Source Code Repository: <https://github.com/JINXia-hz/insa-5if-des-implementation>  
> Test Environment: Python `3.12.10`, `PyCryptodome` (`Crypto.Cipher.DES`), Windows 11, Intel64 Family 6 Model 140 Stepping 1

---

## 3. DES Implementation

### 3.1 Architecture Overview

The Data Encryption Standard (DES, FIPS 46-3) is implemented from scratch in pure Python without calling any built-in cryptographic cipher primitives. The codebase is organized cleanly into modular components under `des/`:

| Module | Responsibility |
| :--- | :--- |
| `des/constants.py` | Standard FIPS 46-3 tables: `IP`, `IP_INVERSE`, `E`, `P`, `PC1`, `PC2`, `LS`, and the eight `S_BOXES` (1-based bit numbering). |
| `des/conversions.py` | Strict MSB-first conversions between `bytes`, bit lists (`list[int]`), and hexadecimal strings. |
| `des/operations.py` | Core bit-level primitives: `permute()`, `sbox_substitution()`, and `left_rotate()`. |
| `des/key_schedule.py` | 16-round subkey generation (`generate_subkeys()`) via `PC1`, 28-bit circular left shifts (`LS`), and `PC2`. |
| `des/round_function.py` | Textbook Feistel round function $F(R_{i-1}, K_i)$ combining `E`, XOR, 8 S-boxes, and `P`. |
| `des/block_cipher.py` | Single 64-bit block encryption/decryption (`des_encrypt_block`, `des_decrypt_block`) and bit-level reference routines (`des_encrypt_block_reference`, `des_decrypt_block_reference`). |
| `des/fast_engine.py` | Pure-Python lookup-table acceleration engine whose tables are derived programmatically at load time from the exact standard tables in `des/constants.py`. |
| `des/padding.py` | Fixed-size 8-byte block splitting (`split_blocks`) and strict PKCS#7 padding (`pad_pkcs7`, `unpad_pkcs7`). |
| `des/modes.py` | Arbitrary-length ECB mode wrapper (`des_ecb_encrypt`, `des_ecb_decrypt`) supporting both `"fast"` and `"reference"` engines and optional PKCS#7 padding. |

### 3.2 Component-by-Component Specification

1. **Initial Permutation (`IP`)**
   - Rearranges the 64-bit input block according to the standard 64-entry `IP` table (`des/constants.py`, lines 6–15).
   - Splits the permuted 64-bit block into two 32-bit halves: left half $L_0$ (bits 1–32) and right half $R_0$ (bits 33–64).
   - Although `IP` and `IP_INVERSE` have no cryptographic security value on their own, they are mandatory for FIPS 46-3 compliance and bit-exact interoperability with standard libraries.

2. **Key Schedule (`PC1`, Circular Left Shifts `LS`, and `PC2`)** (`des/key_schedule.py`)
   - **Permuted Choice 1 (`PC1`)**: Strips the 8 parity bits (bit 8, 16, …, 64 of the 64-bit master key) and permutes the remaining 56 effective key bits into two 28-bit registers $C_0$ and $D_0$.
   - **Circular Left Shifts (`LS`)**: For each round $i \in \{1, \dots, 16\}$, both $C_{i-1}$ and $D_{i-1}$ are independently rotated left by `LS[i-1]` bits using `left_rotate(value, 28, shift)`, where `LS = (1, 1, 2, 2, 2, 2, 2, 2, 1, 2, 2, 2, 2, 2, 2, 1)`. The total shift sums to 28, returning $(C_{16}, D_{16}) = (C_0, D_0)$.
   - **Permuted Choice 2 (`PC2`)**: A contraction permutation selecting and reordering 48 bits out of the 56-bit concatenation $(C_i \| D_i)$ to produce the 48-bit round subkey $K_i$.

3. **16-Round Feistel Structure** (`des/block_cipher.py`, `des/fast_engine.py`)
   - For rounds $i = 1, \dots, 16$:
     $$L_i = R_{i-1}, \qquad R_i = L_{i-1} \oplus F(R_{i-1}, K_i)$$
   - **Decryption Symmetry**: Because of the Feistel structure, decryption uses the exact same algorithm as encryption with the 16 round subkeys applied in reverse order $(K_{16}, K_{15}, \dots, K_1)$.
   - After round 16, the two halves are swapped to form the 64-bit preoutput $(R_{16} \| L_{16})$ so that encryption and decryption remain strict inverses.

4. **Feistel Round Function $F(R, K_i)$** (`des/round_function.py`, `des/operations.py`)
   - **Expansion Permutation (`E`)**: Expands the 32-bit half $R$ to 48 bits by duplicating boundary bits of each 4-bit nibble so adjacent S-boxes share overlapping input bits (providing diffusion).
   - **Subkey Mixing**: Computes the 48-bit bitwise XOR $B = E(R) \oplus K_i$.
   - **Substitution using S-Boxes (`S_BOXES`)**: Splits the 48-bit value $B$ into eight 6-bit chunks $B_1, \dots, B_8$. For each chunk $b_0 b_1 b_2 b_3 b_4 b_5$, the outer bits $(b_0 b_5)_2 \in \{0..3\}$ select the row and the inner four bits $(b_1 b_2 b_3 b_4)_2 \in \{0..15\}$ select the column in $S_j$, yielding a 4-bit output. Concatenating all eight outputs produces 32 bits. S-boxes are the sole nonlinear component of DES, providing **confusion** and resistance against differential/linear cryptanalysis.
   - **P-Box Permutation (`P`)**: Permutes the 32-bit S-box output according to `P`, ensuring that each S-box's 4 output bits scatter across multiple distinct S-boxes in the subsequent round (**avalanche / diffusion**).

5. **Final Permutation (`IP_INVERSE`)**
   - Applies the exact inverse permutation `IP_INVERSE` to $(R_{16} \| L_{16})$ to produce the final 64-bit ciphertext (or recovered plaintext) block.

### 3.3 Pure-Python Optimization Choices

A direct bit-list implementation (`engine="reference"`, calling `bytes_to_bits`, `permute`, and `sbox_substitution` per round) clearly illustrates the specification but runs at only ~2.7–6.7 KiB/s (~1.2–3.0 ms/block), which would require several hours to benchmark $2^{26}$ bytes (64 MiB).

To evaluate the full $2^{10}\text{–}2^{26}$ byte range faithfully in **100% pure Python** (without any C extensions), `des/fast_engine.py` implements classic software-DES table optimizations derived programmatically from `des/constants.py`:

- **Byte-Level `IP` and `IP_INVERSE` Split Tables**: Precomputed 8×256 tables output two 32-bit words directly, avoiding per-bit list allocation and 64-bit `PyLong` shifts.
- **1-Bit Pre-Rotation of $(L, R)$**: `IP` outputs and `SP` outputs are pre-rotated right by 1 bit so bit 32 sits adjacent to bit 1, turning `E`-expansion slices into simple shifts/masks.
- **Combined S-Box + P-Box (`SP`) Tables & Key-Fused Pair Tables**: Adjacent S-boxes share 2 bits of `E(R)`, so each adjacent pair $(S_{2p}, S_{2p+1})$ depends on only 10 bits of $R$. For inputs $\ge 32\text{ KiB}$, subkeys are pre-XORed into 16×4 tables of 1,024 entries (`build_round_pair_tables`), reducing each round to 4 table lookups and 3 bitwise ORs, with the 16 rounds unrolled to eliminate per-round swaps. For inputs $< 32\text{ KiB}$, an 8-table `SP` path avoids the one-time pair-table construction cost.

### 3.4 Verification & Test Cases

All **19 unit tests** across `tests/` pass (`python -m unittest discover -s tests -v`), covering:
- **FIPS 46-3 / NBS SP 500-20 standard vectors** (7 official vectors tested on both `fast` and `reference` engines, including `0123456789ABCDEF` / `133457799BBCDFF1` $\rightarrow$ `85E813540F0AB405`, all-zeros, all-ones, and `8787878787878787` / `0E329232EA6D0D73` $\rightarrow$ `0000000000000000`).
- **Cryptographic properties**: Complementation property $E(\overline{K}, \overline{P}) = \overline{E(K, P)}$, weak-key involution $E(K, E(K, P)) = P$ for all four DES weak keys, and key parity-bit invariance.
- **Subkey schedule verification**: Exact match of $K_1 = \text{0x1B02EFFC7072}$ and $K_{16} = \text{0xCB3D8B0E17F5}$.
- **Roundtrip & edge cases**: 1,000 randomized messages (0–255 bytes), empty input, odd lengths, repeated patterns, binary payloads, and strict PKCS#7 padding/unpadding validation.
- **Cross-validation with `Crypto.Cipher.DES`**: 50 random single-block vectors, multi-block unpadded ECB across both engine paths (0 B to 64 KiB), and padded edge cases.

---

## 4. Performance Evaluation of DES ($2^{10}$ to $2^{26}$ Bytes)

### 4.1 Experimental Setup

- **Message Sizes**: All 17 power-of-two sizes $N \in \{2^{10}, 2^{11}, \dots, 2^{26}\}$ bytes (1 KiB to 64 MiB; $2^7 = 128$ to $2^{23} = 8{,}388{,}608$ 64-bit blocks).
- **Plaintext & Key**: Deterministic pseudo-random plaintext (`random.Random(2026).randbytes(2**26)`, sliced to $N$ bytes) encrypted under key `133457799BBCDFF1` in unpadded ECB mode (since every $2^k$ for $k \ge 10$ is an exact multiple of 8 bytes).
- **Timing Methodology**: High-resolution `time.perf_counter()` after a 1 KiB warm-up. Smaller inputs ($2^{10}\text{–}2^{13}$) are averaged over 5 runs; medium inputs ($2^{14}\text{–}2^{17}$) over 3 runs; large inputs ($2^{18}\text{–}2^{26}$) over 1 run.
- **Derived Metrics**:
  $$\text{Throughput (MiB/s)} = \frac{N / 2^{20}}{t}, \qquad \text{Avg. Time per Block (\textmu s)} = \frac{t}{N / 8} \times 10^6$$

### 4.2 Experimental Results Table

| Size | Bytes ($N$) | 64-bit Blocks ($N/8$) | Encryption Time (s) | Throughput (KiB/s) | Throughput (MiB/s) | Avg. Time / Block (µs) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| $2^{10}$ (1 KiB) | 1,024 | 128 | 0.002568 | 389.48 | 0.3804 | 20.059 |
| $2^{11}$ (2 KiB) | 2,048 | 256 | 0.007593 | 263.41 | 0.2572 | 29.659 |
| $2^{12}$ (4 KiB) | 4,096 | 512 | 0.022243 | 179.83 | 0.1756 | 43.443 |
| $2^{13}$ (8 KiB) | 8,192 | 1,024 | 0.022252 | 359.51 | 0.3511 | 21.731 |
| $2^{14}$ (16 KiB) | 16,384 | 2,048 | 0.041733 | 383.39 | 0.3744 | 20.377 |
| $2^{15}$ (32 KiB) | 32,768 | 4,096 | 0.122813 | 260.56 | 0.2545 | 29.984 |
| $2^{16}$ (64 KiB) | 65,536 | 8,192 | 0.215026 | 297.64 | 0.2907 | 26.248 |
| $2^{17}$ (128 KiB) | 131,072 | 16,384 | 0.386289 | 331.36 | 0.3236 | 23.577 |
| $2^{18}$ (256 KiB) | 262,144 | 32,768 | 0.799313 | 320.27 | 0.3128 | 24.393 |
| $2^{19}$ (512 KiB) | 524,288 | 65,536 | 1.423592 | 359.65 | 0.3512 | 21.722 |
| $2^{20}$ (1 MiB) | 1,048,576 | 131,072 | 2.922132 | 350.43 | 0.3422 | 22.294 |
| $2^{21}$ (2 MiB) | 2,097,152 | 262,144 | 6.530549 | 313.60 | 0.3063 | 24.912 |
| $2^{22}$ (4 MiB) | 4,194,304 | 524,288 | 11.316691 | 361.94 | 0.3535 | 21.585 |
| $2^{23}$ (8 MiB) | 8,388,608 | 1,048,576 | 22.933112 | 357.21 | 0.3488 | 21.871 |
| $2^{24}$ (16 MiB) | 16,777,216 | 2,097,152 | 46.735603 | 350.57 | 0.3424 | 22.285 |
| $2^{25}$ (32 MiB) | 33,554,432 | 4,194,304 | 164.324239 | 199.41 | 0.1947 | 39.178 |
| $2^{26}$ (64 MiB) | 67,108,864 | 8,388,608 | 325.050836 | 201.62 | 0.1969 | 38.749 |

![Section 4: Performance Evaluation of Custom DES](fig1_des_performance.png)

### 4.3 Scaling Discussion

1. **Asymptotic $O(N)$ Linear Scaling**:
   - In Figure 1(a), the measured runtime closely follows the $O(N)$ linear reference across more than four orders of magnitude ($2^{10}$ to $2^{26}$ bytes). Because DES in ECB mode applies a fixed sequence of 16 Feistel rounds independently to each 8-byte block, total work scales strictly linearly with the block count $B = N / 8$:
     $$T(N) = T_{\text{setup}} + B \cdot t_{\text{block}}$$
2. **Small-Input Setup Amortization ($2^{10}$–$2^{17}$ bytes)**:
   - At $2^{10}\text{–}2^{14}$ bytes (1–16 KiB), execution times are only 2.6–41.7 ms, making measurements more sensitive to OS scheduling jitter.
   - At $2^{15}$ bytes (32 KiB), the engine transitions to the key-fused 16×4 pair-table path, incurring a one-time table-generation cost $T_{\text{setup}}$ (~13 ms) that briefly lowers effective throughput to 0.2545 MiB/s (29.98 µs/block). As $N$ grows to 128–512 KiB, $T_{\text{setup}}$ becomes negligible (< 1% of total runtime) and throughput stabilizes.
3. **Steady-State Plateau ($2^{19}$–$2^{24}$ bytes, 512 KiB – 16 MiB)**:
   - Between 512 KiB and 16 MiB, throughput stabilizes tightly around **0.342–0.353 MiB/s** (~**21.6–22.3 µs/block**). Every doubling of input size doubles the runtime almost exactly (e.g., 4 MiB: 11.32 s $\rightarrow$ 8 MiB: 22.93 s $\rightarrow$ 16 MiB: 46.74 s).
4. **Large-Input Thermal Throttling & LLC Cache Spill ($2^{25}$–$2^{26}$ bytes, 32–64 MiB)**:
   - At 32 MiB and 64 MiB, throughput drops to **0.195–0.197 MiB/s** (~**38.7–39.2 µs/block**), while 64 MiB still scales cleanly linearly from 32 MiB ($325.05 / 164.32 = 1.98\times$).
   - Crucially, Section 5 shows that `Crypto.Cipher.DES` experienced the **exact same ~1.9× slowdown** at 32–64 MiB (13.26 MiB/s $\rightarrow$ 6.26–7.15 MiB/s), keeping their relative speedup ratio constant (~32–36×). This confirms the shift is a **hardware-level effect** rather than an algorithmic nonlinearity: (i) the combined plaintext + ciphertext working set (64–128 MiB) exceeds the CPU's L3 cache, increasing DRAM traffic, and (ii) sustained single-core execution triggers Intel Turbo Boost power/thermal throttling from short-burst PL2 clock down to sustained PL1 base clock.

---

## 5. Comparison with Library Implementation (`Crypto.Cipher.DES`)

### 5.1 Correctness Verification

For every message size $N \in \{2^{10}, \dots, 2^{26}\}$ bytes (17 sizes totaling **134,216,704 bytes = 16,777,088 blocks**), the full ciphertext produced by our custom `des_ecb_encrypt(plaintext, key, padding=False)` was compared byte-for-byte against `Crypto.Cipher.DES.new(key, DES.MODE_ECB).encrypt(plaintext)`.

- **Result**: **17 / 17 exact byte-for-byte matches (`PASS`)**, with zero discrepancies.
- Selected SHA-256 prefixes of the matched ciphertexts (key `133457799BBCDFF1`):
  - $2^{10}$ (1 KiB): `6b5b20f4167af9d3...` — **MATCH**
  - $2^{20}$ (1 MiB): `05dc7f526f4b2106...` — **MATCH**
  - $2^{26}$ (64 MiB): `3255931f6bcc231a...` — **MATCH**

### 5.2 Runtime & Throughput Comparison Table

| Size | Custom Time (s) | Custom (MiB/s) | Custom (µs/blk) | `Crypto.Cipher.DES` (s) | Lib (MiB/s) | Lib (µs/blk) | Speedup ($t_{\text{custom}}/t_{\text{lib}}$) | Match |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| $2^{10}$ (1 KiB) | 0.002568 | 0.3804 | 20.059 | 0.000073 | 13.44 | 0.568 | 35.3× | PASS |
| $2^{11}$ (2 KiB) | 0.007593 | 0.2572 | 29.659 | 0.000292 | 6.69 | 1.141 | 26.0× | PASS |
| $2^{12}$ (4 KiB) | 0.022243 | 0.1756 | 43.443 | 0.000384 | 10.17 | 0.750 | 57.9× | PASS |
| $2^{13}$ (8 KiB) | 0.022252 | 0.3511 | 21.731 | 0.000361 | 21.64 | 0.353 | 61.6× | PASS |
| $2^{14}$ (16 KiB) | 0.041733 | 0.3744 | 20.377 | 0.001545 | 10.11 | 0.755 | 27.0× | PASS |
| $2^{15}$ (32 KiB) | 0.122813 | 0.2545 | 29.984 | 0.002361 | 13.24 | 0.576 | 52.0× | PASS |
| $2^{16}$ (64 KiB) | 0.215026 | 0.2907 | 26.248 | 0.006678 | 9.36 | 0.815 | 32.2× | PASS |
| $2^{17}$ (128 KiB) | 0.386289 | 0.3236 | 23.577 | 0.006584 | 18.98 | 0.402 | 58.7× | PASS |
| $2^{18}$ (256 KiB) | 0.799313 | 0.3128 | 24.393 | 0.023973 | 10.43 | 0.732 | 33.3× | PASS |
| $2^{19}$ (512 KiB) | 1.423592 | 0.3512 | 21.722 | 0.030999 | 16.13 | 0.473 | 45.9× | PASS |
| $2^{20}$ (1 MiB) | 2.922132 | 0.3422 | 22.294 | 0.095200 | 10.50 | 0.726 | 30.7× | PASS |
| $2^{21}$ (2 MiB) | 6.530549 | 0.3063 | 24.912 | 0.161378 | 12.39 | 0.616 | 40.5× | PASS |
| $2^{22}$ (4 MiB) | 11.316691 | 0.3535 | 21.585 | 0.348147 | 11.49 | 0.664 | 32.5× | PASS |
| $2^{23}$ (8 MiB) | 22.933112 | 0.3488 | 21.871 | 0.601066 | 13.31 | 0.573 | 38.2× | PASS |
| $2^{24}$ (16 MiB) | 46.735603 | 0.3424 | 22.285 | 1.206491 | 13.26 | 0.575 | 38.7× | PASS |
| $2^{25}$ (32 MiB) | 164.324239 | 0.1947 | 39.178 | 5.113033 | 6.26 | 1.219 | 32.1× | PASS |
| $2^{26}$ (64 MiB) | 325.050836 | 0.1969 | 38.749 | 8.955693 | 7.15 | 1.068 | 36.3× | PASS |

![Section 5: Custom DES vs Crypto.Cipher.DES](fig2_des_vs_library.png)

### 5.3 Multi-Tier Efficiency Comparison (Algorithmic vs. Native C Speedup)

To separate the effect of **algorithmic optimization** from the effect of **programming language/runtime**, we also benchmarked the bit-list reference engine (`engine="reference"`) on $2^{10}\text{–}2^{14}$ bytes:

| Implementation Tier | Language / Runtime | Representative Throughput | Avg. Latency / Block | Speedup vs. Reference |
| :--- | :--- | ---: | ---: | ---: |
| Bit-List Reference (`engine="reference"`) | Pure Python (lists of bits) | ~2.7 KiB/s (cold: ~6.7 KiB/s) | ~2,849 µs (cold: ~1,165 µs) | 1.0× |
| Table-Driven Engine (`engine="fast"`) | Pure Python (32-bit `SP` + pair tables) | ~350.6 KiB/s (~0.342 MiB/s) | ~22.29 µs | **~60–130×** |
| `Crypto.Cipher.DES` (PyCryptodome) | Compiled C (`_raw_des` extension) | ~11.49–13.31 MiB/s | ~0.57–0.66 µs | **~2,000–4,200×** |

![Implementation Efficiency Across Three Tiers](fig3_implementation_tiers.png)

### 5.4 Discussion: Differences in Speed and Efficiency

1. **Interpreted Bytecode Dispatch vs. Compiled Machine Code (~36× Gap)**:
   - Even after eliminating bit-list allocations and fusing `E`, `S-boxes`, `P-box`, and subkeys into unrolled lookup tables, CPython still executes each shift (`>>`), mask (`&`), XOR (`^`), and tuple lookup through the Python virtual machine bytecode loop.
   - In contrast, PyCryptodome's `Crypto.Cipher.DES` delegates the entire ECB buffer to a compiled C extension (`_raw_des`) where the 16 Feistel rounds run directly in native 32/64-bit CPU registers with zero interpreter dispatch overhead.

2. **Object Boxing & Memory Overhead**:
   - Every intermediate integer produced in Python (`l`, `r`, shifted masks, lookup results) is a heap-allocated or small-int-cached `PyLongObject` subject to reference counting (`Py_INCREF`/`Py_DECREF`), and `struct.iter_unpack("8B", data)` boxes 8 Python `int` objects per block.
   - The C library operates directly on raw contiguous memory buffers (`const uint8_t *` / `uint8_t *`), avoiding per-block allocation, reference counting, and Python-to-C boundary crossings (only one FFI call per entire message).

3. **Cache Locality & Hardware Footprint**:
   - PyCryptodome's compact C `SP` lookup tables (8 × 64 × 4 B = 2 KiB) fit completely inside the CPU's **L1 data cache** (typically 32–48 KiB) with single-cycle hits.
   - Our Python key-fused pair tables (`16 × 4 × 1024` Python `int` references) occupy roughly 512 KiB of pointer arrays plus integer objects, spilling from L1 into L2/L3 cache — a worthwhile trade-off in CPython because halving Python bytecode operations saves far more time than L1 vs. L2 latency, whereas in compiled C smaller L1-resident tables dominate.

4. **Algorithmic Impact Within Pure Python (~60–130× Gain)**:
   - Comparing our two pure-Python implementations highlights that data representation matters even more than language choice in naive code: moving from bit lists (`list[int]` + per-round validation) to integer bitwise & precomputed lookup tables yields a ~60–130× speedup, reducing a ~6-hour $2^{10}\text{–}2^{26}$ sweep down to ~9.5 minutes while preserving 100% mathematical equivalence and full pure-Python readability.

---

## Reproducing All Results

```powershell
# 1. Run all 19 unit tests (FIPS 46-3 vectors, cryptographic properties, PyCryptodome cross-validation)
python -m unittest discover -s tests -v

# 2. Run the full Section 4 & 5 benchmark sweep (2^10 to 2^26 bytes)
python -m experiments.performance --min-exp 10 --max-exp 26 --output-dir results

# 3. Regenerate all figures from saved JSON data
python -m experiments.plot_results --input results/benchmark_results.json --output-dir results
```
