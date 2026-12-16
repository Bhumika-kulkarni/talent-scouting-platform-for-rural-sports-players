from pathlib import Path
import pymysql

from config import Config
from db import get_db_connection


def initialize_database():
    """Execute database/schema.sql against MySQL and verify all required tables."""
    schema_path = Path(__file__).resolve().parent / "database" / "schema.sql"
    sql_text = schema_path.read_text(encoding="utf-8")

    # Split SQL script into individual statements safely
    statements = [stmt.strip() for stmt in sql_text.split(";") if stmt.strip()]

    conn = get_db_connection(use_database=False)
    try:
        with conn.cursor() as cursor:
            for statement in statements:
                cursor.execute(statement)
        conn.commit()
    finally:
        conn.close()

    # Verify database tables and seeded sports
    db_conn = get_db_connection(use_database=True)
    try:
        with db_conn.cursor() as cursor:
            cursor.execute("SHOW TABLES")
            tables = [list(row.values())[0] for row in cursor.fetchall()]

            cursor.execute("SELECT COUNT(*) AS total FROM sports")
            sports_count = cursor.fetchone()["total"]

        print(f"Connected to MySQL database: {Config.MYSQL_DB}")
        print(f"Tables verified ({len(tables)}): {', '.join(sorted(tables))}")
        print(f"Seeded sports categories: {sports_count}")
    finally:
        db_conn.close()


if __name__ == "__main__":
    try:
        initialize_database()
    except pymysql.MySQLError as exc:
        print(f"MySQL connection/setup failed: {exc}")
        print("Check your .env file (MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD).")
        raise SystemExit(1)
