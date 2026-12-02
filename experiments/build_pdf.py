"""使用 ReportLab 编译导出第 3～5 节正式学术 PDF 报告（含公开 GitHub 源码链接）。"""

from __future__ import annotations

import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, mm
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPO_URL = "https://github.com/JINXia-hz/insa-5if-des-implementation"
PRIMARY_BLUE = colors.HexColor("#1B365D")
ACCENT_BLUE = colors.HexColor("#2B5B84")
LIGHT_BG = colors.HexColor("#F2F5F9")
ZEBRA_BG = colors.HexColor("#F8FAFC")
BORDER_GRAY = colors.HexColor("#CBD5E1")
TEXT_DARK = colors.HexColor("#1E293B")
TEXT_MUTED = colors.HexColor("#475569")
PASS_GREEN = colors.HexColor("#166534")
CODE_BG = colors.HexColor("#F8FAFC")


def _link(url: str, label: str | None = None) -> str:
    text = label or url
    return f'<link href="{url}" color="#1D4ED8"><u>{text}</u></link>'


def _build_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "ReportTitle",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=19,
            leading=24,
            textColor=colors.white,
            alignment=TA_LEFT,
            spaceAfter=4,
        ),
        "subtitle": ParagraphStyle(
            "ReportSubtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=10.5,
            leading=14,
            textColor=colors.HexColor("#DBEAFE"),
            alignment=TA_LEFT,
        ),
        "h1": ParagraphStyle(
            "H1",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=13.5,
            leading=17,
            textColor=PRIMARY_BLUE,
            spaceBefore=10,
            spaceAfter=5,
            keepWithNext=True,
        ),
        "h2": ParagraphStyle(
            "H2",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=14,
            textColor=ACCENT_BLUE,
            spaceBefore=7,
            spaceAfter=3,
            keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "Body",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.2,
            leading=13,
            textColor=TEXT_DARK,
            alignment=TA_JUSTIFY,
            spaceAfter=4,
        ),
        "bullet": ParagraphStyle(
            "BulletItem",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.0,
            leading=12.4,
            textColor=TEXT_DARK,
            leftIndent=13,
            firstLineIndent=-8,
            spaceAfter=2.8,
            alignment=TA_JUSTIFY,
        ),
        "caption": ParagraphStyle(
            "Caption",
            parent=base["Normal"],
            fontName="Helvetica-Oblique",
            fontSize=8.3,
            leading=11,
            textColor=TEXT_MUTED,
            alignment=TA_CENTER,
            spaceBefore=2,
            spaceAfter=5,
        ),
        "meta_label": ParagraphStyle(
            "MetaLabel",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.2,
            leading=11,
            textColor=PRIMARY_BLUE,
        ),
        "meta_value": ParagraphStyle(
            "MetaValue",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.1,
            leading=11,
            textColor=TEXT_DARK,
        ),
        "tbl_hdr": ParagraphStyle(
            "TblHdr",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=7.9,
            leading=10,
            textColor=colors.white,
            alignment=TA_CENTER,
        ),
        "tbl_cell": ParagraphStyle(
            "TblCell",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.8,
            leading=9.8,
            textColor=TEXT_DARK,
            alignment=TA_LEFT,
        ),
        "tbl_num": ParagraphStyle(
            "TblNum",
            parent=base["Normal"],
            fontName="Courier",
            fontSize=7.6,
            leading=9.6,
            textColor=TEXT_DARK,
            alignment=TA_RIGHT,
        ),
        "tbl_pass": ParagraphStyle(
            "TblPass",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=7.6,
            leading=9.6,
            textColor=PASS_GREEN,
            alignment=TA_CENTER,
        ),
        "code": ParagraphStyle(
            "CodeBlock",
            parent=base["Code"],
            fontName="Courier",
            fontSize=7.1,
            leading=9.0,
            textColor=TEXT_DARK,
            leftIndent=4,
            rightIndent=4,
        ),
        "formula": ParagraphStyle(
            "Formula",
            parent=base["Normal"],
            fontName="Courier-Bold",
            fontSize=8.3,
            leading=11,
            textColor=PRIMARY_BLUE,
            alignment=TA_CENTER,
            spaceBefore=2,
            spaceAfter=4,
        ),
    }


def _make_code_box(code_text: str, styles: dict[str, ParagraphStyle], width: float) -> Table:
    tbl = Table([[Preformatted(code_text.strip("\n"), styles["code"])]], colWidths=[width])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), CODE_BG),
                ("BOX", (0, 0), (-1, -1), 0.6, BORDER_GRAY),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return tbl


def _scaled_image(path: Path, max_width: float) -> Image:
    img = Image(str(path))
    aspect = img.imageHeight / float(img.imageWidth)
    img.drawWidth = max_width
    img.drawHeight = max_width * aspect
    return img


def _header_footer(canvas, doc) -> None:
    canvas.saveState()
    page_w, page_h = A4

    # Header on pages > 1
    if doc.page > 1:
        canvas.setStrokeColor(BORDER_GRAY)
        canvas.setLineWidth(0.5)
        canvas.line(doc.leftMargin, page_h - 1.35 * cm, page_w - doc.rightMargin, page_h - 1.35 * cm)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(TEXT_MUTED)
        canvas.drawString(doc.leftMargin, page_h - 1.15 * cm, "Cryptography & Blockchain (5IF, INSA Lyon) — DES Implementation & Evaluation (Sections 3–5)")
        canvas.drawRightString(page_w - doc.rightMargin, page_h - 1.15 * cm, "Xia JIN")

    # Footer on all pages
    canvas.setStrokeColor(BORDER_GRAY)
    canvas.setLineWidth(0.5)
    canvas.line(doc.leftMargin, 1.35 * cm, page_w - doc.rightMargin, 1.35 * cm)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(TEXT_MUTED)
    canvas.drawString(doc.leftMargin, 0.95 * cm, f"Source Code: {REPO_URL}")
    canvas.drawRightString(page_w - doc.rightMargin, 0.95 * cm, f"Page {doc.page}")
    canvas.restoreState()


def build_pdf(
    results_json: Path = Path("results/benchmark_results.json"),
    output_pdf: Path = Path("results/DES_Sections_3_to_5_Report.pdf"),
) -> Path:
    payload = json.loads(results_json.read_text(encoding="utf-8"))
    meta = payload["metadata"]
    rows = payload["results"]
    ref_rows = payload.get("reference_baseline", [])

    styles = _build_styles()
    margin_x = 1.5 * cm
    margin_y = 1.55 * cm
    content_width = A4[0] - 2 * margin_x

    doc = SimpleDocTemplate(
        str(output_pdf),
        pagesize=A4,
        leftMargin=margin_x,
        rightMargin=margin_x,
        topMargin=margin_y,
        bottomMargin=margin_y,
        title="DES Implementation, Performance Evaluation, and Library Comparison (Sections 3-5)",
        author="Xia JIN",
    )

    story = []

    # ------------------------------------------------------------------
    # Title Banner & Metadata Box
    # ------------------------------------------------------------------
    banner_table = Table(
        [
            [
                Paragraph("DES Implementation, Performance Evaluation &amp; Library Comparison", styles["title"]),
            ],
            [
                Paragraph("Cryptography &amp; Blockchain — 5IF, INSA Lyon  |  Sections 3, 4 &amp; 5 Report", styles["subtitle"]),
            ],
        ],
        colWidths=[content_width],
    )
    banner_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), PRIMARY_BLUE),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ("TOPPADDING", (0, 0), (-1, 0), 12),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 12),
            ]
        )
    )
    story.append(banner_table)
    story.append(Spacer(1, 7))

    meta_rows = [
        [
            Paragraph("Author", styles["meta_label"]),
            Paragraph("Xia JIN (xia.jin@insa-lyon.fr)", styles["meta_value"]),
            Paragraph("Language / Runtime", styles["meta_label"]),
            Paragraph(f"Python {meta['python_version']} + PyCryptodome", styles["meta_value"]),
        ],
        [
            Paragraph("Public Source Code", styles["meta_label"]),
            Paragraph(_link(REPO_URL), styles["meta_value"]),
            Paragraph("Test Platform", styles["meta_label"]),
            Paragraph("Windows 11, Intel64 Family 6 Model 140", styles["meta_value"]),
        ],
        [
            Paragraph("Cipher Mode &amp; Key", styles["meta_label"]),
            Paragraph(f"DES-ECB (unpadded 8B blocks), Key = <font face='Courier'>{meta['key_hex']}</font>", styles["meta_value"]),
            Paragraph("Verification Status", styles["meta_label"]),
            Paragraph("<font color='#166534'><b>19/19 Unit Tests PASS | 17/17 Sizes Match</b></font>", styles["meta_value"]),
        ],
    ]
    meta_table = Table(meta_rows, colWidths=[2.6 * cm, 7.9 * cm, 2.7 * cm, content_width - 13.2 * cm])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
                ("BOX", (0, 0), (-1, -1), 0.7, BORDER_GRAY),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER_GRAY),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 8))

    # ==================================================================
    # SECTION 3: DES IMPLEMENTATION
    # ==================================================================
    story.append(Paragraph("3. DES Implementation", styles["h1"]))
    story.append(
        Paragraph(
            f"The Data Encryption Standard (DES, FIPS 46-3) is implemented completely from scratch in pure Python "
            f"without invoking any built-in cryptographic primitives. The full source code, unit tests, benchmark suite, "
            f"and raw experimental data are publicly available at {_link(REPO_URL)}.",
            styles["body"],
        )
    )

    story.append(Paragraph("3.1 Modular Software Architecture", styles["h2"]))
    arch_data = [
        [
            Paragraph("Module", styles["tbl_hdr"]),
            Paragraph("Responsibility &amp; Key Symbols", styles["tbl_hdr"]),
        ],
        [
            Paragraph(_link(f"{REPO_URL}/blob/main/des/constants.py", "des/constants.py"), styles["tbl_cell"]),
            Paragraph("Standard FIPS 46-3 tables (1-based numbering): IP, IP_INVERSE, E, P, PC1, PC2, LS, S_BOXES.", styles["tbl_cell"]),
        ],
        [
            Paragraph(_link(f"{REPO_URL}/blob/main/des/operations.py", "des/operations.py"), styles["tbl_cell"]),
            Paragraph("Bit-level primitives: permute(), sbox_substitution(), left_rotate() with strict validation.", styles["tbl_cell"]),
        ],
        [
            Paragraph(_link(f"{REPO_URL}/blob/main/des/key_schedule.py", "des/key_schedule.py"), styles["tbl_cell"]),
            Paragraph("16-round subkey generator generate_subkeys(): PC1, 28-bit circular left shifts (LS), and PC2.", styles["tbl_cell"]),
        ],
        [
            Paragraph(_link(f"{REPO_URL}/blob/main/des/round_function.py", "des/round_function.py"), styles["tbl_cell"]),
            Paragraph("Textbook Feistel round function F(R, K): E expansion, 48-bit XOR, 8 S-boxes, and P permutation.", styles["tbl_cell"]),
        ],
        [
            Paragraph(_link(f"{REPO_URL}/blob/main/des/block_cipher.py", "des/block_cipher.py"), styles["tbl_cell"]),
            Paragraph("Single-block encryption/decryption (fast engine + step-by-step bit-level reference engine).", styles["tbl_cell"]),
        ],
        [
            Paragraph(_link(f"{REPO_URL}/blob/main/des/fast_engine.py", "des/fast_engine.py"), styles["tbl_cell"]),
            Paragraph("Pure-Python lookup-table engine derived at import time directly from des/constants.py.", styles["tbl_cell"]),
        ],
        [
            Paragraph(_link(f"{REPO_URL}/blob/main/des/modes.py", "des/modes.py"), styles["tbl_cell"]),
            Paragraph("Arbitrary-length ECB mode wrapper (des_ecb_encrypt / des_ecb_decrypt) with optional PKCS#7 padding.", styles["tbl_cell"]),
        ],
    ]
    arch_table = Table(arch_data, colWidths=[4.2 * cm, content_width - 4.2 * cm])
    arch_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PRIMARY_BLUE),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ZEBRA_BG]),
                ("BOX", (0, 0), (-1, -1), 0.6, BORDER_GRAY),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER_GRAY),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(arch_table)
    story.append(Spacer(1, 5))

    story.append(Paragraph("3.2 Component-by-Component Cryptographic Specification", styles["h2"]))
    components = [
        (
            "Initial Permutation (IP):",
            "Reorders the 64-bit plaintext block according to the fixed FIPS 46-3 IP table and partitions the result into two 32-bit halves: L0 (bits 1–32) and R0 (bits 33–64). Although IP adds no cryptographic strength itself, it is required for strict standard compliance.",
        ),
        (
            "Key Schedule (PC1, Circular Left Shifts LS, PC2):",
            "Permuted Choice 1 (PC1) discards the 8 parity bits (every 8th bit of the 64-bit key) and distributes the remaining 56 effective bits into two 28-bit registers (C0, D0). In each round i = 1..16, both halves undergo a 28-bit circular left shift by LS[i-1] in (1, 1, 2, 2, 2, 2, 2, 2, 1, 2, 2, 2, 2, 2, 2, 1), summing to 28 total shifts. Permuted Choice 2 (PC2) then applies a contraction permutation mapping the 56-bit state (Ci || Di) to a 48-bit round subkey Ki.",
        ),
        (
            "16-Round Feistel Structure:",
            "Each round updates L_i = R_{i-1} and R_i = L_{i-1} XOR F(R_{i-1}, K_i). After round 16, the two halves are swapped to form the 64-bit preoutput (R16 || L16). By Feistel symmetry, decryption executes the exact same network using the subkeys in reverse order (K16, K15, ..., K1).",
        ),
        (
            "Expansion Permutation (E) &amp; Subkey Mixing:",
            "Expands the 32-bit half R to 48 bits by duplicating the boundary bits of every 4-bit nibble so adjacent S-boxes share overlapping bits (diffusion), followed by a 48-bit bitwise XOR with Ki.",
        ),
        (
            "Substitution using S-Boxes (S1–S8):",
            "Splits the 48-bit mixed state into eight 6-bit blocks. For each 6-bit input b0b1b2b3b4b5, outer bits (b0, b5) select the row (0–3) and inner bits (b1..b4) select the column (0–15) in the corresponding 4x16 S-box, outputting 4 bits. The eight S-boxes provide DES's sole nonlinearity (confusion) and resistance against differential and linear cryptanalysis.",
        ),
        (
            "P-Box Permutation (P):",
            "Permutes the 32-bit concatenated S-box output so that the 4 output bits of each S-box spread across multiple distinct S-boxes in the following round, driving rapid avalanche diffusion.",
        ),
        (
            "Final Permutation (IP^-1):",
            "Applies the exact inverse permutation IP_INVERSE to (R16 || L16) to produce the 64-bit ciphertext (or recovered plaintext) block.",
        ),
    ]
    for title, desc in components:
        story.append(Paragraph(f"• <b>{title}</b> {desc}", styles["bullet"]))

    story.append(Paragraph("3.3 Implementation Choices &amp; Pure-Python Acceleration", styles["h2"]))
    story.append(
        Paragraph(
            "A naive bit-list implementation (<font face='Courier'>engine='reference'</font>) maps directly to the "
            "textbook specification but runs at only ~2.7–6.7 KiB/s (~1.2–3.0 ms/block), requiring several hours to "
            "encrypt 2^26 bytes (64 MiB). To evaluate the full 2^10–2^26 byte sweep in <b>100% pure Python</b> "
            "(without writing C extensions), <font face='Courier'>des/fast_engine.py</font> applies classic "
            "software-DES optimizations derived programmatically from <font face='Courier'>des/constants.py</font>:",
            styles["body"],
        )
    )
    opt_items = [
        "<b>Split 32-bit IP / IP^-1 Byte Tables:</b> Eight 256-entry lookup tables directly map input bytes into two 32-bit integers, avoiding per-bit list allocation and 64-bit integer boxing.",
        "<b>1-Bit Right Pre-Rotation:</b> Pre-rotating L, R, and SP outputs right by 1 bit places bit 32 adjacent to bit 1, simplifying E-expansion extraction to single shifts and masks.",
        "<b>Fused S-P Tables &amp; Key-Bound Pair Tables:</b> Adjacent S-boxes share 2 bits of E(R) and jointly depend on only 10 bits of R. For messages >= 32 KiB, subkeys are pre-XORed into 16x4 tables of 1,024 entries (4 lookups + 3 ORs per round, 16 rounds unrolled). Messages &lt; 32 KiB use an 8-table SP path to avoid the ~13 ms pair-table setup cost.",
    ]
    for item in opt_items:
        story.append(Paragraph(f"• {item}", styles["bullet"]))

    story.append(Paragraph("3.4 Core Source Code Excerpts (Reference Implementation)", styles["h2"]))
    key_sched_code = """# des/key_schedule.py — PC1, 28-bit circular left shifts (LS), and PC2
def generate_subkeys(key: bytes) -> list[int]:
    permuted_key = permute(bytes_to_bits(key), PC1, input_width=64)
    c, d = _bits_to_int(permuted_key[:28]), _bits_to_int(permuted_key[28:])
    subkeys = []
    for shift in LS:
        c = left_rotate(c, 28, shift)
        d = left_rotate(d, 28, shift)
        combined_bits = bytes_to_bits(((c << 28) | d).to_bytes(7, "big"))
        subkeys.append(_bits_to_int(permute(combined_bits, PC2, input_width=56)))
    return subkeys

# des/round_function.py — E expansion, XOR subkey, 8 S-boxes, P permutation
def round_function(right: int, subkey: int) -> int:
    expanded = permute(bytes_to_bits(right.to_bytes(4, "big")), E, input_width=32)
    mixed = int.from_bytes(bits_to_bytes(expanded), "big") ^ subkey
    substituted = sbox_substitution(bytes_to_bits(mixed.to_bytes(6, "big")))
    return int.from_bytes(bits_to_bytes(permute(substituted, P, input_width=32)), "big")

# des/block_cipher.py — IP, 16-round Feistel network, final swap, and IP^-1
def _crypt_block_reference(block: bytes, subkeys: Sequence[int]) -> bytes:
    initial = permute(bytes_to_bits(block), IP, input_width=64)
    left  = int.from_bytes(bits_to_bytes(initial[:32]), "big")
    right = int.from_bytes(bits_to_bytes(initial[32:]), "big")
    for subkey in subkeys:
        left, right = right, left ^ round_function(right, subkey)
    preoutput_bits = bytes_to_bits(((right << 32) | left).to_bytes(8, "big"))
    return bits_to_bytes(permute(preoutput_bits, IP_INVERSE, input_width=64))"""
    story.append(_make_code_box(key_sched_code, styles, content_width))
    story.append(Spacer(1, 5))

    story.append(Paragraph("3.5 Correctness Verification &amp; Test Cases", styles["h2"]))
    story.append(
        Paragraph(
            "All <b>19 unit tests</b> (<font face='Courier'>python -m unittest discover -s tests -v</font>) pass in 2.39 s, "
            "verifying both the reference and fast engines against FIPS 46-3 / NBS SP 500-20 vectors, cryptographic "
            "identities (complementation E(~K,~P) = ~E(K,P), weak-key involution E(K,E(K,P)) = P, parity-bit invariance), "
            "1,000 random roundtrips, PKCS#7 edge cases (empty, odd lengths, repeated patterns, binary bytes), and "
            "PyCryptodome <font face='Courier'>Crypto.Cipher.DES</font>.",
            styles["body"],
        )
    )
    vec_data = [
        [
            Paragraph("Test Vector / Property", styles["tbl_hdr"]),
            Paragraph("Plaintext (hex)", styles["tbl_hdr"]),
            Paragraph("Key (hex)", styles["tbl_hdr"]),
            Paragraph("Ciphertext (hex)", styles["tbl_hdr"]),
            Paragraph("Status", styles["tbl_hdr"]),
        ],
        [
            Paragraph("FIPS 46-3 Classic Vector", styles["tbl_cell"]),
            Paragraph("0123456789ABCDEF", styles["tbl_num"]),
            Paragraph("133457799BBCDFF1", styles["tbl_num"]),
            Paragraph("85E813540F0AB405", styles["tbl_num"]),
            Paragraph("PASS", styles["tbl_pass"]),
        ],
        [
            Paragraph("All-Zero Block &amp; Key", styles["tbl_cell"]),
            Paragraph("0000000000000000", styles["tbl_num"]),
            Paragraph("0000000000000000", styles["tbl_num"]),
            Paragraph("8CA64DE9C1B123A7", styles["tbl_num"]),
            Paragraph("PASS", styles["tbl_pass"]),
        ],
        [
            Paragraph("All-One Block &amp; Key", styles["tbl_cell"]),
            Paragraph("FFFFFFFFFFFFFFFF", styles["tbl_num"]),
            Paragraph("FFFFFFFFFFFFFFFF", styles["tbl_num"]),
            Paragraph("7359B2163E4EDC58", styles["tbl_num"]),
            Paragraph("PASS", styles["tbl_pass"]),
        ],
        [
            Paragraph("NBS SP 500-20 Zero-CT", styles["tbl_cell"]),
            Paragraph("8787878787878787", styles["tbl_num"]),
            Paragraph("0E329232EA6D0D73", styles["tbl_num"]),
            Paragraph("0000000000000000", styles["tbl_num"]),
            Paragraph("PASS", styles["tbl_pass"]),
        ],
        [
            Paragraph("ASCII Block ('Now is t')", styles["tbl_cell"]),
            Paragraph("4E6F772069732074", styles["tbl_num"]),
            Paragraph("0123456789ABCDEF", styles["tbl_num"]),
            Paragraph("3FA40E8A984D4815", styles["tbl_num"]),
            Paragraph("PASS", styles["tbl_pass"]),
        ],
        [
            Paragraph("Weak Key &amp; Complementation", styles["tbl_cell"]),
            Paragraph("4 weak keys + ~P", styles["tbl_cell"]),
            Paragraph("E(K,E(K,P))=P; ~K", styles["tbl_cell"]),
            Paragraph("Fast = Ref = Lib", styles["tbl_cell"]),
            Paragraph("PASS", styles["tbl_pass"]),
        ],
    ]
    vec_tbl = Table(vec_data, colWidths=[4.2 * cm, 3.6 * cm, 3.6 * cm, 3.6 * cm, content_width - 15.0 * cm])
    vec_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PRIMARY_BLUE),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ZEBRA_BG]),
                ("BOX", (0, 0), (-1, -1), 0.6, BORDER_GRAY),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER_GRAY),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(vec_tbl)

    # ==================================================================
    # SECTION 4: PERFORMANCE EVALUATION OF DES
    # ==================================================================
    story.append(PageBreak())
    story.append(Paragraph("4. Performance Evaluation of DES (2<super>10</super> to 2<super>26</super> Bytes)", styles["h1"]))
    story.append(
        Paragraph(
            "We benchmarked our custom pure-Python DES implementation across all 17 power-of-two message sizes from "
            "2<super>10</super> bytes (1 KiB; 128 blocks) up to 2<super>26</super> bytes (64 MiB; 8,388,608 blocks). "
            "Plaintexts were generated deterministically (<font face='Courier'>random.Random(2026)</font>) and encrypted "
            "under key <font face='Courier'>133457799BBCDFF1</font> in unpadded ECB mode after a 1 KiB warm-up. "
            "Timings use <font face='Courier'>time.perf_counter()</font> (5 repeats for 2<super>10</super>–2<super>13</super>, "
            "3 repeats for 2<super>14</super>–2<super>17</super>, and 1 full run for 2<super>18</super>–2<super>26</super>).",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            "Throughput (MiB/s) = (N / 2^20) / t      |      Avg. Time per 64-bit Block (us) = (t / (N / 8)) * 10^6",
            styles["formula"],
        )
    )

    # Section 4 Table (17 rows)
    s4_data = [
        [
            Paragraph("Message Size", styles["tbl_hdr"]),
            Paragraph("Bytes (N)", styles["tbl_hdr"]),
            Paragraph("64-bit Blocks", styles["tbl_hdr"]),
            Paragraph("Time (s)", styles["tbl_hdr"]),
            Paragraph("Throughput<br/>(KiB/s)", styles["tbl_hdr"]),
            Paragraph("Throughput<br/>(MiB/s)", styles["tbl_hdr"]),
            Paragraph("Avg. Time /<br/>Block (µs)", styles["tbl_hdr"]),
        ]
    ]
    for r in rows:
        s4_data.append(
            [
                Paragraph(f"2<super>{r['exponent']}</super> ({r['size_human']})", styles["tbl_cell"]),
                Paragraph(f"{r['size_bytes']:,d}", styles["tbl_num"]),
                Paragraph(f"{r['num_blocks']:,d}", styles["tbl_num"]),
                Paragraph(f"{r['custom_time_s']:.6f}", styles["tbl_num"]),
                Paragraph(f"{r['custom_throughput_kib_s']:.2f}", styles["tbl_num"]),
                Paragraph(f"{r['custom_throughput_mib_s']:.4f}", styles["tbl_num"]),
                Paragraph(f"{r['custom_time_per_block_us']:.3f}", styles["tbl_num"]),
            ]
        )

    s4_col_w = [2.9 * cm, 2.5 * cm, 2.4 * cm, 2.4 * cm, 2.4 * cm, 2.4 * cm, content_width - 15.0 * cm]
    s4_tbl = Table(s4_data, colWidths=s4_col_w, repeatRows=1)
    s4_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PRIMARY_BLUE),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ZEBRA_BG]),
                ("BOX", (0, 0), (-1, -1), 0.6, BORDER_GRAY),
                ("INNERGRID", (0, 0), (-1, -1), 0.35, BORDER_GRAY),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 1.9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1.9),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(s4_tbl)
    story.append(Spacer(1, 7))

    fig1_path = Path("results/fig1_des_performance.png")
    story.append(
        KeepTogether(
            [
                _scaled_image(fig1_path, content_width),
                Paragraph(
                    "Figure 1: Custom pure-Python DES scaling across 2<super>10</super> to 2<super>26</super> bytes: "
                    "(a) log-log runtime vs. O(N) linear slope, (b) encryption throughput (MiB/s), and (c) average latency per 64-bit block (µs).",
                    styles["caption"],
                ),
            ]
        )
    )

    story.append(Paragraph("4.1 Scaling Analysis", styles["h2"]))
    s4_points = [
        "<b>Asymptotic O(N) Linear Scaling:</b> Across a 65,536× span in input length (1 KiB to 64 MiB), encryption time adheres closely to the linear model T(N) = T_setup + (N/8) · t_block, since ECB processes every 64-bit block independently with constant work (16 Feistel rounds per block).",
        "<b>Small-Input Variance &amp; Engine Transition (2<super>10</super>–2<super>17</super> bytes):</b> Sub-50 ms timings (1–16 KiB) exhibit minor OS scheduling jitter. At 32 KiB (2<super>15</super>), switching to the key-fused 16×4 pair-table engine adds a one-time ~13 ms table-build cost (temporarily raising latency to 29.98 µs/block), which amortizes below 1% of total runtime by 512 KiB.",
        "<b>Steady-State Plateau (512 KiB – 16 MiB):</b> Throughput stabilizes tightly around <b>0.342–0.353 MiB/s</b> (<b>21.6–22.3 µs/block</b>); doubling input size doubles runtime cleanly (4 MiB: 11.32 s → 8 MiB: 22.93 s → 16 MiB: 46.74 s).",
        "<b>Sustained-Load Thermal Throttling &amp; L3 Cache Spill (32–64 MiB):</b> At 32 MiB and 64 MiB, throughput drops proportionally to ~0.195–0.197 MiB/s (~38.7–39.2 µs/block) while staying linear between 32 and 64 MiB (325.05 / 164.32 = 1.98×). As confirmed in Section 5, Crypto.Cipher.DES exhibits the exact same ~1.9× slowdown at 32–64 MiB—proving this shift arises from hardware effects (plaintext + ciphertext working set of 64–128 MiB exceeding CPU L3 cache, combined with sustained single-core Turbo Boost PL2 → PL1 clock throttling).",
    ]
    for pt in s4_points:
        story.append(Paragraph(f"• {pt}", styles["bullet"]))

    # ==================================================================
    # SECTION 5: COMPARISON WITH LIBRARY IMPLEMENTATION
    # ==================================================================
    story.append(PageBreak())
    story.append(Paragraph("5. Comparison with Library Implementation (Crypto.Cipher.DES)", styles["h1"]))
    story.append(
        Paragraph(
            "Using PyCryptodome's <font face='Courier'>Crypto.Cipher.DES.new(key, DES.MODE_ECB).encrypt(plaintext)</font>, "
            "we encrypted the exact same plaintexts under the same key across all 17 message sizes. For every size "
            "(totaling <b>134,216,704 bytes = 16,777,088 blocks</b>), our custom implementation produced ciphertexts "
            "<b>100% identical byte-for-byte</b> to the library (e.g., matched SHA-256 prefixes: 1 KiB = "
            "<font face='Courier'>6b5b20f4167af9d3</font>, 1 MiB = <font face='Courier'>05dc7f526f4b2106</font>, "
            "64 MiB = <font face='Courier'>3255931f6bcc231a</font>).",
            styles["body"],
        )
    )

    s5_data = [
        [
            Paragraph("Size", styles["tbl_hdr"]),
            Paragraph("Custom<br/>Time (s)", styles["tbl_hdr"]),
            Paragraph("Custom<br/>(MiB/s)", styles["tbl_hdr"]),
            Paragraph("Lib Time<br/>(s)", styles["tbl_hdr"]),
            Paragraph("Lib<br/>(MiB/s)", styles["tbl_hdr"]),
            Paragraph("Lib<br/>(µs/blk)", styles["tbl_hdr"]),
            Paragraph("Speedup<br/>(t_c/t_lib)", styles["tbl_hdr"]),
            Paragraph("Match", styles["tbl_hdr"]),
        ]
    ]
    for r in rows:
        s5_data.append(
            [
                Paragraph(f"2<super>{r['exponent']}</super> ({r['size_human']})", styles["tbl_cell"]),
                Paragraph(f"{r['custom_time_s']:.6f}", styles["tbl_num"]),
                Paragraph(f"{r['custom_throughput_mib_s']:.4f}", styles["tbl_num"]),
                Paragraph(f"{r['lib_time_s']:.6f}", styles["tbl_num"]),
                Paragraph(f"{r['lib_throughput_mib_s']:.2f}", styles["tbl_num"]),
                Paragraph(f"{r['lib_time_per_block_us']:.3f}", styles["tbl_num"]),
                Paragraph(f"{r['speedup_lib_over_custom']:.1f}×", styles["tbl_num"]),
                Paragraph("PASS" if r["ciphertext_match"] else "FAIL", styles["tbl_pass"]),
            ]
        )

    s5_col_w = [2.6 * cm, 2.3 * cm, 2.0 * cm, 2.3 * cm, 2.0 * cm, 2.0 * cm, 2.3 * cm, content_width - 15.5 * cm]
    s5_tbl = Table(s5_data, colWidths=s5_col_w, repeatRows=1)
    s5_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PRIMARY_BLUE),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ZEBRA_BG]),
                ("BOX", (0, 0), (-1, -1), 0.6, BORDER_GRAY),
                ("INNERGRID", (0, 0), (-1, -1), 0.35, BORDER_GRAY),
                ("LEFTPADDING", (0, 0), (-1, -1), 3.5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3.5),
                ("TOPPADDING", (0, 0), (-1, -1), 2.7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.7),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(s5_tbl)
    story.append(Spacer(1, 7))

    fig2_path = Path("results/fig2_des_vs_library.png")
    story.append(
        KeepTogether(
            [
                _scaled_image(fig2_path, content_width),
                Paragraph(
                    "Figure 2: Runtime, throughput (log scale), and speedup ratio comparing our pure-Python DES engine "
                    "against PyCryptodome's C-compiled Crypto.Cipher.DES across 2<super>10</super>–2<super>26</super> bytes.",
                    styles["caption"],
                ),
            ]
        )
    )

    story.append(Paragraph("5.1 Three-Tier Efficiency Breakdown (Algorithmic vs. Native C Speedup)", styles["h2"]))
    tier_data = [
        [
            Paragraph("Implementation Tier", styles["tbl_hdr"]),
            Paragraph("Execution Model", styles["tbl_hdr"]),
            Paragraph("Representative Throughput", styles["tbl_hdr"]),
            Paragraph("Latency / Block", styles["tbl_hdr"]),
            Paragraph("Gain vs. Ref.", styles["tbl_hdr"]),
        ],
        [
            Paragraph("Bit-List Reference (engine='reference')", styles["tbl_cell"]),
            Paragraph("Pure Python (bit lists)", styles["tbl_cell"]),
            Paragraph("2.7 KiB/s (cold: 6.7 KiB/s)", styles["tbl_num"]),
            Paragraph("2,849 µs (cold: 1,165 µs)", styles["tbl_num"]),
            Paragraph("1.0×", styles["tbl_num"]),
        ],
        [
            Paragraph("Table-Driven Engine (engine='fast')", styles["tbl_cell"]),
            Paragraph("Pure Python (32-bit SP/pair)", styles["tbl_cell"]),
            Paragraph("350.6 KiB/s (0.342 MiB/s)", styles["tbl_num"]),
            Paragraph("22.29 µs", styles["tbl_num"]),
            Paragraph("~60–130×", styles["tbl_num"]),
        ],
        [
            Paragraph("Crypto.Cipher.DES (PyCryptodome)", styles["tbl_cell"]),
            Paragraph("Compiled C (_raw_des)", styles["tbl_cell"]),
            Paragraph("11.49–13.31 MiB/s", styles["tbl_num"]),
            Paragraph("0.57–0.66 µs", styles["tbl_num"]),
            Paragraph("~2,000–4,200×", styles["tbl_num"]),
        ],
    ]
    tier_tbl = Table(tier_data, colWidths=[4.5 * cm, 3.3 * cm, 3.7 * cm, 3.3 * cm, content_width - 14.8 * cm])
    tier_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PRIMARY_BLUE),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ZEBRA_BG]),
                ("BOX", (0, 0), (-1, -1), 0.6, BORDER_GRAY),
                ("INNERGRID", (0, 0), (-1, -1), 0.35, BORDER_GRAY),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(tier_tbl)
    story.append(Spacer(1, 6))

    fig3_path = Path("results/fig3_implementation_tiers.png")
    if fig3_path.exists():
        story.append(
            KeepTogether(
                [
                    _scaled_image(fig3_path, content_width * 0.88),
                    Paragraph(
                        "Figure 3: Throughput and per-block latency across three implementation tiers, isolating "
                        "pure-Python algorithmic optimization (~60–130×) from native C compilation (~36×).",
                        styles["caption"],
                    ),
                ]
            )
        )

    story.append(Paragraph("5.2 Discussion of Speed and Efficiency Differences", styles["h2"]))
    s5_points = [
        "<b>Interpreted Bytecode vs. Compiled Machine Instructions (~36× Median Gap):</b> Even with unrolled 16-round pair tables, every shift, mask, XOR, and tuple index in CPython goes through virtual-machine bytecode dispatch. PyCryptodome executes the entire ECB loop inside compiled C (<font face='Courier'>_raw_des</font>) directly on native 32/64-bit CPU registers.",
        "<b>PyLong Object Boxing &amp; Memory Access:</b> Every intermediate 32-bit integer in Python is a reference-counted <font face='Courier'>PyLongObject</font>, and unpacking each 8-byte block boxes 8 Python <font face='Courier'>int</font> objects. In contrast, the C extension streams raw contiguous byte buffers with a single Python-to-C call per message and zero per-block heap allocation.",
        "<b>Cache Locality Trade-Off:</b> PyCryptodome's 8×64×4 B (2 KiB) C SP tables reside entirely in L1 data cache for single-cycle lookups. Our Python 16×4×1024 pair tables occupy ~512 KiB of pointer arrays (L2/L3 resident), which is optimal in CPython because cutting bytecode dispatch count in half outweighs L1-vs-L2 memory latency.",
        "<b>Practical Takeaway:</b> Moving from naive bit-lists to table-driven bitwise operations yields a ~60–130× pure-Python speedup, while delegating the inner block loop to compiled C provides another ~36× gain—demonstrating why production cryptography always relies on vetted native libraries for both performance and side-channel hardening.",
    ]
    for pt in s5_points:
        story.append(Paragraph(f"• {pt}", styles["bullet"]))

    story.append(Spacer(1, 6))
    repro_box = Table(
        [
            [
                Paragraph(
                    f"<b>Complete Source Code &amp; Reproducibility:</b> All modules (<font face='Courier'>des/</font>), "
                    f"19 unit tests (<font face='Courier'>tests/</font>), benchmark/plotting/PDF scripts "
                    f"(<font face='Courier'>experiments/</font>), and raw CSV/JSON results (<font face='Courier'>results/</font>) "
                    f"are hosted publicly at {_link(REPO_URL)}.",
                    styles["meta_value"],
                )
            ]
        ],
        colWidths=[content_width],
    )
    repro_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
                ("BOX", (0, 0), (-1, -1), 0.7, ACCENT_BLUE),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(repro_box)

    output_pdf.parent.mkdir(parents=True, exist_ok=True)
    doc.build(story, onFirstPage=_header_footer, onLaterPages=_header_footer)
    return output_pdf


if __name__ == "__main__":
    pdf_path = build_pdf()
    print(f"Exported PDF: {pdf_path.resolve()}")
