import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent
SRC_DIR = ROOT_DIR / "src"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai.ai_detector import TEMPERATURE_RULES, TEMPERATURE_WARNING_TOLERANCE, assess_temperature, detect_anomaly
from blockchain.blockchain import Blockchain
from data.data_generator import generate_supply_chain_data
from qr.qr_generator import generate_qr


SUPPLY_CHAIN_STAGES = [
    "Trang trại",
    "Nhà máy giết mổ",
    "Kho lạnh",
    "Xe vận chuyển",
    "Siêu thị",
]

STATUS_BY_STAGE = {
    "Trang trại": "Đã xuất chuồng",
    "Nhà máy giết mổ": "Đã kiểm dịch",
    "Kho lạnh": "Đang bảo quản lạnh",
    "Xe vận chuyển": "Đang vận chuyển",
    "Siêu thị": "Sẵn sàng bán",
}

DEFAULT_TEMPERATURE_BY_STAGE = {
    "Trang trại": 28.0,
    "Nhà máy giết mổ": 10.0,
    "Kho lạnh": 3.0,
    "Xe vận chuyển": 4.0,
    "Siêu thị": 7.0,
}

DATA_COLUMNS = [
    "product_id",
    "stage",
    "pig_farm",
    "slaughterhouse",
    "warehouse",
    "truck",
    "supermarket",
    "temperature",
    "time",
    "location",
]


st.set_page_config(page_title="Truy xuất nguồn gốc thịt heo", layout="wide")


@st.cache_data(show_spinner=False)
def create_initial_data():
    generated_data = pd.DataFrame(generate_supply_chain_data(100))
    if "stage" not in generated_data.columns:
        generated_data.insert(
            1,
            "stage",
            generated_data.groupby("product_id").cumcount().map(
                lambda index: SUPPLY_CHAIN_STAGES[index % len(SUPPLY_CHAIN_STAGES)]
            ),
        )
    return generated_data[DATA_COLUMNS]


def get_data():
    return st.session_state.supply_chain_data.copy()


def enrich_temperature_policy(data):
    if data.empty:
        return data.copy()

    enriched = data.copy()
    assessments = enriched.apply(
        lambda row: assess_temperature(row["stage"], row["temperature"]),
        axis=1,
    ).apply(pd.Series)
    enriched = pd.concat([enriched, assessments], axis=1)
    enriched["temperature_deviation"] = pd.to_numeric(
        enriched["temperature_deviation"],
        errors="coerce",
    ).round(2)
    enriched["temperature_status"] = enriched["temperature_level"].map(
        {
            "normal": "Đạt chuẩn",
            "warning": "Cảnh báo - vẫn bán",
            "blocked": "Không được bán",
            "unknown": "Chưa đủ dữ liệu",
        }
    )
    enriched["temperature_rule"] = enriched["stage"].map(
        lambda stage: (
            f"{TEMPERATURE_RULES[stage][0]}°C - {TEMPERATURE_RULES[stage][1]}°C"
            if stage in TEMPERATURE_RULES
            else "Không có ngưỡng chuẩn"
        )
    )
    return enriched


def summarize_product_sale_policy(product_history):
    blocked_count = (product_history["temperature_level"] == "blocked").sum()
    warning_count = (product_history["temperature_level"] == "warning").sum()

    if blocked_count > 0:
        return "Không được bán", blocked_count, warning_count
    if warning_count > 0:
        return "Cảnh báo - vẫn được bán", blocked_count, warning_count
    return "Được bán", blocked_count, warning_count


def build_product_decision_summary(data):
    enriched = enrich_temperature_policy(data)
    if enriched.empty:
        return enriched

    summary = (
        enriched.groupby("product_id")
        .agg(
            warning_count=("temperature_level", lambda values: (values == "warning").sum()),
            blocked_count=("temperature_level", lambda values: (values == "blocked").sum()),
            max_deviation=("temperature_deviation", "max"),
        )
        .reset_index()
    )
    summary["quyết định bán"] = summary["blocked_count"].apply(
        lambda count: "Không được bán" if count > 0 else None
    )
    summary.loc[
        summary["quyết định bán"].isna() & (summary["warning_count"] > 0),
        "quyết định bán",
    ] = "Cảnh báo - vẫn được bán"
    summary["quyết định bán"] = summary["quyết định bán"].fillna("Được bán")
    return summary


def drop_status_column(data):
    return data.drop(columns=["status"], errors="ignore")


def render_metrics(data):
    enriched = enrich_temperature_policy(data)
    product_count = enriched["product_id"].nunique()
    record_count = len(data)
    avg_temp = enriched["temperature"].mean()
    warning_count = (enriched["temperature_level"] == "warning").sum()
    blocked_count = (enriched["temperature_level"] == "blocked").sum()

    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("Số lô thịt", product_count)
    col2.metric("Số bản ghi", record_count)
    col3.metric("Nhiệt độ TB", f"{avg_temp:.1f}°C")
    col4.metric("Cảnh báo vẫn bán", int(warning_count))
    col5.metric("Không được bán", int(blocked_count))


def filter_data(data):
    col1, col2, col3, col4 = st.columns(4)
    product_options = ["Tất cả"] + sorted(data["product_id"].dropna().unique().tolist())
    stage_options = ["Tất cả"] + SUPPLY_CHAIN_STAGES
    sale_options = ["Tất cả", "Đạt chuẩn", "Cảnh báo - vẫn bán", "Không được bán"]

    selected_product = col1.selectbox("Lọc theo mã lô", product_options)
    selected_stage = col2.selectbox("Lọc theo giai đoạn", stage_options)
    selected_sale_status = col3.selectbox("Lọc theo quyết định bán", sale_options)
    max_temperature = col4.slider("Nhiệt độ tối đa", -5.0, 35.0, 35.0, 0.5)

    filtered = enrich_temperature_policy(data)
    if selected_product != "Tất cả":
        filtered = filtered[filtered["product_id"] == selected_product]
    if selected_stage != "Tất cả":
        filtered = filtered[filtered["stage"] == selected_stage]
    if selected_sale_status != "Tất cả":
        filtered = filtered[filtered["temperature_status"] == selected_sale_status]
    filtered = filtered[filtered["temperature"] <= max_temperature]

    return drop_status_column(filtered)


def build_supply_chain_records(
    product_id,
    pig_farm,
    slaughterhouse,
    warehouse,
    truck,
    supermarket,
    handler,
    start_time,
    temperatures,
):
    stage_locations = {
        "Trang trại": pig_farm,
        "Nhà máy giết mổ": slaughterhouse,
        "Kho lạnh": warehouse,
        "Xe vận chuyển": truck,
        "Siêu thị": supermarket,
    }
    stage_offsets = [0, 12, 24, 36, 48]
    records = []

    for stage, offset in zip(SUPPLY_CHAIN_STAGES, stage_offsets):
        records.append(
            {
                "product_id": product_id,
                "stage": stage,
                "pig_farm": pig_farm,
                "slaughterhouse": slaughterhouse,
                "warehouse": warehouse,
                "truck": truck,
                "supermarket": supermarket,
                "temperature": temperatures[stage],
                "time": (start_time + timedelta(hours=offset)).isoformat(timespec="minutes"),
                "location": stage_locations[stage],
            }
        )

    for record in records:
        st.session_state.blockchain.add_block(
            product_id=record["product_id"],
            stage=record["stage"],
            location=record["location"],
            temperature=record["temperature"],
            handler=handler,
        )

    return records


def short_hash(value):
    value = str(value)
    if len(value) <= 16:
        return value
    return f"{value[:8]}...{value[-8:]}"


if "blockchain" not in st.session_state:
    st.session_state.blockchain = Blockchain()

if "supply_chain_data" not in st.session_state:
    st.session_state.supply_chain_data = create_initial_data()


st.sidebar.title("Menu")
menu = st.sidebar.radio(
    "Chọn chức năng",
    [
        "Trang chủ",
        "Tạo lô thịt",
        "Xem Blockchain",
        "Chạy AI",
        "Sinh QR",
        "Xem lịch sử sản phẩm",
    ],
)


if menu == "Trang chủ":
    st.title("AI + Blockchain truy xuất nguồn gốc thịt heo")
    data = get_data()
    render_metrics(data)

    st.subheader("Tổng quan quyết định bán theo lô")
    product_summary = build_product_decision_summary(data)
    st.dataframe(product_summary, use_container_width=True, hide_index=True)

    st.subheader("Dữ liệu chuỗi cung ứng")
    filtered_data = filter_data(data)
    st.dataframe(filtered_data, use_container_width=True, hide_index=True)



elif menu == "Tạo lô thịt":
    st.title("Tạo lô thịt")
    st.write("Tạo một lô thịt đầy đủ 5 giai đoạn và tự động ghi từng giai đoạn vào Blockchain.")

    with st.form("create_product_batch"):
        col1, col2 = st.columns(2)
        product_id = col1.text_input("Mã lô thịt", placeholder="Ví dụ: PORK-0101")
        handler = col2.text_input("Người phụ trách", placeholder="Ví dụ: Nguyễn Văn A")
        start_time = st.datetime_input("Thời gian bắt đầu", value=datetime.now())

        st.subheader("Địa điểm chuỗi cung ứng")
        col1, col2 = st.columns(2)
        pig_farm = col1.text_input("Trang trại", placeholder="Trang trại An Phú")
        slaughterhouse = col2.text_input("Nhà máy giết mổ", placeholder="Nhà máy giết mổ Sạch Việt")
        warehouse = col1.text_input("Kho lạnh", placeholder="Kho lạnh Long Hậu")
        truck = col2.text_input("Xe vận chuyển", placeholder="Xe lạnh 51C-12345")
        supermarket = col1.text_input("Siêu thị", placeholder="Siêu thị Co.opmart Quận 1")

        st.subheader("Nhiệt độ từng giai đoạn")
        temp_cols = st.columns(5)
        temperatures = {}
        for index, stage in enumerate(SUPPLY_CHAIN_STAGES):
            temperatures[stage] = temp_cols[index].number_input(
                stage,
                min_value=-20.0,
                max_value=50.0,
                value=DEFAULT_TEMPERATURE_BY_STAGE[stage],
                step=0.5,
            )

        submitted = st.form_submit_button("Tạo lô thịt đầy đủ")

    if submitted:
        required_values = {
            "Mã lô thịt": product_id,
            "Người phụ trách": handler,
            "Trang trại": pig_farm,
            "Nhà máy giết mổ": slaughterhouse,
            "Kho lạnh": warehouse,
            "Xe vận chuyển": truck,
            "Siêu thị": supermarket,
        }
        missing_fields = [name for name, value in required_values.items() if not str(value).strip()]

        if missing_fields:
            st.warning("Vui lòng nhập đủ thông tin: " + ", ".join(missing_fields))
        elif product_id.strip() in set(st.session_state.supply_chain_data["product_id"]):
            st.error("Mã lô thịt đã tồn tại. Vui lòng nhập mã khác.")
        else:
            records = build_supply_chain_records(
                product_id=product_id.strip(),
                pig_farm=pig_farm.strip(),
                slaughterhouse=slaughterhouse.strip(),
                warehouse=warehouse.strip(),
                truck=truck.strip(),
                supermarket=supermarket.strip(),
                handler=handler.strip(),
                start_time=start_time,
                temperatures=temperatures,
            )

            st.session_state.supply_chain_data = pd.concat(
                [st.session_state.supply_chain_data, pd.DataFrame(records)],
                ignore_index=True,
            )

            st.success("Đã tạo lô thịt, thêm 5 bản ghi dữ liệu và ghi 5 block vào Blockchain.")
            st.dataframe(drop_status_column(enrich_temperature_policy(pd.DataFrame(records))), use_container_width=True, hide_index=True)


elif menu == "Xem Blockchain":
    st.title("Xem Blockchain")
    chain_data = [block.__dict__ for block in st.session_state.blockchain.chain]
    chain_df = pd.DataFrame(chain_data)

    col1, col2, col3 = st.columns(3)
    col1.metric("Số block", len(chain_df))
    col2.metric("Block dữ liệu", max(len(chain_df) - 1, 0))
    col3.metric("Trạng thái", "Hợp lệ" if st.session_state.blockchain.is_chain_valid() else "Không hợp lệ")

    display_df = chain_df.copy()
    if not display_df.empty:
        display_df["previous_hash_short"] = display_df["previous_hash"].apply(short_hash)
        display_df["hash_short"] = display_df["hash"].apply(short_hash)

    st.dataframe(display_df, use_container_width=True, hide_index=True)

    selected_index = st.selectbox("Xem chi tiết block", chain_df["index"].tolist())
    selected_block = chain_df[chain_df["index"] == selected_index].iloc[0].to_dict()
    st.json(selected_block)

    if st.session_state.blockchain.is_chain_valid():
        st.success("Blockchain hợp lệ: các previous_hash đang khớp với hash của block trước.")
    else:
        st.error("Blockchain không hợp lệ: có block bị thay đổi hoặc liên kết hash bị sai.")


elif menu == "Chạy AI":
    st.title("Chạy AI kiểm tra lỗi nhiệt độ")
    data = get_data()

    st.subheader("Ngưỡng nhiệt độ chuẩn")
    temperature_rules = pd.DataFrame(
        [
            {
                "Giai đoạn": stage,
                "Nhiệt độ tối thiểu": min_temperature,
                "Nhiệt độ tối đa": max_temperature,
                "Dung sai cảnh báo": f"<= {TEMPERATURE_WARNING_TOLERANCE}°C",
                "Quyết định": "Lệch trong dung sai: cảnh báo nhưng vẫn bán; lệch lớn hơn: không bán",
            }
            for stage, (min_temperature, max_temperature) in TEMPERATURE_RULES.items()
        ]
    )
    st.dataframe(temperature_rules, use_container_width=True, hide_index=True)

    try:
        anomalies = detect_anomaly(data)
        temperature_errors = anomalies[anomalies["temperature_level"].isin(["warning", "blocked"])].copy()
        temperature_warnings = temperature_errors[temperature_errors["temperature_level"] == "warning"]
        blocked_sales = temperature_errors[temperature_errors["temperature_level"] == "blocked"]

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Tổng bản ghi", len(data))
        col2.metric("Cảnh báo vẫn bán", len(temperature_warnings))
        col3.metric("Không được bán", len(blocked_sales))
        col4.metric("Tỷ lệ cần xử lý", f"{len(temperature_errors) / len(data) * 100:.1f}%" if len(data) else "0%")

        if temperature_errors.empty:
            st.success("Không phát hiện lỗi nhiệt độ theo ngưỡng từng giai đoạn.")
        else:
            st.warning(
                f"Phát hiện {len(temperature_warnings)} dòng cảnh báo vẫn được bán và "
                f"{len(blocked_sales)} dòng không được bán."
            )

            stage_options = ["Tất cả"] + SUPPLY_CHAIN_STAGES
            selected_stage = st.selectbox("Lọc lỗi theo giai đoạn", stage_options)
            if selected_stage != "Tất cả":
                temperature_errors = temperature_errors[temperature_errors["stage"] == selected_stage]

            columns_to_show = [
                "product_id",
                "stage",
                "temperature",
                "temperature_rule",
                "temperature_deviation",
                "sale_decision",
                "time",
                "location",
                "anomaly_reasons",
            ]
            st.dataframe(temperature_errors[columns_to_show], use_container_width=True, hide_index=True)

            st.subheader("Quyết định bán theo lô")
            product_decisions = (
                temperature_errors.groupby("product_id")
                .agg(
                    warning_count=("temperature_level", lambda values: (values == "warning").sum()),
                    blocked_count=("temperature_level", lambda values: (values == "blocked").sum()),
                )
                .reset_index()
            )
            product_decisions["quyết định"] = product_decisions["blocked_count"].apply(
                lambda count: "Không được bán" if count > 0 else "Cảnh báo - vẫn được bán"
            )
            st.dataframe(product_decisions, use_container_width=True, hide_index=True)
    except ValueError as error:
        st.error(str(error))

elif menu == "Sinh QR":
    st.title("Sinh QR")
    data = get_data()
    product_ids = sorted(data["product_id"].dropna().unique())

    if not product_ids:
        st.warning("Chưa có mã lô thịt để tạo QR.")
    else:
        product_id = st.selectbox("Chọn mã lô thịt", product_ids)
        product_history = data[data["product_id"] == product_id].sort_values("time")
        product_history = drop_status_column(enrich_temperature_policy(product_history))

        col1, col2 = st.columns([1, 2])
        with col1:
            if st.button("Tạo QR Code", use_container_width=True):
                qr_path = generate_qr(product_id)
                st.success(f"Đã tạo QR cho {product_id}.")
                st.image(str(qr_path), caption=product_id)
                st.write(qr_path)
        with col2:
            st.subheader("Thông tin sẽ truy xuất bằng QR")
            st.dataframe(product_history, use_container_width=True, hide_index=True)


elif menu == "Xem lịch sử sản phẩm":
    st.title("Xem lịch sử sản phẩm")
    data = get_data()
    product_ids = sorted(data["product_id"].dropna().unique())

    if not product_ids:
        st.warning("Chưa có dữ liệu sản phẩm.")
    else:
        product_id = st.selectbox("Chọn sản phẩm", product_ids)
        product_history = data[data["product_id"] == product_id].sort_values("time")
        product_history = drop_status_column(enrich_temperature_policy(product_history))
        sale_decision, blocked_count, warning_count = summarize_product_sale_policy(product_history)

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Số giai đoạn", len(product_history))
        col2.metric("Nhiệt độ cao nhất", f"{product_history['temperature'].max():.1f}°C")
        col3.metric("Cảnh báo vẫn bán", int(warning_count))
        col4.metric("Không được bán", int(blocked_count))

        if sale_decision == "Không được bán":
            st.error("Quyết định bán: Không được bán vì có giai đoạn lệch nhiệt độ quá 2°C.")
        elif sale_decision == "Cảnh báo - vẫn được bán":
            st.warning("Quyết định bán: Cảnh báo nhiệt độ nhưng vẫn được bán vì mức lệch không quá 2°C.")
        else:
            st.success("Quyết định bán: Được bán vì nhiệt độ các giai đoạn đạt chuẩn.")

        st.subheader("Hành trình sản phẩm")
        for _, row in product_history.iterrows():
            deviation_text = (
                "Không xác định"
                if pd.isna(row["temperature_deviation"])
                else f"{row['temperature_deviation']:.1f}°C"
            )
            if row["temperature_level"] == "blocked":
                decision_text = "Không được bán"
            elif row["temperature_level"] == "warning":
                decision_text = "Cảnh báo - vẫn được bán"
            else:
                decision_text = "Đạt chuẩn - được bán"

            st.markdown(
                f"""
**{row['stage']}**

Địa điểm: {row['location']}  
Thời gian: {row['time']}  
Nhiệt độ: {row['temperature']}°C  
Ngưỡng chuẩn: {row['temperature_rule']}  
Mức lệch: {deviation_text}  
Quyết định: {decision_text}
"""
            )

        st.subheader("Bảng chi tiết")
        st.dataframe(product_history, use_container_width=True, hide_index=True)
