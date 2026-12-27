"""Use the primary paired score verbatim, after checking every frozen action."""
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace
import sys

from prefix import DOMAINS,encoded
from . import score,match_actions as a

h = a.h


def view(rows,tag):
    return [(owner,teacher,key,SimpleNamespace(
             actions=[h.Row(rec.bucket,rec.frozen[tag],rec.truth) for rec in job.actions]))
             for owner,teacher,key,job in rows]


def run(repo):
    sealed = (h.HERE/"match_actions.json").read_bytes()
    frozen,samples,times = a.run(repo)
    h.check(json.loads(encoded(frozen))==json.loads(sealed))
    tick = h.now()
    prior = json.loads((h.HERE/"results.json").read_bytes())
    result = {}
    for tag in frozen["panels"]:
        domains = {d:score.attach(score.evaluate(repo,d,view(samples[d],tag))) for d in DOMAINS}
        for name in set(a.cell.MODES)-{"target","blend"}:
            h.check(domains["retail"]["metrics"][name]==prior["domains"]["retail"]["metrics"][name])
        result[tag] = domains
    return dict(panels=result,source=sha256(sealed).hexdigest()),dict(
        replay=times,scoring=h.elapsed(tick))


if __name__=="__main__":
    h.check(len(sys.argv)==3)
    result,times = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,indent=2))
