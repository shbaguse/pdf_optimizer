import asyncio
from pathlib import Path
from PIL import Image

SUPPORTED_IMAGE  = {"jpg", "jpeg", "png", "webp", "bmp", "tiff"}
SUPPORTED_OFFICE = {"docx", "xlsx", "pptx", "doc", "xls", "ppt", "odt", "ods", "odp"}


async def images_to_pdf(
    input_paths: list[Path],
    output_path: Path,
) -> tuple[bool, str]:
    """
    Konversi satu atau beberapa gambar menjadi satu PDF.
    Urutan halaman sesuai urutan input_paths.
    """
    try:
        images = []
        for p in input_paths:
            img = Image.open(p).convert("RGB")
            images.append(img)

        if not images:
            return False, "Tidak ada gambar valid"

        first = images[0]
        rest  = images[1:] if len(images) > 1 else []

        first.save(
            output_path,
            format="PDF",
            save_all=True,
            append_images=rest,
            resolution=150,
        )

        if not output_path.exists() or output_path.stat().st_size == 0:
            return False, "Output PDF kosong"

        return True, "OK"

    except Exception as e:
        return False, str(e)


async def office_to_pdf(
    input_path: Path,
    output_dir: Path,
) -> tuple[bool, str, Path | None]:
    """
    Konversi dokumen Office ke PDF via LibreOffice headless.
    Return: (success, message, output_path)
    """
    cmd = [
        "libreoffice",
        "--headless",
        "--convert-to", "pdf",
        "--outdir", str(output_dir),
        str(input_path),
    ]

    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=120)

        if proc.returncode != 0:
            err = stderr.decode(errors="replace")
            return False, f"LibreOffice error: {err[:500]}", None

        # LibreOffice output: input filename dengan ekstensi .pdf
        output_path = output_dir / (input_path.stem + ".pdf")

        if not output_path.exists() or output_path.stat().st_size == 0:
            return False, "Output PDF kosong atau tidak terbuat", None

        return True, "OK", output_path

    except asyncio.TimeoutError:
        return False, "Proses timeout (>120 detik). Coba file lebih kecil.", None
    except FileNotFoundError:
        return False, "LibreOffice tidak ditemukan. Jalankan: sudo apt install libreoffice", None
    except Exception as e:
        return False, str(e), None
