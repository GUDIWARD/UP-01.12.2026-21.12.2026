# -*- coding: utf-8 -*-
"""Работа с базой данных SQLite: подключение, схема, демонстрационные данные."""

import os
import sqlite3
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "certificates.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def init_db():
    """Создаёт таблицы (если их нет) и заполняет базу демо-данными при первом запуске."""
    conn = connect()
    try:
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            conn.executescript(f.read())
        conn.commit()
        employees_count = conn.execute("SELECT COUNT(*) FROM Employees").fetchone()[0]
        citizens_count = conn.execute("SELECT COUNT(*) FROM Citizens").fetchone()[0]
        if employees_count == 0 and citizens_count == 0:
            seed(conn)
            conn.commit()
    finally:
        conn.close()


def _ago(**kwargs):
    return (datetime.now() - timedelta(**kwargs)).strftime("%Y-%m-%d %H:%M:%S")


def add_history_entry(conn, application_id, old_status, new_status, employee_id, comment, changed_at):
    """Добавляет запись в журнал изменения статусов заявки."""
    conn.execute(
        """INSERT INTO ApplicationHistory (application_id, old_status, new_status,
                employee_id, comment, changed_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (application_id, old_status, new_status, employee_id, comment, changed_at),
    )


def seed(conn):
    """Начальное наполнение базы: сотрудники, виды справок, граждане, заявки."""
    cur = conn.cursor()

    # --- Сотрудники ---
    employees = [
        ("Иванова Мария Петровна", "Ведущий специалист", "+7 (900) 123-45-67"),
        ("Петров Сергей Николаевич", "Специалист 1 категории", "+7 (900) 234-56-78"),
        ("Смирнова Елена Викторовна", "Начальник отдела", "+7 (900) 345-67-89"),
    ]
    emp_ids = []
    for full_name, position, phone in employees:
        cur.execute(
            "INSERT INTO Employees (full_name, position, phone, created_at) VALUES (?, ?, ?, ?)",
            (full_name, position, phone, _ago(days=60)),
        )
        emp_ids.append(cur.lastrowid)
    ivanova, petrov, smirnova = emp_ids

    # --- Виды справок ---
    cert_types = [
        ("Справка о месте жительства", "Подтверждает факт проживания гражданина по указанному адресу.", 1),
        ("Справка о составе семьи", "Содержит сведения о лицах, зарегистрированных совместно с гражданином.", 1),
        ("Справка о совместном проживании", "Подтверждает совместное проживание гражданина с членами семьи.", 1),
        ("Справка о регистрации по месту пребывания", "Содержит сведения о регистрации гражданина по месту пребывания.", 3),
        ("Справка о наличии личного подсобного хозяйства", "Подтверждает наличие личного подсобного хозяйства (земельный участок, животные).", 3),
    ]
    type_ids = []
    for name, description, days in cert_types:
        cur.execute(
            "INSERT INTO CertificateTypes (name, description, processing_days, is_active, created_at) VALUES (?, ?, ?, 1, ?)",
            (name, description, days, _ago(days=60)),
        )
        type_ids.append(cur.lastrowid)

    # --- Граждане ---
    citizens = [
        ("Соколова", "Анна", "Викторовна", "1988-03-14", "4501", "123456",
         "г. Тверь, ул. Советская, д. 12, кв. 45", "+7 (910) 111-22-33", "sokolova@example.ru"),
        ("Морозов", "Дмитрий", "Алексеевич", "1975-07-02", "4502", "654321",
         "г. Тверь, ул. Мира, д. 7, кв. 3", "+7 (920) 222-33-44", "morozov@example.ru"),
        ("Кузнецова", "Ольга", "Сергеевна", "1992-11-25", "4503", "111222",
         "г. Тверь, пр-т Победы, д. 25, кв. 18", "+7 (930) 333-44-55", None),
        ("Волков", "Игорь", "Павлович", "1963-05-09", "4504", "333444",
         "г. Тверь, ул. Садовая, д. 4", "+7 (950) 444-55-66", None),
        ("Лебедева", "Татьяна", "Ивановна", "1985-01-30", "4505", "555666",
         "г. Тверь, ул. Лесная, д. 19, кв. 7", "+7 (960) 555-66-77", "lebedeva@example.ru"),
        ("Новиков", "Андрей", "Михайлович", "1999-09-17", "4510", "777888",
         "г. Тверь, ул. Школьная, д. 2, кв. 61", "+7 (961) 666-77-88", None),
    ]
    citizen_ids = []
    for last, first, middle, birth, ps, pn, address, phone, email in citizens:
        cur.execute(
            """INSERT INTO Citizens (last_name, first_name, middle_name, birth_date, passport_series,
                    passport_number, address, phone, email, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (last, first, middle, birth, ps, pn, address, phone, email, _ago(days=45)),
        )
        citizen_ids.append(cur.lastrowid)

    # --- Заявки и их история ---
    def add_application(citizen_id, type_id, employee_id, purpose, steps, issued_by=None):
        """steps: список (статус, timedelta-параметры, сотрудник, комментарий)."""
        created_at = _ago(**steps[0][1])
        cur.execute(
            """INSERT INTO Applications (citizen_id, certificate_type_id, employee_id, status, purpose, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (citizen_id, type_id, employee_id, steps[0][0], purpose, created_at),
        )
        app_id = cur.lastrowid
        old_status = None
        ready_at = None
        issued_at = None
        for status, delta, emp_id, comment in steps:
            changed_at = _ago(**delta)
            if status == "ready":
                ready_at = changed_at
            if status == "issued":
                issued_at = changed_at
            add_history_entry(conn, app_id, old_status, status, emp_id, comment, changed_at)
            old_status = status
        cur.execute(
            """UPDATE Applications
               SET status = ?, updated_at = ?, ready_at = ?, issued_at = ?, issued_by = ?
               WHERE id = ?""",
            (steps[-1][0], _ago(**steps[-1][1]), ready_at, issued_at, issued_by, app_id),
        )

    # 1. Выданная справка
    add_application(
        citizen_ids[0], type_ids[0], ivanova,
        "Для оформления субсидии на оплату жилищно-коммунальных услуг.",
        [("new", dict(days=12), ivanova, "Заявка создана"),
         ("processing", dict(days=12, hours=-1), ivanova, "Заявка принята в работу"),
         ("ready", dict(days=11), ivanova, "Справка подготовлена, заявка готова к выдаче"),
         ("issued", dict(days=10), ivanova, "Справка выдана гражданину")],
        issued_by=ivanova,
    )
    # 2. Выданная справка
    add_application(
        citizen_ids[1], type_ids[1], petrov,
        "Для предоставления в образовательное учреждение.",
        [("new", dict(days=9), petrov, "Заявка создана"),
         ("processing", dict(days=9, hours=-2), petrov, "Заявка принята в работу"),
         ("ready", dict(days=8), petrov, "Справка подготовлена, заявка готова к выдаче"),
         ("issued", dict(days=8, hours=-3), smirnova, "Справка выдана гражданину")],
        issued_by=smirnova,
    )
    # 3. Готова к выдаче
    add_application(
        citizen_ids[2], type_ids[0], ivanova,
        "По месту требования.",
        [("new", dict(days=3), ivanova, "Заявка создана"),
         ("processing", dict(days=3, hours=-2), ivanova, "Заявка принята в работу"),
         ("ready", dict(days=1), ivanova, "Справка подготовлена, заявка готова к выдаче")],
    )
    # 4. В обработке
    add_application(
        citizen_ids[3], type_ids[4], petrov,
        "Для получения мер поддержки.",
        [("new", dict(days=2), petrov, "Заявка создана"),
         ("processing", dict(days=1), petrov, "Заявка принята в работу")],
    )
    # 5. Новая заявка
    add_application(
        citizen_ids[4], type_ids[1], ivanova,
        "Для оформления ежемесячного пособия на ребёнка.",
        [("new", dict(hours=2), ivanova, "Заявка создана")],
    )
    # 6. Новая заявка
    add_application(
        citizen_ids[5], type_ids[3], None,
        "Для трудоустройства.",
        [("new", dict(minutes=25), None, "Заявка создана")],
    )
