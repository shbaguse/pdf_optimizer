import asyncio
from pathlib import Path

# Mapping nama kertas ke format Ghostscript (-sPAPERSIZE)
PAPER_SIZES = {
    "a3":     "a3",
    "a4":     "a4",
    "a5":     "a5",
    "a6":     "a6",
    "letter": "letter",
    "legal":  "legal",
    "f4":     None,   # F4 tidak ada di GS, pakai custom
}

# Dimensi F4 dalam points (1 inch = 72 pts)
# F4 = 215.9mm x 330.2mm → 612 x 936 pts (approx)
F4_WIDTH_PT  = 612
F4_HEIGHT_PT = 936

# Custom sizes dalam points (width x height)
CUSTOM_SIZES_PT = {
    "f4": (F4_WIDTH_PT, F4_HEIGHT_PT),
}


async def resize_pdf(
    input_path: Path,
    output_path: Path,
    paper_size: str,
    orientation: str = "portrait",    # "portrait" | "landscape"
    scale_content: bool = True,        # True = Shrink to Fit (Ghostscript -dPDFFitPage)
) -> tuple[bool, str]:
    """
    Resize PDF menggunakan Ghostscript.
    Return: (success: bool, message: str)
    """
    paper_size = paper_size.lower()

    if paper_size in CUSTOM_SIZES_PT:
        # Custom size (misal F4): gunakan -dDEVICEWIDTHPOINTS / -dDEVICEHEIGHTPOINTS
        w_pt, h_pt = CUSTOM_SIZES_PT[paper_size]
        if orientation == "landscape":
            w_pt, h_pt = h_pt, w_pt
        cmd = _build_gs_cmd_custom(input_path, output_path, w_pt, h_pt, scale_content)
    else:
        gs_paper = PAPER_SIZES.get(paper_size, "a4")
        if orientation == "landscape":
            # Ghostscript landscape: swap via -dDEVICEWIDTHPOINTS tidak reliable
            # Cara paling aman: tambah -c "<</Orientation 3>> setpagedevice"
            cmd = _build_gs_cmd_landscape(input_path, output_path, gs_paper, scale_content)
        else:
            cmd = _build_gs_cmd_portrait(input_path, output_path, gs_paper, scale_content)

    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=120)

        if proc.returncode != 0:
            err = stderr.decode(errors="replace")
            return False, f"Ghostscript error: {err[:500]}"

        if not output_path.exists() or output_path.stat().st_size == 0:
            return False, "Output file kosong atau tidak terbuat"

        return True, "OK"

    except asyncio.TimeoutError:
        return False, "Proses timeout (>120 detik). Coba file lebih kecil."
    except FileNotFoundError:
        return False, "Ghostscript (gs) tidak ditemukan di server. Jalankan: sudo apt install ghostscript"
    except Exception as e:
        return False, str(e)


def _build_gs_cmd_portrait(input_path, output_path, paper, scale_content):
    cmd = [
        "gs",
        "-sDEVICE=pdfwrite",
        "-dNOPAUSE",
        "-dBATCH",
        "-dQUIET",
        f"-sPAPERSIZE={paper}",
        "-dFIXEDMEDIA",
    ]
    if scale_content:
        cmd.append("-dPDFFitPage")
    cmd += [f"-sOutputFile={output_path}", str(input_path)]
    return cmd


def _build_gs_cmd_landscape(input_path, output_path, paper, scale_content):
    cmd = [
        "gs",
        "-sDEVICE=pdfwrite",
        "-dNOPAUSE",
        "-dBATCH",
        "-dQUIET",
        f"-sPAPERSIZE={paper}",
        "-dFIXEDMEDIA",
    ]
    if scale_content:
        cmd.append("-dPDFFitPage")
    # Set landscape orientation via PostScript
    cmd += [
        "-c", "<</Orientation 3>> setpagedevice",
        "-f", str(input_path),
        f"-sOutputFile={output_path}",
    ]
    return cmd


def _build_gs_cmd_custom(input_path, output_path, w_pt, h_pt, scale_content):
    cmd = [
        "gs",
        "-sDEVICE=pdfwrite",
        "-dNOPAUSE",
        "-dBATCH",
        "-dQUIET",
        f"-dDEVICEWIDTHPOINTS={w_pt}",
        f"-dDEVICEHEIGHTPOINTS={h_pt}",
        "-dFIXEDMEDIA",
    ]
    if scale_content:
        cmd.append("-dPDFFitPage")
    cmd += [f"-sOutputFile={output_path}", str(input_path)]
    return cmd
