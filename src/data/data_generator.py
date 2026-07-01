import csv
import random
from datetime import datetime, timedelta


STAGES = [
    "Trang trại",
    "Nhà máy giết mổ",
    "Kho lạnh",
    "Xe vận chuyển",
    "Siêu thị",
]

PIG_FARMS = [
    "Trang trại An Phú",
    "Trang trại Bình Minh",
    "Trang trại Hòa Phát",
    "Trang trại Phú Gia",
]

SLAUGHTERHOUSES = [
    "Nhà máy giết mổ Sạch Việt",
    "Nhà máy giết mổ An Toàn",
    "Nhà máy giết mổ Tân Phát",
]

WAREHOUSES = [
    "Kho lạnh Long Hậu",
    "Kho lạnh Sóng Thần",
    "Kho lạnh Cát Lái",
]

TRUCKS = [
    "Xe lạnh 51C-12345",
    "Xe lạnh 51D-67890",
    "Xe lạnh 50H-24680",
    "Xe lạnh 60C-13579",
]

SUPERMARKETS = [
    "Siêu thị Co.opmart Quận 1",
    "Siêu thị WinMart Thủ Đức",
    "Siêu thị GO! An Lạc",
    "Siêu thị Mega Market Bình Phú",
]

LOCATIONS_BY_STAGE = {
    "Trang trại": ["Đồng Nai", "Bình Dương", "Long An", "Tiền Giang"],
    "Nhà máy giết mổ": ["TP. Hồ Chí Minh", "Đồng Nai", "Bình Dương"],
    "Kho lạnh": ["Long Hậu", "Sóng Thần", "Cát Lái"],
    "Xe vận chuyển": ["Quốc lộ 1A", "Cao tốc Long Thành", "Vành đai 3"],
    "Siêu thị": ["Quận 1", "Thủ Đức", "Bình Tân", "Quận 6"],
}

STATUS_BY_STAGE = {
    "Trang trại": "Đã xuất chuồng",
    "Nhà máy giết mổ": "Đã kiểm dịch",
    "Kho lạnh": "Đang bảo quản lạnh",
    "Xe vận chuyển": "Đang vận chuyển",
    "Siêu thị": "Sẵn sàng bán",
}

TEMPERATURE_BY_STAGE = {
    "Trang trại": (24.0, 32.0),
    "Nhà máy giết mổ": (8.0, 15.0),
    "Kho lạnh": (0.0, 4.0),
    "Xe vận chuyển": (2.0, 6.0),
    "Siêu thị": (2.0, 7.0),
}


def generate_supply_chain_data(total_records=100):
    records = []
    if total_records <= 0:
        return records

    start_time = datetime.now() - timedelta(days=30)
    product_count = (total_records + len(STAGES) - 1) // len(STAGES)

    for product_number in range(1, product_count + 1):
        product_id = f"PORK-{product_number:04d}"
        pig_farm = random.choice(PIG_FARMS)
        slaughterhouse = random.choice(SLAUGHTERHOUSES)
        warehouse = random.choice(WAREHOUSES)
        truck = random.choice(TRUCKS)
        supermarket = random.choice(SUPERMARKETS)
        record_time = start_time + timedelta(hours=random.randint(0, 240))

        for stage_index, stage in enumerate(STAGES):
            min_temp, max_temp = TEMPERATURE_BY_STAGE[stage]
            if stage_index > 0:
                record_time += timedelta(hours=random.randint(6, 18))

            records.append(
                {
                    "product_id": product_id,
                    "pig_farm": pig_farm,
                    "slaughterhouse": slaughterhouse,
                    "warehouse": warehouse,
                    "truck": truck,
                    "supermarket": supermarket,
                    "temperature": round(random.uniform(min_temp, max_temp), 1),
                    "time": record_time.isoformat(timespec="minutes"),
                    "location": random.choice(LOCATIONS_BY_STAGE[stage]),
                    "status": STATUS_BY_STAGE[stage],
                }
            )

    return records[:total_records]


def save_to_csv(records, file_path="supply_chain_data.csv"):
    fieldnames = [
        "product_id",
        "pig_farm",
        "slaughterhouse",
        "warehouse",
        "truck",
        "supermarket",
        "temperature",
        "time",
        "location",
        "status",
    ]

    with open(file_path, "w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)


if __name__ == "__main__":
    data = generate_supply_chain_data(total_records=100)
    save_to_csv(data)
