"""Ingest one GitHub connector page by stdin. Discard commit labels and raw material."""
import hashlib
import json
from pathlib import Path
import re
import sys
import types

HERE = Path(__file__).resolve().parent
LEGACY = HERE.parent/"causal_guard_merge_20261229"
sys.path.insert(0,str(LEGACY))
from collect import require,read,OLD,ENCODER

REPOS = dict(A="nuxt/nuxt",B="pnpm/pnpm")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify(manifest):
    for line in (HERE/manifest).read_text().splitlines():
        pin,file = line.split("  ")
        require(sha((HERE/file).read_bytes())==pin,"changed "+file)


def history(stage):
    require(stage in REPOS,"unknown phase")
    rows = json.loads(read("commits.json",OLD))
    rows += json.loads((LEGACY/"EVENTS.json").read_bytes())["rows"]
    if stage=="B":
        verify("SUPPORT.sha256")
        rows += json.loads((HERE/"A.json").read_bytes())["rows"]
    return {r["sha"] for r in rows},{tuple(map(tuple,r["events"])) for r in rows}


def novel(record,known):
    return tuple(map(tuple,record["events"])) not in known


def accept(stage,page):
    verify("PRE.sha256")
    require(page["repo"]==REPOS[stage] and 0<=len(page["records"])<=100,"source")
    identities,known = history(stage)
    encoder = types.ModuleType("frozen")
    exec(compile(read("encoder.py",ENCODER),"encoder.py","exec"),encoder.__dict__)
    rows = []
    stats = dict(returned=len(page["records"]),repeated_id=0,unencoded=0,too_long=0,kept=0,novel=0)
    for token,subject in page["records"]:
        require(re.fullmatch("[0-9a-f]{40}",token) and isinstance(subject,str),"metadata")
        if token in identities:
            stats["repeated_id"] += 1
            continue
        identities.add(token)
        item = encoder.encode(subject.split("\n",1)[0])
        if item is None:
            stats["unencoded"] += 1
            continue
        if len(item[1])>32:
            stats["too_long"] += 1
            continue
        row = dict(sha=token,events=item[1])
        rows.append(row)
        stats["kept"] += 1
        stats["novel"] += int(novel(row,known))
    return dict(stage=stage,repo=REPOS[stage],stats=stats,rows=rows)


if __name__=="__main__":
    phase = sys.argv[1]
    obj = accept(phase,json.load(sys.stdin))
    with (HERE/(phase+".json")).open("x") as f:
        f.write(json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n")
    print(phase,obj["stats"])
