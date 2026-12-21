from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


def make_engine(database_url: str) -> Engine:
    connect_args = {}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        path = database_url.removeprefix("sqlite:///")
        if path and path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(database_url, connect_args=connect_args)

    if database_url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(dbapi_conn, _record):  # pragma: no cover - trivial
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.close()

    return engine


class Database:
    def __init__(self, database_url: str):
        self.engine = make_engine(database_url)
        self.SessionLocal = sessionmaker(bind=self.engine, expire_on_commit=False)

    def create_all(self) -> None:
        from . import models  # noqa: F401  (register tables)

        Base.metadata.create_all(self.engine)
        upgrade_demographics(self.engine)
        add_missing_columns(self.engine)

    def session(self) -> Iterator[Session]:
        db = self.SessionLocal()
        try:
            yield db
        finally:
            db.close()


def add_missing_columns(engine: Engine) -> None:
    """Add demographics and lab columns that are newer than the database.
    Existing rows keep their values and get NULL in the new columns."""
    from .models import Demographics, LabPoint, LabRun

    for table in (Demographics.__table__, LabRun.__table__, LabPoint.__table__):
        have = {c["name"] for c in inspect(engine).get_columns(table.name)}
        with engine.begin() as conn:
            for column in table.columns:
                if column.name not in have:
                    kind = column.type.compile(engine.dialect)
                    conn.execute(text(f"ALTER TABLE {table.name} ADD COLUMN {column.name} {kind}"))


def upgrade_demographics(engine: Engine) -> None:
    """Convert databases from before age and experience were stored as ranges.

    Older versions stored exact `age` and `years_experience`. Each row gets
    its ranges, then the exact columns are dropped. Runs once; later runs
    find no `age` column and do nothing.
    """
    from .models import age_range, years_range

    cols = {c["name"] for c in inspect(engine).get_columns("demographics")}
    if "age" not in cols:
        return
    with engine.begin() as conn:
        for name in ("age_range", "years_range"):
            if name not in cols:
                conn.execute(text(f"ALTER TABLE demographics ADD COLUMN {name} VARCHAR(8)"))
        rows = conn.execute(text("SELECT participant_id, age, years_experience FROM demographics")).all()
        for pid, age, years in rows:
            conn.execute(
                text("UPDATE demographics SET age_range = :a, years_range = :y WHERE participant_id = :p"),
                {"a": age_range(int(age)), "y": years_range(float(years or 0)), "p": pid},
            )
        conn.execute(text("ALTER TABLE demographics DROP COLUMN age"))
        conn.execute(text("ALTER TABLE demographics DROP COLUMN years_experience"))
