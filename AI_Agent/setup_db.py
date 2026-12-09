"""Create the Phase 1 analytical database from AeroScope's analysis-ready CSV."""
import argparse
from contextlib import closing
import csv
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import pyodbc

from .analytics import AIRPORTS, FLIGHTS
from .config import ROOT, connection_string, load_settings


DATABASE = "Depi_Flights"
FLIGHT_TABLE = "dbo.flights_analysis_ready"
AIRPORT_TABLE = "dbo.airports_reference"
AIRLINE_TABLE = "dbo.airlines_reference"
FLIGHT_COLUMNS = {
    "FLIGHT_DATE": "date", "DAY_OF_WEEK": "tinyint", "AIRLINE": "varchar(2)",
    "AIRLINE_NAME": "nvarchar(100)", "ORIGIN_AIRPORT": "varchar(6)",
    "DESTINATION_AIRPORT": "varchar(6)", "ROUTE": "varchar(13)", "TIME_OF_DAY": "varchar(12)",
    "FLIGHT_STATUS": "varchar(12)", "CANCELLED": "bit", "DIVERTED": "bit",
    "CANCELLATION_REASON": "varchar(7)", "DISTANCE": "int",
    "ARRIVAL_KPI_ELIGIBLE": "bit", "DEPARTURE_KPI_ELIGIBLE": "bit",
    "ARRIVAL_DELAY": "int", "DEPARTURE_DELAY": "int", "AIR_SYSTEM_DELAY": "int",
    "SECURITY_DELAY": "int", "AIRLINE_DELAY": "int", "LATE_AIRCRAFT_DELAY": "int",
    "WEATHER_DELAY": "int", "ORIGIN_AIRPORT_UNRESOLVED": "bit",
    "DESTINATION_AIRPORT_UNRESOLVED": "bit", "AIRPORT_MAPPING_REVIEW": "bit",
}
AIRPORT_COLUMNS = {
    "IATA_CODE": "varchar(6)", "AIRPORT": "nvarchar(200)", "CITY": "nvarchar(100)",
    "STATE": "varchar(4)", "COUNTRY": "varchar(4)", "LATITUDE": "decimal(10,6)",
    "LONGITUDE": "decimal(10,6)",
}
AIRLINE_COLUMNS = {"IATA_CODE": "varchar(2)", "AIRLINE": "nvarchar(100)"}
SOURCE_FILES = {
    FLIGHT_TABLE: ("flights_analysis_ready.csv", FLIGHT_COLUMNS),
    AIRPORT_TABLE: ("airports_reference.csv", AIRPORT_COLUMNS),
    AIRLINE_TABLE: ("airlines_reference.csv", AIRLINE_COLUMNS),
}


def identifier(name):
    if not re.fullmatch(r"[A-Za-z0-9_\\.\$-]{1,128}", name):
        raise ValueError("Invalid SQL identifier")
    return "[" + name + "]"


def literal(value):
    return "N'" + str(value).replace("'", "''") + "'"


def admin_connection(database, autocommit=False):
    dsn = connection_string("AEROSCOPE_ADMIN", database)
    return pyodbc.connect(dsn, timeout=5, autocommit=autocommit)


def normalize(source, target, columns):
    """Project by header, retaining exported values, structural nulls, and all rows."""
    row_count = 0
    with source.open(encoding="utf-8-sig", newline="") as inp, target.open(
            "w", encoding="utf-8", newline="\n") as out:
        reader = csv.reader(inp, strict=True)
        header = next(reader)
        indexes = [header.index(name) for name in columns]
        conversions = [i for i, kind in enumerate(columns.values()) if kind in {"bit", "int"}]
        booleans = {"True": "1", "False": "0"}
        for row_count, row in enumerate(reader, 1):
            projected = [row[idx] for idx in indexes]
            for i in conversions:
                value = projected[i]
                projected[i] = booleans.get(value, value.removesuffix(".0"))
            if len(row) != len(header) or any("\t" in value or "\n" in value or "\r" in value for value in projected):
                raise ValueError(f"Invalid CSV record {row_count} in {source.name}")
            out.write("\t".join(projected) + "\n")
    if not row_count:
        raise ValueError(f"Empty source: {source.name}")
    return row_count


def create_analytics(cursor, files, database):
    if cursor.execute("SELECT OBJECT_ID(N'dbo.flights_analysis_ready')").fetchval() is not None:
        raise RuntimeError("The target already contains a flight table. Choose a fresh database.")
    cursor.execute("IF SCHEMA_ID('bi') IS NULL EXEC('CREATE SCHEMA bi AUTHORIZATION dbo')")
    for table, (file, columns, expected) in files.items():
        fields = ", ".join(f"[{column}] {kind} " + ("NOT NULL" if column == "IATA_CODE" else "NULL")
                           for column, kind in columns.items())
        cursor.execute(f"CREATE TABLE {table} ({fields})")
        cursor.execute(f"""BULK INSERT {table} FROM {literal(file)}
            WITH (FIELDTERMINATOR = '0x09', ROWTERMINATOR = '0x0a', CODEPAGE = '65001',
                  TABLOCK, KEEPNULLS, MAXERRORS = 1)""")
        actual = cursor.execute(f"SELECT COUNT_BIG(*) FROM {table}").fetchval()
        if actual != expected:
            raise RuntimeError(f"Import row count mismatch for {table}: {actual} vs {expected}")
        print(f"Imported {actual:,} rows into {table}", flush=True)
    for table in (AIRPORT_TABLE, AIRLINE_TABLE):
        cursor.execute(f"ALTER TABLE {table} ADD PRIMARY KEY (IATA_CODE)")
    invalid = cursor.execute(f"""
        SELECT COUNT_BIG(*) FROM {FLIGHT_TABLE} f
        LEFT JOIN {AIRPORT_TABLE} o ON o.IATA_CODE = f.ORIGIN_AIRPORT
        LEFT JOIN {AIRPORT_TABLE} d ON d.IATA_CODE = f.DESTINATION_AIRPORT
        LEFT JOIN {AIRLINE_TABLE} a ON a.IATA_CODE = f.AIRLINE
        WHERE FLIGHT_DATE IS NULL OR YEAR(FLIGHT_DATE) <> 2015 OR o.IATA_CODE IS NULL
           OR d.IATA_CODE IS NULL OR a.IATA_CODE IS NULL OR ARRIVAL_KPI_ELIGIBLE IS NULL
           OR DEPARTURE_KPI_ELIGIBLE IS NULL OR CANCELLED IS NULL OR DIVERTED IS NULL
           OR (ARRIVAL_KPI_ELIGIBLE = 1 AND (ARRIVAL_DELAY IS NULL OR CANCELLED = 1 OR DIVERTED = 1))
           OR (DEPARTURE_KPI_ELIGIBLE = 1 AND (DEPARTURE_DELAY IS NULL OR CANCELLED = 1 OR DIVERTED = 1))
    """).fetchval()
    if invalid:
        raise RuntimeError(f"Found {invalid:,} invalid flight records")
    columns = ", ".join("[" + column + "]" for column in FLIGHT_COLUMNS)
    cursor.execute(f"CREATE VIEW {FLIGHTS} AS SELECT {columns} FROM {FLIGHT_TABLE}")
    cursor.execute(f"CREATE VIEW {AIRPORTS} AS SELECT {', '.join(AIRPORT_COLUMNS)} FROM {AIRPORT_TABLE}")
    cursor.execute(f"CREATE CLUSTERED COLUMNSTORE INDEX CCI_AeroScopeFlights ON {FLIGHT_TABLE}")
    cursor.execute("IF DATABASE_PRINCIPAL_ID('aeroscope_reader') IS NULL CREATE ROLE aeroscope_reader")
    for view in (FLIGHTS, AIRPORTS):
        cursor.execute(f"GRANT SELECT ON OBJECT::{view} TO aeroscope_reader")
        cursor.execute(f"DENY INSERT, UPDATE, DELETE ON OBJECT::{view} TO aeroscope_reader")
    for table in SOURCE_FILES:
        cursor.execute(f"DENY SELECT, INSERT, UPDATE, DELETE ON OBJECT::{table} TO aeroscope_reader")
    print(f"Created the analytical views and reader role in {database}.", flush=True)


def install(data_dir, database=DATABASE):
    database_sql = identifier(database)
    with TemporaryDirectory(prefix="phase1-", dir=data_dir) as temp:
        files = {}
        for table, (name, columns) in SOURCE_FILES.items():
            source = data_dir / name
            if not source.is_file():
                raise FileNotFoundError(source)
            target = Path(temp).resolve() / name
            print(f"Preparing {source.name}", flush=True)
            files[table] = (target, columns, normalize(source, target, columns))
        with closing(admin_connection("master", autocommit=True)) as conn:
            if conn.execute("SELECT DB_ID(?)", database).fetchval() is None:
                conn.execute(f"CREATE DATABASE {database_sql}")
        with closing(admin_connection(database)) as conn:
            create_analytics(conn.cursor(), files, database)
            conn.commit()


def grant_reader(database, login):
    principal = identifier(login)
    with closing(admin_connection(database)) as conn:
        cur = conn.cursor()
        if cur.execute("SELECT SUSER_ID(?)", login).fetchval() is None:
            raise RuntimeError("The dedicated server login must already exist.")
        if cur.execute("SELECT DATABASE_PRINCIPAL_ID(?)", login).fetchval() is None:
            cur.execute(f"CREATE USER {principal} FOR LOGIN {principal}")
        if cur.execute("SELECT IS_ROLEMEMBER('aeroscope_reader', ?)", login).fetchval() != 1:
            cur.execute(f"ALTER ROLE aeroscope_reader ADD MEMBER {principal}")
        conn.commit()


def main():
    load_settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", default=DATABASE)
    commands = parser.add_subparsers(dest="action", required=True)
    setup = commands.add_parser("import")
    setup.add_argument("--data-dir", type=Path, default=ROOT.parent / "Data" / "processed")
    reader = commands.add_parser("grant-reader")
    reader.add_argument("login")
    args = parser.parse_args()
    if args.action == "import":
        install(args.data_dir.resolve(), args.database)
    elif args.action == "grant-reader":
        grant_reader(args.database, args.login)


if __name__ == "__main__":
    main()
