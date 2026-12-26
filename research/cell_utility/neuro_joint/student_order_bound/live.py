"""All roster permutations, with the pinned read-only tool bodies. No terminal writes."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from prefix import root
from ..profile_edit.train import mark, duration
from ..student_multiorder import freeze as base
from . import solver, verify

st, check = base.st, solver.check


def schedule(client, request, plan):
    n = sum(plan)
    check(len(client.roster) == n == len(client.allowed))
    begin = 0
    for j, width in enumerate(plan, start=1):
        # Full batch chosen upfront. Results can only stop later batches.
        batch = client.roster[begin:begin+width]
        rows = client.read(batch)
        begin += width
        matches = [row for row in rows if st.s.match(request, row.order)]
        if matches:
            check(len(matches) == 1)
            return matches[0], begin, j
    raise ArithmeticError("unique account variant missing")


def collect(host, cases, packets, steps, learned, models):
    plans = solver.schedules(4, 4)
    counts = {p: Counter() for p in plans}
    active = {k: Counter() for k in (st.s.MAIN, "pooled_raw", "claude")}
    for case, packet, decision in zip(cases, packets, steps, strict=True):
        request = packet["variant"]
        uid, original, _ = st.authorize(host, request.form, decision, learned)
        check(uid == case.task.uid and len(original) == 4)
        for roster in permutations(original):
            def fresh():
                return st.s.Client(uid, roster, roster, request, host, learned)
            for plan in plans:
                client = fresh()
                answer, n, j = schedule(client, request, plan)
                check(answer.oid == case.task.order and n == len(client.used) and client.used <= set(roster))
                counts[plan].update(dict(work=n, rounds=j, hits=1))
                counts[plan]["maximum"] = max(counts[plan]["maximum"], n)
                counts[plan]["max_rounds"] = max(counts[plan]["max_rounds"], j)
            for key, measures in active.items():
                client = fresh()
                result, stop, stats = st.s.locate(client, request, key, models)
                check(len(client.used) == stats["reads"] and client.used <= set(roster))
                if result:
                    check(result.oid == case.task.order and stop == "identified")
                measures.update(dict(work=stats["reads"], rounds=stats["rounds"],
                                     hits=int(result is not None), supplements=stats["supplement"]))
    return counts, active


def run(repo):
    start = mark()
    proof = verify.proof()
    check(proof == json.loads((verify.HERE/"proof.json").read_bytes()))
    prior = json.loads((base.HERE/"lock.json").read_bytes())
    check(all(prior[k] == v for k, v in base.stamp().items()))
    old = json.loads((base.HERE/"results.json").read_bytes())
    previous, learned, models, envs = base.load(repo)
    check(root((learned, models)) == prior["evidence"])
    _, _, tools, db_type, reader = envs
    seed = base.slots.prior.parse((base.HERE/"seed.txt").read_bytes())
    db, cases, packets, inputs = st.q.draw(repo, db_type, seed, st.q.gen.N, previous)
    check(inputs == old["inventory"])
    actor = st.q.d.Host(tools, db)
    steps = st.p.requests([item["variant"].form for item in packets], reader)
    begin = mark()
    counts, active = collect(actor, cases, packets, steps, learned, models)
    clock = duration(begin)
    check(root(db.model_dump()) == inputs["database"])
    n = len(cases)*24
    rows = []
    for plan, measured in counts.items():
        means = F(measured["work"], n), F(measured["rounds"], n)
        check(means == solver.means(plan) and measured["hits"] == n)
        check(measured["maximum"] == 4 and measured["max_rounds"] == len(plan))
        rows.append(dict(plan=list(plan), measured=dict(measured), reads=str(means[0]), rounds=str(means[1])))
    check(actor.reads == sum(m["work"] for m in (*counts.values(), *active.values())))
    return dict(rows=rows, trials_per_plan=n, source=inputs["database"], active=active,
                identity=actor.calls, reads=actor.reads, pristine=True, replay=clock, elapsed=duration(start),
                sources={k: sha256((verify.HERE/k).read_bytes()).hexdigest()
                         for k in ("live.py", "proof.json", "../student_multiorder/results.json")})


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
