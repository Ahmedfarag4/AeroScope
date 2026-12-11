from contextlib import closing
from dataclasses import dataclass
import logging
import re
from time import monotonic

import pyodbc

from .analytics import AIRPORTS, FLIGHTS, MEMORY_CAP, ROW_MODE_HINT, Query
from .config import connection_string, event, number

DISCOVERY = """
SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME, DATA_TYPE
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = 'bi' AND TABLE_NAME IN ('vw_PowerBI_Flights', 'vw_AeroScope_Airports')
ORDER BY TABLE_NAME, ORDINAL_POSITION
"""


def sql_for_server(sql, major_version):
    if major_version < 15 and sql.endswith(ROW_MODE_HINT):
        return sql.removesuffix(ROW_MODE_HINT) + MEMORY_CAP
    return sql


class DatabaseError(RuntimeError):
    pass


@dataclass(frozen=True)
class Result:
    columns: tuple
    rows: tuple
    truncated: bool
    executed_sql: str | None = None


class Database:
    def __init__(self):
        self.connection_string = connection_string()
        self.timeout = number("AEROSCOPE_DB_QUERY_SECONDS", 25, 1, 120)
        self.login_timeout = number("AEROSCOPE_DB_LOGIN_SECONDS", 5, 1, 60)

    def _read(self, sql, params=(), max_rows=200):
        start = monotonic()
        try:
            with closing(pyodbc.connect(self.connection_string, timeout=self.login_timeout,
                                        autocommit=True)) as connection:
                connection.timeout = self.timeout
                with closing(connection.cursor()) as cursor:
                    cursor.execute("""
                        SELECT IS_ROLEMEMBER('aeroscope_reader'), IS_SRVROLEMEMBER('sysadmin'),
                               IS_ROLEMEMBER('db_owner'), IS_ROLEMEMBER('db_datareader'),
                               IS_ROLEMEMBER('db_datawriter'), IS_ROLEMEMBER('db_ddladmin'),
                               HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'CONTROL'),
                               HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'CREATE TABLE'),
                               CONVERT(int, SERVERPROPERTY('ProductMajorVersion'))
                    """)
                    *membership, major_version = cursor.fetchone()
                    if membership[0] != 1 or any(value == 1 for value in membership[1:]):
                        raise DatabaseError("Use a dedicated member of the aeroscope_reader role.")
                    sql = sql_for_server(sql, major_version)
                    cursor.execute(sql, params)
                    columns = tuple(col[0] for col in cursor.description)
                    rows = tuple(tuple(row) for row in cursor.fetchmany(max_rows))
        except pyodbc.Error as error:
            state = str(error.args[0]) if error.args else ""
            safe_state = state if len(state) == 5 and state.isalnum() else "unknown"
            event(logging.WARNING, "database_failure", sqlstate=safe_state)
            raise DatabaseError("The SQL Server request failed. Check connectivity, setup, or query timeout.") from None
        event(logging.INFO, "database_read", rows=len(rows), duration_ms=round((monotonic() - start) * 1000))
        return columns, rows, sql

    def discover(self):
        _, rows, _ = self._read(DISCOVERY)
        views = {}
        for schema, name, column, data_type in rows:
            views.setdefault(f"{schema}.{name}", {})[column] = data_type
        if not {FLIGHTS, AIRPORTS}.issubset(views):
            raise DatabaseError("The analytical views are missing or inaccessible.")
        return views

    def execute(self, query: Query):
        columns, rows, sql = self._read(query.sql, query.params, query.limit + 1)
        return Result(columns, rows[:query.limit], len(rows) > query.limit, sql)

    def airport_coordinates(self, codes):
        codes = tuple(dict.fromkeys(code for code in codes if isinstance(code, str)
                                   and re.fullmatch(r"[A-Z0-9]{3,6}", code)))
        if not codes or len(codes) > 100:
            return {}
        placeholders = ", ".join("?" for _ in codes)
        _, rows, _ = self._read(
            f"SELECT IATA_CODE, LATITUDE, LONGITUDE FROM {AIRPORTS} "
            f"WHERE IATA_CODE IN ({placeholders}) AND LATITUDE BETWEEN -90 AND 90 "
            "AND LONGITUDE BETWEEN -180 AND 180 AND (LATITUDE <> 0 OR LONGITUDE <> 0)",
            codes, len(codes),
        )
        return {code: (float(lat), float(lon)) for code, lat, lon in rows}
