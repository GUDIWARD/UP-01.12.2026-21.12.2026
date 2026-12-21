PRAGMA foreign_keys = ON;

-- Сотрудники учреждения
CREATE TABLE IF NOT EXISTS Employees (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name   TEXT NOT NULL,
    position    TEXT NOT NULL,
    phone       TEXT,
    created_at  TEXT NOT NULL
);

-- Граждане
CREATE TABLE IF NOT EXISTS Citizens (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    last_name       TEXT NOT NULL,
    first_name      TEXT NOT NULL,
    middle_name     TEXT,
    birth_date      TEXT,
    passport_series TEXT,
    passport_number TEXT,
    address         TEXT NOT NULL,
    phone           TEXT,
    email           TEXT,
    created_at      TEXT NOT NULL,
    updated_at      TEXT
);

-- Паспортные данные не должны повторяться (если они указаны)
CREATE UNIQUE INDEX IF NOT EXISTS ux_citizens_passport
    ON Citizens (passport_series, passport_number)
    WHERE passport_number IS NOT NULL AND passport_number <> '';

-- Виды справок (справочник)
CREATE TABLE IF NOT EXISTS CertificateTypes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL UNIQUE,
    description     TEXT,
    processing_days INTEGER NOT NULL DEFAULT 1 CHECK (processing_days >= 0),
    is_active       INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at      TEXT NOT NULL
);

-- Заявки на получение справок
CREATE TABLE IF NOT EXISTS Applications (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    citizen_id          INTEGER NOT NULL REFERENCES Citizens(id) ON DELETE RESTRICT,
    certificate_type_id INTEGER NOT NULL REFERENCES CertificateTypes(id) ON DELETE RESTRICT,
    employee_id         INTEGER REFERENCES Employees(id) ON DELETE SET NULL,
    status              TEXT NOT NULL DEFAULT 'new'
                        CHECK (status IN ('new', 'processing', 'ready', 'issued')),
    purpose             TEXT,
    notes               TEXT,
    created_at          TEXT NOT NULL,
    updated_at          TEXT,
    ready_at            TEXT,
    issued_at           TEXT,
    issued_by           INTEGER REFERENCES Employees(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS ix_applications_citizen ON Applications (citizen_id);
CREATE INDEX IF NOT EXISTS ix_applications_status ON Applications (status);

-- История изменения статусов заявок (журнал событий)
CREATE TABLE IF NOT EXISTS ApplicationHistory (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL REFERENCES Applications(id) ON DELETE CASCADE,
    old_status     TEXT,
    new_status     TEXT NOT NULL,
    employee_id    INTEGER REFERENCES Employees(id) ON DELETE SET NULL,
    comment        TEXT,
    changed_at     TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_history_application ON ApplicationHistory (application_id);
