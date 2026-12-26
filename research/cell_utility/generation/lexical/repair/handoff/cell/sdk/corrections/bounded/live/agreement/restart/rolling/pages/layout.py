"""The only production-path change is a page size on an empty simulated store."""
from contextlib import contextmanager
from functools import partial
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest.mock import patch

from ...durable import open_db, SIDES
from ..delta import transport, replay
from ..writes.instrumentation import TOTALS, Measured

PAGES = (512, 1024, 4096)
MODES = ("existing", "delta")
CASES = tuple((p, mode) for p in PAGES for mode in MODES)
CONNECT, CREATE, SPACE = sqlite3.connect, transport.create, replay.space


def new_file(size, path):
    empty = not Path(path).exists()
    db = CONNECT(path)
    if empty:
        assert size in PAGES
        db.execute(f"PRAGMA page_size={size}")
    return db


def inspect(db, size):
    values = {key: db.execute("PRAGMA "+key).fetchone()[0]
              for key in ("page_size", "synchronous", "journal_mode", "page_count", "freelist_count")}
    assert (values["page_size"], values["synchronous"], values["journal_mode"]) == (size, 2, "delete")
    values["overflow"], values["longest"] = db.execute(
        "SELECT count(*) FILTER(WHERE pagetype='overflow'),max(mx_payload) FROM dbstat "
        "WHERE name NOT LIKE 'sqlite_%'").fetchone()
    return values


def survey(size, root):
    result = {}
    for side in SIDES:
        db = open_db(root, side)
        try:
            entry = inspect(db, size)
            assert entry["page_count"]*size == (Path(root)/(side+".sqlite")).stat().st_size
            result[side] = entry
        finally:
            db.close()
    return result


def create(size, root, mode):
    with patch.object(sqlite3, "connect", partial(new_file, size)):
        CREATE(root, mode)
    survey(size, root)


def space(size, root, mode):
    row = SPACE(root, mode)
    row["layout"] = survey(size, root)
    return row


@contextmanager
def page(size):
    assert size in PAGES
    # Only setup and endpoint surveys are affected. Spawned workers use the locked implementations.
    with patch.object(transport, "create", partial(create, size)), patch.object(replay, "space", partial(space, size)):
        yield


def calibration(size, length):
    with TemporaryDirectory(prefix="page-calibration-") as root:
        db = Measured(new_file(size, Path(root)/"test.sqlite"))
        db.execute("PRAGMA journal_mode=DELETE")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("CREATE TABLE test(id INTEGER PRIMARY KEY, value BLOB)")
        with db:
            db.execute("INSERT INTO test VALUES (1,?)", (bytes(length),))
        before = inspect(db, size)
        TOTALS.clear()
        for value in range(1, 5):
            data = bytes([value])*length
            with db:
                db.execute("UPDATE test SET value=? WHERE id=1", (data,))
            assert db.execute("SELECT value FROM test").fetchone()[0] == data
        measured = dict(TOTALS)
        after = inspect(db, size)
        db.close()
        assert before == after and measured["tx"] == 4
        return dict(overflow=before["overflow"], pages=before["page_count"], **measured)


def controls():
    return {size: {n: calibration(size, n) for n in (16, 128, 450, 480, 512, 768, 1000, 1024, 1536, 4096, 8192)}
            for size in PAGES}
