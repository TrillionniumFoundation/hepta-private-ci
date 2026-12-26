"""Reconstruct both archived teacher policies and device selectors before a fresh draw."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from prefix import root
from ..student_slots import freeze as slots
from . import study as st

check, req = st.check, st.s.trained
HERE = Path(__file__).parent
FILES = ("PLAN.md", "OPAQUE.md", "scenario.py", "search.py", "study.py", "freeze.py", "live.py", "test_frozen.py",
         "../student_slots/lock.json", "../student_slots/seed.txt", "../student_request/lock.json",
         "../student_trigger/lock.json", "../student_batches/lock.json", "../student_batches/selector.py")


def stamp():
    prior = json.loads((slots.HERE/"lock.json").read_bytes())
    for k, v in slots.assumptions().items():
        check(v == prior[k])
    return dict(sources={k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES},
                arms=list(st.s.ARMS), costs=str(st.PRICE), kinds=list(st.q.KINDS), main=st.s.MAIN)


def load(repo):
    previous, selectors, _, summary, envs = slots.prepare(repo)
    check(json.loads(json.dumps(summary)) == json.loads((slots.HERE/"lock.json").read_bytes())["fit"])
    second = slots.prior.parse((slots.HERE/"seed.txt").read_bytes())
    _, _, episodes, owners, _ = req.r.host.load(repo)
    extensions, prior = req.build(episodes, owners)
    check(extensions == json.loads((req.HERE/"lock.json").read_bytes()))
    return (previous, second), selectors, (prior["models"], extensions["splits"]), envs


def build(repo):
    evidence = stamp()
    models = load(repo)
    demo = st.execute(repo, st.q.gen.DEV, 8, models)
    check(stamp() == evidence)
    profile = {k: {arm: {name: v for name, v in row.items() if name != "cost"}
                   for arm, row in group.items()} for k, group in demo["results"].items()}
    return dict(evidence, evidence=root(models[1:3]), development=dict(accounts=8, gate=demo["gate"],
                profile=root(profile), inputs=demo["inventory"]["requests"]))


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(build(Path(sys.argv[1])), sort_keys=True, indent=2))
