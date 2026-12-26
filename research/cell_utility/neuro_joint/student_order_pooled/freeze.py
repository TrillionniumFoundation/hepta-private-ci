"""Freeze menus, executable replay and a deterministic development check before seed release."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from prefix import root
from . import replay as r, solver as s

HERE = Path(__file__).parent
check = s.check
FILES = ("PLAN.md","freeze.py","witness.py","solver.py","replay.py","live.py","test_frozen.py",
         "../student_order_dependence/lock.json","../student_order_dependence/coupling.py",
         "../student_order_dependence/live.py","../student_order_trees/lock.json",
         "../student_order_trees/solver.py","../student_order_trees/live.py",
         "../student_order_mix/live.py","../student_order_question/live.py",
         "../student_multiorder/lock.json","../student_multiorder/seed.txt",
         "../student_fresh/generator.py","../student_slots/device.py","../student_slots/panel.py")


def assumptions():
    base = r.a.base
    old = json.loads((base.HERE/"lock.json").read_bytes())
    check(all(old[k]==v for k,v in base.stamp().items()))
    return dict(evidence=old["evidence"], files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES},
                n=r.q.gen.N, arms=list(s.ARMS), kinds=list(r.KINDS))


def build(repo,saved=None):
    stamp = assumptions()
    old = json.loads((s.prior.previous.HERE/"lock.json").read_bytes())
    new = json.loads((s.prior.HERE/"lock.json").read_bytes())
    proof = s.solve(old,new,None if saved is None else saved["proof"])
    fit = r.a.base.load(repo)
    check(root(fit[1:3])==stamp["evidence"])
    demo = r.simulate(repo,r.q.gen.DEV,8,fit,proof)
    check(assumptions()==stamp)
    out = dict(stamp,proof=proof,development=dict(digest=root(demo),requests=demo["inventory"]["requests"],
                                                 stats=demo["stats"]))
    check(saved is None or saved==out)
    return out,fit


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(build(Path(sys.argv[1]))[0],sort_keys=True,separators=(",",":")))
