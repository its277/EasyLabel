import sqlite3
import os
import logging

class DatabaseManager:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.conn = None
        self.cursor = None

    def connect(self):
        try:
            self.conn = sqlite3.connect(self.db_path)
            self.cursor = self.conn.cursor()
            # Enable foreign key enforcement (required for ON DELETE CASCADE)
            self.cursor.execute('PRAGMA foreign_keys = ON')
            self._create_tables()
            logging.info(f"Connected to database at {self.db_path}")
        except sqlite3.Error as e:
            logging.error(f"Database connection error: {e}")
            raise e

    def close(self):
        if self.conn:
            self.conn.close()
            logging.info("Database connection closed.")

    def _create_tables(self):
        try:
            # Images Table
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS Images (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    path TEXT UNIQUE NOT NULL,
                    status TEXT DEFAULT 'Unannotated'
                )
            ''')
            
            # Classes Table
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS Classes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    color TEXT NOT NULL
                )
            ''')

            # Annotations Table (OBB format)
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS Annotations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    image_id INTEGER NOT NULL,
                    class_id INTEGER NOT NULL,
                    center_x REAL NOT NULL,
                    center_y REAL NOT NULL,
                    width REAL NOT NULL,
                    height REAL NOT NULL,
                    angle REAL NOT NULL,
                    FOREIGN KEY(image_id) REFERENCES Images(id) ON DELETE CASCADE,
                    FOREIGN KEY(class_id) REFERENCES Classes(id) ON DELETE CASCADE
                )
            ''')
            self.conn.commit()
            logging.info("Database tables verified/created successfully.")
        except sqlite3.Error as e:
            logging.error(f"Error creating tables: {e}")
            raise e

    # --- Basic CRUD Operations ---

    def add_image(self, path: str, status: str = 'Unannotated') -> int:
        try:
            self.cursor.execute('INSERT INTO Images (path, status) VALUES (?, ?)', (path, status))
            self.conn.commit()
            return self.cursor.lastrowid
        except sqlite3.IntegrityError:
            # Image already exists
            self.cursor.execute('SELECT id FROM Images WHERE path = ?', (path,))
            return self.cursor.fetchone()[0]

    def get_images(self):
        self.cursor.execute('SELECT * FROM Images')
        return self.cursor.fetchall()

    def add_class(self, name: str, color: str) -> int:
        try:
            self.cursor.execute('INSERT INTO Classes (name, color) VALUES (?, ?)', (name, color))
            self.conn.commit()
            return self.cursor.lastrowid
        except sqlite3.IntegrityError:
            # Class already exists
            self.cursor.execute('SELECT id FROM Classes WHERE name = ?', (name,))
            return self.cursor.fetchone()[0]

    def get_classes(self):
        self.cursor.execute('SELECT * FROM Classes')
        return self.cursor.fetchall()

    def add_annotation(self, image_id: int, class_id: int, cx: float, cy: float, w: float, h: float, angle: float):
        self.cursor.execute('''
            INSERT INTO Annotations (image_id, class_id, center_x, center_y, width, height, angle)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (image_id, class_id, cx, cy, w, h, angle))
        self.conn.commit()
        return self.cursor.lastrowid

    def get_annotations(self, image_id: int):
        self.cursor.execute('SELECT * FROM Annotations WHERE image_id = ?', (image_id,))
        return self.cursor.fetchall()

    def delete_annotation(self, annotation_id: int):
        self.cursor.execute('DELETE FROM Annotations WHERE id = ?', (annotation_id,))
        self.conn.commit()

    def update_image_status(self, image_id: int, status: str):
        """Update the annotation status of an image ('Unannotated' or 'Annotated')."""
        self.cursor.execute('UPDATE Images SET status = ? WHERE id = ?', (status, image_id))
        self.conn.commit()

    def has_annotations(self, image_id: int) -> bool:
        """Return True if the image has at least one annotation."""
        self.cursor.execute('SELECT COUNT(*) FROM Annotations WHERE image_id = ?', (image_id,))
        return self.cursor.fetchone()[0] > 0
