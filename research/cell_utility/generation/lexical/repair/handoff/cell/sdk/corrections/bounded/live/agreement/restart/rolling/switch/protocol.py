"""Purpose-bound receiver in a fresh interpreter. No SDK script or original trajectory argument."""
from collections import Counter
from contextlib import closing
import json
from struct import Struct, error as StructError
import subprocess
import sys
from time import perf_counter_ns as now
from unittest.mock import patch

from host import Controller, SHADOW
from host.adapter.receiver import Endpoint
from host.native_cell.owner import Native, expected, check_matrix
from host.native_cell.utility.reader import catalog
from prefix import encoded
from stream_owner import require, opaque
from .codec import model, decode, rows

SIZE, HEADER, REF = Struct(">I"), Struct(">HBBH"), Struct(">HBB")
PURPOSE = "local-public-structure-decode-v1"
OK, DENY = b"K", b"N"


class Metered(Native):
    def __init__(self, *args):
        super().__init__(*args)
        self.work = Counter()

    def _run(self, operation, payload):
        original = subprocess.run

        def logged(*args, **kwargs):
            tick = now()
            result = original(*args, **kwargs)
            self.work.update({operation+"_ns": now()-tick, operation+"_processes": 1,
                              operation+"_in": len(kwargs["input"]), operation+"_out": len(result.stdout)})
            return result

        with patch.object(subprocess, "run", logged):
            return super()._run(operation, payload)


def permit(owner, grant, approved=False):
    require(approved is True, "no coding or separate consumption consent")
    with owner.host._transaction():
        owner._authorize(grant, SHADOW)
        owner.db.execute("CREATE TABLE IF NOT EXISTS approved_codec(reader TEXT PRIMARY KEY, purpose TEXT)")
        owner.db.execute("INSERT INTO approved_codec VALUES (?,?)", (opaque(grant[2]), PURPOSE))


def current(owner, grant):
    # Only inside the Controller transaction. Validate the extra purpose before returning anything.
    owner._authorize(grant, SHADOW)
    row = owner.db.execute("SELECT purpose FROM approved_codec WHERE reader=?", (opaque(grant[2]),)).fetchone()
    require(row == (PURPOSE,), "no codec permit")
    instance, revision, _, digest = owner.host._store._read()
    return [owner.policy, instance, revision, digest, owner._epoch()]


def readout(owner, grant):
    with owner.host._transaction():
        version = current(owner, grant)
        counts = [[0, 0] for _ in range(5)]
        for raw, in owner.db.execute("SELECT counts FROM cell_counts"):
            for i, pair in enumerate(check_matrix(json.loads(raw))):
                for j in (0, 1):
                    counts[i][j] += pair[j]
    q = owner.consume(*grant)
    with owner.host._transaction():
        require(current(owner, grant) == version and q == expected(counts), "not the same model")
    return version, q, counts


def get(stream):
    head = stream.read(4)
    require(len(head) == 4, "incomplete envelope")
    size, = SIZE.unpack(head)
    require(0 < size <= 1_000_000, "bounded envelope")
    data = stream.read(size)
    require(len(data) == size, "incomplete packet")
    return data


def put(stream, raw):
    stream.write(SIZE.pack(len(raw))+raw)
    stream.flush()


class Consumer:
    def __init__(self):
        self.owners, self.models, self.consumed, self.stats = {}, {}, {}, Counter()
        self.staged = None

    def close(self):
        for owner, _ in self.owners.values():
            owner.host.close()

    def attach(self, config):
        require(config["approved"] is True and config["purpose"] == PURPOSE, "explicit consumption purpose")
        key = config["name"]
        require(key not in self.owners, "partition already assigned")
        host = Controller(config["path"], config["domain"])
        try:
            owner = Metered(Endpoint(host, catalog(config["domain"])), config["worker"])
            grant = config["shadow"]
            with host._transaction():
                current(owner, grant)
        except BaseException:
            host.close()
            raise
        self.owners[key] = owner, grant
        return OK

    def bind(self, key, name, version, proposed):
        require(key not in self.models, "bound slot is immutable")
        owner, grant = self.owners[name]
        stamp, q, counts = readout(owner, grant)
        require(version == stamp and q == proposed, "independent Q24 or partition mismatch")
        self.models[key] = name, stamp, q, counts
        return OK

    def access(self, ref, callback):
        key, kind, lane = ref
        require(lane in (0, 1), "unsupported receipt lane")
        name, version, q, counts = self.models[key]
        owner, grant = self.owners[name]
        with owner.host._transaction():
            require(current(owner, grant) == version, "stale slot")
            return callback(model(kind, q, counts))

    def commit(self, ref, wire, windows):
        def prepare(_):
            if ref in self.consumed:
                require(self.consumed[ref][0] == wire, "conflicting delivery")
                return None
            symbols = bytes(y for _, y in rows(windows))
            counts = Counter(deliveries=1, windows=len(windows), events=len(symbols),
                             calls=len(symbols)-len(windows), parallel=symbols.count(2))
            return symbols, counts
        pending = self.access(ref, prepare)
        # The final lease check on exit of _transaction must itself have succeeded.
        if pending is None:
            return b"D"+bytes([ref[-1]])
        symbols, delta = pending
        self.consumed[ref] = (wire, symbols)
        self.stats.update(delta)
        return OK+bytes([ref[-1]])

    def accept(self, data):
        action, body = data[:1], data[1:]
        if action == b"I":
            return self.attach(json.loads(body))
        if action == b"B":
            return self.bind(*json.loads(body))
        if action in (b"P", b"S"):
            key, kind, lane, count = HEADER.unpack(body[:HEADER.size])
            ref = (key, kind, lane)
            windows = self.access(ref, lambda values: decode(count, body[HEADER.size:], values))
            if action == b"S":
                require(self.staged is None and ref not in self.consumed, "no additional in-flight work")
                self.staged = ref, body, windows
                return OK
            return self.commit(ref, body, windows)
        if action == b"F":
            pending, self.staged = self.staged, None
            require(pending is not None, "nothing awaiting release")
            return self.commit(*pending)
        if action == b"V":
            ref = REF.unpack(body)
            return self.access(ref, lambda _: OK+self.consumed[ref][1])
        if data == b"T":
            return encoded(dict(self.stats))
        if data == b"Z":
            require(self.staged is None, "unsettled proposal")
            return encoded(dict(stats=self.stats, work=sum((m.work for m, _ in self.owners.values()), Counter())))
        raise ValueError("unknown instruction")


def main():
    with closing(Consumer()) as service:
        while True:
            message = get(sys.stdin.buffer)
            try:
                result = service.accept(message)
            except (PermissionError, ValueError, KeyError, StructError):
                result = DENY
            put(sys.stdout.buffer, result)
            if message == b"Z":
                return


if __name__ == "__main__":
    main()
