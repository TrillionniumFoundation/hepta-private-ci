"""Single trusted offline host. The second reader requires its own per-lease consent."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from secrets import token_hex
import subprocess
from time import perf_counter_ns

from host import LEARN, SHADOW
from prefix import encoded, root
from stream_owner import opaque, require


class Pair:
    def __init__(self, owner, executable, *, create=False):
        self.owner, self.db = owner, owner.db
        self.executable = Path(executable).resolve(strict=True)
        self.code = sha256(self.executable.read_bytes()).hexdigest()
        self.meter = Counter()
        if create:
            with owner.host._transaction():
                self.db.execute("CREATE TABLE agent_access(id TEXT PRIMARY KEY,"
                                " purpose TEXT, binary TEXT, nonce TEXT)")
                self.db.execute("CREATE TABLE agent_ack(generation TEXT PRIMARY KEY,"
                                " revision INTEGER, checkpoint BLOB, action TEXT, version TEXT)")
                self.db.execute("CREATE TRIGGER unpair AFTER DELETE ON cell_approval BEGIN "
                                "DELETE FROM agent_access WHERE id=OLD.id; END")
                self.db.execute("CREATE TRIGGER abandon AFTER DELETE ON cell_counts BEGIN "
                                "DELETE FROM agent_ack; END")

    def allow(self, grant, purpose, *, approved=False):
        require(approved is True, "independent module consent")
        with self.owner.host._transaction():
            self.owner._authorize(grant, purpose)
            if purpose == LEARN:
                require(not self.db.execute("SELECT 1 FROM cell_counts WHERE lease=?",
                                            (opaque(grant[1]),)).fetchone(), "no retrospective access")
            self.db.execute("INSERT INTO agent_access VALUES(?,?,?,?)",
                            (opaque(grant[2]), purpose, self.code, token_hex(32)))

    def remove(self, grant):
        with self.owner.host._transaction():
            require(self.db.execute("DELETE FROM agent_access WHERE id=?",
                                    (opaque(grant[2]),)).rowcount == 1, "missing approval")

    def _view(self, grant, choice):
        self.owner._check(grant, choice)
        version, origin, votes = self.owner._state(grant)
        access = self.db.execute("SELECT nonce FROM agent_access "
                                 "WHERE id=? AND purpose=? AND binary=?",
                                 (opaque(grant[2]), SHADOW, self.code)).fetchone()
        if not access:
            raise PermissionError("reader has no module grant")
        # The teaching grant must predate its episode. The harness admits no
        # other producer on this temporary host.
        sources = list(self.db.execute(
            "SELECT m.nonce FROM cell_counts c JOIN cell_approval a ON a.lease=c.lease "
            "JOIN agent_access m ON a.id=m.id WHERE m.purpose=? AND m.binary=? ORDER BY c.rowid",
            (LEARN, self.code)))
        if len(sources) != len(votes):
            raise PermissionError("source has no module grant")
        generation = root(["actual-owner-v1", self.code, origin, access[0]])
        ack = self.db.execute("SELECT revision,checkpoint,action,version FROM agent_ack "
                              "WHERE generation=?", (generation,)).fetchone()
        return generation, votes, version, ack

    def view(self, grant, choice):
        with self.owner.host._transaction():
            return self._view(grant, choice)

    def _run(self, generation, seq, checkpoint, command):
        require(sha256(self.executable.read_bytes()).hexdigest() == self.code, "changed module")
        path = self.owner.path.parent/generation
        if seq == 0:
            path.mkdir(mode=0o700, exist_ok=True)
        packet = encoded(dict(generation=generation, sequence=seq, checkpoint=list(checkpoint),
                              command=command))
        start = perf_counter_ns()
        proc = subprocess.run([self.executable, path], input=packet, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, env={}, timeout=20)
        read = int(command == "read")
        self.meter.update(processes=1, wall_ns=perf_counter_ns()-start, sent=len(packet),
                          received=len(proc.stdout), refused=int(proc.returncode != 0))
        proc.check_returncode()
        require(len(proc.stdout) <= 512, "reply size")
        reply = json.loads(proc.stdout)
        decision, value = reply["decision"], bytes(reply["checkpoint"])
        require(len(value) == 32 and reply["sequence"] == seq+1-read, "anchor sequence")
        if read:
            require(value == checkpoint and decision is None, "recovery must not predict")
        else:
            require(value != checkpoint and decision in ("S", "D"), "no signal")
        self.meter.update(recoveries=read, ticks=1-read)
        return seq+1-read, value, decision

    def sync(self, grant, choice, *, barrier=None):
        snapshot = self.view(grant, choice)
        generation, votes, version, ack = snapshot
        seq, checkpoint, action, _ = ack or (0, bytes(32), None, None)
        stream = "?"+"".join(v+"?" for v in votes)
        require(seq <= len(stream) == choice.revision, "unexpected progress")
        if seq == len(stream):
            self._run(generation, seq, checkpoint, "read")
            self.current(grant, choice)
            return
        for command in stream[seq:]:
            require(snapshot == self.view(grant, choice), "approval changed")
            seq, checkpoint, action = self._run(generation, seq, checkpoint, command)
        if barrier:
            barrier()
        require(action == choice.action, "Neuron disagrees with Cell")
        with self.owner.host._transaction():
            require(snapshot == self._view(grant, choice), "obsolete at release")
            self.db.execute("INSERT OR REPLACE INTO agent_ack VALUES(?,?,?,?,?)",
                            (generation, seq, checkpoint, action, version))

    def current(self, grant, choice):
        _, _, version, ack = self.view(grant, choice)
        require(ack and (ack[0], ack[2], ack[3]) == (choice.revision, choice.action, version),
                "no matched durable decision")

    def claim(self, grant, choice, task, *, approved=False):
        require(approved is True, "explicit local application")
        self.current(grant, choice)
        generation, _, _, ack = self.view(grant, choice)
        self._run(generation, ack[0], ack[1], "read")
        self.current(grant, choice)
        self.owner.claim(grant, choice, task, approved=approved)
