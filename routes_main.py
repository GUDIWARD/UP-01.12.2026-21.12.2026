# -*- coding: utf-8 -*-
"""Главная страница (обзор системы)."""

from flask import render_template

from common import APPLICATION_SELECT, STATUS_ORDER, get_db


def register(app):
    @app.route("/")
    def index():
        conn = get_db()
        by_status = {s: 0 for s in STATUS_ORDER}
        for row in conn.execute("SELECT status, COUNT(*) AS cnt FROM Applications GROUP BY status"):
            if row["status"] in by_status:
                by_status[row["status"]] = row["cnt"]
        stats = {
            "citizens": conn.execute("SELECT COUNT(*) FROM Citizens").fetchone()[0],
            "applications": conn.execute("SELECT COUNT(*) FROM Applications").fetchone()[0],
            "ready": by_status["ready"],
            "issued": by_status["issued"],
            "by_status": by_status,
        }
        recent = conn.execute(
            APPLICATION_SELECT + " ORDER BY a.created_at DESC, a.id DESC LIMIT 7"
        ).fetchall()
        ready = conn.execute(
            APPLICATION_SELECT + " WHERE a.status = 'ready' ORDER BY a.ready_at, a.id"
        ).fetchall()
        return render_template("index.html", stats=stats, recent=recent, ready=ready)
