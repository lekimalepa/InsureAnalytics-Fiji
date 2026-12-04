from contextlib import closing
from pathlib import Path
import sqlite3

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_FILE = PROJECT_ROOT / "database" / "insureanalytics.db"
QUERY_DIR = PROJECT_ROOT / "database" / "queries"


def main():
    if not DB_FILE.is_file():
        raise FileNotFoundError(f"Database file not found: {DB_FILE}")

    query_files = sorted(QUERY_DIR.glob("*.sql"))
    if not query_files:
        raise FileNotFoundError(f"No SQL query files found in {QUERY_DIR}")

    print("=" * 70)
    print("INSUREANALYTICS KPI SUITE")
    print("=" * 70)

    with closing(sqlite3.connect(DB_FILE)) as conn:
        for query_file in query_files:
            print("\n" + "=" * 70)
            print(query_file.name)
            print("=" * 70)

            sql = query_file.read_text(encoding="utf-8")
            result = pd.read_sql_query(sql, conn)
            print(result)


if __name__ == "__main__":
    main()
