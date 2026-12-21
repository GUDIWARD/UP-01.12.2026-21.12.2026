# -*- coding: utf-8 -*-
"""Маршруты для заявок: создание, смена статусов, выдача справок, история."""

from flask import flash, redirect, render_template, request, url_for

import db as database
from common import (
    APPLICATION_SELECT,
    CITIZEN_NAME_SQL,
    NEXT_STATUS,
    STATUSES,
    app_number,
    get_application_or_404,
    get_db,
    matches_search,
    parse_int,
)


def _employee_id(conn, raw_value):
    """Возвращает id сотрудника из значения формы или None, если сотрудник не найден."""
    employee_id = parse_int(raw_value)
    if employee_id is None:
        return None
    exists = conn.execute("SELECT 1 FROM Employees WHERE id = ?", (employee_id,)).fetchone()
    return employee_id if exists else None


def _back_to_application(application_id, message=None, category="error"):
    if message is not None:
        flash(message, category)
    return redirect(url_for("application_view", application_id=application_id))


def register(app):
    @app.route("/applications")
    def applications():
        conn = get_db()
        q = (request.args.get("q") or "").strip()
        status = (request.args.get("status") or "").strip()
        raw_type = (request.args.get("type") or "").strip()

        sql = APPLICATION_SELECT + " WHERE 1=1"
        params = []
        if status in STATUSES:
            sql += " AND a.status = ?"
            params.append(status)
        else:
            status = ""
        type_id_value = parse_int(raw_type)
        if type_id_value is not None:
            type_id = str(type_id_value)
            sql += " AND a.certificate_type_id = ?"
            params.append(type_id_value)
        else:
            type_id = ""
        sql += " ORDER BY a.created_at DESC, a.id DESC"
        rows = conn.execute(sql, params).fetchall()

        if q:
            rows = [
                r for r in rows
                if matches_search(
                    q, app_number(r["id"], r["created_at"]), r["citizen_name"],
                    r["type_name"], r["employee_name"],
                )
            ]

        types_list = conn.execute("SELECT id, name FROM CertificateTypes ORDER BY name").fetchall()
        return render_template(
            "applications/list.html",
            applications=rows, types=types_list, q=q, status=status, type_id=type_id,
        )

    @app.route("/applications/new", methods=["GET", "POST"])
    def application_new():
        conn = get_db()
        citizens_list = conn.execute(
            """SELECT id, last_name, first_name, middle_name
               FROM Citizens ORDER BY last_name, first_name, middle_name"""
        ).fetchall()
        types_list = conn.execute(
            "SELECT * FROM CertificateTypes WHERE is_active = 1 ORDER BY name"
        ).fetchall()
        employees_list = conn.execute("SELECT * FROM Employees ORDER BY full_name").fetchall()

        data = {
            "citizen_id": (request.args.get("citizen_id") or "").strip(),
            "certificate_type_id": "",
            "employee_id": "",
            "purpose": "",
            "notes": "",
        }
        errors = {}

        if request.method == "POST":
            data = {
                key: (request.form.get(key) or "").strip()
                for key in ("citizen_id", "certificate_type_id", "employee_id", "purpose", "notes")
            }
            citizen_id = parse_int(data["citizen_id"])
            if citizen_id is None or not conn.execute(
                "SELECT 1 FROM Citizens WHERE id = ?", (citizen_id,)
            ).fetchone():
                errors["citizen_id"] = "Выберите гражданина из списка."

            cert_type_id = parse_int(data["certificate_type_id"])
            if cert_type_id is None:
                errors["certificate_type_id"] = "Выберите вид справки."
            else:
                cert_type = conn.execute(
                    "SELECT * FROM CertificateTypes WHERE id = ?", (cert_type_id,)
                ).fetchone()
                if cert_type is None or not cert_type["is_active"]:
                    errors["certificate_type_id"] = "Выбранный вид справки недоступен."

            employee_id = None
            if data["employee_id"]:
                employee_id = _employee_id(conn, data["employee_id"])
                if employee_id is None:
                    errors["employee_id"] = "Выбранный сотрудник не найден."
            if len(data["purpose"]) > 300:
                errors["purpose"] = "Не более 300 символов."
            if len(data["notes"]) > 300:
                errors["notes"] = "Не более 300 символов."

            if not errors:
                now = database.now()
                cur = conn.execute(
                    """INSERT INTO Applications (citizen_id, certificate_type_id, employee_id,
                            status, purpose, notes, created_at)
                       VALUES (?, ?, ?, 'new', ?, ?, ?)""",
                    (citizen_id, cert_type_id, employee_id,
                     data["purpose"] or None, data["notes"] or None, now),
                )
                app_id = cur.lastrowid
                database.add_history_entry(conn, app_id, None, "new", employee_id, "Заявка создана", now)
                conn.commit()
                flash(f"Заявка {app_number(app_id, now)} создана.", "success")
                return redirect(url_for("application_view", application_id=app_id))

        return render_template(
            "applications/new.html",
            citizens=citizens_list, types=types_list, employees=employees_list,
            data=data, errors=errors,
        )

    @app.route("/applications/<int:application_id>")
    def application_view(application_id):
        conn = get_db()
        application = get_application_or_404(conn, application_id)
        history = conn.execute(
            """SELECT h.*, e.full_name AS employee_name
               FROM ApplicationHistory h
               LEFT JOIN Employees e ON e.id = h.employee_id
               WHERE h.application_id = ?
               ORDER BY h.changed_at, h.id""",
            (application_id,),
        ).fetchall()
        employees_list = conn.execute(
            "SELECT id, full_name, position FROM Employees ORDER BY full_name"
        ).fetchall()
        processing_at = next((h["changed_at"] for h in history if h["new_status"] == "processing"), None)
        return render_template(
            "applications/view.html",
            application=application, history=history,
            employees=employees_list, processing_at=processing_at,
        )

    @app.route("/applications/<int:application_id>/status", methods=["POST"])
    def application_status(application_id):
        conn = get_db()
        application = get_application_or_404(conn, application_id)
        current = application["status"]
        target = (request.form.get("status") or "").strip()
        expected = NEXT_STATUS.get(current)

        if current == "issued":
            return _back_to_application(application_id, "Заявка уже выдана — изменение статуса недоступно.")
        if target == "issued":
            return _back_to_application(
                application_id,
                "Для перевода заявки в статус «Выдана» зарегистрируйте факт выдачи.",
                "warning",
            )
        if target != expected:
            return _back_to_application(application_id, "Недопустимое изменение статуса заявки.")

        raw_emp = (request.form.get("employee_id") or "").strip()
        employee_id = None
        if raw_emp:
            employee_id = _employee_id(conn, raw_emp)
            if employee_id is None:
                return _back_to_application(application_id, "Выбранный сотрудник не найден.")

        now = database.now()
        if target == "processing":
            cur = conn.execute(
                "UPDATE Applications SET status = ?, updated_at = ? WHERE id = ? AND status = ?",
                (target, now, application_id, current),
            )
            comment = "Заявка принята в работу"
        else:  # target == "ready"
            cur = conn.execute(
                """UPDATE Applications
                   SET status = ?, updated_at = ?, ready_at = ?
                   WHERE id = ? AND status = ?""",
                (target, now, now, application_id, current),
            )
            comment = "Справка подготовлена, заявка готова к выдаче"

        if cur.rowcount != 1:
            conn.rollback()
            return _back_to_application(
                application_id,
                "Статус заявки уже был изменён. Обновите страницу и повторите действие.",
            )
        database.add_history_entry(conn, application_id, current, target, employee_id, comment, now)
        conn.commit()
        return _back_to_application(
            application_id,
            f"Статус заявки изменён: «{STATUSES[current]}» → «{STATUSES[target]}».",
            "success",
        )

    @app.route("/applications/<int:application_id>/issue", methods=["POST"])
    def application_issue(application_id):
        conn = get_db()
        application = get_application_or_404(conn, application_id)
        if application["status"] != "ready":
            return _back_to_application(
                application_id, "Зарегистрировать выдачу можно только для готовой справки."
            )

        employee_id = _employee_id(conn, request.form.get("employee_id"))
        if employee_id is None:
            return _back_to_application(application_id, "Укажите сотрудника, выдавшего справку.")

        comment = (request.form.get("comment") or "").strip()[:300] or "Справка выдана гражданину"
        now = database.now()
        cur = conn.execute(
            """UPDATE Applications
               SET status = 'issued', issued_at = ?, issued_by = ?, updated_at = ?
               WHERE id = ? AND status = 'ready'""",
            (now, employee_id, now, application_id),
        )
        if cur.rowcount != 1:
            conn.rollback()
            return _back_to_application(
                application_id,
                "Заявка уже не находится в статусе «Готова» — выдача не зарегистрирована.",
            )
        database.add_history_entry(conn, application_id, "ready", "issued", employee_id, comment, now)
        conn.commit()
        return _back_to_application(application_id, "Факт выдачи справки зарегистрирован.", "success")

    @app.route("/history")
    def history():
        conn = get_db()
        events = conn.execute(
            f"""SELECT h.*, a.created_at AS app_created_at,
                       {CITIZEN_NAME_SQL} AS citizen_name,
                       t.name AS type_name,
                       e.full_name AS employee_name
                FROM ApplicationHistory h
                JOIN Applications a ON a.id = h.application_id
                JOIN Citizens c ON c.id = a.citizen_id
                JOIN CertificateTypes t ON t.id = a.certificate_type_id
                LEFT JOIN Employees e ON e.id = h.employee_id
                ORDER BY h.changed_at DESC, h.id DESC"""
        ).fetchall()
        return render_template("history.html", events=events)
