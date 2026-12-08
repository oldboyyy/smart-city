"""SQLite storage, including local synthetic examples for the dashboard."""
import os
import secrets
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from smartcity.model import ROOT

DB_PATH = Path(os.getenv("SMARTCITY_DB_PATH", str(ROOT / "var" / "appeals.sqlite3")))
SEEDS = [
    ("Әуезов", "road", "high", "active", "Аялдама маңындағы жолда терең шұңқыр пайда болды."),
    ("Алмалы", "lighting", "medium", "new", "Үшінші бағанаға орнатылған көше шамы сөнген."),
    ("Медеу", "water", "high", "active", "Су құбыры жарылып, аулаға су жайылып жатыр."),
    ("Бостандық", "waste", "medium", "resolved", "Жәшіктің қасында бірнеше қап қоқыс қалып қойған."),
    ("Алатау", "heating", "high", "new", "Жылу сөнді, бөлмедегі радиаторлар салқын."),
    ("Жетісу", "road", "medium", "resolved", "Асфальттың қиылысқа жақын бөлігі жарылған."),
    ("Түрксіб", "road", "medium", "active", "Аулаға кіреберісте асфальт үгітіліп жатыр."),
    ("Алмалы", "waste", "medium", "resolved", "Контейнер толып, қалдықтар төгіліп жатыр."),
    ("Бостандық", "lighting", "medium", "active", "Өткелдің үстіндегі шам жыпылықтап тұр."),
    ("Әуезов", "road", "medium", "resolved", "Жолдың шеті шөгіп, асфальт ойылып қалған."),
    ("Жетісу", "water", "high", "new", "Краннан мүлдем су жоқ, жөндеу тобын жіберіңіздер."),
    ("Алатау", "waste", "medium", "resolved", "Орындықтың маңынан шашылған қоқысты жинау керек."),
    ("Алмалы", "lighting", "medium", "resolved", "Тротуардың шетінде бір шам істемейді."),
    ("Медеу", "road", "medium", "resolved", "Автобус бұрылатын жерде жол жабығы көтерілген."),
]


QUEUE_COLUMNS = "id, district, category, priority, status, created_at"
SORTS = {
    "queue": "status = 'resolved', status != 'review', priority IS NOT 'high', id DESC",
    "newest": "id DESC",
    "oldest": "id ASC",
}
PAGE_SIZE = 5


class RetryConflict(Exception):
    """An existing request key was used for different input."""


class VersionConflict(Exception):
    """The record changed after the operator opened it."""


@dataclass(frozen=True)
class QueueFilter:
    district: str = ""
    status: str = ""
    category: str = ""
    priority: str = ""
    query: str = ""
    days: int = 0
    sort: str = "queue"

    def where(self, include_district=True):
        clauses = []
        params = []
        for column in ("district", "status", "category", "priority"):
            if column == "district" and not include_district:
                continue
            value = getattr(self, column)
            if value == "unassigned" and column in {"category", "priority"}:
                clauses.append(f"{column} IS NULL")
            elif value:
                clauses.append(f"{column} = ?")
                params.append(value)
        if self.days:
            clauses.append("created_at >= datetime('now', ?)")
            params.append(f"-{self.days} days")
        if self.query:
            clauses.append("""
                (instr(fold(printf('SC-%03d', id)), ?) > 0
                 OR instr(fold(address), ?) > 0 OR instr(fold(description), ?) > 0)
            """)
            params.extend([self.query.casefold()] * 3)
        return (" WHERE " + " AND ".join(clauses) if clauses else ""), params


def connect():
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.create_function("fold", 1, str.casefold)
    return connection


def initialize():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect()) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS appeals (
                id INTEGER PRIMARY KEY,
                code TEXT NOT NULL UNIQUE,
                district TEXT NOT NULL,
                address TEXT NOT NULL,
                description TEXT NOT NULL,
                category TEXT,
                priority TEXT,
                confidence REAL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                version INTEGER NOT NULL DEFAULT 1,
                request_key TEXT,
                request_digest TEXT
            )
        """)
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(appeals)")}
        for name, definition in [
            ("version", "INTEGER NOT NULL DEFAULT 1"),
            ("request_key", "TEXT"),
            ("request_digest", "TEXT"),
        ]:
            if name not in columns:
                connection.execute(f"ALTER TABLE appeals ADD COLUMN {name} {definition}")
        connection.execute("CREATE UNIQUE INDEX IF NOT EXISTS appeal_retry_idx ON appeals(request_key)")
        connection.execute("CREATE INDEX IF NOT EXISTS appeal_queue_idx ON appeals(district, status, id)")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS appeal_events (
                appeal_id INTEGER NOT NULL REFERENCES appeals(id) ON DELETE CASCADE,
                version INTEGER NOT NULL,
                kind TEXT NOT NULL,
                status TEXT NOT NULL,
                category TEXT,
                priority TEXT,
                occurred_at TEXT,
                PRIMARY KEY (appeal_id, version)
            )
        """)
        if connection.execute("SELECT 1 FROM appeals LIMIT 1").fetchone() is None:
            for district, category, priority, status, text in reversed(SEEDS):
                connection.execute("""
                    INSERT INTO appeals (code,district,address,description,category,priority,status)
                    VALUES (?,?,?,?,?,?,?)
                """, (secrets.token_hex(8), district, "Оқу мысалы, 1-учаске", text, category, priority, status))
        connection.execute("""
            INSERT INTO appeal_events (appeal_id, version, kind, status, category, priority)
            SELECT id, version, 'snapshot', status, category, priority FROM appeals a
            WHERE NOT EXISTS (SELECT 1 FROM appeal_events e WHERE e.appeal_id = a.id)
        """)


def history(connection, identifier, resident=False):
    public = " AND kind != 'assignment'" if resident else ""
    return [dict(row) for row in connection.execute(
        f"""SELECT kind, status, category, priority, occurred_at FROM appeal_events
            WHERE appeal_id = ? {public} ORDER BY version""", (identifier,)
    )]


def with_history(connection, row, resident=False):
    return {**dict(row), "history": history(connection, row["id"], resident)}


def log_event(connection, identifier, version, kind, status, category, priority):
    connection.execute("""
        INSERT INTO appeal_events (appeal_id,version,kind,status,category,priority,occurred_at)
        VALUES (?,?,?,?,?,?,CURRENT_TIMESTAMP)
    """, (identifier, version, kind, status, category, priority))


def create_appeal(district, address, description, category, priority, confidence, status,
                  request_key=None, request_digest=None):
    with closing(connect()) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        if request_key is not None:
            previous = connection.execute("SELECT * FROM appeals WHERE request_key = ?", (request_key,)).fetchone()
            if previous is not None:
                if previous["request_digest"] != request_digest:
                    raise RetryConflict
                return with_history(connection, previous, resident=True), False
        cursor = connection.execute("""
            INSERT INTO appeals (code,district,address,description,category,priority,confidence,status,request_key,request_digest)
            VALUES (?,?,?,?,?,?,?,?,?,?)
        """, (secrets.token_hex(8), district, address, description, category, priority, confidence,
              status, request_key, request_digest))
        identifier = cursor.lastrowid
        log_event(connection, identifier, 1, "created", status, category, priority)
        row = connection.execute("SELECT * FROM appeals WHERE id = ?", (identifier,)).fetchone()
        return with_history(connection, row, resident=True), True


def find_by_code(code):
    with closing(connect()) as connection, connection:
        connection.execute("BEGIN")
        row = connection.execute("SELECT * FROM appeals WHERE code = ?", (code,)).fetchone()
        return with_history(connection, row, resident=True) if row is not None else None


def dashboard_rows():
    """Original operator listing, retained for existing API clients."""
    with closing(connect()) as connection:
        return [dict(row) for row in connection.execute(
            "SELECT id,district,category,priority,status FROM appeals ORDER BY id DESC"
        )]


def select_queue(connection, filters, page=None):
    where, params = filters.where()
    sql = f"SELECT {QUEUE_COLUMNS} FROM appeals{where} ORDER BY {SORTS[filters.sort]}"
    if page:
        sql += " LIMIT ? OFFSET ?"
        params.extend([PAGE_SIZE, (page - 1) * PAGE_SIZE])
    return [dict(row) for row in connection.execute(sql, params)]


def queue_rows(filters):
    with closing(connect()) as connection:
        return select_queue(connection, filters)


def queue_page(filters, page):
    where, params = filters.where()
    map_where, map_params = filters.where(include_district=False)
    with closing(connect()) as connection, connection:
        connection.execute("BEGIN")
        summary = connection.execute(
            f"""SELECT status, category, priority, count(*) AS total FROM appeals{where}
                GROUP BY status, category, priority""", params
        ).fetchall()
        totals = {"status": {}, "category": {}, "priority": {}}
        total = 0
        for item in summary:
            total += item["total"]
            for dimension in totals:
                name = item[dimension] or "unassigned"
                counts = totals[dimension]
                counts[name] = counts.get(name, 0) + item["total"]
        districts = dict(connection.execute(
            f"SELECT district, count(*) FROM appeals{map_where} GROUP BY district", map_params
        ).fetchall())
        pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
        page = min(page, pages)
        return {
            "rows": select_queue(connection, filters, page),
            "totals": totals,
            "districts": districts,
            "total": total,
            "page": page,
            "pages": pages,
            "page_size": PAGE_SIZE,
        }


def operator_details(identifier):
    with closing(connect()) as connection, connection:
        connection.execute("BEGIN")
        row = connection.execute("""
            SELECT id,district,address,description,category,priority,confidence,status,created_at,version
            FROM appeals WHERE id = ?
        """, (identifier,)).fetchone()
        return with_history(connection, row) if row is not None else None


def change_status(identifier, status, category, priority, version):
    with closing(connect()) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute("SELECT * FROM appeals WHERE id = ?", (identifier,)).fetchone()
        if row is None:
            return None
        if row["version"] != version:
            raise VersionConflict
        old = (row["status"], row["category"], row["priority"])
        if old == (status, category, priority):
            return version
        new_version = version + 1
        connection.execute("""
            UPDATE appeals SET status = ?, category = ?, priority = ?, version = ? WHERE id = ?
        """, (status, category, priority, new_version, identifier))
        kind = "assignment" if row["status"] == status else "status"
        log_event(connection, identifier, new_version, kind, status, category, priority)
        return new_version
