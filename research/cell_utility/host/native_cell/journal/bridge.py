"""Single-owner derived journal. Never release a previous decision on stale consent."""
from collections import Counter
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path
from secrets import token_hex
import subprocess
import sys
from time import perf_counter_ns

from host import Controller, LEARN, SHADOW
from host.adapter.receiver import Endpoint
from host.native_cell.exercise import CATALOG
from host.native_cell.owner import Native, check_matrix, independent
from host.native_cell.utility.replay import enroll
from prefix import encoded, root
from stream_owner import require, opaque

METHOD = "search_direct_flight"
PURPOSE = "offline-public-pair-S-first-visible-length-v1"


def one_vote(raw):
    table = check_matrix(json.loads(raw))
    if table == independent([1, 0]):
        return "S"
    require(table == independent([1, 1, 0]), "unapproved episode shape")
    return "D"


def majority(votes):
    return "D" if votes.count("D") > votes.count("S") else "S"


@dataclass(frozen=True)
class Choice:
    version: str
    action: str
    checkpoint: str
    calls: int
    replayed: int
    revision: int


def advance(cell, folder, generation, votes, meter, *, mode="Advance"):
    if mode != "ReplayOnly":
        folder.mkdir(mode=0o700, exist_ok=True)
    start = perf_counter_ns()
    packet = encoded(dict(votes=votes, generation=generation,
                          mode=mode))
    process = subprocess.run([cell, folder], input=packet, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, check=True, timeout=20, env={})
    meter.update(rust_processes=1, rust_ns=perf_counter_ns()-start,
                 to_cell=len(packet), from_cell=len(process.stdout))
    require(len(process.stdout) <= 512, "Cell reply size")
    reply = json.loads(process.stdout)
    require(set(reply) == {"decision", "checkpoint", "calls", "replayed", "revision"}
            and reply["decision"] == majority(votes)
            and reply["revision"] == 1+2*len(votes) == reply["calls"]+reply["replayed"]
            and len(bytes(reply["checkpoint"])) == 32, "Cell path disagrees with oracle")
    meter.update(inferred=reply["calls"], hits=reply["replayed"])
    return reply


class Owner(Native):
    """Dedicated scratch store. Project only its committed S-first SDK episodes."""
    def __init__(self, host, path, worker, cell, create):
        super().__init__(Endpoint(host, {**CATALOG, METHOD: METHOD}), worker)
        self.path = Path(path).resolve()
        self.cell = Path(cell).resolve(strict=True)
        self.cell_code = sha256(self.cell.read_bytes()).hexdigest()
        self.context = root([PURPOSE, self.policy, self.cell_code])
        self.meter = Counter()
        with host._transaction():
            if create:
                self.db.execute("CREATE TABLE experiment(profile TEXT, nonce TEXT, cycle INTEGER)")
                self.db.execute("INSERT INTO experiment VALUES(?,?,0)", (self.context, token_hex(32)))
                self.db.execute("CREATE TABLE permit(id TEXT PRIMARY KEY, use TEXT)")
                self.db.execute("CREATE TABLE claimed(task TEXT PRIMARY KEY)")
                self.db.execute("CREATE TABLE issued(version TEXT PRIMARY KEY, action TEXT,"
                                " checkpoint TEXT, revision INTEGER)")
                self.db.execute("CREATE TRIGGER supersede AFTER INSERT ON cell_counts BEGIN "
                                "DELETE FROM issued; END")
                self.db.execute("CREATE TRIGGER forget AFTER DELETE ON cell_approval BEGIN "
                                "DELETE FROM permit WHERE id=OLD.id; DELETE FROM issued; END")
                self.db.execute("CREATE TRIGGER rotate AFTER DELETE ON cell_counts BEGIN "
                                "UPDATE experiment SET cycle=cycle+1; DELETE FROM issued; END")
            self._generation()

    def _generation(self):
        [(profile, nonce, cycle)] = self.db.execute("SELECT * FROM experiment")
        require(profile == self.context, "wrong binary or purpose")
        return root([profile, nonce, cycle])

    def _run(self, operation, payload):
        require(operation == "Learn" and payload in ([1, 0], [1, 1, 0]), "teaching shape")
        start = perf_counter_ns()
        result = super()._run(operation, payload)
        self.meter.update(teacher_processes=1, teacher_ns=perf_counter_ns()-start,
                          to_teacher=len(encoded({operation: payload})), from_teacher=len(encoded(result)))
        return result

    def allow(self, use, *, approved=False):
        require(approved is True and use in (LEARN, SHADOW), "explicit extra local purpose")
        grant = enroll(self, use)
        with self.host._transaction():
            super()._authorize(grant, use)
            self.db.execute("INSERT INTO permit VALUES(?,?)", (opaque(grant[2]), use))
        return grant

    def _authorize(self, grant, purpose):
        super()._authorize(grant, purpose)
        if not self.db.execute("SELECT 1 FROM permit WHERE id=? AND use=?",
                               (opaque(grant[2]), purpose)).fetchone():
            raise PermissionError("missing local experiment permit")

    def _state(self, grant):
        self._authorize(grant, SHADOW)
        generation = self._generation()
        votes = "".join(one_vote(raw) for raw, in self.db.execute(
            "SELECT counts FROM cell_counts ORDER BY rowid"))
        require(len(votes) <= 16, "fixture bound")
        version = root([generation, self._epoch(), opaque(grant[2]), votes])
        return version, generation, votes

    def inspect(self, grant):
        with self.host._transaction():
            return self._state(grant)

    def project(self, grant, *, barrier=None, replay=False):
        version, generation, votes = self.inspect(grant)
        require(sha256(self.cell.read_bytes()).hexdigest() == self.cell_code, "changed executable")
        reply = advance(self.cell, self.path.parent/generation, generation, votes, self.meter,
                        mode="ReplayOnly" if replay else "Advance")
        if barrier:
            barrier()
        choice = Choice(version, reply["decision"], bytes(reply["checkpoint"]).hex(),
                        reply["calls"], reply["replayed"], reply["revision"])
        with self.host._transaction():
            require(self._state(grant)[0] == version, "stale after compute")
            if not replay:
                self.db.execute("INSERT OR IGNORE INTO issued VALUES(?,?,?,?)",
                                (version, choice.action, choice.checkpoint, choice.revision))
            self._check(grant, choice)
        return choice

    def _check(self, grant, choice):
        require(self._state(grant)[0] == choice.version, "stale before application")
        saved = self.db.execute("SELECT action,checkpoint,revision FROM issued WHERE version=?",
                                (choice.version,)).fetchone()
        require(saved == (choice.action, choice.checkpoint, choice.revision), "unissued decision")

    def current(self, grant, choice):
        with self.host._transaction():
            self._check(grant, choice)

    def reopen(self, grant):
        start = perf_counter_ns()
        data = encoded(dict(path=str(self.path), worker=str(self.worker), cell=str(self.cell),
                            grant=grant))
        proc = subprocess.run([sys.executable, "-B", "-m", __package__+".bridge"], input=data,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              timeout=30, check=True)
        response = json.loads(proc.stdout)
        self.meter.update(reopen_ns=perf_counter_ns()-start, to_reader=len(data),
                          from_reader=len(proc.stdout), reader_processes=1)
        self.meter.update(response["meter"])
        choice = Choice(**response["choice"])
        require(choice.calls == 0, "unexpected inference on recovery")
        self.current(grant, choice)
        return choice

    def claim(self, grant, choice, task, *, approved=False):
        require(approved is True, "explicit read approval")
        with self.host._transaction():
            self._check(grant, choice)
            require(self.db.execute("INSERT OR IGNORE INTO claimed VALUES(?)",
                                    (opaque(task),)).rowcount == 1, "already claimed")


@contextmanager
def opened(path, worker, cell, *, create=False):
    with closing(Controller(path, "airline", create=create)) as host:
        yield Owner(host, path, worker, cell, create)


if __name__ == "__main__":
    request = json.loads(sys.stdin.buffer.read(8192))
    with opened(request["path"], request["worker"], request["cell"]) as owner:
        result = owner.project(request["grant"], replay=True)
        sys.stdout.buffer.write(encoded(dict(choice=asdict(result), meter=owner.meter)))
