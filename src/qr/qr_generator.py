from pathlib import Path

import qrcode


PROJECT_ROOT = Path(__file__).resolve().parents[2]
QR_OUTPUT_DIR = PROJECT_ROOT / "assets" / "qr_codes"


def generate_qr(product_id):
    product_id = str(product_id).strip()
    if not product_id:
        raise ValueError("product_id không được để trống")

    QR_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    qr_image = qrcode.make(product_id)
    safe_product_id = product_id.replace("/", "_").replace("\\", "_")
    file_path = QR_OUTPUT_DIR / f"{safe_product_id}.png"
    qr_image.save(file_path)

    return file_path
