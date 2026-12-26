"""One draw plus exact finite replay. Execute local SDK actions before independent scoring."""
import asyncio
from collections import Counter
from fractions import Fraction as Q
from importlib.metadata import version
import json
from pathlib import Path
from secrets import randbelow
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

from host.native_cell.exercise import offline
from stream_owner import require
from ....tree import answer
from ..bulk.run import opened, single
from ..option.audit import TABLE
from ..option.planner import primary
from ..option.run import approved, publish, reset, retire
from ..policy import WORLDS
from ..waitoffer.run import audit, ordinary, stats, teach
from .contract import availability, contract, population
from .routing import Gate, MODES, WIDTH, bands, decide, waiting


async def episode(owner, head, plan, world, part, mode, rates, ticket, gate, withdraw):
    data = stats()
    t = clock()
    snap = publish(owner, head, data)
    begin = owner.meter.copy()
    require(not approved(owner, snap) and not snap.count, "unexpected support")
    record, tasks = [], []
    route = None
    role = "base"
    choose_ns = 0
    for i, x in enumerate(plan.inputs):
        kind = "prefix" if i < 3 else "idle"
        if i == 3:
            start = clock()
            route = decide(mode, plan, part, tuple(approved(owner, snap)), rates, ticket)
            gate.commit(route)
            choose_ns = clock()-start
            role = route.role
        if route is not None and i == route.slot:
            if route.role == "wait":
                if gate.reveal(i):
                    kind = "extra"
                else:
                    kind = role = "deny"
            else:
                require(route.role == "paid" and route.query is not None, "unapproved question")
                snap, task = await teach(owner, head, snap, world, route.query, data,
                                         approved_lesson=True)
                tasks.append(task)
        snap, task, item = await ordinary(owner, head, snap, world, x, kind, data)
        if task is not None:
            tasks.append(task)
        record.append(item)
    require(gate.revealed == (route.role == "wait"), "unexpected availability lookup")
    final = tuple(approved(owner, snap))
    current = owner.meter-begin
    expected = 3+int(role in ("paid", "wait"))
    require(len(final) == len(tasks) == expected == current["feedback_n"] <= 4,
            "wrong number of observations")
    retire(owner, head, snap, data, keep=False)
    if withdraw:
        reset(owner, snap, tasks, len(record)+data["lesson"]["tasks"], data)
    elapsed = clock()-t
    normal, paid, extra = data["service"], data["lesson"], data["candidates"]
    require(extra["applications"] == int(gate.revealed)
            and extra["terminals"] == extra["learned"] == int(role == "wait")
            and (role != "deny" or not extra["items"])
            and paid["tasks"] == int(role == "paid"), "disclosure mismatch")
    pipe = data["execution"]["bind"]
    meter = Counter(segments=1, candidates=int(role != "base"), wait=int(gate.revealed),
                    confirmed=int(role == "wait"), denied=int(role == "deny"),
                    feedback=expected-3, learning=expected, paid=paid["tasks"],
                    tasks=normal["tasks"], misses=normal["misses"],
                    lesson_misses=paid["misses"], reads=normal["reads"]+paid["reads"],
                    observed_B=current["sent"]+current["received"],
                    pipe_B=sum(row["sent"]+row["received"] for row in pipe.values()),
                    revoked=data["checks"]["revoked"], elapsed_ns=elapsed,
                    choose_ns=choose_ns, service_ns=normal["sdk_ns"], lesson_ns=paid["sdk_ns"])
    return role, (route.slot, route.query, tuple(record), final), meter


async def trial(root, paths, plans, parts, world, mode, rates, ticket, grants):
    out = {}
    start = clock()
    with TemporaryDirectory(dir=root) as folder:
        with opened(Path(folder), *paths, "join") as owner:
            for part in parts:
                gate = Gate(grants[part])
                with single(paths[1], stats()["shutdown"]) as head:
                    out[part] = await episode(owner, head, plans[part], world, part, mode, rates,
                                              ticket, gate, part == 0 or len(parts) == 1)
            count = sum(row["tasks"]+row["paid"] for _, _, row in out.values())
            require(owner.db.execute("SELECT count(*),sum(done) FROM claim").fetchone() == (count, count),
                    "incomplete service")
    duration = clock()-start
    for part, (role, record, _) in out.items():
        audit(plans[part], world, role, record)
    return out, duration


def paired(actual, base, charged, sample, ticket, approved_mask, tally):
    role, response, measured = actual
    _, log, start = base
    _, _, teaching = charged
    diff = start["reads"]-measured["reads"]
    if sample is None:
        require(role == "base" and log == response == charged[1] and not diff,
                "ineligible service depends on a draw")
        return
    r, a, w = sample
    if waiting(ticket, r):
        expect = "wait" if approved_mask else "deny"
        saving = w if approved_mask else 0
    else:
        expect = "paid"
        saving = a
        require(response == charged[1], "different paid service")
    require(role == expect and diff == saving, "realized and predicted benefits differ")
    if role == "deny":
        require(response[2:] == log[2:], "denial changed service or evidence")
    delta = teaching["reads"]-measured["reads"]
    tally.update(candidates=1, saved=diff, vs_paid=delta, tasks=measured["tasks"],
                 improved=int(delta > 0), same=int(delta == 0), worse=int(delta < 0),
                 mismatches=0)


def complete(entry, unaffected):
    # Only additive counts transfer across identical non-candidate segments.
    full = {k: entry["live"][k]+unaffected[k] for k in
            ("segments", "tasks", "reads", "misses", "paid", "lesson_misses", "learning")}
    require(full["segments"] == 240 and full["tasks"] == 4920 and
            full["reads"] == sum(full[k] for k in ("tasks", "misses", "paid", "lesson_misses")),
            "full cost")
    entry["counts"] = full


def totals(panel, locked):
    table = []
    for contract_row in locked["bands"]:
        code = contract_row["first"]
        row = dict(first=code, mass=contract_row["mass"])
        for mode in MODES:
            v = panel[code, mode]
            summary = {k: v["live"][k] for k in ("denied", "wait", "paid", "feedback")}
            summary["saved"] = v["pair"]["saved"]
            require(summary == contract_row[mode] and v["pair"]["candidates"] == 80
                    and v["pair"]["vs_paid"] == summary["saved"]-locked["paid"]
                    and v["counts"]["reads"] == 6404-summary["saved"], "band mismatch")
            row[mode] = dict(v)
        table.append(row)
    weighted = {}
    for mode in MODES:
        def mean(get):
            return str(sum(Q(x["mass"], WIDTH)*get(x[mode]) for x in table))
        values = [x[mode]["pair"]["saved"] for x in table]
        weighted[mode] = dict(
            saved=mean(lambda x: x["pair"]["saved"]),
            normal_misses=mean(lambda x: x["counts"]["misses"]),
            lesson_reads=mean(lambda x: x["counts"]["paid"]+x["counts"]["lesson_misses"]),
            better=mean(lambda x: int(x["pair"]["vs_paid"] > 0)),
            equal=mean(lambda x: int(x["pair"]["vs_paid"] == 0)),
            worse=mean(lambda x: int(x["pair"]["vs_paid"] < 0)),
            low=min(values), high=max(values),
            **{k: mean(lambda x: x["live"][k]) for k in
               ("wait", "confirmed", "paid", "denied", "feedback")})
        require(weighted[mode]["saved"] == locked["expected"][mode], "expectation mismatch")
    return table, weighted


def blank():
    return dict(live=Counter(), pair=Counter())


async def run_panel(root, paths, plans, frozen, roster, rates, locked, ticket):
    intervals = bands(rates)
    draw, = [lo for lo, hi in intervals if lo <= ticket < hi]
    controls = {"base": Counter(), "paid": Counter()}
    panel = {(lo, m): blank() for lo, _ in intervals for m in MODES}
    unaffected = Counter()
    # The evaluator's assignments know the full family. Only a committed
    # wait at the right slot may elicit the corresponding approval.
    masks = {(lo, m): frozen if m == "fixed" else availability(roster, lo)
             for lo, _ in intervals for m in MODES}
    identity = {v: i for i, v in enumerate(TABLE)}
    seen = set()
    for i, world in enumerate(WORLDS):
        h = identity[tuple(answer(world, x) for x in range(64))]
        require(h not in seen, "nonunique synthetic world")
        seen.add(h)
        history = {}
        full = ["base", "paid", *MODES]
        j = i % len(full)
        for m in full[j:]+full[:j]:
            permits = [(e, h) in masks[draw, m] if m in MODES else False for e in (0, 1)]
            out, elapsed = await trial(root, paths, plans, (0, 1), world, m, rates, ticket, permits)
            history[m] = out
            total = panel[draw, m]["live"] if m in MODES else controls[m]
            for _, _, measured in out.values():
                total.update(measured)
            total.update(wall_ns=elapsed)
        for e in (0, 1):
            key = (e, h)
            base, paid = history["base"][e], history["paid"][e]
            sample = roster.get(key)
            require(base[0] == "base" and paid[0] == ("paid" if sample else "base")
                    and base[2]["reads"]-paid[2]["reads"] == (sample.a if sample else 0),
                    "baseline or paid mismatch")
            for m in MODES:
                paired(history[m][e], base, paid, sample, ticket, key in masks[draw, m],
                       panel[draw, m]["pair"])
            if not sample:
                unaffected.update(base[2])
                continue
            for lo, _ in intervals:
                if lo == draw:
                    continue
                for m in MODES if i % 2 == 0 else MODES[::-1]:
                    entry = panel[lo, m]
                    permit = key in masks[lo, m]
                    out, elapsed = await trial(root, paths, plans, (e,), world, m, rates, lo,
                                               {e: permit})
                    entry["live"].update(out[e][2])
                    entry["live"].update(wall_ns=elapsed)
                    paired(out[e], base, paid, sample, lo, permit, entry["pair"])
    require(len(seen) == len(TABLE) and unaffected["segments"] == 160
            and controls["base"]["reads"] == 6404 and controls["paid"]["reads"] == 6316,
            "baseline alignment")
    for (lo, _), entry in panel.items():
        complete(entry, Counter() if lo == draw else unaffected)
    table, weighted = totals(panel, locked)
    return dict(realized_band=draw, controls=controls, reused_segments=unaffected["segments"],
                reused_tasks=unaffected["tasks"], bands=table, expected=weighted)


def run(worker, head, replay=None):
    require(version("openai-agents") == "0.28.0", "SDK version")
    t = clock()
    plans = primary()
    locked = json.loads(Path(__file__).with_name("contract.json").read_text())
    require(contract(plans) == locked, "different precommitment")
    roster, rates = population(plans)
    fixed = availability(roster)
    require(replay is None or replay in {lo for lo, _ in bands(rates)}, "unknown band")
    ticket = randbelow(WIDTH) if replay is None else replay
    prep = clock()-t
    with TemporaryDirectory() as tmp, offline():
        report = asyncio.run(run_panel(tmp, (Path(worker), Path(head)), plans, fixed,
                                       roster, rates, locked, ticket))
    return dict(fresh_draw=replay is None, elapsed_ns=clock()-t, prep_ns=prep, **report)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:3], replay=int(sys.argv[3]) if len(sys.argv) > 3 else None),
                     sort_keys=True, separators=(",", ":")))
