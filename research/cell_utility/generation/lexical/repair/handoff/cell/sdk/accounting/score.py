"""Execute the approved simulations once, then retry only the anonymous totals."""
import asyncio
from collections import Counter
from contextlib import contextmanager
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Lock
from time import perf_counter_ns as wall

from host.native_cell.exercise import offline
from .......data import require
from ..... import fit
from .....context import adapt
from ....score import extra_panel
from ...bridge import reader, bill
from ..adapter import trial
from ..score import Site
from ..resume.recover import recover
from ..resume.score import audit
from ..resume.train import prepare
from . import ledger as book
from .supervisor import Supervisor

HERE = Path(__file__).resolve().parent


class LocalRule:
    """Identical SDK boundary. This local, fixed rule has no learned contributors."""
    def __init__(self):
        self.lock = Lock()
        self.revision = 1

    def serve(self, answers, apply):
        value, = answers
        bits = tuple(bool(value & (1 << i)) for i in range(8))
        return "committed", apply((fit.hand(bits),))

    def withdraw(self, scope):
        require(scope in ("A", "B"), "simulated version change")
        self.revision += 1


@contextmanager
def provider(name, binary, native_bytes, models, source):
    if name.startswith("rule"):
        yield LocalRule()
        return
    snapshots = models["R9" if name == "unknown" else name[:2]]
    if name.endswith("_local"):
        retained = snapshots[int(source == "A")]
        snapshots = (retained,)*3
    with reader(binary, native_bytes) as host:
        host.allow_mock_mms(snapshots)
        yield host


class Observed(Site):
    """The missing-receipt branch cannot read its hidden outcome before stopping."""
    def __init__(self, original, hidden=None):
        super().__init__(original)
        self.hidden = hidden
        self.stages = []
        self.effects = []

    def ask(self):
        view = super().ask()
        self.stages.append(Counter(questions=view.count))
        return view

    def change(self, slot):
        row = self.stages[-1]
        row["issued"] += 1
        if self.hidden is not False:
            super().change(slot)
            self.effects.append(slot)
        if self.hidden is None:
            row["confirmed"] += 1

    def verify(self):
        require(self.hidden is None, "no follow-up on a missing receipt")
        super().verify()
        self.stages[-1]["checks"] += 1


def segment(session, row, status, flags=0):
    stats = session.stats
    require(stats["runs"] == 1 and stats["writes"] == row["issued"]
            and stats["checks"] == row["checks"] and stats["questions"] == row["questions"]
            and not stats["blocked"], "site and SDK agree on every dispatch")
    return book.encode(status=status, flags=flags, confirmed=row["confirmed"],
                       issued=row["issued"], **{k: stats[k] for k in
                       ("questions", "checks", "interruptions", "approved",
                        "entered", "denied", "model_calls", "outer")})


async def perform(name, user, source, host, counts):
    site = Observed(user, source == "A" if name == "unknown" else None)
    if name == "unknown":
        # "recorded" means dispatched. No public mock completion receipt is returned.
        run = await trial(host, site, "after_one")
        row, = site.stages
        require(run.status == "rejected" and run.stats["withdrawals"] == 1
                and row["issued"] == 1 and not row["confirmed"] and not row["checks"]
                and len(site.effects) == int(source == "A"), "stop on missing receipt")
        counts["unconfirmed_effects"] += len(site.effects)
        counts["unconfirmed_ineffective"] += 1-len(site.effects)
        return segment(run, row, book.MISSING)
    prefix = b""
    if name in book.RESTART:
        first, final, done, _, _ = await recover(host, site, source, "after_one")
        old, row = site.stages
        require(first.status == "rejected" and first.stats["withdrawals"] == 1
                and site.effects == done, "same mock, resumed after one confirmation")
        prefix = segment(first, old, book.END)
    else:
        first = final = await trial(host, site, "full")
        row, = site.stages
    # No reference data enters either Runner or its approvals. One separate audit copy.
    verdict = audit(user, site, first, final, site.effects)
    counts["audit_copies"] += 1
    require(not verdict["repeated"] and sum(s["confirmed"] for s in site.stages)
            == len(site.effects), "actual completed effects")
    flags = 0
    status = dict(completed=book.COMPLETE, uncertain=book.ABSTAIN,
                  stale=book.CONFLICT)[final.status]
    if status == book.COMPLETE:
        flags = sum((1-verdict[k]) << i for i, k in
                    enumerate(("assertion_failures", "wrong_sequence", "drift")))
    require((flags == 7) == bool(verdict["passed"]), "three independent terminal conditions")
    counts["audit_passed"] += verdict["passed"]
    return prefix+segment(final, row, status, flags)


async def panel(binary, models, key, users):
    n, size = book.SHAPES[key]
    require(len(users) == n*size, "registered panel size")
    native = {k: [] for k in book.NAMES}
    observed = Counter()
    timings = Counter()
    with TemporaryDirectory(prefix="sim-accounting-") as directory:
        runner = Supervisor(Path(directory)/"progress.sqlite", key)
        runner.command(b"I", 0, b"I")
        for i in range(n):
            runner.start(i)
            batch = bytearray()
            for j in range(i*size, (i+1)*size):
                source = "A" if j % 2 == 0 else "B"
                for name in book.NAMES:
                    start = wall()
                    with provider(name, binary, native[name], models, source) as host:
                        batch.extend(await perform(name, users[j], source, host, observed))
                    timings[name] += wall()-start
                    observed["service_copies"] += 1
            require(len(batch) == size*book.SLOT, "fixed arity, original order")
            runner.finish(i, bytes(batch))
            del batch
        summary = json.loads(runner.command(b"E", n, None))
        require(observed["audit_passed"] == sum(v["passed"] for v in summary["lanes"].values())
                and summary["slots"] == len(users), "one attribution per original and arm")
    return dict(summary=summary, accounting=dict(runner.counts), observed=dict(observed),
                native={k: bill(v) for k, v in native.items()}), dict(
                    services_and_audits_ns=dict(timings), accounting_ns=runner.ns)


def study(repo, binary):
    start = wall()
    training, timing, models = prepare(repo, binary)
    prior = HERE.parent/"resume"
    require(training == json.loads((prior/"lock.json").read_text()), "same P3 and R9 teaching")
    stamp = wall()
    old, _ = fit.sources(repo)
    recipes, overlap = extra_panel(repo, old)
    lib = adapt.extended(repo)
    users = {k: [adapt.Scenario(lib, r) for r in group] for k, group in recipes.items()}
    require(overlap == json.loads((prior/"results.json").read_text())["overlap"]
            and set(users) == set(book.SHAPES), "previously used public panel")
    timing["inputs_ns"] = wall()-stamp
    output = {}
    with offline():
        for key in book.SHAPES:
            output[key], timing[key] = asyncio.run(panel(binary, models, key, users[key]))
    timing["total_ns"] = wall()-start
    return dict(overlap=overlap, panels=output), timing


if __name__ == "__main__":
    result, timing = study(Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)
    fit.emit(result)
