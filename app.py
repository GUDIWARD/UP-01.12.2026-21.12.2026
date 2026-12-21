# -*- coding: utf-8 -*-
"""Система учёта выдачи справок населению — точка входа (Flask + SQLite)."""

import os

from flask import Flask, render_template

import db as database
import routes_applications
import routes_catalog
import routes_citizens
import routes_main
from common import close_db, register_template_helpers

app = Flask(__name__)
# Для локального учебного запуска ключ можно не задавать; в ином окружении — через переменную SECRET_KEY
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "uchebnaya-praktika-spravki-secret-key")

register_template_helpers(app)
app.teardown_appcontext(close_db)

routes_main.register(app)
routes_citizens.register(app)
routes_catalog.register(app)
routes_applications.register(app)


@app.errorhandler(404)
def not_found(_error):
    return render_template("404.html"), 404


# Создаём базу и демо-данные при первом запуске
database.init_db()

if __name__ == "__main__":
    # Отладчик включается только явно: FLASK_DEBUG=1
    debug = os.environ.get("FLASK_DEBUG") == "1"
    app.run(host="127.0.0.1", port=5000, debug=debug)
