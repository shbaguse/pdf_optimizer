#!/bin/bash
# Deploy PDF & Image Resizer ke server-lab
# Jalankan sebagai user tb: bash deploy.sh

set -e
APP_DIR="/home/tb/apps/pdf-image-resizer"
SERVICE="pdf-image-resizer"

echo "=== [1/6] Install system dependencies ==="
sudo apt-get update -qq
sudo apt-get install -y ghostscript python3-venv python3-pip

echo "=== [2/6] Buat direktori ==="
mkdir -p "$APP_DIR"/{routers,services,utils,templates,static}

echo "=== [3/6] Copy files ke $APP_DIR ==="
# Jalankan dari direktori yang berisi file hasil clone/copy
cp -r . "$APP_DIR/"

echo "=== [4/6] Setup Python venv ==="
cd "$APP_DIR"
python3 -m venv venv
venv/bin/pip install --upgrade pip -q
venv/bin/pip install -r requirements.txt -q

echo "=== [5/6] Install systemd service ==="
sudo cp "$APP_DIR/pdf-image-resizer.service" /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable "$SERVICE"
sudo systemctl restart "$SERVICE"

echo "=== [6/6] Verifikasi ==="
sleep 2
STATUS=$(systemctl is-active "$SERVICE")
if [ "$STATUS" = "active" ]; then
  echo "✅ Service $SERVICE berjalan di port 8088"
  echo "   Akses: http://192.168.10.17:8088"
  echo "   Tailscale: http://100.86.201.14:8088"
else
  echo "❌ Service gagal start. Cek log:"
  echo "   journalctl -u $SERVICE -n 30"
fi

echo ""
echo "=== Verifikasi Ghostscript ==="
gs --version && echo "✅ Ghostscript OK" || echo "❌ Ghostscript tidak ditemukan"
