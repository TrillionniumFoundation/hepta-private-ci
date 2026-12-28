"""Read the ordered GitHub Actions calendar, then outcomes only in a separate invocation."""
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlencode

from lineage_source import check,wire,digest

REPO="TrillionniumFoundation/hepta-private-ci"
STOP="2026-12-27T22:39:28Z"
MAX_PAGES=10
IDS={336746106,336746120}
CLOCK=("id","workflow_id","head_sha","run_number","created_at","updated_at","run_attempt","status","event","name","head_branch")


def moment(s):
    return datetime.fromisoformat(s)


def read_page(folder,i,labels):
    mode="outcome" if labels else "clock"
    fields=CLOCK+(("conclusion",) if labels else ())
    file=folder/f"{mode}-{i}.json"
    query=urlencode(dict(event="push",branch="main",created="<="+STOP,per_page=100,page=i))
    key="repos/"+REPO+"/actions/runs?"+query
    if not file.exists():
        program="[.workflow_runs[]|{"+",".join(fields)+"}]"
        raw=subprocess.check_output(["gh","api",key,"--jq",program],timeout=90)
        rows=json.loads(raw)
        check(isinstance(rows,list) and len(rows)<=100)
        with file.open("xb") as out:
            out.write(wire(dict(query=key,rows=rows)))
    data=json.loads(file.read_bytes())
    check(data["query"]==key)
    for row in data["rows"]:
        check(set(row)==set(fields) and row["event"]=="push" and row["head_branch"]=="main")
        check(row["created_at"]<=row["updated_at"] and row["created_at"]<=STOP)
    return data["rows"]


def run(folder,labels):
    folder.mkdir(exist_ok=True)
    rows=[]
    for i in range(1,MAX_PAGES+1):
        batch=read_page(folder,i,labels)
        rows.extend(batch)
        if len(batch)<100:
            break
    check(len(rows)==len({r["id"] for r in rows}))
    return sorted(rows,key=lambda r:(r["created_at"],r["id"]))


def summary(rows):
    stats={}
    for workflow in sorted({r["workflow_id"] for r in rows}):
        group=[r for r in rows if r["workflow_id"]==workflow]
        counts=[]
        for r in group:
            prior=[q for q in group if q["created_at"]<r["created_at"] and q["updated_at"]<r["created_at"]
                   and q["status"]=="completed" and q["head_sha"]!=r["head_sha"]]
            counts.append(len({q["head_sha"] for q in prior}))
        stats[workflow]=dict(name=group[-1]["name"],n=len(group),heads=len(set(r["head_sha"] for r in group)),
            eligible=sum(x>=195 for x in counts),three=sum(x>=3 for x in counts),
            status=Counter(v["status"] for v in group),attempts=Counter(v["run_attempt"] for v in group))
    return dict(h=digest(rows),n=len(rows),start=rows[0]["created_at"],end=rows[-1]["created_at"],stats=stats)


if __name__=="__main__":
    check(sys.argv[2] in ("clock","outcome"))
    want=sys.argv[2]=="outcome"
    data=run(Path(sys.argv[1]),want)
    sys.stdout.buffer.write(wire(data if want else summary(data)))
