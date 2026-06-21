import sqlite3
from datetime import datetime, timezone
from pathlib import Path


class LocalStore:
    def __init__(self, sqlite_path: Path):
        self.sqlite_path = sqlite_path
        # Support in-memory DB used in tests. Use a persistent connection
        # when sqlite_path is the special ':memory:' marker so multiple
        # connections within the same process share schema/state.
        self._memory_conn = None
        if str(self.sqlite_path) == ":memory:":
            self._memory_conn = sqlite3.connect(":memory:")
            self._init()
        else:
            self.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
            self._init()

    def _connect(self) -> sqlite3.Connection:
        if self._memory_conn is not None:
            return self._memory_conn
        return sqlite3.connect(self.sqlite_path)

    def _init(self) -> None:
        with self._connect() as con:
            con.execute(
                """
                create table if not exists messages (
                    id integer primary key autoincrement,
                    session_id text not null,
                    role text not null,
                    content text not null,
                    created_at text not null
                )
                """
            )
            con.execute(
                """
                create index if not exists idx_messages_session
                on messages(session_id, id)
                """
            )

    def add_message(self, session_id: str, role: str, content: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as con:
            con.execute(
                "insert into messages(session_id, role, content, created_at) values (?, ?, ?, ?)",
                (session_id, role, content, now),
            )

    def recent_messages(self, session_id: str, limit: int = 10) -> list[dict[str, str]]:
        with self._connect() as con:
            rows = con.execute(
                """
                select role, content
                from messages
                where session_id = ?
                order by id desc
                limit ?
                """,
                (session_id, limit),
            ).fetchall()

        return [{"role": role, "content": content} for role, content in reversed(rows)]
