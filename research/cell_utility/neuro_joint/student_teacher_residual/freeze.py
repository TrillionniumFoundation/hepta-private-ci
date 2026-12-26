"""Recover the frozen teacher models and learn finite exact change tables."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import tree as z

a,g,t,check = z.a,z.g,z.t,z.check
HERE = Path(__file__).parent
FILES = ("PLAN.md","tree.py","freeze.py","test_tree.py","../student_teacher_objective/lock.json",
         "../student_teacher_objective/live.py","../student_teacher_objective/results.json")
CASES = tuple((f"joint_{k}",k,"joint",z.PENALTY) for k in a.MASKS)+(
    ("choose",7,"choose",z.PENALTY),("stop",7,"stop",z.PENALTY),("plain",7,"joint",0),
    ("fixed",7,"fixed",z.PENALTY))
MAIN = "joint_7"


def load(repo):
    lock = json.loads((t.HERE/"lock.json").read_bytes())
    for path,expected in lock["files"].items():
        check(sha256((t.HERE/path).read_bytes()).hexdigest()==expected)
    material,rows,counters = t.material(repo)
    check(lock["teachers"]==counters)
    models = {}
    for mask,key in zip(a.MASKS,a.TAGS,strict=True):
        chosen = [ep for ep in rows if mask&(1<<ep.source)]
        models[key],notes = t.fit(chosen)
        check(notes==lock["models"][key])
    models["member"] = t.member(rows)
    check(g.root(models["member"])==lock["member_digest"])
    return material,rows,models


def train(rows):
    tables,summary = {},{}
    for k in a.MASKS:
        chosen = [v for v in rows if (1<<v.source)&k]
        for budget in a.BUDGETS:
            catalogue = z.catalog(chosen,budget)
            base = z.solve(catalogue,"fixed",0)
            check(not base.edits)
            for name,mask,mode,penalty in CASES:
                if mask!=k:
                    continue
                policy = z.solve(catalogue,mode,penalty)
                check(policy.value>=base.value)
                note = z.verify(chosen,budget,policy,penalty,catalogue[0])
                tables[budget,name] = policy.edits
                summary.setdefault(str(budget),{})[name] = dict(
                    note,scale=catalogue[0],nodes=len(catalogue[1]),mode=mode,mask=k,cost=penalty)
    check(len(tables)==len(a.BUDGETS)*len(CASES))
    return summary,tables


def build(repo):
    material,rows,models = load(repo)
    details,tables = train(rows)
    files = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    return dict(details=details,files=files,rules=list(z.RULES),main=MAIN),tables,material,models


if __name__=="__main__":
    print(json.dumps(build(Path(sys.argv[1]))[0],sort_keys=True,indent=2))
