
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path


class ConversationService:
    def __init__(self, database_path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize_database()

    def _connect(self):
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def initialize_database(self):
        with self._connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id TEXT NOT NULL,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    sources TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (conversation_id)
                        REFERENCES conversations(id)
                        ON DELETE CASCADE
                )
            """)

    def save_exchange(self, conversation_id, question, answer, sources):
        now = datetime.now(timezone.utc).isoformat()

        with self._connect() as connection:
            if conversation_id:
                existing = connection.execute(
                    "SELECT id FROM conversations WHERE id = ?",
                    (conversation_id,)
                ).fetchone()

                if not existing:
                    raise ValueError("Conversation not found.")
            else:
                conversation_id = str(uuid.uuid4())
                title = question.strip()[:60]

                connection.execute("""
                    INSERT INTO conversations (id, title, created_at, updated_at)
                    VALUES (?, ?, ?, ?)
                """, (conversation_id, title, now, now))

            connection.execute("""
                INSERT INTO messages
                (conversation_id, question, answer, sources, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (
                conversation_id,
                question,
                answer,
                json.dumps(sources or []),
                now
            ))

            connection.execute("""
                UPDATE conversations
                SET updated_at = ?
                WHERE id = ?
            """, (now, conversation_id))

        return conversation_id

    def list_conversations(self):
        with self._connect() as connection:
            rows = connection.execute("""
                SELECT c.id, c.title, c.created_at, c.updated_at,
                       COUNT(m.id) AS message_count
                FROM conversations c
                LEFT JOIN messages m ON c.id = m.conversation_id
                GROUP BY c.id
                ORDER BY c.updated_at DESC
            """).fetchall()

        return [dict(row) for row in rows]

    def get_conversation(self, conversation_id):
        with self._connect() as connection:
            conversation = connection.execute("""
                SELECT * FROM conversations WHERE id = ?
            """, (conversation_id,)).fetchone()

            if not conversation:
                return None

            messages = connection.execute("""
                SELECT id, question, answer, sources, created_at
                FROM messages
                WHERE conversation_id = ?
                ORDER BY id ASC
            """, (conversation_id,)).fetchall()

        result = dict(conversation)
        result["messages"] = []

        for message in messages:
            item = dict(message)
            item["sources"] = json.loads(item["sources"])
            result["messages"].append(item)

        return result

    def delete_conversation(self, conversation_id):
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM conversations WHERE id = ?",
                (conversation_id,)
            )
            return cursor.rowcount > 0
