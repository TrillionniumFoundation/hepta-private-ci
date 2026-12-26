"""Two independently approved hosts, same finite SDK service flow."""
import asyncio
from collections import Counter, defaultdict
from contextlib import ExitStack
from importlib.metadata import version
import json
from pathlib import Path
from secrets import token_hex
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock
from typing import NamedTuple

from host.native_cell.exercise import offline
from stream_owner import require
from ....panel import simulator
from ....tree import answer
from ..ledger import opened
from ..policy import MAIN, MASKS, UNIVERSE, WORLDS, Policy, questions, restrict
from ..run import loaded
from ..select.run import retract
from ..theory import demos, rollout
from .theory import Filter, Trace, decide, predictions, weights


class Completed(NamedTuple):
    host: object
    initial: list
    events: dict
    decisions: list
    state: int


async def perform(host, env, warm, spare, meter):
    initial = []
    state = UNIVERSE
    start = clock()
    if warm:
        while questions()[state] is not None:
            q = questions()[state]
            count, y = await host.execute("lesson", q, 0, token_hex(32), simulator(env, q),
                                          approved=True, observe=True)
            require(count == 1+y and len(initial) < 7, "teaching")
            initial.append((q, y))
            state = restrict(state, q, y)
    meter["teaching"].update(total_ns=clock()-start, reads=sum(1+y for _, y in initial),
                             demos=len(initial))
    live = Filter(initial)
    start = clock()
    decisions = []
    events = {}
    refresh = True
    with ExitStack() as stack:
        for i, x in enumerate(MAIN):
            if refresh:
                stack.close()
                stamp, forecast = stack.enter_context(loaded(host, meter["native"]))
                require(stamp.count == len(initial)+len(events), "support")
            # The opt-in decision sees only previous confirmed observations and x.
            ask = live.ask(x, spare)
            regular = live.ask(x, False)
            action = int(forecast(x, "query") > 0)
            require(action == decide(live.zero, x), "decision")
            task = token_hex(32)
            begin = clock()
            count, y = await host.execute("service", x, action, task, simulator(env, x),
                                          approved=True, observe=ask, snapshot=stamp)
            meter["service"].update(sdk_ns=clock()-begin, tasks=1, reads=count)
            decisions.append((action, count))
            if ask:
                require(y is not None, "approved feedback")
                old = live.zero
                live.record(x, y)
                require((old != live.zero) == regular, "expected narrowing")
                if not regular:
                    require(weights(live.zero) == stamp.bundle.weights, "reserve changed weights")
                events[i] = task, x, y
                meter["service"].update(recorded=1, spare=int(not regular), updates=int(regular))
                try:
                    host.check(stamp)
                except ValueError as error:
                    require(str(error) == "retired readout", "retirement reason")
                else:
                    raise ValueError("grant failed to retire old snapshot")
            else:
                require(y is None, "unauthorized learning")
                host.check(stamp)
            refresh = ask
    meter["service"].update(total_ns=clock()-start, worlds=1)
    require(host.meter["feedback_n"] == len(initial)+len(events), "terminal count")
    meter["feedback"].update(host.meter)
    return Completed(host, initial, events, decisions, live.zero)


def reference(initial, labels, indices):
    view = Trace(initial)
    for i, (x, y) in enumerate(labels):
        view.step(x, y, i in indices)
    return view


async def audit(env, both, joint, meters):
    # No scoring labels are accessed until all applications in both hosts have ended.
    initial = both["ordinary"].initial
    require(initial == both["reserve"].initial and (not initial or initial == demos(env)), "lessons")
    labels = [(x, answer(env, x)) for x in MAIN]
    actions = rollout("vote", initial, labels, True)
    expected = [(a, 1+int(a != y)) for a, (_, y) in zip(actions, labels)]
    full = reference(initial, labels, range(len(labels)))
    ordinary = both["ordinary"]
    subset = reference(initial, labels, ordinary.events)
    protected = reference(initial, labels, both["reserve"].events)
    require(protected.without == full.without and set(ordinary.events) <= set(both["reserve"].events),
            "one-deletion cover")
    selected = max(ordinary.events, key=lambda i: (subset.without[i].bit_count()
                   - full.without[i].bit_count(), -i), default=None)
    joint.update(worlds=1, eligible=int(selected is not None))
    for key, actual in both.items():
        require(actual.state == full.current and actual.decisions == expected, "service flow")
        for i, (_, x, y) in actual.events.items():
            require(labels[i] == (x, y), "confirmed evidence")
        target = None if selected is None else actual.events[selected][:2]
        old, raw, new = await retract(actual.host, target, initial, list(actual.events.values()),
                                      env, meters[key]["withdrawal"])
        require(old == full.current and weights(old) == raw, "final publication")
        if selected is not None:
            state, new_raw, decisions = new
            target_state = (subset if key == "ordinary" else full).without[selected]
            require(state == target_state and weights(state) == new_raw, "filtered model")
            mask = sum(int(v) << i for i, v in enumerate(decisions))
            require(mask == predictions(state), "after withdrawal")
            if key == "ordinary":
                baseline = full.without[selected]
                joint.update(wider=int(state != baseline),
                             extra=state.bit_count()-baseline.bit_count(),
                             different_weights=int(new_raw != weights(baseline)),
                             different_actions=int(mask != predictions(baseline)),
                             mismatches=(mask ^ predictions(baseline)).bit_count())


async def run_panel(tmp, paths):
    result = {}
    for warm in (False, True):
        meters = {key: defaultdict(Counter) for key in ("ordinary", "reserve")}
        summary = Counter()
        for i, env in enumerate(w for w in WORLDS if w[0] in MASKS[::5]):
            with ExitStack() as services:
                both = {}
                for spare in ((False, True) if i % 2 == 0 else (True, False)):
                    key = "reserve" if spare else "ordinary"
                    place = Path(services.enter_context(TemporaryDirectory(dir=tmp)))
                    host = services.enter_context(opened(place, *paths, "vote"))
                    both[key] = await perform(host, env, warm, spare, meters[key])
                await audit(env, both, summary, meters)
        result["prior" if warm else "cold"] = dict(runs=meters, comparison=summary)
    return result


def run(*args):
    require(version("openai-agents") == "0.28.0", "pinned SDK")
    paths = tuple(Path(a) for a in args)
    start = clock()
    with TemporaryDirectory() as tmp, offline():
        questions()
        prep = clock()-start
        data = asyncio.run(run_panel(tmp, paths))
    return dict(sdk=version("openai-agents"), elapsed_ns=clock()-start, solve_ns=prep, pairs=data)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
