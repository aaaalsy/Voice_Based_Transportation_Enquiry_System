"""
database/db.py
MySQL connection pool and query helpers for the transport system.
"""

import os
import logging
from contextlib import contextmanager
from typing import Optional, List, Dict, Any

import mysql.connector
from mysql.connector import pooling, Error as MySQLError

logger = logging.getLogger(__name__)

# ── Connection config (override with env vars) ──────────────────────────────
DB_CONFIG = {
    "host":     os.getenv("DB_HOST",     "localhost"),
    "port":     int(os.getenv("DB_PORT", "3306")),
    "user":     os.getenv("DB_USER",     "root"),
    "password": os.getenv("DB_PASSWORD", "password"),
    "database": os.getenv("DB_NAME",     "transport_db"),
    "charset":  "utf8mb4",
    "time_zone": "+05:30",
}

_pool: Optional[pooling.MySQLConnectionPool] = None


def get_pool() -> pooling.MySQLConnectionPool:
    """Return (or lazily create) the connection pool."""
    global _pool
    if _pool is None:
        _pool = pooling.MySQLConnectionPool(
            pool_name="transport_pool",
            pool_size=5,
            pool_reset_session=True,
            **DB_CONFIG,
        )
        logger.info("MySQL connection pool created.")
    return _pool


@contextmanager
def get_connection():
    """Context manager that yields a pooled connection and auto-closes it."""
    conn = get_pool().get_connection()
    try:
        yield conn
    finally:
        conn.close()


def execute_query(
    sql: str,
    params: tuple = (),
    fetch: bool = True,
    commit: bool = False,
) -> Any:
    """
    Execute a SQL statement and optionally return results.

    Args:
        sql:    SQL string (use %s placeholders).
        params: Tuple of bind parameters.
        fetch:  If True, return all rows as list-of-dicts.
        commit: If True, commit after execution (INSERT/UPDATE/DELETE).

    Returns:
        List[Dict] if fetch=True, else last-insert-id or rowcount.
    """
    with get_connection() as conn:
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(sql, params)
            if commit:
                conn.commit()
                return cursor.lastrowid if cursor.lastrowid else cursor.rowcount
            if fetch:
                return cursor.fetchall()
        except MySQLError as exc:
            logger.error("MySQL error: %s | SQL: %s | Params: %s", exc, sql, params)
            if commit:
                conn.rollback()
            raise
        finally:
            cursor.close()
    return []


def call_procedure(proc_name: str, args: tuple = ()) -> List[Dict]:
    """Call a stored procedure and return all result rows."""
    with get_connection() as conn:
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.callproc(proc_name, args)
            rows = []
            for result in cursor.stored_results():
                rows.extend(result.fetchall())
            return rows
        except MySQLError as exc:
            logger.error("Procedure %s error: %s", proc_name, exc)
            raise
        finally:
            cursor.close()


# ── Domain-specific query helpers ────────────────────────────────────────────

def get_next_transport(route_keyword: str, transport_type: str = "", current_time: str = None) -> List[Dict]:
    """Return up to 5 upcoming transports matching route keyword."""
    import datetime
    if not current_time:
        current_time = datetime.datetime.now().strftime("%H:%M:%S")
    sql = """
        SELECT transport_id, type, route, departure_time, arrival_time,
               TIMEDIFF(arrival_time, departure_time)  AS journey_duration,
               operator, available_seats, delay_minutes, status,
               TIMEDIFF(departure_time, %s)            AS time_until_departure
        FROM   transport
        WHERE  route LIKE %s
          AND  (%s = '' OR type = %s)
          AND  departure_time >= %s
          AND  status != 'cancelled'
        ORDER  BY departure_time ASC
        LIMIT  5
    """
    like = f"%{route_keyword}%"
    return execute_query(sql, (current_time, like, transport_type, transport_type, current_time))


def get_transport_by_route(route_keyword: str) -> List[Dict]:
    """Full schedule for a route (all times)."""
    sql = """
        SELECT transport_id, type, route, departure_time, arrival_time,
               TIMEDIFF(arrival_time, departure_time) AS journey_duration,
               operator, available_seats, total_seats, delay_minutes, status
        FROM   transport
        WHERE  route LIKE %s
        ORDER  BY type, departure_time
    """
    return execute_query(sql, (f"%{route_keyword}%",))


def get_delayed_transport() -> List[Dict]:
    """Return all currently delayed or cancelled transports."""
    sql = """
        SELECT transport_id, type, route, departure_time,
               delay_minutes, status,
               ADDTIME(departure_time, SEC_TO_TIME(delay_minutes * 60)) AS actual_departure
        FROM   transport
        WHERE  status IN ('delayed', 'cancelled') OR delay_minutes > 0
        ORDER  BY delay_minutes DESC
    """
    return execute_query(sql)


def get_user_history(user_id: int) -> List[Dict]:
    """JOIN: full transport history for a user."""
    sql = """
        SELECT u.name, t.type, t.route, t.departure_time, t.arrival_time,
               q.query_text, q.intent, q.query_time
        FROM   queries  q
        JOIN   users    u ON q.user_id     = u.user_id
        JOIN   transport t ON q.transport_id = t.transport_id
        WHERE  u.user_id = %s
        ORDER  BY q.query_time DESC
        LIMIT  20
    """
    return execute_query(sql, (user_id,))


def log_query(user_id: int, transport_id: Optional[int],
              query_text: str, intent: str, response_text: str) -> int:
    """Insert a query log record; return new query_id."""
    sql = """
        INSERT INTO queries (user_id, transport_id, query_text, intent, response_text)
        VALUES (%s, %s, %s, %s, %s)
    """
    return execute_query(
        sql,
        (user_id, transport_id, query_text, intent, response_text),
        fetch=False, commit=True,
    )


def get_most_queried_types() -> List[Dict]:
    sql = """
        SELECT t.type, COUNT(q.query_id) AS query_count
        FROM   queries q JOIN transport t ON q.transport_id = t.transport_id
        GROUP  BY t.type
        ORDER  BY query_count DESC
    """
    return execute_query(sql)


def get_transport_analytics() -> List[Dict]:
    return execute_query("SELECT * FROM transport_usage_analytics")


def get_frequently_queried_routes() -> List[Dict]:
    return execute_query("SELECT * FROM frequently_queried_routes LIMIT 10")


def get_daily_summary() -> List[Dict]:
    return execute_query("SELECT * FROM daily_query_summary LIMIT 30")


def get_user_by_id(user_id: int) -> Optional[Dict]:
    rows = execute_query("SELECT * FROM users WHERE user_id = %s", (user_id,))
    return rows[0] if rows else None


def get_or_create_guest_user() -> int:
    """Return user_id=1 (guest) or create it."""
    rows = execute_query("SELECT user_id FROM users WHERE user_id = 1")
    if rows:
        return rows[0]["user_id"]
    execute_query(
        "INSERT INTO users (name, contact) VALUES ('Guest', '0000000000')",
        fetch=False, commit=True,
    )
    return 1
