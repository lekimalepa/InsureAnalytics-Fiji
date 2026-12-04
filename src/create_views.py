from contextlib import closing
from pathlib import Path
import sqlite3

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_FILE = PROJECT_ROOT / "database" / "insureanalytics.db"
VIEW_FILE = PROJECT_ROOT / "database" / "views.sql"


def main():
    if not DB_FILE.is_file():
        raise FileNotFoundError(f"Database file not found: {DB_FILE}")
    if not VIEW_FILE.is_file():
        raise FileNotFoundError(f"View definition file not found: {VIEW_FILE}")

    sql_script = VIEW_FILE.read_text(encoding="utf-8")
    with closing(sqlite3.connect(DB_FILE)) as conn:
        conn.executescript(f"BEGIN;\n{sql_script}\nCOMMIT;")

    print("Views created successfully.")


if __name__ == "__main__":
    main()
