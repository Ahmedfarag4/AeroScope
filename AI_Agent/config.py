import json
import logging
import os
import re
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
LOG = logging.getLogger("aeroscope")


def event(level, name, **fields):
    LOG.log(level, json.dumps({"event": name, **fields}, ensure_ascii=False))


class ConfigurationError(RuntimeError):
    pass


def load_settings():
    load_dotenv(ROOT / ".env", interpolate=False)


def setting(name, default=None, *, preserve_whitespace=False):
    value = os.environ.get(name, default)
    if not value or not value.strip():
        raise ConfigurationError(f"Set {name} in AI_Agent/.env or the environment.")
    return value if preserve_whitespace else value.strip()


def number(name, default, minimum, maximum):
    try:
        value = int(setting(name, str(default)))
    except ValueError:
        value = minimum - 1
    if not minimum <= value <= maximum:
        raise ConfigurationError(f"{name} must be between {minimum} and {maximum}.")
    return value


def connection_string(prefix="AEROSCOPE_DB", database=None):
    server = setting(f"{prefix}_SERVER", r"lpc:.\SQLEXPRESS")
    driver = setting(f"{prefix}_DRIVER", "ODBC Driver 18 for SQL Server")
    database = database or setting(f"{prefix}_NAME", "Depi_Flights")
    encrypt = setting(f"{prefix}_ENCRYPT", "yes")
    trust = setting(f"{prefix}_TRUST_CERT", "no")
    if encrypt not in ("yes", "no") or trust not in ("yes", "no"):
        raise ConfigurationError("Connection encryption settings expect yes or no.")
    if encrypt == "no" and not re.fullmatch(r"lpc:\.(?:\\[\w]+)?", server, re.I):
        raise ConfigurationError("Disabling encryption is supported only for local shared memory.")
    options = {"DRIVER": driver, "SERVER": server, "DATABASE": database, "Encrypt": encrypt,
               "TrustServerCertificate": trust}
    auth = setting(f"{prefix}_AUTH", "sql" if prefix == "AEROSCOPE_DB" else "windows")
    if auth == "windows":
        options["Trusted_Connection"] = "yes"
    elif auth == "sql":
        options["UID"] = setting(f"{prefix}_USER")
        options["PWD"] = setting(f"{prefix}_PASSWORD", preserve_whitespace=True)
    else:
        raise ConfigurationError("Database authentication expects sql or windows.")
    return ";".join(key + "={" + value.replace("}", "}}") + "}" for key, value in options.items())
