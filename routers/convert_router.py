import os
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse, JSONResponse, Response

from utils.session_manager import create_session, get_session_path, delete_session
from services.convert_service import (
    images_to_pdf, office_to_pdf,
    SUPPORTED_IMAGE, SUPPORTED_OFFICE,
)
from services.scan_service import auto_scan

router = APIRouter(prefix="/api/convert", tags=["convert"])

MAX_SIZE_MB    = int(os.getenv("MAX_FILE_SIZE_MB", "100"))
MAX_SIZE_BYTES = MAX_SIZE_MB * 1024 * 1024
ALL_SUPPORTED  = SUPPORTED_IMAGE | SUPPORTED_OFFICE


@router.post("/scan-enhance")
async def scan_enhance(
    file: UploadFile = File(...),
    mode: str = Form("color"),  # "color" atau "bw"
):
    """
    Auto-crop + perspective correction untuk foto dokumen dari kamera.
    Return: gambar JPEG hasil koreksi (bukan JSON), header X-Corrected
    menandakan apakah tepi dokumen berhasil dideteksi & diluruskan.
    """
    content = await file.read()
    if len(content) > MAX_SIZE_BYTES:
        raise HTTPException(413, f"File terlalu besar. Maksimal {MAX_SIZE_MB}MB")

    if mode not in ("color", "bw"):
        mode = "color"

    try:
        processed, corrected = auto_scan(content, enhance_mode=mode)
    except Exception as e:
        raise HTTPException(500, f"Gagal proses gambar: {e}")

    return Response(
        content=processed,
        media_type="image/jpeg",
        headers={"X-Corrected": "true" if corrected else "false"},
    )


@router.post("/to-pdf")
async def convert_to_pdf(files: list[UploadFile] = File(...)):
    """
    Convert gambar atau dokumen Office ke PDF.
    - Gambar: bisa multi-file → digabung jadi 1 PDF multi-halaman
    - Office (docx/xlsx/pptx): 1 file per request
    """
    if not files:
        raise HTTPException(400, "Tidak ada file yang diupload")

    # Baca & validasi semua file
    file_data = []
    for f in files:
        ext = Path(f.filename).suffix.lstrip(".").lower()
        if ext not in ALL_SUPPORTED:
            raise HTTPException(
                400,
                f"Format '{ext}' tidak didukung. "
                f"Gambar: {', '.join(sorted(SUPPORTED_IMAGE))} | "
                f"Dokumen: {', '.join(sorted(SUPPORTED_OFFICE))}"
            )
        content = await f.read()
        if len(content) > MAX_SIZE_BYTES:
            raise HTTPException(413, f"File '{f.filename}' terlalu besar. Maksimal {MAX_SIZE_MB}MB")
        file_data.append((f.filename, ext, content))

    # Tentukan mode berdasarkan tipe file pertama
    first_ext = file_data[0][1]
    is_office  = first_ext in SUPPORTED_OFFICE
    is_image   = first_ext in SUPPORTED_IMAGE

    # Validasi: jangan campur office dan image
    for fname, ext, _ in file_data[1:]:
        if is_office and ext in SUPPORTED_IMAGE:
            raise HTTPException(400, "Jangan campur file Office dan gambar dalam satu request")
        if is_image and ext in SUPPORTED_OFFICE:
            raise HTTPException(400, "Jangan campur file gambar dan Office dalam satu request")

    # Office: hanya 1 file
    if is_office and len(file_data) > 1:
        raise HTTPException(400, "Konversi dokumen Office: 1 file per request")

    # Buat session
    session_id, session_path = create_session()

    try:
        if is_image:
            # Simpan semua gambar ke session
            input_paths = []
            for fname, ext, content in file_data:
                p = session_path / fname
                p.write_bytes(content)
                input_paths.append(p)

            # Nama output: nama file pertama atau "images_combined"
            if len(input_paths) == 1:
                out_name = Path(file_data[0][0]).stem + ".pdf"
            else:
                out_name = "images_combined.pdf"
            output_path = session_path / out_name

            success, msg = await images_to_pdf(input_paths, output_path)

            if not success:
                delete_session(session_id)
                raise HTTPException(500, msg)

        else:
            # Office → PDF via LibreOffice
            fname, ext, content = file_data[0]
            input_path = session_path / fname
            input_path.write_bytes(content)

            success, msg, output_path = await office_to_pdf(input_path, session_path)

            if not success:
                delete_session(session_id)
                raise HTTPException(500, msg)

            out_name = output_path.name

        orig_bytes  = sum(len(c) for _, _, c in file_data)
        final_bytes = output_path.stat().st_size

        return JSONResponse({
            "session_id":   session_id,
            "filename":     out_name,
            "download_url": f"/api/convert/download/{session_id}/{out_name}",
            "input_files":  len(file_data),
            "original_bytes": orig_bytes,
            "result_bytes":   final_bytes,
        })

    except HTTPException:
        raise
    except Exception as e:
        delete_session(session_id)
        raise HTTPException(500, str(e))


@router.get("/download/{session_id}/{filename}")
async def convert_download(session_id: str, filename: str, delete_after: bool = False):
    session_path = get_session_path(session_id)
    if not session_path:
        raise HTTPException(404, "Session tidak ditemukan atau sudah expired")

    file_path = session_path / filename
    if not file_path.exists():
        raise HTTPException(404, "File tidak ditemukan")

    if delete_after:
        created_file = session_path / ".created"
        if created_file.exists():
            created_file.write_text("2000-01-01T00:00:00")

    return FileResponse(
        file_path,
        filename=filename,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
