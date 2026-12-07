import os
from dotenv import load_dotenv

try:
    import pymysql
    from pymysql.cursors import DictCursor
    from pymysql.err import IntegrityError as PyMySQLIntegrityError
except ImportError:  # pragma: no cover
    pymysql = None
    DictCursor = None
    PyMySQLIntegrityError = None

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
    from psycopg2 import IntegrityError as Psycopg2IntegrityError
except ImportError:  # pragma: no cover
    psycopg2 = None
    RealDictCursor = None
    Psycopg2IntegrityError = None

load_dotenv()

DB_INTEGRITY_ERRORS = tuple(
    err for err in (PyMySQLIntegrityError, Psycopg2IntegrityError) if err is not None
) or (Exception,)


def _normalize_postgres_url(url: str) -> str:
    dsn = url.strip()
    if dsn.startswith('postgres://'):
        dsn = 'postgresql://' + dsn[len('postgres://'):]
    if 'sslmode=' not in dsn and '127.0.0.1' not in dsn and 'localhost' not in dsn:
        pemisah = '&' if '?' in dsn else '?'
        dsn = f'{dsn}{pemisah}sslmode=require'
    return dsn


class Database:
    """Abstraksi koneksi database: mendukung Neon/Supabase PostgreSQL (DATABASE_URL) dan MySQL."""

    def __init__(self, database_url: str | None = None):
        self._explicit_url = database_url

    @property
    def database_url(self) -> str:
        if self._explicit_url is not None:
            return self._explicit_url.strip()
        return (
            os.getenv('DATABASE_URL')
            or os.getenv('POSTGRES_URL')
            or os.getenv('POSTGRES_URL_NON_POOLING')
            or ''
        ).strip()

    @property
    def is_postgres(self) -> bool:
        url = self.database_url.lower()
        return url.startswith('postgres://') or url.startswith('postgresql://')

    def connect(self):
        if self.is_postgres:
            if psycopg2 is None:
                raise RuntimeError('psycopg2-binary belum terpasang untuk koneksi PostgreSQL')
            conn = psycopg2.connect(
                _normalize_postgres_url(self.database_url),
                cursor_factory=RealDictCursor,
                connect_timeout=10,
            )
            conn.autocommit = False
            return conn

        if pymysql is None:
            raise RuntimeError('PyMySQL belum terpasang untuk koneksi MySQL')
        return pymysql.connect(
            host=os.getenv('MYSQL_HOST', '127.0.0.1'),
            port=int(os.getenv('MYSQL_PORT', '3306')),
            user=os.getenv('MYSQL_USER', 'root'),
            password=os.getenv('MYSQL_PASSWORD', ''),
            database=os.getenv('MYSQL_DB', 'pos_oop'),
            charset='utf8mb4',
            cursorclass=DictCursor,
            autocommit=False,
        )
