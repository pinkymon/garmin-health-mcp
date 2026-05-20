"""
Garmin Health MCP - SQLite 資料庫層
負責建表、寫入、查詢所有健康資料
"""

import sqlite3
import json
from datetime import datetime, date
from pathlib import Path
from contextlib import contextmanager

DB_PATH = Path(__file__).parent / "garmin_health.db"


@contextmanager
def get_connection():
    """取得資料庫連線（自動 commit / rollback）"""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """初始化所有資料表"""
    with get_connection() as conn:
        conn.executescript("""
        -- 每日總覽（步數、卡路里、距離、樓層）
        CREATE TABLE IF NOT EXISTS daily_summary (
            date TEXT PRIMARY KEY,
            total_steps INTEGER,
            total_calories INTEGER,
            active_calories INTEGER,
            total_distance_meters REAL,
            floors_ascended INTEGER,
            floors_descended INTEGER,
            min_heart_rate INTEGER,
            max_heart_rate INTEGER,
            resting_heart_rate INTEGER,
            average_stress INTEGER,
            intensity_minutes INTEGER,
            raw_json TEXT,
            synced_at TEXT
        );

        -- 心率資料
        CREATE TABLE IF NOT EXISTS heart_rate (
            date TEXT PRIMARY KEY,
            resting_hr INTEGER,
            min_hr INTEGER,
            max_hr INTEGER,
            avg_hr INTEGER,
            raw_json TEXT,
            synced_at TEXT
        );

        -- 睡眠資料
        CREATE TABLE IF NOT EXISTS sleep (
            date TEXT PRIMARY KEY,
            sleep_start TEXT,
            sleep_end TEXT,
            total_sleep_seconds INTEGER,
            deep_sleep_seconds INTEGER,
            light_sleep_seconds INTEGER,
            rem_sleep_seconds INTEGER,
            awake_seconds INTEGER,
            sleep_score INTEGER,
            raw_json TEXT,
            synced_at TEXT
        );

        -- 壓力資料
        CREATE TABLE IF NOT EXISTS stress (
            date TEXT PRIMARY KEY,
            avg_stress INTEGER,
            max_stress INTEGER,
            stress_duration_seconds INTEGER,
            rest_duration_seconds INTEGER,
            low_stress_seconds INTEGER,
            medium_stress_seconds INTEGER,
            high_stress_seconds INTEGER,
            raw_json TEXT,
            synced_at TEXT
        );

        -- 體重 / 身體組成
        CREATE TABLE IF NOT EXISTS body_composition (
            date TEXT PRIMARY KEY,
            weight REAL,
            bmi REAL,
            body_fat_percentage REAL,
            muscle_mass REAL,
            bone_mass REAL,
            body_water REAL,
            raw_json TEXT,
            synced_at TEXT
        );

        -- 血氧 SpO2
        CREATE TABLE IF NOT EXISTS spo2 (
            date TEXT PRIMARY KEY,
            avg_spo2 REAL,
            min_spo2 REAL,
            max_spo2 REAL,
            raw_json TEXT,
            synced_at TEXT
        );

        -- 心率變異 HRV
        CREATE TABLE IF NOT EXISTS hrv (
            date TEXT PRIMARY KEY,
            hrv_value REAL,
            baseline_low REAL,
            baseline_high REAL,
            status TEXT,
            raw_json TEXT,
            synced_at TEXT
        );

        -- Body Battery
        CREATE TABLE IF NOT EXISTS body_battery (
            date TEXT PRIMARY KEY,
            start_level INTEGER,
            end_level INTEGER,
            highest INTEGER,
            lowest INTEGER,
            charged INTEGER,
            drained INTEGER,
            raw_json TEXT,
            synced_at TEXT
        );

        -- 呼吸
        CREATE TABLE IF NOT EXISTS respiration (
            date TEXT PRIMARY KEY,
            avg_breathing_rate REAL,
            min_breathing_rate REAL,
            max_breathing_rate REAL,
            raw_json TEXT,
            synced_at TEXT
        );

        -- 活動 / 運動
        CREATE TABLE IF NOT EXISTS activities (
            activity_id TEXT PRIMARY KEY,
            date TEXT,
            activity_type TEXT,
            activity_name TEXT,
            duration_seconds REAL,
            distance_meters REAL,
            calories INTEGER,
            avg_hr INTEGER,
            max_hr INTEGER,
            avg_pace TEXT,
            elevation_gain REAL,
            raw_json TEXT,
            synced_at TEXT
        );

        -- 同步紀錄
        CREATE TABLE IF NOT EXISTS sync_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sync_type TEXT,
            start_date TEXT,
            end_date TEXT,
            records_synced INTEGER,
            status TEXT,
            error_message TEXT,
            synced_at TEXT
        );

        -- 索引加速查詢
        CREATE INDEX IF NOT EXISTS idx_activities_date ON activities(date);
        CREATE INDEX IF NOT EXISTS idx_sync_log_type ON sync_log(sync_type, synced_at);
        """)


# ──────────────────────────────────────────
# 寫入函式
# ──────────────────────────────────────────

def upsert_daily_summary(date_str: str, data: dict):
    now = datetime.now().isoformat()
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO daily_summary (date, total_steps, total_calories, active_calories,
                total_distance_meters, floors_ascended, floors_descended,
                min_heart_rate, max_heart_rate, resting_heart_rate,
                average_stress, intensity_minutes, raw_json, synced_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                total_steps=excluded.total_steps, total_calories=excluded.total_calories,
                active_calories=excluded.active_calories, total_distance_meters=excluded.total_distance_meters,
                floors_ascended=excluded.floors_ascended, floors_descended=excluded.floors_descended,
                min_heart_rate=excluded.min_heart_rate, max_heart_rate=excluded.max_heart_rate,
                resting_heart_rate=excluded.resting_heart_rate, average_stress=excluded.average_stress,
                intensity_minutes=excluded.intensity_minutes, raw_json=excluded.raw_json,
                synced_at=excluded.synced_at
        """, (
            date_str,
            data.get("totalSteps"),
            data.get("totalKilocalories"),
            data.get("activeKilocalories"),
            data.get("totalDistanceMeters"),
            data.get("floorsAscended"),
            data.get("floorsDescended"),
            data.get("minHeartRate"),
            data.get("maxHeartRate"),
            data.get("restingHeartRate"),
            data.get("averageStressLevel"),
            data.get("intensityMinutes"),
            json.dumps(data, ensure_ascii=False),
            now,
        ))


def upsert_heart_rate(date_str: str, data: dict):
    now = datetime.now().isoformat()
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO heart_rate (date, resting_hr, min_hr, max_hr, avg_hr, raw_json, synced_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                resting_hr=excluded.resting_hr, min_hr=excluded.min_hr, max_hr=excluded.max_hr,
                avg_hr=excluded.avg_hr, raw_json=excluded.raw_json, synced_at=excluded.synced_at
        """, (
            date_str,
            data.get("restingHeartRate"),
            data.get("minHeartRate"),
            data.get("maxHeartRate"),
            data.get("averageHeartRate"),
            json.dumps(data, ensure_ascii=False),
            now,
        ))


def upsert_sleep(date_str: str, data: dict):
    now = datetime.now().isoformat()
    sleep_levels = data.get("dailySleepDTO") or {}
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO sleep (date, sleep_start, sleep_end, total_sleep_seconds,
                deep_sleep_seconds, light_sleep_seconds, rem_sleep_seconds,
                awake_seconds, sleep_score, raw_json, synced_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                sleep_start=excluded.sleep_start, sleep_end=excluded.sleep_end,
                total_sleep_seconds=excluded.total_sleep_seconds,
                deep_sleep_seconds=excluded.deep_sleep_seconds,
                light_sleep_seconds=excluded.light_sleep_seconds,
                rem_sleep_seconds=excluded.rem_sleep_seconds,
                awake_seconds=excluded.awake_seconds,
                sleep_score=excluded.sleep_score,
                raw_json=excluded.raw_json, synced_at=excluded.synced_at
        """, (
            date_str,
            sleep_levels.get("sleepStartTimestampLocal"),
            sleep_levels.get("sleepEndTimestampLocal"),
            sleep_levels.get("sleepTimeSeconds"),
            sleep_levels.get("deepSleepSeconds"),
            sleep_levels.get("lightSleepSeconds"),
            sleep_levels.get("remSleepSeconds"),
            sleep_levels.get("awakeSleepSeconds"),
            (sleep_levels.get("sleepScores") or {}).get("overall", {}).get("value"),
            json.dumps(data, ensure_ascii=False),
            now,
        ))


def upsert_stress(date_str: str, data: dict):
    now = datetime.now().isoformat()
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO stress (date, avg_stress, max_stress, stress_duration_seconds,
                rest_duration_seconds, low_stress_seconds, medium_stress_seconds,
                high_stress_seconds, raw_json, synced_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                avg_stress=excluded.avg_stress, max_stress=excluded.max_stress,
                stress_duration_seconds=excluded.stress_duration_seconds,
                rest_duration_seconds=excluded.rest_duration_seconds,
                low_stress_seconds=excluded.low_stress_seconds,
                medium_stress_seconds=excluded.medium_stress_seconds,
                high_stress_seconds=excluded.high_stress_seconds,
                raw_json=excluded.raw_json, synced_at=excluded.synced_at
        """, (
            date_str,
            data.get("avgStressLevel") or data.get("averageStressLevel"),
            data.get("maxStressLevel"),
            data.get("stressDuration"),
            data.get("restStressDuration"),
            data.get("lowStressDuration"),
            data.get("mediumStressDuration"),
            data.get("highStressDuration"),
            json.dumps(data, ensure_ascii=False),
            now,
        ))


def upsert_body_composition(date_str: str, data: dict):
    now = datetime.now().isoformat()
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO body_composition (date, weight, bmi, body_fat_percentage,
                muscle_mass, bone_mass, body_water, raw_json, synced_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                weight=excluded.weight, bmi=excluded.bmi,
                body_fat_percentage=excluded.body_fat_percentage,
                muscle_mass=excluded.muscle_mass, bone_mass=excluded.bone_mass,
                body_water=excluded.body_water, raw_json=excluded.raw_json,
                synced_at=excluded.synced_at
        """, (
            date_str,
            data.get("weight", 0) / 1000 if data.get("weight") else None,  # Garmin 回傳克
            data.get("bmi"),
            data.get("bodyFatPercentage") or data.get("bodyFat"),
            data.get("muscleMass"),
            data.get("boneMass"),
            data.get("bodyWater"),
            json.dumps(data, ensure_ascii=False),
            now,
        ))


def upsert_spo2(date_str: str, data: dict):
    now = datetime.now().isoformat()
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO spo2 (date, avg_spo2, min_spo2, max_spo2, raw_json, synced_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                avg_spo2=excluded.avg_spo2, min_spo2=excluded.min_spo2,
                max_spo2=excluded.max_spo2, raw_json=excluded.raw_json,
                synced_at=excluded.synced_at
        """, (
            date_str,
            data.get("averageSpO2"),
            data.get("lowestSpO2"),
            data.get("highestSpO2") or data.get("latestSpO2"),
            json.dumps(data, ensure_ascii=False),
            now,
        ))


def upsert_hrv(date_str: str, data: dict):
    now = datetime.now().isoformat()
    summary = data.get("hrvSummary", data)
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO hrv (date, hrv_value, baseline_low, baseline_high, status, raw_json, synced_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                hrv_value=excluded.hrv_value, baseline_low=excluded.baseline_low,
                baseline_high=excluded.baseline_high, status=excluded.status,
                raw_json=excluded.raw_json, synced_at=excluded.synced_at
        """, (
            date_str,
            summary.get("weeklyAvg") or summary.get("lastNightAvg"),
            summary.get("baselineLowUpper"),
            summary.get("baselineBalancedUpper"),
            summary.get("status"),
            json.dumps(data, ensure_ascii=False),
            now,
        ))


def upsert_body_battery(date_str: str, data: dict):
    now = datetime.now().isoformat()
    # data 可能是 list 或 dict
    if isinstance(data, list):
        if not data:
            return
        first = data[0]
        last = data[-1]
        highest = max(d.get("chargedValue", 0) or d.get("bodyBatteryLevel", 0) for d in data)
        lowest = min(d.get("drainedValue", 100) or d.get("bodyBatteryLevel", 100) for d in data)
        raw = data
    else:
        first = last = data
        highest = data.get("highest") or data.get("charged")
        lowest = data.get("lowest") or data.get("drained")
        raw = data

    with get_connection() as conn:
        conn.execute("""
            INSERT INTO body_battery (date, start_level, end_level, highest, lowest,
                charged, drained, raw_json, synced_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                start_level=excluded.start_level, end_level=excluded.end_level,
                highest=excluded.highest, lowest=excluded.lowest,
                charged=excluded.charged, drained=excluded.drained,
                raw_json=excluded.raw_json, synced_at=excluded.synced_at
        """, (
            date_str,
            first.get("bodyBatteryLevel") or first.get("charged"),
            last.get("bodyBatteryLevel") or last.get("drained"),
            highest, lowest,
            data.get("totalCharged") if isinstance(data, dict) else None,
            data.get("totalDrained") if isinstance(data, dict) else None,
            json.dumps(raw, ensure_ascii=False),
            now,
        ))


def upsert_respiration(date_str: str, data: dict):
    now = datetime.now().isoformat()
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO respiration (date, avg_breathing_rate, min_breathing_rate,
                max_breathing_rate, raw_json, synced_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                avg_breathing_rate=excluded.avg_breathing_rate,
                min_breathing_rate=excluded.min_breathing_rate,
                max_breathing_rate=excluded.max_breathing_rate,
                raw_json=excluded.raw_json, synced_at=excluded.synced_at
        """, (
            date_str,
            data.get("avgWakingRespirationValue") or data.get("avgSleepRespirationValue"),
            data.get("lowestRespirationValue"),
            data.get("highestRespirationValue"),
            json.dumps(data, ensure_ascii=False),
            now,
        ))


def upsert_activity(data: dict):
    now = datetime.now().isoformat()
    start = data.get("startTimeLocal", "")
    date_str = start[:10] if start else None
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO activities (activity_id, date, activity_type, activity_name,
                duration_seconds, distance_meters, calories, avg_hr, max_hr,
                avg_pace, elevation_gain, raw_json, synced_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(activity_id) DO UPDATE SET
                activity_type=excluded.activity_type, activity_name=excluded.activity_name,
                duration_seconds=excluded.duration_seconds, distance_meters=excluded.distance_meters,
                calories=excluded.calories, avg_hr=excluded.avg_hr, max_hr=excluded.max_hr,
                avg_pace=excluded.avg_pace, elevation_gain=excluded.elevation_gain,
                raw_json=excluded.raw_json, synced_at=excluded.synced_at
        """, (
            str(data.get("activityId")),
            date_str,
            data.get("activityType", {}).get("typeKey") if isinstance(data.get("activityType"), dict) else data.get("activityType"),
            data.get("activityName"),
            data.get("duration"),
            data.get("distance"),
            data.get("calories"),
            data.get("averageHR"),
            data.get("maxHR"),
            data.get("averagePace"),
            data.get("elevationGain"),
            json.dumps(data, ensure_ascii=False),
            now,
        ))


def log_sync(sync_type: str, start_date: str, end_date: str, count: int, status: str, error: str = None):
    now = datetime.now().isoformat()
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO sync_log (sync_type, start_date, end_date, records_synced, status, error_message, synced_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (sync_type, start_date, end_date, count, status, error, now))


# ──────────────────────────────────────────
# 查詢函式
# ──────────────────────────────────────────

def query_table(table: str, start_date: str = None, end_date: str = None, limit: int = 30) -> list[dict]:
    """通用查詢函式"""
    date_col = "date"
    with get_connection() as conn:
        conditions = []
        params = []
        if start_date:
            conditions.append(f"{date_col} >= ?")
            params.append(start_date)
        if end_date:
            conditions.append(f"{date_col} <= ?")
            params.append(end_date)

        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"SELECT * FROM {table} {where} ORDER BY {date_col} DESC LIMIT ?"
        params.append(limit)

        rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]


def get_latest_sync(sync_type: str) -> dict | None:
    """取得某種資料最後一次同步的時間"""
    with get_connection() as conn:
        row = conn.execute("""
            SELECT * FROM sync_log WHERE sync_type = ? AND status = 'success'
            ORDER BY synced_at DESC LIMIT 1
        """, (sync_type,)).fetchone()
        return dict(row) if row else None


def get_date_range_stats(table: str, column: str, start_date: str, end_date: str) -> dict:
    """取得某欄位在日期範圍內的統計（avg, min, max, count）"""
    with get_connection() as conn:
        row = conn.execute(f"""
            SELECT AVG({column}) as avg_val, MIN({column}) as min_val,
                   MAX({column}) as max_val, COUNT(*) as count
            FROM {table}
            WHERE date >= ? AND date <= ? AND {column} IS NOT NULL
        """, (start_date, end_date)).fetchone()
        return dict(row) if row else {}
