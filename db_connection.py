import os
import psycopg2
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager
from settings import settings

# Database connection parameters
DB_HOST = settings.db_host
DB_PORT = settings.db_port
DB_NAME = settings.db_name
DB_USER = settings.db_user
DB_PASSWORD = settings.db_password.get_secret_value()

def get_db_connection():
    try:
        # Establish a connection to the PostgreSQL database
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD
        )
        return conn
    except Exception as e:
        print(f"Error connecting to the database: {e}")
        return None


@contextmanager
def db_session(dict_cursor=True):
    conn = None

    try:
        conn = get_db_connection()

        if conn is None:
            raise ConnectionError("Unable to connect to the database.")

        with conn:
            if dict_cursor:
                cursor_context = conn.cursor(cursor_factory=RealDictCursor)
            else:
                cursor_context = conn.cursor()

            with cursor_context as cursor:
                yield cursor

    except Exception as e:
        print(f"Database session error: {e}")
        raise

    finally:
        if conn:
            conn.close()
