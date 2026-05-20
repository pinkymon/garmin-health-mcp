"""
Garmin Health MCP - 資料同步引擎
負責從 Garmin Connect 拉取資料並寫入本地 SQLite
"""

import os
import logging
from datetime import datetime, timedelta
from pathlib import Path

from garminconnect import Garmin

from db import (
    init_db, upsert_daily_summary, upsert_heart_rate, upsert_sleep,
    upsert_stress, upsert_body_composition, upsert_spo2, upsert_hrv,
    upsert_body_battery, upsert_respiration, upsert_activity, log_sync,
)

logger = logging.getLogger("garmin-sync")

TOKEN_DIR = Path(__file__).parent / ".garmin_tokens"


def get_garmin_client() -> Garmin:
    """
    建立 Garmin Connect 連線。
    優先使用已儲存的 token，若過期則用帳密重新登入。
    MCP Server 模式下不支援互動式 MFA，請先執行 login_setup.py 取得 token。
    """
    email = os.environ.get("GARMIN_EMAIL", "")
    password = os.environ.get("GARMIN_PASSWORD", "")
    is_cn = os.environ.get("GARMIN_CN", "false").lower() == "true"

    TOKEN_DIR.mkdir(exist_ok=True)
    token_file = TOKEN_DIR / "garmin_tokens.json"

    # 用 tokenstore 路徑登入：有 token 就自動復用，沒有就帳密登入
    # 注意：MCP Server 模式不支援互動式 MFA，需先執行 login_setup.py 建立 token
    if not token_file.exists() and (not email or not password):
        raise ValueError(
            "找不到有效的 token，請先執行 login_setup.py 完成登入設定。\n"
            "  cd ~/working/garmin-health-mcp\n"
            "  source .venv/bin/activate\n"
            "  python login_setup.py"
        )

    client = Garmin(email=email, password=password, is_cn=is_cn)
    try:
        client.login(str(token_file))
        logger.info("Garmin Connect 登入成功")
        return client
    except Exception as e:
        raise ValueError(
            f"登入失敗: {e}\n"
            "Token 可能已過期，請重新執行 login_setup.py 完成互動式登入。"
        )


def safe_call(func, *args, **kwargs):
    """安全呼叫 API，回傳 (data, error)"""
    try:
        result = func(*args, **kwargs)
        return result, None
    except Exception as e:
        logger.warning(f"API 呼叫失敗 {func.__name__}: {e}")
        return None, str(e)


def sync_date(client: Garmin, date_str: str) -> dict:
    """同步指定日期的所有健康資料"""
    results = {}

    # 1. 每日總覽
    data, err = safe_call(client.get_user_summary, date_str)
    if data and not err:
        upsert_daily_summary(date_str, data)
        results["daily_summary"] = "ok"
    else:
        results["daily_summary"] = f"failed: {err}"

    # 2. 心率
    data, err = safe_call(client.get_heart_rates, date_str)
    if data and not err:
        upsert_heart_rate(date_str, data)
        results["heart_rate"] = "ok"
    else:
        results["heart_rate"] = f"failed: {err}"

    # 3. 睡眠
    data, err = safe_call(client.get_sleep_data, date_str)
    if data and not err:
        upsert_sleep(date_str, data)
        results["sleep"] = "ok"
    else:
        results["sleep"] = f"failed: {err}"

    # 4. 壓力
    data, err = safe_call(client.get_all_day_stress, date_str)
    if data and not err:
        upsert_stress(date_str, data)
        results["stress"] = "ok"
    else:
        results["stress"] = f"failed: {err}"

    # 5. 身體組成
    data, err = safe_call(client.get_body_composition, date_str)
    if data and not err:
        upsert_body_composition(date_str, data)
        results["body_composition"] = "ok"
    else:
        results["body_composition"] = f"failed: {err}"

    # 6. SpO2
    data, err = safe_call(client.get_spo2_data, date_str)
    if data and not err:
        upsert_spo2(date_str, data)
        results["spo2"] = "ok"
    else:
        results["spo2"] = f"failed: {err}"

    # 7. HRV
    data, err = safe_call(client.get_hrv_data, date_str)
    if data and not err:
        upsert_hrv(date_str, data)
        results["hrv"] = "ok"
    else:
        results["hrv"] = f"failed: {err}"

    # 8. Body Battery
    data, err = safe_call(client.get_body_battery, date_str)
    if data and not err:
        upsert_body_battery(date_str, data)
        results["body_battery"] = "ok"
    else:
        results["body_battery"] = f"failed: {err}"

    # 9. 呼吸
    data, err = safe_call(client.get_respiration_data, date_str)
    if data and not err:
        upsert_respiration(date_str, data)
        results["respiration"] = "ok"
    else:
        results["respiration"] = f"failed: {err}"

    return results


def sync_activities(client: Garmin, limit: int = 20) -> int:
    """同步最近的活動"""
    data, err = safe_call(client.get_activities, 0, limit)
    if not data or err:
        logger.warning(f"活動同步失敗: {err}")
        return 0

    count = 0
    for activity in data:
        try:
            upsert_activity(activity)
            count += 1
        except Exception as e:
            logger.warning(f"寫入活動失敗: {e}")

    return count


def sync_date_range(client: Garmin, start_date: str, end_date: str) -> dict:
    """
    同步日期範圍內的所有資料。
    回傳 {"synced_days": N, "results": {...}}
    """
    init_db()

    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")
    current = start

    all_results = {}
    synced_days = 0

    while current <= end:
        ds = current.strftime("%Y-%m-%d")
        logger.info(f"同步 {ds}...")
        try:
            day_results = sync_date(client, ds)
            all_results[ds] = day_results
            synced_days += 1
        except Exception as e:
            logger.error(f"同步 {ds} 失敗: {e}")
            all_results[ds] = {"error": str(e)}

        current += timedelta(days=1)

    # 同步活動
    activity_count = sync_activities(client)

    log_sync("full_sync", start_date, end_date, synced_days, "success")

    return {
        "synced_days": synced_days,
        "activity_count": activity_count,
        "date_range": f"{start_date} ~ {end_date}",
        "details": all_results,
    }
