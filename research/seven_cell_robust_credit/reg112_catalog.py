"""Catalogue only public task and model coverage. Scores and run-derived costs stay off the trainer."""
from pathlib import Path
from hashlib import sha1,sha256
from urllib.request import Request,urlopen
from collections import Counter,defaultdict
from lineage_source import check,digest,wire
import json,sys

REF="52cb829c7a2efb2d659285c4b1768d191d97f8d2"
NAME,BLOB,SIZE=["reports/time-horizon-1-1/data/raw/runs.jsonl","0a22eb1fcadcbdafbbabcf84e1121d7b59cc57ee",15008064]


def obtain():
    file=Path(BLOB+".jsonl")
    if file.exists():
        raw=file.read_bytes()
    else:
        url=f"https://raw.githubusercontent.com/METR/eval-analysis-public/{REF}/{NAME}"
        with urlopen(Request(url,headers={"User-Agent":"HeptaResearchData"}),timeout=240) as r:
            raw=r.read(SIZE+1)
    check(len(raw)==SIZE and sha1(f"blob {SIZE}\0".encode()+raw).hexdigest()==BLOB)
    if not file.exists():
        with file.open("xb") as f:f.write(raw)
    return raw


def coverage():
    raw=obtain()
    items=[json.loads(line) for line in raw.splitlines()]
    seen=defaultdict(Counter)
    families=defaultdict(set)
    times=defaultdict(set)
    for r in items:
        task=r["task_id"]
        families[r.get("task_family")].add(task)
        times[task].add(r.get("human_minutes"))
        seen[str(r.get("alias"))][task]+=1
    return dict(pin=sha256(raw).hexdigest(),n=len(items),fields=sorted(set().union(*(set(r) for r in items))),
                models={k:[len(m),sum(m.values()),min(m.values()),max(m.values())] for k,m in seen.items()},
                tasks=len(times),groups=len(families),sizes=sorted(map(len,families.values())),
                bad_time=sum(len(t)!=1 or None in t or min(t)<=0 for t in times.values()))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(coverage()))
