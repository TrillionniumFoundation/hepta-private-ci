"""Opt-in host callback. Only a trusted host may set grants and submit public actions."""
import hashlib
import struct
import subprocess
from threading import RLock


def bounded(x, n):
    if type(x) is not int or x < 0 or x >= n:
        raise ValueError("expected bounded integer")
    return x


class Observer:
    """Single-process shadow learning. No action dispatch, raw conversation, storage or network."""
    def __init__(self, binary, schema):
        if not isinstance(schema, bytes) or len(schema) != 32 or not any(schema):
            raise ValueError("bind a nonempty 32-byte schema digest")
        self.binary = binary
        self.schema = schema
        self.lock = RLock()
        self.rights = {}
        self.retired = {}
        self.active = {}
        self.pending = {}
        self.child = None
        self.closed = False
        self._reset()

    def _dispose(self):
        if self.child:
            self.child.stdin.close()
            self.child.wait()
            self.child.stdout.close()
            self.child = None

    def close(self):
        with self.lock:
            self.closed = True
            self._dispose()
            self.rights.clear()
            self.pending.clear()
            self.active.clear()

    def _read(self, n):
        msg = self.child.stdout.read(n)
        if len(msg) != n:
            raise RuntimeError("native observer halted")
        return msg

    def _reset(self):
        self._dispose()
        self.child = subprocess.Popen([self.binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.child.stdin.write(self.schema)
        self._send({k:v for k,v in self.active.items() if k not in self.pending})

    def _send(self, batch):
        self.child.stdin.write(struct.pack("<BI", 1, len(batch)))
        for (u,p,g,t), (x,a) in batch.items():
            name = hashlib.sha256(self.schema + struct.pack("<4I",u,p,g,t)).digest()
            self.child.stdin.write(struct.pack("<32sBQB",name,p,x,a))
        self.child.stdin.flush()
        self.last_count, self.model = struct.unpack("<I32s", self._read(36))

    def _open(self):
        if self.closed:
            raise RuntimeError("closed")

    @staticmethod
    def _id(user, source, generation):
        return bounded(user,2**31), bounded(source,256), bounded(generation,2**31)

    def decide(self, user, source, generation, role, allowed):
        with self.lock:
            self._open()
            u,p,g = self._id(user, source, generation)
            if role not in ("user","provider") or type(allowed) is not bool:
                raise ValueError("explicit independent decisions required")
            if g <= self.retired.get((u,p),-1):
                if not allowed:
                    return
                raise PermissionError("retired")
            if any(pair[:2] == (u,p) and pair[2] != g for pair in self.rights):
                raise PermissionError("close prior generation first")
            if allowed:
                self.rights.setdefault((u,p,g),set()).add(role)
                return
            self.rights.pop((u,p,g),None)
            self.retired[u,p] = g
            self.active = {k:v for k,v in self.active.items() if k[:3] != (u,p,g)}
            self.pending = {k:v for k,v in self.pending.items() if k[:3] != (u,p,g)}
            self._reset()

    def _require(self, key):
        self._open()
        if self.rights.get(key) != {"user","provider"}:
            raise PermissionError("not enabled for this purpose")

    def predict(self, user, source, generation, bits):
        with self.lock:
            self._require(self._id(user,source,generation))
            bounded(bits,1<<61)
            if not self.last_count:
                return None
            self.child.stdin.write(struct.pack("<BQ",2,bits))
            self.child.stdin.flush()
            return int.from_bytes(self._read(1),'little')

    def observe(self, user, source, generation, event, bits, action):
        """Imitation only. The event is a finalized externally visible first action."""
        with self.lock:
            key = self._id(user,source,generation)
            self._require(key)
            row = key + (bounded(event,2**31),)
            value = bounded(bits,1<<61), bounded(action,27)
            if row in self.active:
                if self.active[row] != value:
                    raise ValueError("conflicting observation")
                return False
            if len(self.active) >= 65536:
                raise OverflowError("window full")
            self.active[row] = self.pending[row] = value
            return True

    def flush(self):
        with self.lock:
            self._open()
            if self.pending:
                self._send(self.pending)
                self.pending.clear()
            if self.last_count != len(self.active):
                raise RuntimeError("accounting mismatch")
            return self.last_count, self.model.hex()
