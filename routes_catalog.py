# -*- coding: utf-8 -*-
"""Маршруты для справочников: виды справок и сотрудники."""

from flask import abort, flash, redirect, render_template, request, url_for

import db as database
from common import PHONE_RE, get_db, parse_int


def _type_name_taken(conn, name, type_id=None):
    # Сравниваем в Python: LOWER() в SQLite не работает с кириллицей
    for row in conn.execute("SELECT id, name FROM CertificateTypes"):
        if row["name"].strip().lower() == name.lower() and row["id"] != type_id:
            return True
    return False


def _type_form_data(form):
    return {
        "name": (form.get("name") or "").strip(),
        "description": (form.get("description") or "").strip(),
        "processing_days": (form.get("processing_days") or "").strip(),
        "is_active": bool(form.get("is_active")),
    }


def _validate_cert_type(conn, data, type_id=None):
    errors = {}
    days = parse_int(data["processing_days"])
    if not data["name"]:
        errors["name"] = "Укажите название вида справки."
    elif len(data["name"]) > 150:
        errors["name"] = "Название не должно превышать 150 символов."
    elif _type_name_taken(conn, data["name"], type_id=type_id):
        errors["name"] = "Вид справки с таким названием уже существует."
    if days is None or not 0 <= days <= 365:
        errors["processing_days"] = "Укажите целое число от 0 до 365."
    return errors, days


def _employee_form_data(form):
    return {key: (form.get(key) or "").strip() for key in ("full_name", "position", "phone")}


def _validate_employee(data):
    errors = {}
    if not data["full_name"]:
        errors["full_name"] = "Укажите ФИО сотрудника."
    if not data["position"]:
        errors["position"] = "Укажите должность."
    if data["phone"] and not PHONE_RE.fullmatch(data["phone"]):
        errors["phone"] = "Некорректный номер телефона."
    return errors


def register(app):
    # ---------------- Виды справок ----------------
    @app.route("/certificate-types")
    def certificate_types():
        conn = get_db()
        rows = conn.execute(
            """SELECT t.*,
                      (SELECT COUNT(*) FROM Applications a WHERE a.certificate_type_id = t.id) AS apps_count
               FROM CertificateTypes t
               ORDER BY t.is_active DESC, t.name"""
        ).fetchall()
        return render_template("certificate_types/list.html", types=rows)

    @app.route("/certificate-types/new", methods=["GET", "POST"])
    def certificate_type_new():
        conn = get_db()
        data = {"name": "", "description": "", "processing_days": "1", "is_active": True}
        errors = {}
        if request.method == "POST":
            data = _type_form_data(request.form)
            errors, days = _validate_cert_type(conn, data)
            if not errors:
                conn.execute(
                    """INSERT INTO CertificateTypes (name, description, processing_days, is_active, created_at)
                       VALUES (?, ?, ?, ?, ?)""",
                    (data["name"], data["description"] or None, days,
                     1 if data["is_active"] else 0, database.now()),
                )
                conn.commit()
                flash(f"Вид справки «{data['name']}» добавлен.", "success")
                return redirect(url_for("certificate_types"))
        return render_template("certificate_types/form.html", data=data, errors=errors, cert_type=None)

    @app.route("/certificate-types/<int:type_id>/edit", methods=["GET", "POST"])
    def certificate_type_edit(type_id):
        conn = get_db()
        cert_type = conn.execute("SELECT * FROM CertificateTypes WHERE id = ?", (type_id,)).fetchone()
        if cert_type is None:
            abort(404)
        data = {
            "name": cert_type["name"],
            "description": cert_type["description"] or "",
            "processing_days": str(cert_type["processing_days"]),
            "is_active": bool(cert_type["is_active"]),
        }
        errors = {}
        if request.method == "POST":
            data = _type_form_data(request.form)
            errors, days = _validate_cert_type(conn, data, type_id=type_id)
            if not errors:
                conn.execute(
                    """UPDATE CertificateTypes
                       SET name = ?, description = ?, processing_days = ?, is_active = ?
                       WHERE id = ?""",
                    (data["name"], data["description"] or None, days,
                     1 if data["is_active"] else 0, type_id),
                )
                conn.commit()
                flash("Изменения в виде справки сохранены.", "success")
                return redirect(url_for("certificate_types"))
        return render_template("certificate_types/form.html", data=data, errors=errors, cert_type=cert_type)

    # ---------------- Сотрудники ----------------
    @app.route("/employees")
    def employees():
        conn = get_db()
        rows = conn.execute(
            """SELECT e.*,
                      (SELECT COUNT(*) FROM Applications a WHERE a.employee_id = e.id) AS apps_count
               FROM Employees e
               ORDER BY e.full_name"""
        ).fetchall()
        return render_template("employees/list.html", employees=rows)

    @app.route("/employees/new", methods=["GET", "POST"])
    def employee_new():
        conn = get_db()
        data = {"full_name": "", "position": "", "phone": ""}
        errors = {}
        if request.method == "POST":
            data = _employee_form_data(request.form)
            errors = _validate_employee(data)
            if not errors:
                conn.execute(
                    "INSERT INTO Employees (full_name, position, phone, created_at) VALUES (?, ?, ?, ?)",
                    (data["full_name"], data["position"], data["phone"] or None, database.now()),
                )
                conn.commit()
                flash(f"Сотрудник «{data['full_name']}» добавлен.", "success")
                return redirect(url_for("employees"))
        return render_template("employees/form.html", data=data, errors=errors, employee=None)

    @app.route("/employees/<int:employee_id>/edit", methods=["GET", "POST"])
    def employee_edit(employee_id):
        conn = get_db()
        employee = conn.execute("SELECT * FROM Employees WHERE id = ?", (employee_id,)).fetchone()
        if employee is None:
            abort(404)
        data = {
            "full_name": employee["full_name"],
            "position": employee["position"],
            "phone": employee["phone"] or "",
        }
        errors = {}
        if request.method == "POST":
            data = _employee_form_data(request.form)
            errors = _validate_employee(data)
            if not errors:
                conn.execute(
                    "UPDATE Employees SET full_name = ?, position = ?, phone = ? WHERE id = ?",
                    (data["full_name"], data["position"], data["phone"] or None, employee_id),
                )
                conn.commit()
                flash("Данные сотрудника сохранены.", "success")
                return redirect(url_for("employees"))
        return render_template("employees/form.html", data=data, errors=errors, employee=employee)
