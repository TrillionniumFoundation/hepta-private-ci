"""One local mock service. Ending an SDK approval cannot transfer it to a new session."""
from collections import Counter
from contextlib import ExitStack
from dataclasses import dataclass
from threading import Lock
from time import perf_counter_ns as wall

from .......data import require
from ..... import fit
from ...bridge import reader
from ..adapter import trial
from ..retain.policy import Fresh
from ..retain.view import permission
from .pricing import METHODS


@dataclass(frozen=True)
class License:
    active: bool = True
    owner: bool = True
    retained: bool = True
    stable: bool = True
    receipt: bool = True
    continue_local: bool = True


class Native:
    """Charge spawn through enrollment acknowledgement and count all actual reads."""
    def __init__(self, owner, masks):
        self.stats = owner.stats
        start = wall()
        self.life = owner.stack.enter_context(ExitStack())
        self.host = self.life.enter_context(reader(owner.binary, owner.wire))
        self.host.allow_mock_mms(masks)
        self.stats["load_ns"] += wall()-start
        self.stats["loads"] += 1
        self.lock = self.host.lock
        self.allowed = True

    @property
    def revision(self):
        return self.host.revision

    def serve(self, answers, apply):
        require(self.allowed, "owner is active")
        result = self.host.serve(answers, apply)
        self.stats["batches"] += 1
        self.stats["predictions"] += len(answers)
        return result

    def withdraw(self, scope):
        require(self.allowed, "current owner")
        self.host.withdraw(scope)
        self.allowed = scope != "reader"
        self.stats["peer_removed" if self.allowed else "owner_closed"] += 1


class Owner:
    """A service has at most one live model for the fresh session, and no stored proposal."""
    def __init__(self, stack, binary, wire, snapshots, peer, method, gate, license):
        require(method in METHODS and peer in ("A", "B"), "registered policy")
        self.stack, self.binary, self.wire = stack, binary, wire
        self.peer, self.snapshots = peer, snapshots
        self.local = snapshots[int(peer == "A")]
        self.method, self.gate, self.license = method, gate, license
        self.stats = Counter()
        self.model = None
        self.solo = False
        self.started = self.ended = self.renewed = False

    def decide(self, code):
        return self.gate.permits_original(self.local, code, self.stats)

    def first(self, answers, apply):
        require(not self.started, "one approved initial diagnosis")
        self.started = True
        code, = answers
        probe = self.method in ("first", "hold")
        if self.method in ("cold", "warm"):
            probe = self.decide(code)
        if probe:
            self.model = Native(self, (self.local,)*3)
            status, result = self.model.serve(answers, apply)
            require(status == "committed", "original local inference")
            if result != (-1,):
                self.solo = True
                self.stats["solo"] += 1
                return status, result
            require(self.method in ("first", "hold"), "no false positives from filter")
            self.model.life.close()  # no preflight reader survives an abstention
        self.model = Native(self, self.snapshots)
        self.stats["peer"] += 1
        return self.model.serve(answers, apply)

    def end(self):
        require(self.started and not self.ended, "end original lease")
        self.ended = True
        self.stats["lease_ended"] += 1
        grant = self.license
        self.snapshots = None
        if not self.solo:
            self.model.withdraw(self.peer)
        keep = self.solo and self.method in ("hold", "warm") and grant.continue_local
        if not (grant.owner and grant.active and grant.receipt) or (self.solo and not keep):
            self.model.withdraw("reader")
            self.model = None
        elif keep:
            self.stats["local_kept"] += 1

    async def resume(self, progress, original):
        require(self.ended and not self.renewed, "one renewal at most")
        self.renewed = True
        grant = self.license
        branch = self.method if self.method in ("two", "select") else (
            "original" if self.solo else "zero")
        mode = permission(branch, receipt=grant.receipt, active=grant.active and grant.owner,
                          retained=grant.retained, stable=grant.stable)
        if mode == "stop":
            require(self.model is None, "nothing active after full close")
            return None
        if self.model is None:
            require(self.solo, "only a local owner is re-enrolled")
            self.model = Native(self, (self.local,)*3)
        wrapper = Second(self, progress, mode, None if mode == "six" else original)
        run = await trial(wrapper, wrapper, "full")
        require(run.stats["denied"] == 0 and run.stats["checks"] == int(run.status == "completed")
                and (run.status == "stale") == wrapper.conflict
                and len(progress.done) == 1+run.stats["writes"], "approved recovery")
        return wrapper, run


class First:
    """The first lease always ends even when the model owner's permission continues."""
    def __init__(self, owner):
        self.owner = owner
        self.revision = 1
        self.lock = Lock()

    def serve(self, answers, apply):
        if self.owner is None:
            return "disabled", None
        return self.owner.first(answers, apply)

    def withdraw(self, scope):
        with self.lock:
            require(scope == "reader" and self.revision == 1, "one local lease")
            owner, self.owner = self.owner, None
            self.revision += 1
            owner.end()


class Second(Fresh):
    def __init__(self, owner, progress, mode, prior):
        super().__init__(owner.model, progress, mode, prior)
        self.owner = owner

    def ask(self):
        result = super().ask()
        # Only inside the newly approved diagnosis. The old inputs are host-local.
        if self.mode == "select":
            self.mode = "original" if self.owner.decide(fit.encode(self.prior.bits)) else "zero"
        return result
