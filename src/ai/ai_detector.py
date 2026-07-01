import pandas as pd
from sklearn.ensemble import IsolationForest


REQUIRED_COLUMNS = [
    "product_id",
    "stage",
    "temperature",
    "time",
]

TEMPERATURE_RULES = {
    "Trang trại": (25, 30),
    "Nhà máy giết mổ": (8, 15),
    "Kho lạnh": (-2, 5),
    "Xe vận chuyển": (4, 6),
    "Siêu thị": (6, 8),
}

TEMPERATURE_WARNING_TOLERANCE = 2
MAX_TRANSPORT_HOURS = 24


def assess_temperature(stage, temperature):
    return _assess_temperature({"stage": stage, "temperature": temperature})


def detect_anomaly(dataframe):
    missing_columns = [column for column in REQUIRED_COLUMNS if column not in dataframe.columns]
    if missing_columns:
        raise ValueError(f"DataFrame thiếu cột bắt buộc: {missing_columns}")

    data = dataframe.copy()
    if data.empty:
        return data

    data["time"] = pd.to_datetime(data["time"], errors="coerce")
    data["temperature"] = pd.to_numeric(data["temperature"], errors="coerce")

    data["missing_data_anomaly"] = data[REQUIRED_COLUMNS].isna().any(axis=1)
    temperature_assessments = data.apply(_assess_temperature, axis=1).apply(pd.Series)
    data = pd.concat([data, temperature_assessments], axis=1)
    data["temperature_anomaly"] = data["temperature_level"].isin(["warning", "blocked"])
    data["temperature_rule"] = data["stage"].apply(_get_temperature_rule_text)

    data = data.sort_values(["product_id", "time"], na_position="last")
    data["transport_hours"] = data.groupby("product_id")["time"].diff().dt.total_seconds() / 3600
    data["long_transport_anomaly"] = data["transport_hours"] > MAX_TRANSPORT_HOURS

    data["isolation_forest_anomaly"] = False
    valid_model_data = data[["temperature", "transport_hours"]].fillna(0)
    if len(valid_model_data) >= 2:
        isolation_forest = IsolationForest(contamination=0.1, random_state=42)
        data["isolation_forest_result"] = isolation_forest.fit_predict(valid_model_data)
        data["isolation_forest_anomaly"] = data["isolation_forest_result"] == -1
    else:
        data["isolation_forest_result"] = 1

    anomaly_columns = [
        "missing_data_anomaly",
        "temperature_anomaly",
        "long_transport_anomaly",
        "isolation_forest_anomaly",
    ]

    anomalies = data[data[anomaly_columns].any(axis=1)].copy()
    if anomalies.empty:
        return anomalies

    anomalies["anomaly_reasons"] = anomalies.apply(_get_anomaly_reasons, axis=1)

    return anomalies


def _is_temperature_anomaly(row):
    return _assess_temperature(row)["temperature_level"] in ["warning", "blocked"]


def _assess_temperature(row):
    stage = row.get("stage")
    temperature = row.get("temperature")

    if pd.isna(stage) or pd.isna(temperature):
        return {
            "temperature_deviation": None,
            "temperature_level": "unknown",
            "sale_allowed": False,
            "sale_decision": "Không đủ dữ liệu để quyết định bán",
        }

    rule = TEMPERATURE_RULES.get(stage)
    if rule is None:
        return {
            "temperature_deviation": None,
            "temperature_level": "unknown",
            "sale_allowed": False,
            "sale_decision": "Không có ngưỡng chuẩn để quyết định bán",
        }

    min_temperature, max_temperature = rule
    if min_temperature <= temperature <= max_temperature:
        deviation = 0
    elif temperature < min_temperature:
        deviation = min_temperature - temperature
    else:
        deviation = temperature - max_temperature
    deviation = round(deviation, 2)

    if deviation == 0:
        return {
            "temperature_deviation": deviation,
            "temperature_level": "normal",
            "sale_allowed": True,
            "sale_decision": "Đạt chuẩn - được bán",
        }

    if deviation <= TEMPERATURE_WARNING_TOLERANCE:
        return {
            "temperature_deviation": deviation,
            "temperature_level": "warning",
            "sale_allowed": True,
            "sale_decision": "Cảnh báo nhiệt độ - vẫn được bán",
        }

    return {
        "temperature_deviation": deviation,
        "temperature_level": "blocked",
        "sale_allowed": False,
        "sale_decision": "Không được bán do lệch nhiệt độ quá 2°C",
    }


def _get_temperature_rule_text(stage):
    rule = TEMPERATURE_RULES.get(stage)
    if rule is None:
        return "Không có ngưỡng chuẩn"

    min_temperature, max_temperature = rule
    return f"{min_temperature}°C - {max_temperature}°C"


def _get_anomaly_reasons(row):
    reasons = []

    if row["missing_data_anomaly"]:
        reasons.append("Thiếu dữ liệu")

    if row["temperature_anomaly"]:
        if row["temperature_level"] == "warning":
            reasons.append(
                f"Cảnh báo: nhiệt độ {row['temperature']}°C lệch {row['temperature_deviation']}°C so với ngưỡng {row['temperature_rule']} của giai đoạn {row['stage']}; vẫn được bán"
            )
        elif row["temperature_level"] == "blocked":
            reasons.append(
                f"Không được bán: nhiệt độ {row['temperature']}°C lệch {row['temperature_deviation']}°C so với ngưỡng {row['temperature_rule']} của giai đoạn {row['stage']}"
            )

    if row["long_transport_anomaly"]:
        reasons.append("Thời gian vận chuyển quá lâu")

    if row["isolation_forest_anomaly"]:
        reasons.append("Isolation Forest phát hiện bất thường")

    return ", ".join(reasons)
