# pdf-image-resizer

## Overview
PDF dan Image resize/compress tool. Backend: Ghostscript (PDF), LibreOffice headless (Office-to-PDF).

## Stack
- **Runtime:** FastAPI + Uvicorn/Gunicorn
- **Port:** 8090 (internal: 9088) (via Nginx)
- **Database:** Tidak ada DB
- **Venv:** ~/apps/venvs/fastapi

## Service Management
```bash
sudo systemctl status pdf-image-resizer
sudo systemctl restart pdf-image-resizer
sudo systemctl stop pdf-image-resizer
sudo journalctl -u pdf-image-resizer -f
```

## Last Updated
2026-06-30

## Notes
- Jangan edit file langsung di production. Gunakan patch script.
- Backup otomatis ke NAS setiap malam via cron.
