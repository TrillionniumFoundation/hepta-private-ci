"""Produce source, training, decision, then evaluation records in that order."""
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json,sys
import numpy as np
from prefix import DOMAINS,encoded,root
from .study import data,check,prior,decisions,serialize,freeze,IDS
from .audit import audit
from .scoring import per_task,summarize,bootstrap


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","study.py","scoring.py","audit.py",
         "test_policy.py","../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def wire():
    # Single outstanding choice. Ordered context is known to both parties.
    for teacher in IDS:
        for z in (0,1):
            send = bytes([teacher])
            i = send[0]
            check(i in IDS,"teacher code")
            response = bytes([2*i+z])
            check(divmod(response[0],2)==(teacher,z),"teacher echo and reward")
            topic = bytes(32)
            frame = topic+send
            check(len(frame)==33 and frame[:32]==topic and frame[-1]==teacher,"topic label")
    return dict(calls=4,preinstalled=8,announce_once=40,announce_every=136,
                committed_choices=4,per_teacher_scores=3)


def run(stage,archive,order):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("train","select","score") and order in ("0","1"),"stage")
    domains = DOMAINS[::-1] if order=="1" else DOMAINS
    trained = dict(source=source,teachers={})
    for domain in domains:
        trained["teachers"][domain] = serialize(prior(data(archive,domain,True)))
    if stage=="train":
        return trained
    check(trained==json.loads((HERE/"training.json").read_bytes()),"frozen rates")
    held,plans = {},{}
    chosen = dict(source=source,prior=root(trained),roster={})
    for domain in domains:
        rates = tuple(map(F,trained["teachers"][domain]["rate"]))
        tasks = held[domain] = data(archive,domain,False)
        runs = plans[domain] = decisions(tasks,rates)
        chosen["roster"][domain] = serialize(freeze(tasks,runs,rates))
    if stage=="select":
        return chosen
    check(chosen==json.loads((HERE/"decisions.json").read_bytes()),"frozen routes")
    result = dict(source=source,prior=root(chosen),wire=wire(),cases={},overlap={})
    panels = {}
    for domain in domains:
        leader = trained["teachers"][domain]["order"][0]
        panels[domain] = per_task(held[domain],plans[domain],leader)
        result["overlap"][domain] = audit(archive,domain,held[domain],plans[domain])
    rng = np.random.default_rng(91307)
    for name in (*DOMAINS,"pooled"):
        groups = [panels[k] for k in DOMAINS] if name=="pooled" else [panels[name]]
        entry = summarize([row for group in groups for row in group])
        entry["intervals"] = bootstrap(groups,rng)
        result["cases"][name] = entry
    return serialize(result)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
