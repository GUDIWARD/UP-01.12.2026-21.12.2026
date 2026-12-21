# -*- coding: utf-8 -*-
"""Маршруты для работы с гражданами."""

import re
from datetime import date, datetime

from flask import abort, flash, redirect, render_template, request, url_for

import db as database
from common import APPLICATION_SELECT, EMAIL_RE, PHONE_RE, full_name, get_db, matches_search

CITIZEN_FIELDS = (
    "last_name", "first_name", "middle_name", "birth_date",
    "passport_series", "passport_number", "address", "phone", "email",
)


def _citizen_form_data(form):
    return {key: (form.get(key) or "").strip() for key in CITIZEN_FIELDS}


def _citizen_values(data):
    """Значения полей гражданина в порядке столбцов таблицы Citizens (без служебных дат)."""
    return (
        data["last_name"], data["first_name"], data["middle_name"] or None,
        data["birth_date"] or None, data["passport_series"] or None,
        data["passport_number"] or None, data["address"],
        data["phone"] or None, data["email"] or None,
    )


def _validate_citizen(conn, data, citizen_id=None):
    errors = {}
    if not data["last_name"]:
        errors["last_name"] = "Укажите фамилию."
    if not data["first_name"]:
        errors["first_name"] = "Укажите имя."
    if not data["address"]:
        errors["address"] = "Укажите адрес места жительства."

    if data["birth_date"]:
        try:
            born = datetime.strptime(data["birth_date"], "%Y-%m-%d").date()
            if born > date.today():
                errors["birth_date"] = "Дата рождения не может быть в будущем."
        except ValueError:
            errors["birth_date"] = "Некорректная дата рождения."

    ps, pn = data["passport_series"], data["passport_number"]
    if ps or pn:
        if not ps:
            errors["passport_series"] = "Укажите серию паспорта."
        elif not re.fullmatch(r"\d{4}", ps):
            errors["passport_series"] = "Серия состоит из 4 цифр."
        if not pn:
            errors["passport_number"] = "Укажите номер паспорта."
        elif not re.fullmatch(r"\d{6}", pn):
            errors["passport_number"] = "Номер состоит из 6 цифр."
    if ps and pn and not {"passport_series", "passport_number"} & set(errors):
        sql = "SELECT id FROM Citizens WHERE passport_series = ? AND passport_number = ?"
        params = [ps, pn]
        if citizen_id is not None:
            sql += " AND id <> ?"
            params.append(citizen_id)
        if conn.execute(sql, params).fetchone():
            errors["passport_number"] = "Гражданин с таким паспортом уже зарегистрирован."

    if data["phone"] and not PHONE_RE.fullmatch(data["phone"]):
        errors["phone"] = "Некорректный номер телефона."
    if data["email"] and not EMAIL_RE.fullmatch(data["email"]):
        errors["email"] = "Некорректный адрес электронной почты."
    return errors


def register(app):
    @app.route("/citizens")
    def citizens():
        conn = get_db()
        q = (request.args.get("q") or "").strip()
        rows = conn.execute(
            """SELECT c.*,
                      (SELECT COUNT(*) FROM Applications a WHERE a.citizen_id = c.id) AS apps_count
               FROM Citizens c
               ORDER BY c.last_name, c.first_name, c.middle_name"""
        ).fetchall()
        if q:
            rows = [
                r for r in rows
                if matches_search(
                    q, r["last_name"], r["first_name"], r["middle_name"], r["address"],
                    r["phone"], r["passport_series"], r["passport_number"], r["email"],
                )
            ]
        return render_template("citizens/list.html", citizens=rows, q=q)

    @app.route("/citizens/new", methods=["GET", "POST"])
    def citizen_new():
        conn = get_db()
        data = {key: "" for key in CITIZEN_FIELDS}
        errors = {}
        if request.method == "POST":
            data = _citizen_form_data(request.form)
            errors = _validate_citizen(conn, data)
            if not errors:
                cur = conn.execute(
                    """INSERT INTO Citizens (last_name, first_name, middle_name, birth_date,
                            passport_series, passport_number, address, phone, email, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    _citizen_values(data) + (database.now(),),
                )
                conn.commit()
                name = full_name(data["last_name"], data["first_name"], data["middle_name"])
                flash(f"Гражданин «{name}» добавлен в реестр.", "success")
                return redirect(url_for("citizen_view", citizen_id=cur.lastrowid))
        return render_template("citizens/form.html", data=data, errors=errors, citizen=None)

    @app.route("/citizens/<int:citizen_id>")
    def citizen_view(citizen_id):
        conn = get_db()
        citizen = conn.execute("SELECT * FROM Citizens WHERE id = ?", (citizen_id,)).fetchone()
        if citizen is None:
            abort(404)
        applications = conn.execute(
            APPLICATION_SELECT + " WHERE a.citizen_id = ? ORDER BY a.created_at DESC, a.id DESC",
            (citizen_id,),
        ).fetchall()
        return render_template("citizens/view.html", citizen=citizen, applications=applications)

    @app.route("/citizens/<int:citizen_id>/edit", methods=["GET", "POST"])
    def citizen_edit(citizen_id):
        conn = get_db()
        citizen = conn.execute("SELECT * FROM Citizens WHERE id = ?", (citizen_id,)).fetchone()
        if citizen is None:
            abort(404)
        data = {key: (citizen[key] or "") for key in CITIZEN_FIELDS}
        errors = {}
        if request.method == "POST":
            data = _citizen_form_data(request.form)
            errors = _validate_citizen(conn, data, citizen_id=citizen_id)
            if not errors:
                conn.execute(
                    """UPDATE Citizens
                       SET last_name = ?, first_name = ?, middle_name = ?, birth_date = ?,
                           passport_series = ?, passport_number = ?, address = ?, phone = ?,
                           email = ?, updated_at = ?
                       WHERE id = ?""",
                    _citizen_values(data) + (database.now(), citizen_id),
                )
                conn.commit()
                flash("Данные гражданина сохранены.", "success")
                return redirect(url_for("citizen_view", citizen_id=citizen_id))
        return render_template("citizens/form.html", data=data, errors=errors, citizen=citizen)
