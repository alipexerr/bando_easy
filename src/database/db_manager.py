import sqlite3
import datetime


class DBManager:
    def __init__(self, db_path = "src/database/database.db"):
        self.db_path = db_path
        self.create_table()

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def create_table(self):
        query = '''
        CREATE TABLE IF NOT EXISTS tenders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT UNIQUE,
        link TEXT UNIQUE,
        expiary_date TEXT,
        SCRAPED_AT TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        '''
        with self._connect() as conn:
            conn.execute(query)
        
    def insert_tender(self, titles):
        query = 'INSERT OR IGNORE INTO tenders (title, link, expiary_date, SCRAPED_AT) VALUES (?, ?, ?, ?)'

        with self._connect() as conn:
            cursor = conn.cursor()
            data_to_insert = [(t['title'].strip(), t['link'], t['expiary_date'], datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")) for t in titles]
            cursor.executemany(query, data_to_insert)
            conn.commit()  
        
    def get_all_tenders(self):
        with self._connect() as conn:
            return conn.execute('SELECT * FROM tenders ORDER BY id').fetchall()