"""Run students on their own SDK tool paths. Only synthetic, process-local inputs."""
import asyncio
from dataclasses import dataclass
import json
from tempfile import TemporaryDirectory

from sdk_demand import METHODS, check_system, choose, fit, singleton
from sdk_fixture import (Books, COMMAND, Script, TOOLS, actor, execute, local, observe,
                         permits, prefix, problems, require)
from sdk_trial import checked, clean, offline_only, unit


class Student(Script):
    """A local model backend. No teacher plan, controller or grant."""
    def __init__(self, model, mode, cues):
        super().__init__(None)
        self.model, self.mode, self.cues = model, mode, cues
        self.seen, self.refused = [], False

    def choose(self):
        action = choose(self.model, self.mode, self.cues, self.seen,
                        mapping=COMMAND if self.mode == "manual" else None)
        if action is None:
            self.refused = True
            return "reply"
        if action != "reply":
            require(action in TOOLS and action not in self.seen, "local bounds")
            self.seen.append(action)
        return action


async def lesson(host, key, item, i, name, reverse):
    books = Books(i)
    plan = item.plan[::-1] if reverse else item.plan
    a = actor(Script(plan), books)
    watcher, fresh = observe(host, key, unit(i, name), "arrival", item, a)
    try:
        ok = books.verify(item, await execute(a, watcher))
        require(watcher.finish(verified=ok, current=fresh) == "learned", "lesson")
        return item.cues, tuple(books.done)
    finally:
        watcher.cancel()


async def play(model, mode, item, i):
    books = Books(i+1000)
    student = Student(model, mode, item.cues)
    result = await execute(actor(student, books))
    require(books.done == student.seen and len(books.done) == len(set(books.done)), "execution")
    got, required = set(books.done), set(item.plan)
    ok = books.verify(item, result) and not student.refused
    other = required ^ {TOOLS[-1]} if len(item.plan) >= 3 else required
    alternative = (not student.refused and got == other and not result.interruptions
                   and result.final_output == str(sum(books.values[n] for n in other)))
    require(not (len(required) >= 3 and ok and alternative), "incompatible requirements")
    return dict(correct=int(ok), changed=int(alternative), calls=len(got),
                missed=len(required-got), extra=len(got-required), refused=int(student.refused),
                path=[TOOLS.index(n) for n in books.done])


@dataclass
class Source:
    key: tuple
    entries: list
    notes: list


async def teach(host, name, reverse, subset=TOOLS):
    source = Source(permits(host), [], [])
    for i, request in enumerate(problems("fit")):
        if set(request.plan) <= set(subset):
            example = await lesson(host, source.key, request, i, name, reverse)
            source.notes.append(example)
            source.entries.append((request, reverse))
    return source


def synthetic_fit(host, owners, *, allow_fixture=False):
    """Test harness reads only its own fresh synthetic state and checks the entire sum."""
    require(allow_fixture is True, "explicit local fixture only")
    examples = [x for source in owners for x in source.notes]
    entries = [x for source in owners for x in source.entries]
    checked(host, entries)
    total = host._store._read()[2]
    check_system(total, TOOLS, examples)
    return fit(total, TOOLS, singleton(examples))


async def evaluate(host, name, owners):
    model = synthetic_fit(host, owners, allow_fixture=True)
    old = host._store._read()[-1]
    result = {}
    for mode in METHODS:
        result[mode] = {}
        for panel in ("familiar", "compose"):
            items = list(problems(panel))
            rows = [await play(model, mode, r, i) for i, r in enumerate(items)]
            aggregate = {k: sum(row[k] for row in rows) for k in rows[0] if k != "path"}
            result[mode][panel] = dict(**aggregate, count=len(rows),
                                       paths=[row["path"] for row in rows],
                                       rejected=[i for i, row in enumerate(rows) if row["refused"]])
    require(old == host._store._read()[-1], "student changed teacher state")
    return dict(name=name, received=model.received, counts=model.bag_id,
                singletons=len(model.table), results=result)


async def study():
    checks = []
    for case in ("opposite", "same", "complement"):
        with TemporaryDirectory() as folder, local(folder) as host:
            pieces = case == "complement"
            left = await teach(host, case+"0", False, TOOLS[:2] if pieces else TOOLS)
            if case != "same":
                checks.append(await evaluate(host, "left" if pieces else "forward", [left]))
            right = await teach(host, case+"1", case != "same", TOOLS[2:] if pieces else TOOLS)
            checks.append(await evaluate(host, case, [left, right]))
            host.withdraw(left.key[0])
            if case != "same":
                checks.append(await evaluate(host, "right" if pieces else "reverse", [right]))
            host.withdraw(right.key[0])
            checked(host, [])
            if case == "opposite":
                checks.append(await evaluate(host, "empty", []))
            clean(folder, [*left.key, *right.key])
    return dict(tools=TOOLS, states=checks, sdk_runs=sum(
        p["count"] for r in checks for m in r["results"].values() for p in m.values()),
        lessons=40*4+12*2)


if __name__ == "__main__":
    offline_only()
    print(json.dumps(asyncio.run(study()), sort_keys=True, separators=(",", ":")))
