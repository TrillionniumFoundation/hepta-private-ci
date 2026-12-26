"""Refit field selectors on disclosed development cases and freeze all evaluation code."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from prefix import root
from ..student_fresh import freeze as fresh, live as prior
from . import study as st

HERE = Path(__file__).parent
FILES = ("PLAN.md", "INTERVENTION.md", "learner.py", "device.py", "panel.py", "study.py",
         "freeze.py", "live.py", "test_frozen.py", "../student_fresh/lock.json", "../student_fresh/seed.txt")


def assumptions():
    previous = json.loads((fresh.HERE/"lock.json").read_bytes())
    for k, v in fresh.assumptions().items():
        st.check(v == previous[k])
    return dict(sources={k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES},
                policies=list(st.l.POLICIES), modes=list(st.l.MODES), n=st.gen.N)


def prepare(repo):
    inputs = fresh.load(repo)
    db, cases, inventory = st.gen.generate(repo, inputs[3], st.gen.DEV, 8)
    learned, base, summary = st.fit(db, cases)
    st.check(root(db.model_dump()) == inventory["database"])
    previous = prior.parse((fresh.HERE/"seed.txt").read_bytes())
    return previous, learned, base, summary, inputs


def build(repo):
    stamp = assumptions()
    previous, learned, base, summary, inputs = prepare(repo)
    development = st.execute(repo, st.gen.DEV, 8, previous, learned, base, inputs)
    st.check(stamp == assumptions())
    metrics = {m: {k: item["metrics"] for k, item in group.items()}
               for m, group in development["results"].items()}
    return dict(stamp, fit=summary, development=dict(n=32, data=development["inventory"]["cases"],
                                                      metrics=root(metrics), gate=development["gate"]),
                proof=development["proof"])


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(build(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
