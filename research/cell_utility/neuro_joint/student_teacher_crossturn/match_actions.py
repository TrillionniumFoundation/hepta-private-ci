"""Replay each accepted structural item once for the two matched training panels."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from prefix import DOMAINS,encoded
from . import actions as a

h,cell = a.h,a.cell
FILES = ("matched.json","match_actions.py","match_score.py","actions.json")


def dense(v):
    return json.dumps(v,sort_keys=True,separators=(",",":"),default=str).encode()


def fixed():
    models = json.loads((h.HERE/"matched.json").read_bytes())
    for p,fingerprint in models["sources"].items():
        h.check(fingerprint==sha256((h.HERE/p).read_bytes()).hexdigest())
    metadata = {p:sha256((h.HERE/p).read_bytes()).hexdigest() for p in FILES}
    original = json.loads((h.HERE/"models.json").read_bytes())
    previous = json.loads((h.HERE/"actions.json").read_bytes())
    h.check(a.locked(original)==previous["files"])
    active = {label:variant for label,variant in models["variants"].items() if variant}
    for model in active.values():
        h.check(model["tables"]["airline"]==original["tables"]["airline"])
    return active,metadata,original,previous


def run(repo):
    tick = h.now()
    panels,programs,old,prior = fixed()
    all_records = {}
    reports = {tag:{"summary":{}} for tag in panels}
    for d in DOMAINS:
        heads = {tag:cell.forecast(model,d) for tag,model in panels.items()}
        heads["original"] = cell.forecast(old,d)
        lookup = [{tag:head[x] for tag,head in heads.items()} for x in range(30)]
        if d=="retail":
            for row in lookup:
                for tag in panels:
                    for name in set(cell.MODES)-{"target","blend"}:
                        h.check(row[tag][name]==row["original"][name])
        cache = {tag:[dense(a) for a in table] for tag,table in heads.items()}
        groups,meters = h.replay(repo,d,False,lookup.__getitem__)
        hashes = {tag:sha256() for tag in heads}
        records = []
        for uid,(key,owner,teachers) in enumerate(groups):
            for i,episode in enumerate(teachers):
                h.check(episode is not None)
                for j,(x,stored) in enumerate(episode.prefix):
                    h.check(stored is lookup[x])
                    mark = encoded([uid,i,j,x])
                    for tag,q in hashes.items():
                        q.update(mark)
                        q.update(cache[tag][x])
                records.append((owner,i,key,episode))
        original = prior["summary"][d]
        h.check(meters==original["counts"] and hashes["original"].hexdigest()==original["forecasts"])
        for tag in panels:
            reports[tag]["summary"][d] = dict(forecasts=hashes[tag].hexdigest(),counts=meters,
                response=sha256(b"\n".join(cache[tag])).hexdigest())
        all_records[d] = records
    return dict(programs=programs,panels=reports),all_records,dict(total=h.elapsed(tick))


if __name__=="__main__":
    h.check(len(sys.argv)==3)
    result,_,times = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,indent=2))
