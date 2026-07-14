from pathlib import Path
from PIL import Image

SUPPORTED_FORMATS = {"jpg", "jpeg", "png", "webp", "bmp", "tiff"}

OUTPUT_FORMAT_MAP = {
    "jpg":  ("JPEG", ".jpg"),
    "png":  ("PNG",  ".png"),
    "webp": ("WEBP", ".webp"),
}

# Preset resolusi populer (width, height) dalam pixel
PRESETS = {
    "instagram_square":  (1080, 1080),
    "instagram_portrait":(1080, 1350),
    "instagram_landscape":(1080, 566),
    "linkedin_post":     (1200, 627),
    "foto_3x4_300dpi":  (354,  472),
    "foto_4x6_300dpi":  (1200, 1800),
    "a4_72dpi":          (595,  842),
    "a4_150dpi":         (1240, 1754),
    "a4_300dpi":         (2480, 3508),
    "a5_150dpi":         (874,  1240),
    "a5_300dpi":         (1748, 2480),
}


def resize_image(
    input_path: Path,
    output_path: Path,
    width: int | None = None,
    height: int | None = None,
    preset: str | None = None,
    maintain_aspect: bool = True,
    output_format: str = "jpg",
    quality: int = 85,
    dpi: int | None = None,
) -> tuple[bool, str, dict]:
    """
    Resize image menggunakan Pillow.
    Return: (success, message, info_dict)
    """
    try:
        img = Image.open(input_path)
        orig_w, orig_h = img.size
        orig_mode = img.mode

        # Tentukan target dimensi
        if preset and preset in PRESETS:
            target_w, target_h = PRESETS[preset]
        elif width and height:
            target_w, target_h = width, height
        elif width and maintain_aspect:
            ratio = width / orig_w
            target_w = width
            target_h = int(orig_h * ratio)
        elif height and maintain_aspect:
            ratio = height / orig_h
            target_w = int(orig_w * ratio)
            target_h = height
        else:
            target_w = width or orig_w
            target_h = height or orig_h

        # Resize
        resized = img.resize((target_w, target_h), Image.LANCZOS)

        # Format output
        fmt_key = output_format.lower()
        if fmt_key not in OUTPUT_FORMAT_MAP:
            fmt_key = "jpg"
        pil_format, ext = OUTPUT_FORMAT_MAP[fmt_key]

        # Pastikan ekstensi output sesuai
        output_path = output_path.with_suffix(ext)

        # Convert mode jika perlu
        if pil_format == "JPEG" and resized.mode in ("RGBA", "P"):
            resized = resized.convert("RGB")

        # Save kwargs
        save_kwargs = {}
        if pil_format == "JPEG":
            save_kwargs["quality"] = quality
            save_kwargs["optimize"] = True
        elif pil_format == "PNG":
            save_kwargs["optimize"] = True
        elif pil_format == "WEBP":
            save_kwargs["quality"] = quality

        if dpi:
            save_kwargs["dpi"] = (dpi, dpi)

        resized.save(output_path, format=pil_format, **save_kwargs)

        orig_size  = input_path.stat().st_size
        final_size = output_path.stat().st_size

        info = {
            "original_size":   f"{orig_w}x{orig_h}",
            "result_size":     f"{target_w}x{target_h}",
            "original_bytes":  orig_size,
            "result_bytes":    final_size,
            "reduction_pct":   round((1 - final_size / orig_size) * 100, 1) if orig_size else 0,
            "output_filename": output_path.name,
        }

        return True, "OK", info

    except Exception as e:
        return False, str(e), {}
