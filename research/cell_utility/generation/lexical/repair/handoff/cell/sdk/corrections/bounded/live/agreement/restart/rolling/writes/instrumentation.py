"""Count only current-process writes inside an SQLite transaction. No file contents."""
from collections import Counter
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest.mock import patch

from .. import engine
from ...durable import open_db

TOTALS = Counter()


def process():
    data = dict(line.split(": ") for line in Path("/proc/self/io").read_text().splitlines())
    return {name: int(data[name]) for name in ("wchar", "syscw", "write_bytes", "cancelled_write_bytes")}


def tally():
    return dict(**process(), db_wchar=TOTALS["wchar"], db_syscw=TOTALS["syscw"], transactions=TOTALS["tx"])


class Measured:
    def __init__(self, connection):
        self.conn = connection

    def __getattr__(self, name):
        return getattr(self.conn, name)

    def __enter__(self):
        self.before = process()
        self.conn.__enter__()
        return self

    def __exit__(self, *args):
        try:
            return self.conn.__exit__(*args)
        finally:
            after = process()
            TOTALS.update(wchar=after["wchar"]-self.before["wchar"],
                          syscw=after["syscw"]-self.before["syscw"], tx=1)


def local_db(root, side):
    return Measured(open_db(root, side))


def run_with_counter(fn, args):
    TOTALS.clear()
    with patch.object(engine, "open_db", local_db), patch.object(engine, "io", tally):
        fn(*args)


def measured_sender(*args):
    run_with_counter(engine.sender, args)


def measured_reader(*args):
    run_with_counter(engine.receiver, args)


def pair(root, interval):
    # spawn imports the worker module afresh. No changes to the frozen algorithms.
    with patch.object(engine, "sender", measured_sender), patch.object(engine, "receiver", measured_reader):
        return engine.CheckpointPair(root, interval)


def calibration():
    with TemporaryDirectory(prefix="public-meter-") as folder:
        path = Path(folder)/"write.sqlite"
        db = Measured(sqlite3.connect(path))
        db.execute("PRAGMA journal_mode=DELETE")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("CREATE TABLE test(payload BLOB)")
        TOTALS.clear()
        with db:
            assert db.execute("SELECT count(*) FROM test").fetchone()[0] == 0
        no_change = dict(TOTALS)
        assert not no_change["wchar"] and not no_change["syscw"]
        TOTALS.clear()
        before, start = process(), path.stat().st_size
        with db:
            db.execute("INSERT INTO test VALUES (?)", (bytes(32768),))
        after = process()
        final = path.stat().st_size
        db.close()
        assert after["wchar"]-before["wchar"] == TOTALS["wchar"] >= 32768
        assert after["syscw"]-before["syscw"] == TOTALS["syscw"] > 0
        assert final > start
        return dict(read_only=no_change, transaction=dict(TOTALS), before=start, after=final,
                    write_bytes=after["write_bytes"]-before["write_bytes"])
