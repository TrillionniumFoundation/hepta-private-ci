"""Local independent worker. One command and one database directory per simulation."""
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import time


def handle(folder, code):
    with closing(sqlite3.connect(folder/"flow.db")) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA synchronous=FULL")
        db.execute("ATTACH DATABASE ? AS mock", (str(folder/"service.db"),))
        job = db.execute("SELECT attempt FROM flow").fetchone()[0]
        if code in ("P", "C", "V"):
            if not job or not db.execute("SELECT use AND ack FROM flow").fetchone()[0]:
                return "N"
            proof = folder/f"run{job}"/"service.sqlite"
            if not proof.is_file():
                return "N"
            db.execute("ATTACH DATABASE ? AS native", (str(proof),))
        with db:
            db.execute("BEGIN IMMEDIATE")
            state = db.execute("SELECT * FROM flow").fetchone()
            if state["attempt"] != job:
                return "N"
            if code in ("A", "F"):
                if not (job == state["launch"] and state["execute"] and not state["ack"]):
                    return "N"
                # The committed effect is the single row. An identical request cannot add two.
                db.execute("INSERT OR IGNORE INTO mock.operation VALUES(1)")
                return "Y"
            if code in ("Q", "U"):
                if not state["lookup"]:
                    return "N"
                if code == "U":
                    return "?"
                return "Y" if db.execute("SELECT 1 FROM mock.operation").fetchone() else "0"
            if code not in ("P", "C", "V"):
                return "N"
            if not state["use"] or not state["ack"]:
                return "N"
            if not db.execute("SELECT 1 FROM mock.operation").fetchone():
                return "N"
            now = int(time.time())
            proof = db.execute(
                "SELECT count(*) FROM native.terminal t "
                "JOIN native.cell_counts c ON 1=1 "
                "JOIN native.entry e ON c.lease=e.owner AND e.role='service' "
                "JOIN native.cell_approval p ON p.id=e.consent AND p.lease=c.lease "
                "JOIN native.leases l ON l.id=c.lease AND l.purpose='host-local-learn-v1' "
                "JOIN native.adapter_consent a ON a.id=l.id AND a.purpose=l.purpose "
                "AND a.source=l.source AND a.until=l.until "
                "WHERE t.slot=1 AND l.until>? AND ? >= (SELECT last FROM native.host_time)",
                (now, now)).fetchone()[0]
            still_current = db.execute("SELECT 1 FROM native.leases WHERE until<=?",
                                       (int(time.time()),)).fetchone() is None
            if proof != 1 or not still_current:
                db.execute("UPDATE recognition SET active=0")
                return "N"
            if code == "P":
                return "Y"
            if code == "C":
                db.execute("INSERT OR IGNORE INTO recognition VALUES(1,1)")
            active = db.execute("SELECT active FROM recognition WHERE slot=1").fetchone()
            return "Y" if active and active[0] == 1 else "N"


if __name__ == "__main__":
    op = sys.stdin.buffer.readline(3).decode("ascii").strip()
    result = handle(Path(sys.argv[1]), op)
    if op == "F" and result == "Y":
        # Commit, then omit the reply. The caller also exits before admitting any status.
        sys.exit(71)
    print(result, flush=True)
