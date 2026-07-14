import os
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse, JSONResponse

from utils.session_manager import create_session, get_session_path, delete_session
from services.image_service import resize_image, SUPPORTED_FORMATS, PRESETS, OUTPUT_FORMAT_MAP

router = APIRouter(prefix="/api/image", tags=["image"])

MAX_SIZE_MB    = int(os.getenv("MAX_FILE_SIZE_MB", "100"))
MAX_SIZE_BYTES = MAX_SIZE_MB * 1024 * 1024


@router.post("/resize")
async def image_resize(
    file: UploadFile = File(...),
    width: int | None = Form(None),
    height: int | None = Form(None),
    preset: str | None = Form(None),
    maintain_aspect: bool = Form(True),
    output_format: str = Form("jpg"),
    quality: int = Form(85),
    dpi: int | None = Form(None),
):
    # Validasi ekstensi
    ext = Path(file.filename).suffix.lstrip(".").lower()
    if ext not in SUPPORTED_FORMATS:
        raise HTTPException(400, f"Format tidak didukung. Pilihan: {', '.join(SUPPORTED_FORMATS)}")

    # Validasi output format
    if output_format.lower() not in OUTPUT_FORMAT_MAP:
        raise HTTPException(400, "Output format tidak valid. Pilihan: jpg, png, webp")

    # Validasi input dimensi
    if not preset and not width and not height:
        raise HTTPException(400, "Tentukan width, height, atau pilih preset")

    # Validasi quality
    quality = max(1, min(100, quality))

    # Baca file
    content = await file.read()
    if len(content) > MAX_SIZE_BYTES:
        raise HTTPException(413, f"File terlalu besar. Maksimal {MAX_SIZE_MB}MB")

    # Buat session
    session_id, session_path = create_session()
    input_path  = session_path / f"input{Path(file.filename).suffix}"
    output_path = session_path / f"{Path(file.filename).stem}_resized"  # ext ditentukan service

    input_path.write_bytes(content)

    success, msg, info = resize_image(
        input_path, output_path,
        width=width,
        height=height,
        preset=preset,
        maintain_aspect=maintain_aspect,
        output_format=output_format,
        quality=quality,
        dpi=dpi,
    )

    if not success:
        delete_session(session_id)
        raise HTTPException(500, msg)

    filename = info["output_filename"]

    return JSONResponse({
        "session_id":      session_id,
        "filename":        filename,
        "download_url":    f"/api/image/download/{session_id}/{filename}",
        "original_size":   info["original_size"],
        "result_size":     info["result_size"],
        "original_bytes":  info["original_bytes"],
        "result_bytes":    info["result_bytes"],
        "reduction_pct":   info["reduction_pct"],
    })


@router.get("/download/{session_id}/{filename}")
async def image_download(session_id: str, filename: str, delete_after: bool = False):
    session_path = get_session_path(session_id)
    if not session_path:
        raise HTTPException(404, "Session tidak ditemukan atau sudah expired")

    file_path = session_path / filename
    if not file_path.exists():
        raise HTTPException(404, "File tidak ditemukan")

    # Deteksi media type
    ext = Path(filename).suffix.lower()
    media_type_map = {
        ".jpg":  "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png":  "image/png",
        ".webp": "image/webp",
    }
    media_type = media_type_map.get(ext, "application/octet-stream")

    if delete_after:
        created_file = session_path / ".created"
        if created_file.exists():
            created_file.write_text("2000-01-01T00:00:00")

    return FileResponse(
        file_path,
        filename=filename,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/presets")
async def list_presets():
    return JSONResponse({"presets": list(PRESETS.keys())})
