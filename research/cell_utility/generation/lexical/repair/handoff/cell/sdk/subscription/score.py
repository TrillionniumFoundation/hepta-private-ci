"""Only the simulated reply and frozen preselection enter a currently approved trial."""
import asyncio
from collections import Counter
from contextlib import ExitStack
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns as wall

from host.native_cell.exercise import offline
from .......data import require
from ..... import fit
from ...bridge import reader, bill
from ..accounting.score import LocalRule
from ..marginal.protocol import PANELS
from ..marginal.score import Pipe
from .policy import ARMS, R, RATIOS, donors
from .sdk import service
from .train import HERE, order, prepare


class Student:
    def __init__(self, source, fallback, clocks):
        self.revision = 1
        self.source = source
        self.fallback = fallback
        self.stats = Counter()
        self.clocks = clocks

    def serve(self, answers, apply):
        if self.source is not None:
            t = wall()
            code, values = self.source.serve(answers, tuple)
            self.clocks["native_read_ns"] += wall()-t
            require(code == "committed", "current mock reader")
            self.stats["inferences"] += 1
            if values != (-1,):
                self.stats["student"] += 1
                return code, apply(values)
            self.stats["unresolved"] += 1
            if not self.fallback:
                return code, apply(values)
            self.stats["fallback"] += 1
        self.stats["teacher"] += 1
        t = wall()
        result = LocalRule().serve(answers, apply)
        self.clocks["rule_ns"] += wall()-t
        return result


async def execute(binary, live, key, wire, clocks, pipe):
    compact = not key.startswith("old_")
    with ExitStack() as stack:
        host = None
        if live is not None:
            t = wall()
            host = stack.enter_context(reader(binary, wire))
            host.allow_mock_mms((live,)*3)
            clocks["load_ns"] += wall()-t
        student = Student(host, compact, clocks)
        status, counts = await service(student, pipe, compact)
        pipe.seal(status, counts)
        return status, counts, student.stats


async def replay(binary, pipe, masks, plans):
    wires = {k: [] for k in ARMS}
    timings = {k: Counter() for k in ARMS}
    roles = {p: {k: Counter() for k in ARMS} for p in PANELS}
    fees = {p: {k: Counter() for k in RATIOS} for p in PANELS}
    for r in order():
        for panel in PANELS:
            seen = {}
            for key in ARMS:
                source = plans["1"][r] if key == "choose" else key.removeprefix("old_")
                live = None if source in ("H", "deny") else masks[r][source]
                now = wall()
                outcome, stats, count = await execute(binary, live, key, wires[key], timings[key], pipe)
                timings[key]["sdk_and_ipc_ns"] += wall()-now
                seen[key] = (outcome, stats, count)
                roles[panel][key].update({f: count[f] for f in
                                         ("inferences", "student", "unresolved", "fallback", "teacher")})
            require(seen["choose"] == seen[plans["1"][r]], "same licensed branch")
            for ratio, strategy in plans.items():
                status, counts, usage = seen[strategy[r]]
                fees[panel][ratio].update(requests=7+counts["writes"]+counts["checks"],
                                          teacher=usage["teacher"], completed=counts["checks"])
    for panel in PANELS:
        for k, usage in roles[panel].items():
            qty = (sum(map(donors, plans["1"])) if k == "choose"
                   else R*donors(k.removeprefix("old_")))
            usage["subscriptions"] = qty
        for ratio, counts in fees[panel].items():
            charge = sum(map(donors, plans[ratio]))
            counts["subscriptions"] = charge
            counts["surcharge"] = str(charge*Fraction(ratio)+counts["teacher"])
    return (dict(roles=roles, alternate=fees, native={k: bill(v) for k, v in wires.items()}), timings)


def study(repo, binary):
    start = wall()
    training, timing, masks, plans = prepare(repo, binary)
    require(training == json.loads((HERE/"lock.json").read_text()), "same teachers and frozen plans")
    t = wall()
    with subprocess.Popen([sys.executable, "-B", "-m",
                           "generation.lexical.repair.handoff.cell.sdk.subscription.endpoint", str(repo)],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        try:
            pipe = Pipe(child)
            require(pipe.read(1) == b"R", "independent local verifier ready")
            ready = wall()
            with offline():
                result, timing["branches"] = asyncio.run(replay(binary, pipe, masks, plans))
        finally:
            child.stdin.close()
        raw = child.stdout.read()
        require(child.wait() == 0, "independent service totals")
    result.update(json.loads(raw[16:]))
    result["pipe"] = dict(sent=pipe.sent, received=pipe.received, summary_and_clock=len(raw))
    timing.update(endpoint_start_ns=ready-t, endpoint_inputs_ns=int.from_bytes(raw[:8], "little"),
                  endpoint_audit_ns=int.from_bytes(raw[8:16], "little"),
                  trials_and_verification_ns=wall()-ready, total_ns=wall()-start)
    return result, timing


if __name__ == "__main__":
    result, timing = study(Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)
    fit.emit(result)
