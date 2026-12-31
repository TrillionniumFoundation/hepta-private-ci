"""Only projected proposals enter this sandbox. Reuse the previous in-memory controls."""
import json
from pathlib import Path
import sqlite3
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from sayroute_sql import Fixture, sha, need, key

HEADS = ["static","nearest","balanced3","balanced6","pos3","veto3","pos6","veto6"]


def run(raw,stamp):
    x = json.loads(raw)
    need(key(x)+b"\n"==raw and sha(raw)==stamp and set(x)=={"anchor","heads","rows"},"proposal")
    anchor = x["anchor"]
    need(x["heads"]==HEADS and len(x["rows"])==108 and type(anchor) is str and len(anchor)==64,"shape")
    lab = Fixture()
    try:
        results = []
        for i,row in enumerate(x["rows"]):
            need(len(row)==8 and all(type(d) is int and 0<=d<=10 for d in row),"digit")
            results.append([lab.trial(anchor,h,i,d) for h,d in zip(HEADS,row,strict=True)])
        need(lab.db.execute("SELECT COUNT(*) FROM used").fetchone()==(lab.restored,),"count")
        need(lab.denied["absent"]==864 and lab.state()==[100]*10,"reset")
        return dict(anchor=anchor,proposal=stamp,rows=results,denied=dict(lab.denied),
                    restored=lab.restored,sqlite=sqlite3.sqlite_version,external_calls=0,devices=0)
    finally:
        lab.db.close()


if __name__=="__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv)==2,"use -IB PROPOSAL_SHA")
    sys.stdout.buffer.write(key(run(sys.stdin.buffer.read(30001),sys.argv[1]))+b"\n")
