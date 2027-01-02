"""Loads the synthetic dataset into MariaDB.

Run from the repo root:  python datagen/load.py
It drops and recreates the five tables, so loading twice gives the same data.
"""

import json
from pathlib import Path

import pymysql

import generate

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "datagen" / "schema.sql"
GROUND_TRUTH_PATH = ROOT / "ground_truth" / "phase1.json"


def read_env(path):
    """Reads simple KEY=VALUE lines. Comments and blank lines are skipped."""
    values = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            key, _, value = line.partition("=")
            values[key] = value
    return values


def schema_statements():
    lines = SCHEMA_PATH.read_text().splitlines()
    sql = "\n".join(l for l in lines if not l.lstrip().startswith("--"))
    return [s.strip() for s in sql.split(";") if s.strip()]


def insert(cursor, table, rows):
    # Table and column names come from our own code, never from user input.
    columns = list(rows[0])
    sql = "INSERT INTO {} ({}) VALUES ({})".format(
        table, ", ".join(columns), ", ".join(["%s"] * len(columns)))
    cursor.executemany(sql, [
        [json.dumps(v, sort_keys=True) if isinstance(v, dict) else v
         for v in (row[c] for c in columns)]
        for row in rows
    ])


def main():
    env = read_env(ROOT / ".env")
    tables = generate.build(generate.load_config())

    connection = pymysql.connect(
        host="127.0.0.1",
        port=int(env.get("MARIADB_PORT", "3306")),
        user=env["MARIADB_USER"],
        password=env["MARIADB_PASSWORD"],
        database=env["MARIADB_DATABASE"],
        charset="utf8mb4",
    )
    try:
        with connection.cursor() as cursor:
            # MariaDB commits DROP and CREATE at once; the inserts below
            # are one transaction.
            for statement in schema_statements():
                cursor.execute(statement)
            for table, rows in tables.items():
                insert(cursor, table, rows)
        connection.commit()
    finally:
        connection.close()

    GROUND_TRUTH_PATH.parent.mkdir(exist_ok=True)
    GROUND_TRUTH_PATH.write_text(
        json.dumps(generate.ground_truth(), indent=2) + "\n")

    for table, rows in tables.items():
        print(f"{table}: {len(rows)}")


if __name__ == "__main__":
    main()
