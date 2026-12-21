# -*- coding: utf-8 -*-
"""Общие константы, работа с подключением к БД и вспомогательные функции."""

import re
from datetime import date, datetime

from flask import abort, g

import db as database

STATUSES = {
    "new": "Новая",
    "processing": "В обработке",
    "ready": "Готова",
    "issued": "Выдана",
}
STATUS_ORDER = ["new", "processing", "ready", "issued"]
NEXT_STATUS = {"new": "processing", "processing": "ready", "ready": "issued"}

# Полное ФИО гражданина одной строкой для выборок и поиска
CITIZEN_NAME_SQL = "(c.last_name || ' ' || c.first_name || COALESCE(' ' || NULLIF(c.middle_name, ''), ''))"

# SQLite не приводит кириллицу к нижнему регистру в LIKE/LOWER,
# поэтому поиск по подстроке выполняется в Python (см. matches_search)
APPLICATION_SELECT = f"""
    SELECT a.*,
           c.last_name, c.first_name, c.middle_name, c.birth_date,
           c.passport_series, c.passport_number, c.address, c.phone AS citizen_phone,
           {CITIZEN_NAME_SQL} AS citizen_name,
           t.name AS type_name, t.processing_days,
           e.full_name AS employee_name,
           i.full_name AS issued_by_name
    FROM Applications a
    JOIN Citizens c ON c.id = a.citizen_id
    JOIN CertificateTypes t ON t.id = a.certificate_type_id
    LEFT JOIN Employees e ON e.id = a.employee_id
    LEFT JOIN Employees i ON i.id = a.issued_by
"""

PHONE_RE = re.compile(r"[0-9+\-()\s]{5,20}")
EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def get_db():
    if "db" not in g:
        g.db = database.connect()
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def get_application_or_404(conn, application_id):
    row = conn.execute(APPLICATION_SELECT + " WHERE a.id = ?", (application_id,)).fetchone()
    if row is None:
        abort(404)
    return row


def fmt_date(value):
    if not value:
        return "—"
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").strftime("%d.%m.%Y")
    except ValueError:
        return str(value)


def fmt_datetime(value):
    if not value:
        return "—"
    try:
        return datetime.strptime(str(value)[:19], "%Y-%m-%d %H:%M:%S").strftime("%d.%m.%Y %H:%M")
    except ValueError:
        return str(value)


def app_number(app_id, created_at):
    year = str(created_at or "")[:4]
    return f"№ {app_id:04d}/{year}" if year else f"№ {app_id:04d}"


def plural(n, one, few, many):
    n = abs(int(n))
    if n % 10 == 1 and n % 100 != 11:
        return f"{n} {one}"
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return f"{n} {few}"
    return f"{n} {many}"


def full_name(last_name, first_name, middle_name=""):
    return " ".join(p for p in (last_name, first_name, middle_name) if p)


def parse_int(value):
    """Возвращает целое число из строки из ASCII-цифр или None.

    Ограничение длины защищает от ValueError при преобразовании очень длинных строк
    и от ложных срабатываний isdigit() на нецифровых символах вроде «²».
    """
    value = (value or "").strip()
    if not value.isascii() or not value.isdigit() or len(value) > 9:
        return None
    return int(value)


def matches_search(query, *values):
    """Регистронезависимый поиск подстроки по набору значений (включая кириллицу)."""
    haystack = " ".join(str(v) for v in values if v).lower()
    return query.lower() in haystack


def register_template_helpers(app):
    app.jinja_env.filters["fmt_date"] = fmt_date
    app.jinja_env.filters["fmt_datetime"] = fmt_datetime
    app.jinja_env.globals.update(
        STATUSES=STATUSES,
        STATUS_ORDER=STATUS_ORDER,
        app_number=app_number,
        full_name=full_name,
        plural=plural,
    )

    @app.context_processor
    def inject_globals():
        return {"current_year": date.today().year}
