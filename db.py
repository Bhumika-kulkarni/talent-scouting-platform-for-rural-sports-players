import pymysql
from pymysql.cursors import DictCursor
from config import Config


def get_db_connection(use_database=True):
    """Create and return a PyMySQL connection using DictCursor."""
    conn_params = {
        "host": Config.MYSQL_HOST,
        "port": Config.MYSQL_PORT,
        "user": Config.MYSQL_USER,
        "password": Config.MYSQL_PASSWORD,
        "charset": "utf8mb4",
        "cursorclass": DictCursor,
        "autocommit": False,
    }
    if Config.MYSQL_SSL:
        conn_params["ssl"] = {}
    if use_database:
        conn_params["database"] = Config.MYSQL_DB
    return pymysql.connect(**conn_params)


def test_db_connection():
    """Verify connectivity to MySQL and the rural_sports_db database."""
    conn = get_db_connection(use_database=True)
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT 1 AS ok")
            result = cursor.fetchone()
            return bool(result and result.get("ok") == 1)
    finally:
        conn.close()
