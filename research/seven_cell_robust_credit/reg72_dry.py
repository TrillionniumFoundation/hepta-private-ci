"""Check all synthetic transcripts without treating transport time as model improvement."""
import json
from pathlib import Path
import sys

from lineage_source import check,wire,digest
from reg72_review import review

ROOT=Path(__file__).resolve().parent


def run():
    def read(n):
        return json.loads((ROOT/("reg72_"+n+".json")).read_bytes())
    first=read("two")
    middle=read("eight")
    full=read("sixteen")
    full["scorer"]=read("sixteen_scorer")
    reports=[]
    for j,t in enumerate((first,middle,full)):
        row=review(t)
        check(row["ix"]==6+j)
        r=t["relay"]
        before=r["status"]["actor"]["before"][1]["usage_usec"]
        charged=row["actor"]["usage_usec"]-before
        check(charged>0)
        reports.append(dict(review=row,total_ns=r["total_ns"],trace=digest(t),marks=r["marks"],
                            actor_delta_us=charged,main_time_le_4s=r["elapsed_ns"]<=4*10**9))
    return reports


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
