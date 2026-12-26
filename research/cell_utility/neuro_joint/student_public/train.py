"""Feedback-only fit. A proof of public optimality and an old private policy failure."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from ..student_coupling import train as prior
from . import solver as sol

HERE = Path(__file__).parent
FILES = ("PLAN.md", "solver.py", "train.py", "../student_coupling/lock.json",
         "../student_coupling/solver.py", "../student_coupling/train.py", "../student_coupling/live.py")
MAIN = "public3"
CONTROLS = ("safe3", "open3", "simple3", "mix3")
check = sol.check


def derive(lock, plans):
    info = sol.analyze_families()
    proofs, bank = {}, {}
    for idx, row in lock["contexts"].items():
        context = tuple(map(int, idx.split(",")))
        labels, weights = tuple(row["labels"]), tuple(row["weights"])
        mix, proof = sol.optimize(labels, weights)
        report = prior.evidence(labels, weights, 3, mix, bank, True)
        check(report["value"] == proof["lower"] == proof["upper"])
        check(report["revealed"] == [[x, x] for x in proof["public"]])
        check(max(F(x) for x in proof["public"]) <= sol.s.LIMIT)
        check(F(report["value"]) >= F(row["policies"]["simple3"]["value"]))
        plans[context][MAIN] = mix
        row["policies"][MAIN] = report
        proofs[idx] = dict(proof=proof, policy=report)
    witness = sol.counterexample(tuple(lock["contexts"]["0,1"]["labels"]), plans[0, 1]["mix3"], 0)
    return dict(families=info, certificates=proofs, bank=bank, old_pending_cancel=witness,
                sources={k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})


def build(repo):
    lock, plans, env = prior.load(repo)
    record = derive(lock, plans)
    return record, (lock, plans, env)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(build(Path(sys.argv[1]))[0], sort_keys=True, separators=(",", ":")))
