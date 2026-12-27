"""Recover completed prefix and read-only traces from the first failed trial."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

from deferred_check import wire
from meter_suite import check


def snapshot(work,role):
    check(role in ("AC","B"))
    root = work/"default"/role
    result = dict(role=role,status={})
    for y in range(2013,2025):
        path = root/("fremont"+str(y))
        flags = ("started","observed","meter","failure","payment_ipc")
        result["status"][str(y)] = [name for name in flags if (path/name).is_file()]
    folder = root/"fremont2022"
    if (folder/"meter").is_file():
        result["meter"] = json.loads((folder/"meter").read_bytes())
    evidence = {}
    for phase in role:
        p = folder/phase
        counts = dict(physical=(p/"physical").stat().st_size)
        for database,table in (("ledger","settlement"),("debits","response")):
            with sqlite3.connect((p/database).resolve().as_uri()+"?mode=ro",uri=True) as conn:
                counts[table] = conn.execute("SELECT count(*) FROM "+table).fetchone()[0]
                if phase=="B" and database=="debits":
                    counts["permission"] = conn.execute("SELECT count(*) FROM permission").fetchone()[0]
        evidence[phase] = counts
    result["evidence"] = evidence
    return result


if __name__=="__main__":
    work = Path(sys.argv[1]).resolve()
    role = sys.argv[2]
    check(role in ("AC","B"))
    prefix = subprocess.check_output([sys.executable,"-B","-S","meter_peer.py","export",
                                     work/"default",role,"2013","2022"],cwd=work/"harness")
    sys.stdout.buffer.write(wire(dict(snapshot=snapshot(work,role),completed=json.loads(prefix))))
