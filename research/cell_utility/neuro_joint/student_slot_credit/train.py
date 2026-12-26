"""Counterfactual support sets on disclosed development examples only."""
from hashlib import sha256
from itertools import chain
import json
from pathlib import Path
import sys

from prefix import root
from ..student_slots import freeze as before
from . import edit

st, check = before.st, edit.check
HERE = Path(__file__).parent
FILES = ("PLAN.md", "edit.py", "train.py", "../student_slots/lock.json",
         "../student_slots/freeze.py", "../student_slots/panel.py", "../student_slots/study.py",
         "../student_slots/device.py", "../student_slots/learner.py")
ASSISTS = ("identity", "address")


def partitions(repo):
    _, old = st.d.env.source_tools(repo)
    db, cases, _ = st.gen.generate(repo, type(old), st.gen.DEV, 8)
    groups = {f"part{j}": list(st.d.examples(db, cases[j::7])) for j in range(7)}
    changed = db.model_copy(deep=True)
    j = next(i for i, c in enumerate(cases) if db.orders[c.task.order].status == "pending")
    changed.users[cases[j].task.uid].name.last_name = "DemoFamily"
    extras = list(st.d.examples(changed, [cases[j], cases[(j+1) % len(cases)]]))[:5]
    groups["identity"] = [x for x in extras if x[0] == st.d.env.ZIP]
    groups["address"] = [x for x in extras if x[0] == st.d.env.MOVE]
    check(len(groups["identity"]) == len(groups["address"]) == 1)
    return groups, st.fit(db, cases)[:2]


def add(vectors):
    out = edit.ZERO
    for v in vectors:
        out = edit.combine(out, v)
    return out


def derive(repo):
    sources = {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    groups, (corrected, base) = partitions(repo)
    vectors = {k: edit.count(g) for k, g in groups.items()}
    full = add(vectors.values())
    check(add(reversed(list(vectors.values()))) == full)
    vals = list(vectors.values())
    check(add(add(vals[j::3]) for j in range(3)) == full)
    check(full == edit.count(chain(*groups.values())))
    check(corrected == edit.select(full))
    ledger = edit.Store()
    for k, v in vectors.items():
        ledger.accept(k, v)
    check(ledger.total == full)
    reversals = {}
    for k, v in vectors.items():
        ledger.remove(k)
        other = list(chain(*(g for j, g in groups.items() if k != j)))
        check(ledger.total == edit.count(other))
        check(edit.select(ledger.total) == st.l.fit(other)[0])
        reversals[k] = dict(examples=len(groups[k]), total=root(ledger.total),
                            choices=root(edit.select(ledger.total)))
        ledger.accept("restore-" + k, v)
        check(ledger.total == full)
    plans = {}
    for mask in range(4):
        eligible = {k for k in groups if k.startswith("part")} | {
            k for i, k in enumerate(ASSISTS) if mask & (1 << i)}
        vector = add(v for k, v in vectors.items() if k in eligible)
        plans[mask] = edit.select(vector)
        examples = list(chain(*(v for k, v in groups.items() if k in eligible)))
        check(plans[mask] == st.l.fit(examples)[0])
    check(plans[0] == base and plans[3] == corrected)
    for i in range(4):
        check(bool(plans[i][st.d.env.ZIP]["last_name"]) == bool(i & 1))
        check(bool(plans[i][st.d.env.MOVE]["country"]) == bool(i & 2))
    # Different receipt names alone do not prevent an exact replay under a new name.
    aliases = []
    for n in (1, 2, 4, 8, 32, 64):
        vec = add([full] + [vectors[k] for _ in range(n - 1) for k in ASSISTS])
        check(edit.select(vec) == corrected)
        aliases.append(dict(copies=n, counters=root(vec), choices=root(edit.select(vec))))
    return dict(sources=sources, full=root(full), width=edit.SIZE, removals=reversals,
                aliases=aliases, plans=[root(plans[k]) for k in range(4)]), plans


if __name__ == "__main__":
    print(json.dumps(derive(Path(sys.argv[1]))[0], sort_keys=True, indent=2))
