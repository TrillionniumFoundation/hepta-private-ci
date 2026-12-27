"""No scoring labels required. Parse published task names to exclude overlapping variants."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import re
import sys

from prefix import root,task_root
from ..student_teacher_crosstelecom import amended as task

HERE,check,h = Path(__file__).parent,task.check,task.h
INTENTS = ("service_issue","mobile_data_issue","mms_issue")
ALLOWED = dict(zip(INTENTS,((29,29),(36,10),(49,2)),strict=True))


def atom(name):
    for group in ("apn","roaming","suspension"):
        if group in name:
            return group
    if name.startswith("break_app"):
        return "permissions"
    return name


def shape(key):
    match = re.fullmatch(r"\[([a-z_]+)\]([a-z_|]+)\[PERSONA:[a-zA-Z_]+\]",key)
    check(match is not None)
    intent,group = match.groups()
    raw = frozenset(group.split("|"))
    check(intent in INTENTS and "" not in raw)
    normalized = frozenset(atom(k) for k in raw)
    return intent,raw,normalized


def project(keys):
    report,folds = {},{}
    for name in INTENTS:
        withheld = {k for k,v in keys.items() if v[0]==name}
        atoms = set().union(*(keys[k][2] for k in withheld))
        available = {k for k,(intent,_,terms) in keys.items() if intent!=name and atoms.isdisjoint(terms)}
        check(not available & withheld)
        for j in range(3):
            check({keys[k][j] for k in withheld}.isdisjoint(keys[k][j] for k in available))
        check(atoms.isdisjoint(set().union(*(keys[k][2] for k in available))))
        check((len(withheld),len(available))==ALLOWED[name])
        report[name] = dict(train=len(available),test=len(withheld),
            train_digest=root(sorted(available)),test_digest=root(sorted(withheld)),
            train_patterns=len(set(keys[k][2] for k in available)),
            test_patterns=len(set(keys[k][2] for k in withheld)),
            train_atoms=len(set().union(*(keys[k][2] for k in available))),test_atoms=len(atoms))
        folds[name] = (frozenset(available),frozenset(withheld))
    return report,folds


def run(repo):
    tick = h.now()
    manifest = (task.HERE/"actions.json").read_bytes()
    inventory = json.loads(manifest)
    models = task.a.fit.HERE/"models.json"
    check(inventory["source"]==sha256(models.read_bytes()).hexdigest())
    source,keys = {},None
    for teacher,descriptor in inventory["targets"].items():
        packet = (repo/descriptor["path"]).read_bytes()
        check(sha256(packet).hexdigest()==descriptor["digest"])
        source[teacher] = dict(sha256=descriptor["digest"],bytes=len(packet))
        trials = Counter()
        groups = {}
        for episode in json.loads(packet)["simulations"]:
            raw = episode["task_id"]
            k = task_root("telecom",raw)
            trials[k,episode["trial"]] += 1
            code = shape(raw)
            check(groups.setdefault(k,code)==code)
        check(root(sorted(groups))==descriptor["keys"])
        check(len(trials)==456 and len(groups)==114 and all(v==1 for v in trials.values()))
        check(keys is None or keys==groups)
        keys = groups
    summary,folds = project(keys)
    result = dict(file=sha256(Path(__file__).read_bytes()).hexdigest(),
                  plan=sha256((HERE/"PLAN.md").read_bytes()).hexdigest(),sources=source,
                  action=sha256(manifest).hexdigest(),folds=summary)
    return result,dict(total=h.elapsed(tick)),folds


if __name__=="__main__":
    check(len(sys.argv)==3)
    task.a.fit.t.deliver(*run(Path(sys.argv[2]))[:2])
