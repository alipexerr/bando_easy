import datetime
import sqlite3


class DBManager:
    TABLE_NAME = "tenders"
    COLUMN_DEFINITIONS = {
        "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
        "title": "TEXT",
        "link": "TEXT UNIQUE",
        "platform_name": "TEXT",
        "procedure_type": "TEXT",
        "contract_type": "TEXT",
        "appalto_category": "TEXT",
        "merceological_area": "TEXT",
        "execution_location": "TEXT",
        "contracting_authority": "TEXT",
        "cpv": "TEXT",
        "publication_date": "TEXT",
        "last_update_date": "TEXT",
        "expiry_date": "TEXT",
        "sector_type": "TEXT",
        "evaluation_date": "TEXT",
        "award_criteria": "TEXT",
        "all_cigs": "TEXT",
        "contract_duration": "TEXT",
        "number_of_lots": "INTEGER",
        "contact_email": "TEXT",
        "rup": "TEXT",
        "amount_details": "TEXT",
        "total_amount": "REAL",
        "lotti_details": "TEXT",
        "n_bando": "TEXT",
        "codice_sigef": "TEXT",
        "scraped_at": "TEXT",
    }

    UPSERT_COLUMNS = [
        "title",
        "link",
        "platform_name",
        "procedure_type",
        "contract_type",
        "appalto_category",
        "merceological_area",
        "execution_location",
        "contracting_authority",
        "cpv",
        "publication_date",
        "last_update_date",
        "expiry_date",
        "sector_type",
        "evaluation_date",
        "award_criteria",
        "all_cigs",
        "contract_duration",
        "number_of_lots",
        "contact_email",
        "rup",
        "amount_details",
        "total_amount",
        "lotti_details",
        "n_bando",
        "codice_sigef",
        "scraped_at",
    ]

    def __init__(self, db_path="src/database/database.db"):
        self.db_path = db_path
        self._create_table()

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def _create_table(self):
        columns_sql = ",\n                    ".join(
            f"{name} {definition}" for name, definition in self.COLUMN_DEFINITIONS.items()
        )

        with self._connect() as conn:
            conn.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {self.TABLE_NAME} (
                    {columns_sql}
                )
                """
            )
            existing_columns = {
                row[1] for row in conn.execute(f"PRAGMA table_info({self.TABLE_NAME})").fetchall()
            }
            for name, definition in self.COLUMN_DEFINITIONS.items():
                if name not in existing_columns:
                    conn.execute(
                        f"ALTER TABLE {self.TABLE_NAME} ADD COLUMN {name} {definition}"
                    )

    def insert_tender(self, tenders: list[dict]):
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        rows = [self._build_row(tender, now) for tender in tenders]
        if not rows:
            print("No tenders to save.")
            return

        placeholders = ", ".join("?" for _ in self.UPSERT_COLUMNS)
        column_list = ", ".join(self.UPSERT_COLUMNS)
        update_list = ", ".join(
            f"{column} = excluded.{column}"
            for column in self.UPSERT_COLUMNS
            if column != "link"
        )

        with self._connect() as conn:
            conn.executemany(
                f"""
                INSERT INTO {self.TABLE_NAME} ({column_list})
                VALUES ({placeholders})
                ON CONFLICT(link) DO UPDATE SET
                {update_list}
                """,
                rows,
            )
        print(f"Saved or updated {len(rows)} tenders.")

    def _build_row(self, tender: dict, now: str):
        return (
            tender["title"],
            tender["link"],
            tender.get("platform_name", "N/A"),
            tender.get("procedure_type", "N/A"),
            tender.get("contract_type", "N/A"),
            tender.get("appalto_category", "N/A"),
            tender.get("merceological_area", "N/A"),
            tender.get("execution_location", "N/A"),
            tender.get("contracting_authority", "N/A"),
            tender.get("cpv", "N/A"),
            tender.get("publication_date", "N/A"),
            tender.get("last_update_date", "N/A"),
            tender.get("expiry_date", "N/A"),
            tender.get("sector_type", "N/A"),
            tender.get("evaluation_date", "N/A"),
            tender.get("award_criteria", "N/A"),
            tender.get("all_cigs", "N/A"),
            tender.get("contract_duration", "N/A"),
            tender.get("number_of_lots"),
            tender.get("contact_email", "N/A"),
            tender.get("rup", "N/A"),
            tender.get("amount_details", "N/A"),
            float(tender.get("total_amount", 0.0) or 0.0),
            tender.get("lotti_details", "N/A"),
            tender.get("n_bando", "N/A"),
            tender.get("codice_sigef", "N/A"),
            now,
        )

    def get_all(self):
        with self._connect() as conn:
            return conn.execute(f"SELECT * FROM {self.TABLE_NAME} ORDER BY id").fetchall()

    def delete_missing_tenders(self, platform_name: str, active_links: list[str]):
        with self._connect() as conn:
            if active_links:
                placeholders = ", ".join("?" for _ in active_links)
                conn.execute(
                    f"""
                    DELETE FROM {self.TABLE_NAME}
                    WHERE platform_name = ?
                    AND link NOT IN ({placeholders})
                    """,
                    [platform_name, *active_links],
                )
            else:
                conn.execute(
                    f"DELETE FROM {self.TABLE_NAME} WHERE platform_name = ?",
                    (platform_name,),
                )
