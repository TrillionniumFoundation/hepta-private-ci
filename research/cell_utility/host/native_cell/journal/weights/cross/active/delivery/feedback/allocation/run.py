"""Offline visible projections. Service windows are selected only after the readers agree."""
import asyncio
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, gettempdir
from time import perf_counter_ns as now

from host.native_cell.exercise import offline
from host.native_cell.utility.windows import project
from host.native_cell.utility.replay import score
from prefix import DOMAINS, read, split, task_root
from stream_owner import require
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.protocol import (
    DENY, OK)
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.trial import (
    Gated, Link)
from ..drift.panel import TEACHERS
from ..insertion.model import payload, rows
from ..insertion.reader import DISPATCH, HEADER, MASK
from ..insertion.run import Bank
from .policy import ARMS, BILLS, METHODS, MULTI, PAIRS, Moments, Report, choose, values
from .reader import approved, choice, permit_extra, revoke_extra


def project_panel(archive, domain, fit):
    data, log = {}, {}
    common = None
    for teacher in TEACHERS:
        tasks, episodes = read(archive, domain, teacher)
        require(common is None or tasks == common, "unmatched panels")
        common = tasks
        early, late = split(tasks)
        require(not set(early).intersection(late), "task overlap")
        wanted = early if fit else late
        by_key = defaultdict(list)
        for ep in episodes:
            by_key[task_root(domain, ep["task_id"])].append(ep)
        record = log[teacher] = Counter(tasks=len(wanted))
        data[teacher] = {}
        for i, key in enumerate(wanted):
            candidates = sorted(by_key[key], key=lambda ep: ep["trial"])
            require(len(candidates) == 4, "four trials")
            for j in ((0,) if fit else (1, 2, 3)):
                ep = candidates[j]
                record.update(trials=1)
                if fit and ep["reward_info"]["reward"] != 1:
                    record.update(unsuccessful=1)
                    continue
                windows = tuple(project(ep["messages"], record))
                if windows:
                    record.update(complete=1)
                    data[teacher][i, j] = windows
                else:
                    record.update(empty=1)
    return data, log


@contextmanager
def client():
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".reader"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
        try:
            yield Link(process)
        finally:
            if process.poll() is None:
                process.stdin.close()
                process.wait(timeout=30)


class Gate(Gated):
    def __init__(self, pipe, seq, masks):
        super().__init__(pipe.child, {"L": (None, values(masks["B"]))})
        self.pipe, self.seq, self.masks = pipe, seq, masks

    def predict(self, state, hint):
        self.pipe.check("decision", b"A"+DISPATCH.pack(self.seq, state), MASK.pack(choice(self.masks, state)))
        return super().predict(state, hint)


class Study:
    def __init__(self, bank, groups):
        self.bank = bank
        self.link = bank.link
        self.groups = groups
        self.timing = Counter()
        self.training, self.after = Moments(), Moments()
        self.seq = 0
        self.last = {}

    def permit(self):
        return approved(self.bank.owner, self.bank.shadow, self.bank.version)

    async def fit(self, prepared):
        permit_extra(self.bank.owner, self.bank.shadow, approved=True)
        for t in TEACHERS:
            bundles = tuple(prepared[t].values())
            await self.bank.teach([w for record in bundles for w in record], "prior")
            start = now()
            for record in bundles:
                self.training.absorb(record)
            self.timing["histogram_ns"] += now()-start
        self.bank.bind("prior", self.training.counts)
        with self.permit():
            start = now()
            self.masks = choose(self.bank.q, self.bank.counts, self.training.multi, self.training.bills)
            self.timing.update(choose_ns=now()-start)
        self.link.check("parallel", b"M"+MULTI.pack(*self.training.multi))
        self.link.check("bills", b"T"+BILLS.pack(*self.training.bills),
                        OK+bytes(self.masks[k] for k in METHODS))

    def settle(self, actual):
        sizes = {}
        symbols = bytes(v for _, v in rows(actual))
        with self.permit():
            tables = {k: values(self.masks[k]) for k in ARMS}
        for i, k in enumerate(ARMS):
            start = now()
            content, bits = payload(actual, tables[k])
            request = b"P"+HEADER.pack(self.seq, i, len(actual))+content
            self.timing[k+"_encoding_ns"] += now()-start
            ref = DISPATCH.pack(self.seq, i)
            self.link.check("deliver/"+k, request, OK+ref)
            self.link.check("repeat/"+k, request, b"D"+ref)
            self.link.check("audit/"+k, b"V"+ref, OK+symbols)
            self.last[k] = request, ref
            sizes[k] = len(content), bits
        return sizes

    async def serve(self, domain, tests, count):
        for order in range(1, 4):
            for index in range(count):
                for teacher in TEACHERS:
                    script = tests[teacher].get((index, order))
                    if not script:
                        continue
                    self.seq += 1
                    with self.permit():
                        gate = Gate(self.link, self.seq, self.masks)
                    start = now()
                    for window in script:
                        await score(self.bank.owner, self.bank.shadow, gate, window)
                    self.timing["sdk_ns"] += now()-start
                    actual = tuple(gate.observed)
                    require(actual == script and not gate.intent, "unsettled service")
                    sizes = self.settle(actual)
                    points = self.after.absorb(actual)
                    ordinal = "trial"+str(order+1)
                    for label in ("all", domain, teacher, ordinal, domain+"_"+teacher, domain+"_"+ordinal,
                                  teacher+"_"+ordinal, domain+"_"+teacher+"_"+ordinal):
                        self.groups[label].append(actual, self.masks, sizes, points)

    def close(self):
        revoke_extra(self.bank.owner, self.bank.shadow)
        for k, (request, ref) in self.last.items():
            self.link.check("revoked/"+k, request, DENY)
            self.link.check("denied/"+k, b"V"+ref, DENY)
        self.bank.probe(OK)
        require(self.bank.owner.revoke(self.bank.shadow[2]) == 1, "primary grant")
        self.bank.probe(DENY)
        result = json.loads(self.link.ask("close", b"Z"))
        require(self.link.child.wait(timeout=30) == 0 and result["deliveries"] == self.seq*len(ARMS),
                "unexpected delivery count")
        return dict(masks=self.masks, training=self.training.metrics(), hindsight=self.after.metrics(),
                    ipc=self.link.account, sender=self.bank.owner.work, stages=self.bank.fees,
                    timing=self.timing, receiver=result)


async def experiment(domain, worker, access, reports):
    with TemporaryDirectory() as tmp, client() as pipe, ExitStack() as stack:
        bank = Bank("L", tmp, domain, worker, pipe, stack)
        study = Study(bank, reports)
        teach, fit = access(True)
        await study.fit(teach)
        held, test = access(False)
        await study.serve(domain, held, test["gpt"]["tasks"])
        return dict(fit=fit, test=test, **study.close())


def run(worker, archive):
    require(version("openai-agents") == "0.28.0", "SDK")
    start = now()
    reports = defaultdict(Report)
    observations = {}
    for d in DOMAINS:
        def source(fit, domain=d):
            return project_panel(archive, domain, fit)
        with offline():
            observations[d] = asyncio.run(experiment(d, worker, source, reports))
    return dict(elapsed_ns=now()-start, domains=observations, pairs=PAIRS,
                groups={k: v.render() for k, v in reports.items()})


if __name__ == "__main__":
    gettempdir()
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
