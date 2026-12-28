"""Bind conclusions to the frozen GH clock and emit a lock before any scoring."""
import json
from pathlib import Path
import sys

from reg64_source import run,CLOCK
from reg64_predict import labels
from reg64_clock import calendar
from lineage_source import check,digest,wire

HERE=Path(__file__).resolve().parent


def normalize(rows,data):
    check(rows==[{k:r[k] for k in CLOCK} for r in data])
    check(all(set(r)==set(CLOCK)|{"conclusion"} for r in data))
    values=[r["conclusion"] for r in data]
    check(len(labels(rows,values))==1000)
    return values


def gate(rows):
    dummy=[dict(r,conclusion="success") for r in rows]
    check(normalize(rows,dummy)==["success"]*1000)
    for changed in (dummy[::-1],dummy[:-1],dummy+[dummy[-1]],
                    [dict(dummy[0],run_attempt=2)]+dummy[1:],
                    [dict(dummy[0],conclusion=None)]+dummy[1:],
                    [dict(dummy[0],updated_at=rows[-1]["updated_at"])]+dummy[1:]):
        try:
            normalize(rows,changed)
        except ValueError:
            continue
        raise ValueError("mismatch")


if __name__=="__main__":
    rows=calendar()
    gate(rows)
    if sys.argv[1]=="verify":
        print(digest(rows))
    else:
        check(sys.argv[1]=="collect")
        values=normalize(rows,run(Path(sys.argv[2]),True))
        dest=HERE/"reg64_outcomes.json"
        if dest.exists():
            check(dest.read_bytes()==wire(values))
        else:
            with dest.open("xb") as f:
                f.write(wire(values))
        print(digest(values))
