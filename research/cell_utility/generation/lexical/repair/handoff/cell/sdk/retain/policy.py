"""Two independently approved local sessions. No score-time label input."""
from threading import Lock
from types import SimpleNamespace

from .......data import require
from ..... import fit
from .....context import adapt
from ...bridge import reader
from ..adapter import EXTRA, trial
from ..accounting.score import LocalRule
from ..resume.receipt.policy import Rule, operations, suffix
from .view import advance, permission, refresh


class Initial:
    """New readers are opened lazily. An unused peer is never loaded or queried."""
    def __init__(self, stack, binary, log, masks, peer, mode):
        self.stack = stack
        self.binary = binary
        self.log = log
        self.masks = masks
        self.peer = peer
        self.mode = mode
        self.local = None if masks is None else masks[int(peer == "A")]
        self.joint = self.solo = False
        self.revision = 1
        self.lock = Lock()
        self.active = None

    def open(self, snapshots):
        proc = self.stack.enter_context(reader(self.binary, self.log))
        proc.allow_mock_mms(snapshots)
        return proc

    def serve(self, answers, apply):
        require(self.active is None, "one original diagnosis")
        if self.masks is None:
            self.active = LocalRule()
        elif self.mode == "first":
            self.active = self.open((self.local,)*3)
            status, candidate = self.active.serve(answers, apply)
            require(status == "committed", "local preflight")
            if candidate != (-1,):
                self.solo = True
                return status, candidate
        if self.masks is not None:
            self.active = self.open(self.masks)
            self.joint = True
        return self.active.serve(answers, apply)

    def withdraw(self, scope):
        require(scope == "reader" and self.revision == 1, "one edition expires")
        self.active.withdraw("reader" if self.solo else self.peer)
        self.masks = None
        self.revision += 1

    def renew(self):
        require(self.revision == 2, "first reader ended")
        if self.joint:
            # This same native owner now holds only its local prefix.
            return self.active
        if self.solo:
            return self.open((self.local,)*3)
        return LocalRule()


class Progress:
    """Only successful changes append a local confirmation."""
    def __init__(self, site):
        self.site = site
        self.done = []

    def ask(self):
        return self.site.ask()

    def change(self, slot):
        require(slot not in self.done, "new effect")
        self.site.change(slot)
        self.done.append(slot)

    def verify(self):
        self.site.verify()


class Fresh:
    """A renewed one-use authority for either the initial or the updated input."""
    def __init__(self, host, progress, mode, prior):
        self.host = host
        self.lock = host.lock
        self.revision = host.revision
        self.mode = mode
        self.progress = progress
        self.slot, = progress.done
        self.prior = prior
        self.from_original = False
        self.conflict = False
        self.omitted = 0

    def ask(self):
        site = self.progress.site
        if self.mode == "six":
            require(self.prior is None, "fresh inquiry has no retained answers")
            self.view, count = site.ask(), 6
        elif self.mode == "one":
            self.view, count = refresh(site.user, self.prior, self.slot), 1
            require(adapt.frame(site.user) == site.before, "unchanged unrelated fields")
        else:
            self.view, count = advance(self.prior, self.slot), 0
        # The diagnosis step still requires one SDK approval even with no new questions.
        return SimpleNamespace(count=count, bits=self.view.bits,
                               abroad=self.view.abroad, preference=self.view.preference)

    def serve(self, answers, apply):
        require(self.revision == self.host.revision and answers == [fit.encode(self.view.bits)],
                "new local diagnosis")
        if self.mode in ("two", "original"):
            answers = [fit.encode(self.prior.bits)]+(answers if self.mode == "two" else [])
        status, proposals = self.host.serve(answers, tuple)
        require(status == "committed" and len(proposals) == len(answers), "retained model only")
        self.from_original = self.mode in ("two", "original") and proposals[0] >= 0
        chosen = proposals[0] if self.from_original else proposals[-1]
        if chosen == -1:
            return status, apply((-1,))
        if self.from_original:
            full = operations(chosen, self.prior)
            plan = full[1:] if full[:1] == (self.slot,) else None
        else:
            full = operations(chosen, self.view)
            plan = suffix(full, (self.slot,), Rule.RECEIPT)
        if plan is None or (EXTRA in plan) != (self.view.abroad and not self.view.preference):
            self.conflict = True
            return "conflict", None
        self.omitted = len(full)-len(plan)
        self.authorized = plan
        return status, apply((sum(1 << i for i in plan if i != EXTRA),))

    def change(self, slot):
        require(self.authorized[len(self.progress.done)-1] == slot, "approved suffix order")
        self.progress.change(slot)

    def verify(self):
        require(tuple(self.progress.done[1:]) == self.authorized, "entire suffix")
        self.progress.verify()


async def renewed(host, progress, prior, mode, *, receipt, active, retained, stable):
    mode = permission(mode, receipt=receipt, active=active, retained=retained, stable=stable)
    if mode == "stop":
        return None
    wrapper = Fresh(host, progress, mode, None if mode == "six" else prior)
    run = await trial(wrapper, wrapper, "full")
    require(run.stats["denied"] == 0 and run.stats["checks"] == int(run.status == "completed")
            and (run.status == "stale") == wrapper.conflict
            and len(progress.done) == 1+run.stats["writes"], "renewed session")
    return wrapper, run
