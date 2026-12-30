"""A shadow-only adoption register. All actors and business evidence are synthetic.

The application uses the append log as its only authority. Every ledger entry
has a deterministic outcome. A historical result never grants permission to
take action. Read current status by actually appending a read barrier.
"""

from contextlib import closing
from dataclasses import dataclass, asdict
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import json
import sqlite3

from witness import Log, MEMBERS, SCOPE

SLOTS = 18
CAP = 400
AWARD = 364
ROOTS = ("one", "two")
SOURCE = "B"
INITIAL = CAP * SLOTS
ALPHA = Fraction(1, 20)


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def digest(*args):
    return sha256(encode((SCOPE, *args))).hexdigest()


def candidate(name):
    """Two synthetic scalar policies, both independent of any outside service."""
    return encode({"one": [3, 7, 1], "two": [7, 3, 2]}[name])


def inference(job, blob):
    a, b, c = json.loads(blob)
    return int((job * a + c) % 11 < b)


def expected(job, name):
    # An independent check of deterministic model input, version and decision.
    answer = int((job * 3 + 1) % 11 < 7) if name == "one" else int((job * 7 + 2) % 11 < 3)
    return digest("consumer", job, SOURCE, sha256(candidate(name)).hexdigest(), answer)


def observe(directory, job, name):
    """Simulated independent consumer reading an artifact and retaining a receipt.

    This service has no spending authority. It can only emit a shadow evaluation
    for the named (window,job,model). Real authentication is outside this test.
    """
    blob = (Path(directory) / f"{name}.model").read_bytes()
    result = inference(job, blob)
    artifact = sha256(blob).hexdigest()
    receipt = digest("consumer", job, SOURCE, artifact, result)
    with closing(sqlite3.connect(Path(directory) / "consumer.sqlite3")) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS observations(job,version,decision,receipt,"
                   "PRIMARY KEY(job,version))")
        db.execute("INSERT OR IGNORE INTO observations VALUES(?,?,?,?)",
                   (job, artifact, result, receipt))
        if db.execute("SELECT receipt FROM observations WHERE job=? AND version=?",
                      (job, artifact)).fetchone() != (receipt,):
            raise ValueError("Consumer disagreement")
    return receipt


@dataclass(frozen=True)
class Event:
    token: str
    op: str
    actor: str
    job: int = -1
    epoch: int = 0
    name: str = "one"
    receipt: str = ""

    def wire(self):
        if any(type(v) is not str for v in (self.token, self.op, self.actor, self.name, self.receipt)):
            raise TypeError("Invalid text field")
        if not self.token or type(self.job) is not int or type(self.epoch) is not int:
            raise TypeError("Invalid identifier")
        return encode(asdict(self))


@dataclass(frozen=True)
class Entry:
    name: str
    ordinal: int
    status: str


class Register:
    def __init__(self):
        self.jobs = {}
        self.retired = False
        self.epoch = [0] * 3
        self.intents = {}
        self.original = {}
        self.applied = set()
        self.result = None

    def view(self):
        n = len(self.jobs)
        held = CAP * sum(x.status == "held" for x in self.jobs.values())
        spent = AWARD * len(self.applied)
        return dict(
            held=held, spent=spent, free=INITIAL-held-spent, retired=self.retired,
            risk=str(ALPHA * Fraction(n, n+1)), epoch=self.epoch.copy(),
            entries={job: asdict(item) for job, item in sorted(self.jobs.items())},
            use_count=len(self.applied),
        )

    def apply(self, command):
        if command.token in self.intents:
            self.result = "repeat" if command == self.intents[command.token] else "conflict"
        else:
            self.intents[command.token] = command
            self.result = self._step(command)
            self.original[command.token] = self.result
        return self.result

    def first_outcome(self, command):
        """Historical disposition only. A replay cannot authorize a second effect."""
        if command.token not in self.intents:
            return "unknown"
        if command != self.intents[command.token]:
            return "conflict"
        return self.original[command.token]

    def _step(self, c):
        if c.op == "barrier":
            return "read"
        if c.op == "withdraw" and c.actor == SOURCE:
            if self.retired:
                return "retired"
            self.retired = True
            for j, item in list(self.jobs.items()):
                status = {"held": "cancelled", "used": "stopped"}.get(item.status, item.status)
                self.jobs[j] = Entry(item.name, item.ordinal, status)
            return "withdrawn"
        if not 0 <= c.job < SLOTS or c.name not in ROOTS:
            return "malformed"
        group = c.job % 3
        epoch = self.epoch[group]
        if c.epoch != epoch:
            return "stale"
        if c.op == "handoff" and c.actor == "registry":
            self.epoch[group] += 1
            return "moved"
        if c.actor != owner(group, epoch):
            return "not-owner"
        if self.retired:
            return "retired"
        item = self.jobs.get(c.job)
        if c.op == "reserve":
            if item is not None:
                return "occupied"
            self.jobs[c.job] = Entry(c.name, len(self.jobs)+1, "held")
            return "reserved"
        if item is None or item.status != "held" or c.name != item.name:
            return "unavailable"
        if c.op == "cancel":
            self.jobs[c.job] = Entry(c.name, item.ordinal, "cancelled")
            return "cancelled"
        if c.op != "apply" or c.receipt != expected(c.job, c.name):
            return "rejected"
        if c.job in self.applied:
            raise RuntimeError("Duplicate use")
        self.jobs[c.job] = Entry(c.name, item.ordinal, "used")
        self.applied.add(c.job)
        return "adopted"


def owner(group, epoch):
    return f"owner-{group}-{epoch}"


def issue(token, action, job, epoch=0, name="one", receipt=""):
    return Event(token, action, owner(job % 3, epoch), job, epoch, name, receipt)


def replay(rows):
    state = Register()
    for raw in rows:
        state.apply(Event(**json.loads(raw)))
    return state


def submit(base, event, reachable=MEMBERS, *, cut=None):
    """A new coordinator opens the databases from scratch on every operation."""
    with Log(base, reachable) as log:
        entries = log.append(event.wire(), cut=cut)
    return replay(entries)
