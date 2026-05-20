"""
Garmin Health MCP Server
提供 Garmin 健康資料的 MCP 工具，支援即時同步 + 本地資料庫查詢
"""

import json
import logging
from datetime import datetime, timedelta

from fastmcp import FastMCP

from db import (
    init_db, query_table, get_latest_sync,
    get_date_range_stats,
)
from sync import get_garmin_client, sync_date_range, sync_date, sync_activities

logger = logging.getLogger("garmin-mcp")
logging.basicConfig(level=logging.INFO)

mcp = FastMCP(
    name="Garmin Health",
    instructions=(
        "Garmin 健康資料 MCP Server。"
        "可查詢心率、睡眠、壓力、體重、血氧、HRV、Body Battery、呼吸、運動活動等。"
        "資料存在本地 SQLite，可透過 sync 工具從 Garmin Connect 同步最新資料。"
    ),
)

# 啟動時初始化資料庫
init_db()


# ──────────────────────────────────────────
# 同步工具
# ──────────────────────────────────────────

@mcp.tool
def sync_garmin_data(days: int = 7) -> str:
    """
    從 Garmin Connect 同步最近 N 天的健康資料到本地資料庫。
    預設同步最近 7 天。首次使用建議設 days=30 或更多來拉取歷史資料。

    Args:
        days: 要同步的天數（從今天往前算）
    """
    try:
        client = get_garmin_client()
        end_date = datetime.now().strftime("%Y-%m-%d")
        start_date = (datetime.now() - timedelta(days=days - 1)).strftime("%Y-%m-%d")

        result = sync_date_range(client, start_date, end_date)

        # 簡化輸出（不含每天的詳細結果）
        summary = {
            "status": "success",
            "synced_days": result["synced_days"],
            "activity_count": result["activity_count"],
            "date_range": result["date_range"],
        }
        return json.dumps(summary, ensure_ascii=False, indent=2)

    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False)


@mcp.tool
def sync_today() -> str:
    """
    快速同步今天的健康資料。
    """
    try:
        client = get_garmin_client()
        today = datetime.now().strftime("%Y-%m-%d")
        results = sync_date(client, today)
        return json.dumps({"status": "success", "date": today, "results": results}, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False)


# ──────────────────────────────────────────
# 查詢工具
# ──────────────────────────────────────────

@mcp.tool
def get_health_summary(start_date: str = None, end_date: str = None, days: int = 7) -> str:
    """
    取得健康總覽（步數、卡路里、心率、壓力等）。
    可指定日期範圍或最近天數。

    Args:
        start_date: 開始日期 (YYYY-MM-DD)，不填則用 days 參數
        end_date: 結束日期 (YYYY-MM-DD)，不填則為今天
        days: 最近幾天（預設 7）
    """
    if not end_date:
        end_date = datetime.now().strftime("%Y-%m-%d")
    if not start_date:
        start_date = (datetime.now() - timedelta(days=days - 1)).strftime("%Y-%m-%d")

    data = query_table("daily_summary", start_date, end_date, limit=days)
    # 移除 raw_json 欄位以精簡輸出
    for row in data:
        row.pop("raw_json", None)

    return json.dumps({"start": start_date, "end": end_date, "count": len(data), "data": data}, ensure_ascii=False, indent=2)


@mcp.tool
def get_heart_rate_data(start_date: str = None, end_date: str = None, days: int = 7) -> str:
    """
    查詢心率資料（靜息心率、最低、最高、平均）。

    Args:
        start_date: 開始日期 (YYYY-MM-DD)
        end_date: 結束日期 (YYYY-MM-DD)
        days: 最近幾天（預設 7）
    """
    if not end_date:
        end_date = datetime.now().strftime("%Y-%m-%d")
    if not start_date:
        start_date = (datetime.now() - timedelta(days=days - 1)).strftime("%Y-%m-%d")

    data = query_table("heart_rate", start_date, end_date, limit=days)
    for row in data:
        row.pop("raw_json", None)

    stats = get_date_range_stats("heart_rate", "resting_hr", start_date, end_date)

    return json.dumps({
        "start": start_date, "end": end_date,
        "resting_hr_stats": stats,
        "daily": data,
    }, ensure_ascii=False, indent=2)


@mcp.tool
def get_sleep_data(start_date: str = None, end_date: str = None, days: int = 7) -> str:
    """
    查詢睡眠資料（總睡眠、深睡、淺睡、REM、睡眠分數）。

    Args:
        start_date: 開始日期 (YYYY-MM-DD)
        end_date: 結束日期 (YYYY-MM-DD)
        days: 最近幾天（預設 7）
    """
    if not end_date:
        end_date = datetime.now().strftime("%Y-%m-%d")
    if not start_date:
        start_date = (datetime.now() - timedelta(days=days - 1)).strftime("%Y-%m-%d")

    data = query_table("sleep", start_date, end_date, limit=days)
    for row in data:
        row.pop("raw_json", None)
        # 將秒數轉為小時（方便閱讀）
        for key in ["total_sleep_seconds", "deep_sleep_seconds", "light_sleep_seconds",
                     "rem_sleep_seconds", "awake_seconds"]:
            if row.get(key):
                row[key.replace("_seconds", "_hours")] = round(row[key] / 3600, 2)

    stats = get_date_range_stats("sleep", "sleep_score", start_date, end_date)

    return json.dumps({
        "start": start_date, "end": end_date,
        "sleep_score_stats": stats,
        "daily": data,
    }, ensure_ascii=False, indent=2)


@mcp.tool
def get_stress_data(start_date: str = None, end_date: str = None, days: int = 7) -> str:
    """
    查詢壓力資料（平均壓力、最高壓力、低/中/高壓力時間）。

    Args:
        start_date: 開始日期 (YYYY-MM-DD)
        end_date: 結束日期 (YYYY-MM-DD)
        days: 最近幾天（預設 7）
    """
    if not end_date:
        end_date = datetime.now().strftime("%Y-%m-%d")
    if not start_date:
        start_date = (datetime.now() - timedelta(days=days - 1)).strftime("%Y-%m-%d")

    data = query_table("stress", start_date, end_date, limit=days)
    for row in data:
        row.pop("raw_json", None)

    stats = get_date_range_stats("stress", "avg_stress", start_date, end_date)

    return json.dumps({
        "start": start_date, "end": end_date,
        "stress_stats": stats,
        "daily": data,
    }, ensure_ascii=False, indent=2)


@mcp.tool
def get_weight_data(start_date: str = None, end_date: str = None, days: int = 30) -> str:
    """
    查詢體重與身體組成（體重、BMI、體脂率、肌肉量）。

    Args:
        start_date: 開始日期 (YYYY-MM-DD)
        end_date: 結束日期 (YYYY-MM-DD)
        days: 最近幾天（預設 30）
    """
    if not end_date:
        end_date = datetime.now().strftime("%Y-%m-%d")
    if not start_date:
        start_date = (datetime.now() - timedelta(days=days - 1)).strftime("%Y-%m-%d")

    data = query_table("body_composition", start_date, end_date, limit=days)
    for row in data:
        row.pop("raw_json", None)

    stats = get_date_range_stats("body_composition", "weight", start_date, end_date)

    return json.dumps({
        "start": start_date, "end": end_date,
        "weight_stats": stats,
        "daily": data,
    }, ensure_ascii=False, indent=2)


@mcp.tool
def get_spo2_data(start_date: str = None, end_date: str = None, days: int = 7) -> str:
    """
    查詢血氧 SpO2 資料。

    Args:
        start_date: 開始日期 (YYYY-MM-DD)
        end_date: 結束日期 (YYYY-MM-DD)
        days: 最近幾天（預設 7）
    """
    if not end_date:
        end_date = datetime.now().strftime("%Y-%m-%d")
    if not start_date:
        start_date = (datetime.now() - timedelta(days=days - 1)).strftime("%Y-%m-%d")

    data = query_table("spo2", start_date, end_date, limit=days)
    for row in data:
        row.pop("raw_json", None)

    return json.dumps({"start": start_date, "end": end_date, "data": data}, ensure_ascii=False, indent=2)


@mcp.tool
def get_hrv_data(start_date: str = None, end_date: str = None, days: int = 7) -> str:
    """
    查詢心率變異 (HRV) 資料。

    Args:
        start_date: 開始日期 (YYYY-MM-DD)
        end_date: 結束日期 (YYYY-MM-DD)
        days: 最近幾天（預設 7）
    """
    if not end_date:
        end_date = datetime.now().strftime("%Y-%m-%d")
    if not start_date:
        start_date = (datetime.now() - timedelta(days=days - 1)).strftime("%Y-%m-%d")

    data = query_table("hrv", start_date, end_date, limit=days)
    for row in data:
        row.pop("raw_json", None)

    return json.dumps({"start": start_date, "end": end_date, "data": data}, ensure_ascii=False, indent=2)


@mcp.tool
def get_body_battery_data(start_date: str = None, end_date: str = None, days: int = 7) -> str:
    """
    查詢 Body Battery（身體能量）資料。

    Args:
        start_date: 開始日期 (YYYY-MM-DD)
        end_date: 結束日期 (YYYY-MM-DD)
        days: 最近幾天（預設 7）
    """
    if not end_date:
        end_date = datetime.now().strftime("%Y-%m-%d")
    if not start_date:
        start_date = (datetime.now() - timedelta(days=days - 1)).strftime("%Y-%m-%d")

    data = query_table("body_battery", start_date, end_date, limit=days)
    for row in data:
        row.pop("raw_json", None)

    return json.dumps({"start": start_date, "end": end_date, "data": data}, ensure_ascii=False, indent=2)


@mcp.tool
def get_activities_data(limit: int = 20, activity_type: str = None) -> str:
    """
    查詢運動活動紀錄（跑步、騎車、游泳等）。

    Args:
        limit: 回傳筆數（預設 20）
        activity_type: 篩選活動類型（如 running, cycling, swimming），不填則全部
    """
    from db import get_connection

    with get_connection() as conn:
        if activity_type:
            rows = conn.execute(
                "SELECT * FROM activities WHERE activity_type LIKE ? ORDER BY date DESC LIMIT ?",
                (f"%{activity_type}%", limit)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM activities ORDER BY date DESC LIMIT ?",
                (limit,)
            ).fetchall()

    data = [dict(r) for r in rows]
    for row in data:
        row.pop("raw_json", None)
        # 轉換秒數為分鐘
        if row.get("duration_seconds"):
            row["duration_minutes"] = round(row["duration_seconds"] / 60, 1)
        # 轉換距離為公里
        if row.get("distance_meters"):
            row["distance_km"] = round(row["distance_meters"] / 1000, 2)

    return json.dumps({"count": len(data), "activities": data}, ensure_ascii=False, indent=2)


@mcp.tool
def get_health_trends(metric: str, days: int = 30) -> str:
    """
    分析健康趨勢：計算指定指標在一段時間內的平均值、趨勢變化。
    支援的 metric: steps, resting_hr, sleep_score, avg_stress, weight, hrv_value, avg_spo2

    Args:
        metric: 要分析的指標名稱
        days: 分析的天數（預設 30）
    """
    metric_map = {
        "steps": ("daily_summary", "total_steps"),
        "resting_hr": ("heart_rate", "resting_hr"),
        "sleep_score": ("sleep", "sleep_score"),
        "avg_stress": ("stress", "avg_stress"),
        "weight": ("body_composition", "weight"),
        "hrv_value": ("hrv", "hrv_value"),
        "avg_spo2": ("spo2", "avg_spo2"),
    }

    if metric not in metric_map:
        return json.dumps({
            "error": f"不支援的指標: {metric}",
            "available": list(metric_map.keys())
        }, ensure_ascii=False)

    table, column = metric_map[metric]
    end_date = datetime.now().strftime("%Y-%m-%d")
    start_date = (datetime.now() - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    mid_date = (datetime.now() - timedelta(days=days // 2)).strftime("%Y-%m-%d")

    # 全期間統計
    overall = get_date_range_stats(table, column, start_date, end_date)

    # 前半段 vs 後半段（看趨勢方向）
    first_half = get_date_range_stats(table, column, start_date, mid_date)
    second_half = get_date_range_stats(table, column, mid_date, end_date)

    trend = "unknown"
    if first_half.get("avg_val") and second_half.get("avg_val"):
        diff = second_half["avg_val"] - first_half["avg_val"]
        pct = (diff / first_half["avg_val"] * 100) if first_half["avg_val"] else 0
        trend = "up" if diff > 0 else "down" if diff < 0 else "stable"

        trend_info = {
            "direction": trend,
            "change": round(diff, 2),
            "change_percent": round(pct, 1),
        }
    else:
        trend_info = {"direction": "insufficient_data"}

    # 每日數據
    data = query_table(table, start_date, end_date, limit=days)
    daily_values = [
        {"date": row["date"], "value": row.get(column)}
        for row in data if row.get(column) is not None
    ]

    return json.dumps({
        "metric": metric,
        "period": f"{start_date} ~ {end_date}",
        "overall_stats": overall,
        "trend": trend_info,
        "first_half_avg": first_half.get("avg_val"),
        "second_half_avg": second_half.get("avg_val"),
        "daily_values": daily_values,
    }, ensure_ascii=False, indent=2)


@mcp.tool
def get_sync_status() -> str:
    """
    查看資料同步狀態：最後同步時間、資料庫中的資料筆數。
    """
    from db import get_connection

    tables = [
        "daily_summary", "heart_rate", "sleep", "stress",
        "body_composition", "spo2", "hrv", "body_battery",
        "respiration", "activities",
    ]

    status = {}
    with get_connection() as conn:
        for table in tables:
            row = conn.execute(f"""
                SELECT COUNT(*) as count,
                       MIN(date) as earliest,
                       MAX(date) as latest
                FROM {table}
            """).fetchone()
            status[table] = dict(row)

    last_sync = get_latest_sync("full_sync")

    return json.dumps({
        "tables": status,
        "last_sync": dict(last_sync) if last_sync else None,
    }, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    mcp.run()
