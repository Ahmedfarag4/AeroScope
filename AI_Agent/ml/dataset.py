"""Prepare the approved AeroScope view for offline training in bounded reads."""
from datetime import date, timedelta
import json
from pathlib import Path
from time import perf_counter

import pyarrow as pa
import pyarrow.parquet as pq

from ..analytics import FLIGHTS, Query
from ..config import load_settings
from ..database import Database


WORK = Path(__file__).resolve().parents[2] / ".aeroscope-ml"
DATA = WORK / "data"
SCHEDULE = ("flight_date", "airline", "origin", "destination", "time_band", "distance")
OUTCOMES = ("cancelled", "diverted", "arrival_eligible", "arrival_delay")
FIELDS = dict(zip(SCHEDULE + OUTCOMES, (
    "FLIGHT_DATE", "AIRLINE", "ORIGIN_AIRPORT", "DESTINATION_AIRPORT", "TIME_OF_DAY", "DISTANCE",
    "CANCELLED", "DIVERTED", "ARRIVAL_KPI_ELIGIBLE", "ARRIVAL_DELAY",
), strict=True))
SCHEMA = pa.schema(list(zip(FIELDS, (
    pa.date32(), pa.string(), pa.string(), pa.string(), pa.string(), pa.int32(),
    pa.bool_(), pa.bool_(), pa.bool_(), pa.int32(),
), strict=True)))
VIEW_ROWS = 5_819_079
BATCH_LIMIT = 180_000


def extract():
    load_settings()
    database = Database()
    identity = database.execute(Query(
        """SELECT DB_NAME(), IS_ROLEMEMBER('aeroscope_reader'),
                  (SELECT authentication_type_desc FROM sys.database_principals WHERE principal_id=USER_ID())""",
        (), 1,
    )).rows[0]
    if identity != ("Depi_Flights", 1, "DATABASE"):
        raise RuntimeError("Expected the dedicated contained reader for Depi_Flights.")
    DATA.mkdir(parents=True, exist_ok=True)
    snapshot = DATA / "snapshot.json"
    if snapshot.exists():
        raise FileExistsError(f"Training snapshot already exists at {snapshot}.")
    projection = ", ".join(f"{source} AS [{name}]" for name, source in FIELDS.items())
    sql = (f"SELECT TOP ({BATCH_LIMIT + 1}) {projection} FROM {FLIGHTS} "
           "WHERE FLIGHT_DATE >= ? AND FLIGHT_DATE < ?")
    started = perf_counter()
    counts = []
    for month in range(1, 13):
        first = date(2015, month, 1)
        end = date(2015, month + 1, 1) if month < 12 else date(2016, 1, 1)
        path = DATA / f"2015-{month:02}.parquet"
        total = 0
        if path.is_file():
            total = pq.ParquetFile(path).metadata.num_rows
        else:
            temp = path.with_suffix(".tmp")
            with pq.ParquetWriter(temp, SCHEMA, compression="zstd") as writer:
                while first < end:
                    following = min(first + timedelta(days=7), end)
                    result = database.execute(Query(sql, (first, following), BATCH_LIMIT))
                    if result.truncated or not result.rows or result.columns != tuple(FIELDS):
                        raise RuntimeError(f"Incomplete or unexpected training batch starting {first}.")
                    if not all(first <= row[0] < following for row in result.rows):
                        raise RuntimeError("The view returned rows outside the bound dates.")
                    writer.write_table(pa.Table.from_arrays(
                        [pa.array(values, type=field.type) for values, field in zip(zip(*result.rows), SCHEMA, strict=True)],
                        schema=SCHEMA,
                    ))
                    total += len(result.rows)
                    first = following
            temp.replace(path)
        counts.append(total)
        print(f"2015-{month:02}  {total:,} rows", flush=True)
    if sum(counts) != VIEW_ROWS:
        raise RuntimeError(f"Expected {VIEW_ROWS:,} dated rows, received {sum(counts):,}.")
    temporary = snapshot.with_suffix(".tmp")
    temporary.write_text(json.dumps({"version": 1, "fields": list(FIELDS), "rows_by_month": counts,
                                     "seconds": round(perf_counter() - started, 3)}, indent=2), encoding="utf-8")
    temporary.replace(snapshot)


if __name__ == "__main__":
    extract()
