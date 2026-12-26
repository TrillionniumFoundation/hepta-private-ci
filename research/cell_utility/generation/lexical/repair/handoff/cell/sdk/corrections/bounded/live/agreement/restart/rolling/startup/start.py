"""The supervisor will not dispatch until three stopped-state reports agree."""
from time import perf_counter_ns, process_time_ns

from ...durable import Refused, inspect, SIDES
from .. import engine
from ..host import client, storage
from ..sole import authority
from . import workers as w

CASES = ("twice_serial", "once_serial", "twice_parallel", "once_parallel")


def header(root):
    db = storage.host_db(root)
    try:
        scope, version, disabled = db.execute("SELECT scope,version,disabled FROM meta").fetchone()
        row = db.execute("SELECT i,length(op),result IS NULL FROM last WHERE id=1").fetchone()
    finally:
        db.close()
    peers = inspect(root)
    if tuple(p[0] for p in peers) != SIDES or any(p[1] != scope for p in peers):
        raise Refused("different scopes")
    if disabled or any(p[3] for p in peers):
        storage.stop(root, "input")
        raise Refused("withdrawn")
    if version != authority.HOST_VERSION or any(p[2] != authority.NEW for p in peers):
        raise Refused("unsupported versions")
    if not row or row[0] < 0 or row[1] is None or bool(row[0]) != bool(row[1]) or not row[2]:
        raise Refused("invalid admission row")
    return row[0]


def check(h, i, c, a, r, actual, known):
    p, s, d = h-i, a-c, r-a
    if p not in (0, 1) or not 0 <= s <= p or not 0 <= d <= p or actual < known:
        raise Refused("inconsistent progress")
    return p, s, d


def ready(pipe, size, timings, name):
    data = pipe.recv_bytes()
    if len(data) != size+w.TIME.size:
        raise Refused(name+" unavailable")
    wall, cpu = w.TIME.unpack(data[size:])
    timings[name+"_init_ns"] = wall
    timings[name+"_init_cpu"] = cpu
    timings["ready_bytes"] += len(data)
    return data[:size]


class Endpoint:
    close = engine.CheckpointPair.close
    failed = False


class Channel(client.Host):
    def __init__(self, root, case):
        if case not in CASES:
            raise ValueError("unknown startup mode")
        start, cpu = perf_counter_ns(), process_time_ns()
        self.unlocked = False
        self.failed, self.fault, self.detail = False, "none", None
        self.stats = costs = dict(ready_bytes=0)
        workers, pipes = [], []

        def pipe():
            both = engine.CTX.Pipe(duplex=False)
            pipes.extend(both)
            return both

        def launch(target, args):
            item = engine.CTX.Process(target=target, args=args)
            item.start()
            workers.append(item)
            return item

        try:
            self.admitted = header(root)
            first = perf_counter_ns()
            duplicate = authority.inspect_prefix(root, "sole") if case.startswith("twice") else None
            costs["header_ns"] = first-start
            costs["extra_check_ns"] = perf_counter_ns()-first if duplicate is not None else 0
            prepared = perf_counter_ns()
            costs["preflight_cpu"] = process_time_ns()-cpu
            parallel = case.endswith("parallel")
            self.endpoint = ep = Endpoint()
            host_in, ep.to_sender = pipe()
            ep.from_sender, host_out = pipe()
            request, tx = pipe()
            rx, reply = pipe()
            seen, announce = pipe()
            source, self.tx = pipe()
            self.rx, target = pipe()
            args = (root, self.admitted, source, target, ep.to_sender, ep.from_sender)
            ep.reader = launch(w.reader, (root, request, reply, announce))
            ep.sender = launch(w.sender, (root, host_in, host_out, tx, rx))
            for end in (request, tx, rx, reply, announce, host_in, host_out):
                end.close()
            if parallel:
                self.child = launch(w.host, args)
                source.close()
                target.close()
            data = ready(ep.from_sender, engine.START.size+w.PAIR.size, costs, "sender")
            ep.known, ep.reused, ep.confirmed = engine.START.unpack(data[:engine.START.size])
            c, a = w.PAIR.unpack(data[engine.START.size:])
            data = ready(seen, 1+w.PAIR.size, costs, "reader")
            seen.close()
            if data[:1] != b"K":
                raise Refused("reader unavailable")
            r, actual = w.PAIR.unpack(data[1:])
            pair_ready = perf_counter_ns()
            if not parallel:
                self.child = launch(w.host, args)
                source.close()
                target.close()
            if ready(self.rx, 1, costs, "host") != b"K":
                raise Refused("host unavailable")
            received = perf_counter_ns()
            self.prefix = check(self.admitted, ep.known, c, a, r, actual, ep.confirmed)
            if duplicate is not None and duplicate != self.prefix:
                raise Refused("cross-check disagreement")
            if not all(item.is_alive() for item in workers):
                raise Refused("worker lost before admission")
            self.pending = bool(self.prefix[0])
            self.unlocked = True
            self.ready_ns = perf_counter_ns()-start
            costs.update(pair_ns=pair_ready-prepared, rest_ns=received-pair_ready, ready_ns=self.ready_ns,
                         supervisor_cpu=process_time_ns()-cpu)
        except BaseException as exc:
            for item in workers:
                if item.is_alive():
                    item.terminate()
            for end in pipes:
                end.close()
            for item in workers:
                item.join()
                item.close()
            if isinstance(exc, (OSError, EOFError, ValueError)) and not isinstance(exc, Refused):
                raise Refused("incomplete startup") from exc
            raise

    def step(self, index, op=None):
        if not self.unlocked or (self.pending and (op is not None or index != self.admitted)):
            raise Refused("restore last admission before new input")
        result = super().step(index, op)
        if self.pending:
            if not result:
                self.unlocked = False
                raise Refused("admission could not be recovered")
            self.pending = False
        return result

    def close(self):
        self.unlocked = False
        return super().close()
