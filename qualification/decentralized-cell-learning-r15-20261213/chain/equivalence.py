"""Before evaluation, remove provably identical comparisons under the R15 search contract."""
import itertools
import json
from pathlib import Path
import sys

from protocol import digest, require
from roster import STUDENT, verify_panel

sys.path.insert(0, str(STUDENT))
import panel
import solver


def reduced(model, task, static):
    objects, start, _ = task
    for k, rule in solver.ground(model, objects, start):
        # Facts in the initial state with no deleting operator stay at heuristic level zero.
        yield k, rule.pre - static, rule.add, rule.delete, rule.forbid


def equivalent(first, second, task):
    if first == second:
        return True
    deleted = {p[0] for m in (first,second) for rule in m.values() for p in rule.delete}
    static = frozenset(p for p in task[1] if p[0] not in deleted)
    return all(a == b for a,b in itertools.zip_longest(
        reduced(first,task,static), reduced(second,task,static)))


def inspect(root):
    verify_panel(root)
    report = {}
    for d in panel.DOMAINS:
        env = solver.domain(root/'classical'/d/'domain.pddl')
        problems = panel.cases(root,d)
        train = [solver.problem(path) for n,path in problems[:4]]
        tasks = [solver.problem(path) for n,path in problems[8:] if n<=32]
        walks = [list(solver.walk(d,i,t,env)) for i,t in enumerate(train)]
        packets = [solver.collect(w[:16]) for w in walks]
        mixed = solver.fit(solver.merge(packets))
        singles = [solver.fit(solver.collect(w)) for w in walks]
        # This verifies the comparison for every possible development selector.
        require(all(mixed == single for single in singles), 'not all arms identical')
        require(all(equivalent(mixed,env,t) for t in tasks), 'different grounded problem')
        def prefix(trace):
            return next(n for n in range(1,len(trace)+1) if solver.fit(solver.collect(trace[:n]))==mixed)
        steps = next(j for j in range(1,17)
                     if solver.fit(solver.merge([solver.collect(w[:j]) for w in walks]))==mixed)
        # Additional diagnostic. At each total budget compare against source 0, without selection.
        skipped = {}
        for n in (4,8,16,32,64):
            a = solver.fit(solver.collect(walks[0][:n]))
            b = solver.fit(solver.merge([solver.collect(w[:n//4]) for w in walks]))
            skipped[n] = dict(equal_unbound=a==b, no_search=sum(equivalent(a,b,t) for t in tasks))
        report[d] = dict(fingerprint=solver.fingerprint(mixed), tasks=len(tasks),
                         matching_single_sources=4, exact_environment=mixed==env,
                         matching_reduced_tasks=len(tasks), first_single_match=list(map(prefix,walks)),
                         first_mixed_per_source=steps, prefix_diagnostic=skipped)
    return dict(domains=report, source={k:digest((STUDENT/k).read_bytes())
                for k in ('solver.py','search.cpp','panel.py')})


if __name__ == '__main__':
    print(json.dumps(inspect(Path(sys.argv[1])), indent=2, sort_keys=True))
