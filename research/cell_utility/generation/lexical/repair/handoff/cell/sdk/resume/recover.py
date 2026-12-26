"""End the old Runner, then ask again on the same mock object under the remaining source."""
from .......data import require
from ..adapter import EXTRA, trial


class Progress:
    """Local single-service journal. Only positions already applied can block a new proposal."""
    def __init__(self, site):
        self.site = site
        self.done = []
        self.outer_needed = False

    def ask(self):
        view = self.site.ask()
        self.outer_needed = view.abroad and not view.preference
        return view

    def change(self, slot):
        require(slot not in self.done, "no repeated write")
        self.site.change(slot)
        self.done.append(slot)

    def verify(self):
        self.site.verify()


class JointLease:
    """A reader of the joint edition. Withdrawal removes the selected contributing source."""
    def __init__(self, host, progress, source):
        self.host = host
        self.progress = progress
        self.source = source
        self.duplicates = 0
        self.proposal = None

    @property
    def lock(self):
        return self.host.lock

    @property
    def revision(self):
        return self.host.revision

    def withdraw(self, scope):
        # trial asks to end this reader. The underlying owner drops that source and the joint edition.
        require(scope == "reader" and self.source in ("A", "B"), "once per old lease")
        source, self.source = self.source, None
        self.host.withdraw(source)

    def serve(self, answers, apply):
        status, result = self.host.serve(answers, apply)
        if status == "committed" and result != (-1,):
            value, = result
            proposal = tuple(i for i in range(9) if value & (1 << i))
            if self.progress.outer_needed:
                proposal += (EXTRA,)
            if any(i in self.progress.done for i in proposal):
                self.duplicates += 1
                return "repeated", None
            self.proposal = proposal
        return status, result


async def recover(host, site, source, moment):
    require(moment in ("expired", "after_one"), "registered interruption")
    state = Progress(site)
    version = host.revision
    old = JointLease(host, state, source)
    before = await trial(old, state, moment)
    expected = int(moment == "after_one")
    require(old.source is None and old.proposal and host.revision == version+1
            and before.stats["blocked"] == 1-expected and before.stats["denied"] == expected
            and before.stats["checks"] == 0 and before.stats["writes"] == len(state.done) == expected,
            "old edition ended before next application")
    # No reference to the old input, outputs, permissions or pending steps goes into the new session.
    fresh = JointLease(host, state, None)
    after = await trial(fresh, state, "full")
    require(after.stats["questions"] == 6 and before.stats["questions"] == 6
            and after.stats["checks"] == int(after.status == "completed")
            and after.status in ("completed", "uncertain", "stale")
            and int(after.status == "stale") == fresh.duplicates, "fresh diagnosis or refusal")
    return before, after, state.done, old.proposal == fresh.proposal, fresh.duplicates
