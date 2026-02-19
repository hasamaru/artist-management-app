import sqlite3
import os
import pandas as pd
from datetime import datetime

DB_PATH = "artist_management.db"

DEFAULT_MEMBERS = ["田中太郎", "鈴木花子", "佐藤次郎"]

DISTRIBUTION_RATES = {
    "artist": 0.25,
    "management": 0.20,
    "stock": 0.30,
    "tax": 0.25,
}

PRESET_STOCK_ITEMS = ["家賃", "Zoom", "Google Workspace", "Adobe CC", "その他"]


def get_connection():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_db():
    conn = get_connection()
    try:
        c = conn.cursor()
        c.execute("""
            CREATE TABLE IF NOT EXISTS members (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                year_month TEXT NOT NULL,
                member_id INTEGER NOT NULL,
                project_name TEXT NOT NULL,
                revenue REAL NOT NULL DEFAULT 0,
                expense REAL NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (member_id) REFERENCES members(id)
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS stock_usages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usage_date TEXT NOT NULL,
                item_name TEXT NOT NULL,
                amount REAL NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            )
        """)
        for name in DEFAULT_MEMBERS:
            c.execute("INSERT OR IGNORE INTO members (name) VALUES (?)", (name,))
        conn.commit()
    finally:
        conn.close()


def calculate_distribution(gross_profit: float) -> dict:
    return {
        "gross_profit": gross_profit,
        "dist_artist": gross_profit * DISTRIBUTION_RATES["artist"],
        "dist_management": gross_profit * DISTRIBUTION_RATES["management"],
        "dist_stock": gross_profit * DISTRIBUTION_RATES["stock"],
        "dist_tax": gross_profit * DISTRIBUTION_RATES["tax"],
    }


# ── Members ──────────────────────────────────────────────

def get_all_members(active_only: bool = True) -> pd.DataFrame:
    conn = get_connection()
    try:
        if active_only:
            df = pd.read_sql_query(
                "SELECT id, name FROM members WHERE is_active=1 ORDER BY id", conn
            )
        else:
            df = pd.read_sql_query(
                "SELECT id, name, is_active, created_at FROM members ORDER BY id", conn
            )
        return df
    finally:
        conn.close()


def add_member(name: str) -> bool:
    conn = get_connection()
    try:
        conn.execute("INSERT INTO members (name) VALUES (?)", (name,))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def update_member(member_id: int, name: str) -> bool:
    conn = get_connection()
    try:
        conn.execute("UPDATE members SET name=? WHERE id=?", (name, member_id))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def deactivate_member(member_id: int):
    conn = get_connection()
    try:
        conn.execute("UPDATE members SET is_active=0 WHERE id=?", (member_id,))
        conn.commit()
    finally:
        conn.close()


def reactivate_member(member_id: int):
    conn = get_connection()
    try:
        conn.execute("UPDATE members SET is_active=1 WHERE id=?", (member_id,))
        conn.commit()
    finally:
        conn.close()


# ── Projects ─────────────────────────────────────────────

def add_project(year_month: str, member_id: int, project_name: str,
                revenue: float, expense: float) -> int:
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO projects (year_month, member_id, project_name, revenue, expense) VALUES (?,?,?,?,?)",
            (year_month, member_id, project_name, revenue, expense)
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def get_projects(year_month: str = None, member_id: int = None) -> pd.DataFrame:
    conn = get_connection()
    try:
        query = """
            SELECT p.id, p.year_month, m.name AS member_name, p.project_name,
                   p.revenue, p.expense,
                   (p.revenue - p.expense) AS gross_profit,
                   (p.revenue - p.expense) * 0.25 AS dist_artist,
                   (p.revenue - p.expense) * 0.20 AS dist_management,
                   (p.revenue - p.expense) * 0.30 AS dist_stock,
                   (p.revenue - p.expense) * 0.25 AS dist_tax,
                   p.created_at
            FROM projects p
            JOIN members m ON p.member_id = m.id
            WHERE 1=1
        """
        params = []
        if year_month:
            query += " AND p.year_month = ?"
            params.append(year_month)
        if member_id:
            query += " AND p.member_id = ?"
            params.append(member_id)
        query += " ORDER BY p.year_month DESC, p.id DESC"
        df = pd.read_sql_query(query, conn, params=params)
        return df
    finally:
        conn.close()


def update_project(project_id: int, year_month: str, member_id: int,
                   project_name: str, revenue: float, expense: float) -> bool:
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE projects SET year_month=?, member_id=?, project_name=?, revenue=?, expense=? WHERE id=?",
            (year_month, member_id, project_name, revenue, expense, project_id)
        )
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()


def delete_project(project_id: int):
    conn = get_connection()
    try:
        conn.execute("DELETE FROM projects WHERE id=?", (project_id,))
        conn.commit()
    finally:
        conn.close()


# ── Stock Usages ─────────────────────────────────────────

def add_stock_usage(usage_date: str, item_name: str, amount: float) -> int:
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO stock_usages (usage_date, item_name, amount) VALUES (?,?,?)",
            (usage_date, item_name, amount)
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def get_stock_usages() -> pd.DataFrame:
    conn = get_connection()
    try:
        df = pd.read_sql_query(
            "SELECT id, usage_date, item_name, amount, created_at FROM stock_usages ORDER BY usage_date DESC, id DESC",
            conn
        )
        return df
    finally:
        conn.close()


def update_stock_usage(usage_id: int, usage_date: str, item_name: str, amount: float) -> bool:
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE stock_usages SET usage_date=?, item_name=?, amount=? WHERE id=?",
            (usage_date, item_name, amount, usage_id)
        )
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()


def delete_stock_usage(usage_id: int):
    conn = get_connection()
    try:
        conn.execute("DELETE FROM stock_usages WHERE id=?", (usage_id,))
        conn.commit()
    finally:
        conn.close()


# ── Aggregation ──────────────────────────────────────────

def get_monthly_summary() -> pd.DataFrame:
    conn = get_connection()
    try:
        df = pd.read_sql_query("""
            SELECT
                year_month AS 年月,
                SUM(revenue) AS 売上合計,
                SUM(expense) AS 経費合計,
                SUM(revenue - expense) AS 粗利合計,
                SUM((revenue - expense) * 0.25) AS Artist分配,
                SUM((revenue - expense) * 0.20) AS Management分配,
                SUM((revenue - expense) * 0.30) AS Stock積立,
                SUM((revenue - expense) * 0.25) AS Tax
            FROM projects
            GROUP BY year_month
            ORDER BY year_month DESC
        """, conn)
        return df
    finally:
        conn.close()


def get_member_stock_contribution() -> pd.DataFrame:
    conn = get_connection()
    try:
        df = pd.read_sql_query("""
            SELECT
                m.name AS 担当者,
                SUM((p.revenue - p.expense) * 0.30) AS Stock貢献累計
            FROM projects p
            JOIN members m ON p.member_id = m.id
            GROUP BY m.id, m.name
            ORDER BY Stock貢献累計 DESC
        """, conn)
        return df
    finally:
        conn.close()


def get_total_stock_balance() -> dict:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT COALESCE(SUM((revenue - expense) * 0.30), 0) AS total FROM projects"
        ).fetchone()
        total_accumulated = row["total"]

        row2 = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total FROM stock_usages"
        ).fetchone()
        total_used = row2["total"]

        return {
            "accumulated": total_accumulated,
            "used": total_used,
            "balance": total_accumulated - total_used,
        }
    finally:
        conn.close()


def get_stock_usage_breakdown() -> pd.DataFrame:
    conn = get_connection()
    try:
        df = pd.read_sql_query("""
            SELECT item_name AS 項目, SUM(amount) AS 合計金額
            FROM stock_usages
            GROUP BY item_name
            ORDER BY 合計金額 DESC
        """, conn)
        return df
    finally:
        conn.close()
