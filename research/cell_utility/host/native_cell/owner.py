"""Trusted local embedding. Never hand a Controller, an approval or a native executable to a model."""
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
from secrets import token_hex
import subprocess

from host import LEARN, SHADOW
from host.adapter.live import VisibleRun
from host.adapter.receiver import decode
from neuro_joint.student_teacher_dual.session import Tap
from prefix import Q, encoded, root
from stream_owner import opaque, require


def check_matrix(counts):
    require(type(counts) is list and len(counts) == 5 and all(
        type(pair) is list and len(pair) == 2 and all(
            type(v) is int and 0 <= v <= 65536*511 for v in pair) for pair in counts), "numeric shape")
    return counts


def independent(turns):
    counts = [[0, 0] for _ in range(5)]
    for i, kind in enumerate(turns):
        state = 0 if not i else turns[i-1]+2*int(i > 1)
        counts[state][int(kind > 0)] += 1
    return counts


def expected(counts):
    return [((b+1)*Q+(a+b+2)//2)//(a+b+2) for a, b in counts]


class Native:
    """One protocol/binary identity per research database. Additional opt-in on each base lease."""
    def __init__(self, endpoint, worker):
        require(endpoint.cues is False, "structural profile only")
        self.endpoint = endpoint
        self.host = endpoint.host
        self.db = self.host._store.db
        self.worker = Path(worker).resolve(strict=True)
        self.code = sha256(self.worker.read_bytes()).hexdigest()
        self.policy = root(["native-kind-v1", endpoint.policy, self.code])
        with self.host._transaction():
            for stmt in (
                "CREATE TABLE IF NOT EXISTS cell_profile(k INTEGER PRIMARY KEY CHECK(k=1),"
                "policy TEXT NOT NULL, epoch INTEGER NOT NULL)",
                "CREATE TABLE IF NOT EXISTS cell_approval(id TEXT PRIMARY KEY, lease TEXT UNIQUE NOT NULL)",
                "CREATE TABLE IF NOT EXISTS cell_counts(unit TEXT PRIMARY KEY, lease TEXT NOT NULL,"
                "counts BLOB NOT NULL)",
                "CREATE TRIGGER IF NOT EXISTS cell_close AFTER DELETE ON leases BEGIN "
                "DELETE FROM cell_approval WHERE lease=OLD.id; END",
                "CREATE TRIGGER IF NOT EXISTS cell_remove AFTER DELETE ON cell_approval BEGIN "
                "DELETE FROM cell_counts WHERE lease=OLD.lease; "
                "UPDATE cell_profile SET epoch=epoch+1; END",
                "CREATE TRIGGER IF NOT EXISTS cell_bump AFTER INSERT ON cell_counts BEGIN "
                "UPDATE cell_profile SET epoch=epoch+1; END",
            ):
                self.db.execute(stmt)
            self.db.execute("INSERT OR IGNORE INTO cell_profile VALUES(1,?,0)", (self.policy,))
            self._epoch()

    def _epoch(self):
        [(policy, epoch)] = self.db.execute("SELECT policy,epoch FROM cell_profile")
        require(policy == self.policy, "policy mismatch")
        return epoch

    def _run(self, operation, payload):
        require(sha256(self.worker.read_bytes()).hexdigest() == self.code, "changed binary")
        proc = subprocess.run([self.worker], input=encoded({operation: payload}), timeout=10,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env={}, check=True)
        require(len(proc.stdout) <= 1024, "numeric packet")
        result = json.loads(proc.stdout)
        counts = check_matrix(result["counts"])
        truth = independent(payload) if operation == "Learn" else payload
        require(set(result) == {"counts", "q24"} and counts == truth and
                result["q24"] == expected(truth), "native numeric mismatch")
        return result

    def _base(self, source, lease, purpose):
        self._epoch()
        self.host._authorize(opaque(source), opaque(lease), purpose)
        ok = self.db.execute("SELECT 1 FROM adapter_consent WHERE id=? AND policy=?",
                             (opaque(lease), self.endpoint.policy)).fetchone()
        if not ok:
            raise PermissionError("missing adapter approval")

    def approve(self, source, lease, purpose, *, approved=False):
        require(approved is True and purpose in (LEARN, SHADOW), "separate Cell approval")
        with self.host._transaction():
            self._base(source, lease, purpose)
            token = token_hex(32)
            self.db.execute("INSERT INTO cell_approval VALUES(?,?)", (opaque(token), opaque(lease)))
        return token

    def revoke(self, approval):
        with self.host._transaction():
            return self.db.execute("DELETE FROM cell_approval WHERE id=?", (opaque(approval),)).rowcount

    def _authorize(self, grant, purpose):
        source, lease, extra = grant
        self._base(source, lease, purpose)
        if not self.db.execute("SELECT 1 FROM cell_approval WHERE id=? AND lease=?",
                               (opaque(extra), opaque(lease))).fetchone():
            raise PermissionError("missing Cell approval")

    def start(self, source, group, trial, agent, *, learn, approval):
        grant = source, learn, approval
        with self.host._transaction():
            self._authorize(grant, LEARN)
        channel = self.endpoint.start(source, group, trial, learn=learn)
        return VisibleRun.for_sdk(Recorder(channel, self, grant), agent)

    def consume(self, source, shadow, approval, *, barrier=None):
        """Never release a cached result on the authority of a pre-computation snapshot."""
        grant = source, shadow, approval
        with self.host._transaction():
            self._authorize(grant, SHADOW)
            epoch = self._epoch()
            counts = [[0, 0] for _ in range(5)]
            for raw, in self.db.execute("SELECT counts FROM cell_counts"):
                for row, delta in zip(counts, check_matrix(json.loads(raw)), strict=True):
                    row[0] += delta[0]
                    row[1] += delta[1]
            require(any(sum(row) for row in counts), "empty Cell")
        scores = self._run("Score", counts)["q24"]
        if barrier is not None:
            barrier()
        with self.host._transaction():
            self._authorize(grant, SHADOW)
            require(epoch == self._epoch(), "superseded Cell")
            return scores


class Recorder(Tap):
    """A temporary post-validation projection of the exact frames accepted by the structural tap."""
    def __init__(self, channel, owner, grant):
        super().__init__(channel)
        self.owner, self.grant = owner, grant
        self.turns = []

    def abort(self):
        self.turns.clear()
        super().abort()

    def check(self):
        self.channel.check()
        with self.owner.host._transaction():
            self.owner._authorize(self.grant, LEARN)

    @contextmanager
    def guarded(self):
        try:
            self.check()
            yield
        except BaseException:
            self.abort()
            raise

    def accept(self, raw):
        self.check()
        prior = self.channel.seq
        result = super().accept(raw)
        if self.channel.seq > prior:
            item = decode(raw)
            if item["kind"] in ("calls", "reply"):
                self.turns.append(min(item.get("count", 0), 2))
        return result

    def finish(self, *, success):
        self.check()
        if not success:
            return self.channel.finish(success=success)
        db = self.owner.db

        def contribute(unit, key):
            # Invoked inside Controller's pre-existing terminal transaction, not a nested transaction.
            self.owner._authorize(self.grant, LEARN)
            require(unit == self.channel._session._unit and key == opaque(self.grant[1]), "wrong unit")
            return encoded(self.owner._run("Learn", self.turns)["counts"])

        db.create_function("cell_observe", 2, contribute)
        try:
            db.execute("CREATE TEMP TRIGGER cell_commit AFTER INSERT ON main.seen BEGIN "
                       "INSERT INTO cell_counts VALUES(NEW.unit,NEW.owner,cell_observe(NEW.unit,NEW.owner)); END")
            try:
                return self.channel.finish(success=success)
            finally:
                db.execute("DROP TRIGGER temp.cell_commit")
        finally:
            db.create_function("cell_observe", 2, None)
