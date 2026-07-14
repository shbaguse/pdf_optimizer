import os
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse, JSONResponse

from utils.session_manager import create_session, get_session_path, delete_session
from services.pdf_service import resize_pdf, PAPER_SIZES, CUSTOM_SIZES_PT

router = APIRouter(prefix="/api/pdf", tags=["pdf"])

MAX_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "100"))
MAX_SIZE_BYTES = MAX_SIZE_MB * 1024 * 1024


@router.post("/resize")
async def pdf_resize(
    file: UploadFile = File(...),
    paper_size: str = Form("a4"),
    orientation: str = Form("portrait"),
    scale_content: bool = Form(True),
):
    # Validasi tipe file
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Hanya file PDF yang diterima")

    # Baca file dan cek ukuran
    content = await file.read()
    if len(content) > MAX_SIZE_BYTES:
        raise HTTPException(413, f"File terlalu besar. Maksimal {MAX_SIZE_MB}MB")

    # Validasi paper_size
    valid_sizes = list(PAPER_SIZES.keys()) + list(CUSTOM_SIZES_PT.keys())
    if paper_size.lower() not in valid_sizes:
        raise HTTPException(400, f"Ukuran kertas tidak valid. Pilihan: {', '.join(valid_sizes)}")

    # Buat session
    session_id, session_path = create_session()
    input_path  = session_path / "input.pdf"
    output_name = f"{Path(file.filename).stem}_{paper_size.upper()}.pdf"
    output_path = session_path / output_name

    # Tulis input ke disk sementara
    input_path.write_bytes(content)

    # Proses via Ghostscript
    orig_size = len(content)
    success, msg = await resize_pdf(
        input_path, output_path,
        paper_size=paper_size,
        orientation=orientation,
        scale_content=scale_content,
    )

    if not success:
        delete_session(session_id)
        raise HTTPException(500, msg)

    final_size = output_path.stat().st_size

    return JSONResponse({
        "session_id":      session_id,
        "filename":        output_name,
        "download_url":    f"/api/pdf/download/{session_id}/{output_name}",
        "original_bytes":  orig_size,
        "result_bytes":    final_size,
        "reduction_pct":   round((1 - final_size / orig_size) * 100, 1) if orig_size else 0,
    })


@router.get("/download/{session_id}/{filename}")
async def pdf_download(session_id: str, filename: str, delete_after: bool = False):
    session_path = get_session_path(session_id)
    if not session_path:
        raise HTTPException(404, "Session tidak ditemukan atau sudah expired")

    file_path = session_path / filename
    if not file_path.exists():
        raise HTTPException(404, "File tidak ditemukan")

    # Gunakan background task untuk delete after send jika diminta
    if delete_after:
        # Kirim dulu, lalu hapus via lifespan event (workaround sederhana)
        response = FileResponse(
            file_path,
            filename=filename,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
        # Flag session untuk dihapus setelah response dikirim
        # APScheduler akan bersihkan dalam interval berikutnya
        # Untuk immediate delete, jadikan TTL = 0 dengan menghapus .created
        created_file = session_path / ".created"
        if created_file.exists():
            created_file.write_text("2000-01-01T00:00:00")  # Set ke masa lalu → expired
        return response

    return FileResponse(
        file_path,
        filename=filename,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
