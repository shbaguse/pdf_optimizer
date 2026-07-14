"""
Auto-crop & perspective correction untuk hasil foto dokumen dari kamera.
Deteksi tepi dokumen (Canny + contour 4 titik) → warpPerspective supaya
hasilnya tegak lurus seperti scanner. Fallback ke gambar asli kalau
tepi dokumen tidak terdeteksi (misal background terlalu ramai).
"""
import cv2
import numpy as np


def order_points(pts: np.ndarray) -> np.ndarray:
    """Urutkan 4 titik: top-left, top-right, bottom-right, bottom-left."""
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    return rect


def four_point_transform(image: np.ndarray, pts: np.ndarray) -> np.ndarray:
    rect = order_points(pts)
    (tl, tr, br, bl) = rect

    width_a = np.linalg.norm(br - bl)
    width_b = np.linalg.norm(tr - tl)
    max_width = max(int(width_a), int(width_b))

    height_a = np.linalg.norm(tr - br)
    height_b = np.linalg.norm(tl - bl)
    max_height = max(int(height_a), int(height_b))

    if max_width < 10 or max_height < 10:
        return image  # kontur terlalu kecil, kemungkinan bukan dokumen

    dst = np.array([
        [0, 0],
        [max_width - 1, 0],
        [max_width - 1, max_height - 1],
        [0, max_height - 1],
    ], dtype="float32")

    m = cv2.getPerspectiveTransform(rect, dst)
    return cv2.warpPerspective(image, m, (max_width, max_height))


def find_document_contour(image: np.ndarray):
    """Return 4 titik sudut dokumen (dalam skala gambar asli), atau None kalau tidak ketemu."""
    orig_h, orig_w = image.shape[:2]
    ratio = orig_h / 800.0 if orig_h > 800 else 1.0
    small = cv2.resize(image, (int(orig_w / ratio), int(orig_h / ratio)))

    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    edged = cv2.Canny(gray, 50, 150)
    edged = cv2.dilate(edged, np.ones((3, 3), np.uint8), iterations=1)

    contours, _ = cv2.findContours(edged.copy(), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    contours = sorted(contours, key=cv2.contourArea, reverse=True)[:5]

    small_area = small.shape[0] * small.shape[1]

    for c in contours:
        peri = cv2.arcLength(c, True)
        approx = cv2.approxPolyDP(c, 0.02 * peri, True)
        if len(approx) == 4 and cv2.contourArea(approx) > 0.15 * small_area:
            return approx.reshape(4, 2).astype("float32") * ratio

    return None


def auto_scan(image_bytes: bytes, enhance_mode: str = "color") -> tuple[bytes, bool]:
    """
    Proses gambar hasil foto kamera jadi "hasil scan":
    1. Deteksi & luruskan (perspective correction) kalau tepi dokumen ketemu
    2. Enhance: mode "color" (contrast boost/CLAHE) atau "bw" (hitam-putih tajam ala scanner)

    Return: (jpeg_bytes, corrected) — corrected=True kalau perspective correction berhasil diterapkan.
    """
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    image = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Gagal decode gambar")

    corrected = False
    pts = find_document_contour(image)
    if pts is not None:
        warped = four_point_transform(image, pts)
        if warped is not image:
            image = warped
            corrected = True

    if enhance_mode == "bw":
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        result = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY, 25, 15,
        )
        result = cv2.cvtColor(result, cv2.COLOR_GRAY2BGR)
    else:
        lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        l = clahe.apply(l)
        result = cv2.cvtColor(cv2.merge((l, a, b)), cv2.COLOR_LAB2BGR)

    ok, buf = cv2.imencode(".jpg", result, [cv2.IMWRITE_JPEG_QUALITY, 92])
    if not ok:
        raise ValueError("Gagal encode hasil")

    return buf.tobytes(), corrected
