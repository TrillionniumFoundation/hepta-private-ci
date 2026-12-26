"""Bind the prior and menu proofs before any downstream episode scoring."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path

from . import frontier, solver as sol

m, check = sol.m, sol.check
HERE = Path(__file__).parent
FILES = ("PLAN.md", "train.py", "solver.py", "frontier.py",
         "../student_order_mix/solver.py", "../student_order_mix/train.py",
         "../student_order_mix/lock.json", "../student_order_mix/live.py",
         "../student_order_mix/results.json", "../student_coupling/train.py",
         "../student_coupling/solver.py", "../student_leaf/solver.py")


def build(saved=None):
    bank = {} if saved is None else saved["bank"]
    menus, info = frontier.frontiers(bank, saved is None)
    old = json.loads((HERE/"../student_order_mix/lock.json").read_bytes())
    certs, changes = {}, {}
    for counts, cue in m.contexts():
        key = m.code(counts, cue)
        program = sol.build(counts, cue, menus)
        proof = sol.proof(program, None if saved is None else saved["certificates"][key])
        baseline = old["certificates"][key]
        check(len(program.labels) - len(program.safe) == baseline["constraints"])
        change = F(proof["lower"])-F(baseline["net"]["classes"])
        check(change >= 0)
        changes[key], certs[key] = change, proof
    summary = dict(count=len(certs), strict=sum(x>0 for x in changes.values()),
                   maximum=str(max(changes.values())), max_at=max(changes, key=changes.get),
                   worst=str(max(F(c["worst"]) for c in certs.values())),
                   largest_support=max(len(x) for c in certs.values() for x in c["mix"].values()))
    check(summary["count"] == 155 and F(summary["worst"])<=m.s.LIMIT)
    result = dict(bank=bank, frontiers=info, certificates=certs, summary=summary,
                  sources={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})
    check(saved is None or saved == result)
    return result


if __name__ == "__main__":
    print(json.dumps(build(), sort_keys=True, separators=(",", ":")))
