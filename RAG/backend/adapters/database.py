import sqlite3
import os
import json
from typing import List, Optional
from core.entities import LawRecord

class SQLiteLawRepository:
    def __init__(self, db_path: str = "data/maharashtra_laws.db"):
        self.db_path = db_path

    def _get_connection(self):
        # Ensure directories exist
        db_dir = os.path.dirname(self.db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        return sqlite3.connect(self.db_path)

    def initialize_db(self, seed_json_path: str = None):
        """Initializes SQLite database table and seeds it if empty."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        # Create Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS laws (
                id INTEGER PRIMARY KEY,
                category TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                applicable_act TEXT,
                penalty TEXT,
                authority TEXT,
                jurisdiction TEXT NOT NULL
            )
        """)
        conn.commit()

        # Check if database is empty
        cursor.execute("SELECT COUNT(*) FROM laws")
        count = cursor.fetchone()[0]
        
        if count == 0 and seed_json_path and os.path.exists(seed_json_path):
            print(f"[SQLite] Seeding database from JSON file: {seed_json_path}")
            with open(seed_json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            records = data.get("records", []) if isinstance(data, dict) else data
            
            for r in records:
                cursor.execute("""
                    INSERT INTO laws (id, category, title, description, applicable_act, penalty, authority, jurisdiction)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    r.get("id"),
                    r.get("category", "General"),
                    r.get("title", ""),
                    r.get("description", ""),
                    r.get("applicable_act", ""),
                    r.get("penalty", ""),
                    r.get("authority", ""),
                    r.get("jurisdiction", "Maharashtra")
                ))
            conn.commit()
        conn.close()

    def get_by_id(self, law_id: int) -> Optional[LawRecord]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, category, title, description, applicable_act, penalty, authority, jurisdiction FROM laws WHERE id = ?", (law_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return LawRecord(
                id=row[0],
                category=row[1],
                title=row[2],
                description=row[3],
                applicable_act=row[4],
                penalty=row[5],
                authority=row[6],
                jurisdiction=row[7]
            )
        return None

    def get_all(self) -> List[LawRecord]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, category, title, description, applicable_act, penalty, authority, jurisdiction FROM laws")
        rows = cursor.fetchall()
        conn.close()
        
        return [
            LawRecord(
                id=row[0],
                category=row[1],
                title=row[2],
                description=row[3],
                applicable_act=row[4],
                penalty=row[5],
                authority=row[6],
                jurisdiction=row[7]
            )
            for row in rows
        ]

    def add(self, category: str, title: str, description: str, applicable_act: str, penalty: str, authority: str, jurisdiction: str) -> LawRecord:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO laws (category, title, description, applicable_act, penalty, authority, jurisdiction)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (category, title, description, applicable_act, penalty, authority, jurisdiction))
        new_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return LawRecord(
            id=new_id,
            category=category,
            title=title,
            description=description,
            applicable_act=applicable_act,
            penalty=penalty,
            authority=authority,
            jurisdiction=jurisdiction
        )

    def update(self, record_id: int, category: str, title: str, description: str, applicable_act: str, penalty: str, authority: str, jurisdiction: str) -> bool:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE laws
            SET category = ?, title = ?, description = ?, applicable_act = ?, penalty = ?, authority = ?, jurisdiction = ?
            WHERE id = ?
        """, (category, title, description, applicable_act, penalty, authority, jurisdiction, record_id))
        rows_affected = cursor.rowcount
        conn.commit()
        conn.close()
        return rows_affected > 0

    def delete(self, record_id: int) -> bool:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM laws WHERE id = ?", (record_id,))
        rows_affected = cursor.rowcount
        conn.commit()
        conn.close()
        return rows_affected > 0

