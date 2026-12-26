"""Sparse conditional counts plus explicit in-flight state."""
from base64 import b64decode, b64encode
from collections import Counter
import json
import zlib

from ........telemetry.model import Predict
from .....stream import FIELDS, require
from ....wire import Worker
from ...durable import WIDTH
from ...engine import REPORT
from .. import snapshot

NAMES = ("existing", "compact", "delta")
VERSION = {k: snapshot.VERSION if k == "existing" else snapshot.VERSION+"/"+k+"1" for k in NAMES}
KEYS = ("snapshot", "metrics", *("m"+str(i) for i in range(14)))
ORIGINAL = snapshot.record


def sparse(model, method):
    data = bytearray()
    for h in range(8):
        row = model.values.get((method, h))
        if row is not None:
            for j, mass in enumerate(row):
                if mass:
                    require(mass > 0, "negative count")
                    data.append(7*h+j)
                    while mass >= 128:
                        data.append(128+mass % 128)
                        mass >>= 7
                    data.append(mass)
    return bytes(data)


def rebuilt(columns):
    require(len(columns) == 14, "all method columns required")
    model = Predict("history", None)
    for m, data in enumerate(columns):
        cursor, last = 0, -1
        while cursor < len(data):
            slot = data[cursor]
            require(last < slot < 56, "conditional slot")
            last = slot
            cursor += 1
            size = shift = 0
            while True:
                require(cursor < len(data), "count")
                token = data[cursor]
                cursor += 1
                size += (token & 127) << shift
                if token < 128:
                    break
                shift += 7
            require(size > 0, "zero written")
            h, y = divmod(slot, 7)
            model.values[m, h][y] = size
            model.counts[m][y] += size
            model.all[y] += size
    return model


def columns(model):
    return tuple(sparse(model, i) for i in range(14))


def window(worker):
    data = bytearray(worker.kt.last.get(m, 7) for m in range(14))
    for methods, predictions in worker.open:
        data.extend(m+16*p for m, p in zip(methods, predictions, strict=True))
        data[-1] |= 128
    return bytes(data)


def report(worker):
    return REPORT.pack(*(worker.stats[k] for k in FIELDS))


def blocks(worker):
    return (window(worker), report(worker), *columns(worker.kt))


def restore(parts):
    header, scores, *bodies = parts
    require(len(header) >= 14, "history")
    worker = Worker(WIDTH)
    worker.kt = rebuilt(bodies)
    for m, value in enumerate(header[:14]):
        require(value <= 7, "last value")
        if value < 7:
            worker.kt.last[m] = value
    methods, predicted = [], []
    for token in header[14:]:
        p, m = divmod(token & 127, 16)
        require(p < 7 and m < 14, "current batch")
        methods.append(m)
        predicted.append(p)
        if token & 128:
            worker.open.append((tuple(methods), tuple(predicted)))
            methods.clear()
            predicted.clear()
    require(not methods and len(worker.open) <= WIDTH, "unfinished batch")
    worker.stats = Counter(dict(zip(FIELDS, REPORT.unpack(scores), strict=True)))
    require(sum(worker.kt.all) == worker.stats["events"], "event count")
    require(blocks(worker) == tuple(parts), "lossless projection")
    return worker


def encode(client, index, interval):
    require(not (client.ready or client.closed or client.pending or client.flight or client.batches
                 or client.labels or client.masses), "unconfirmed boundary")
    require(client.confirmed == client.control["events"] and client.total["trials"] % interval == 0,
            "not a checkpoint")
    counts = columns(client.kt)
    require(counts == columns(client.shadow), "unconfirmed statistics")
    # There is no outstanding proposal. The next request begins with a reset.
    data = dict(version=snapshot.VERSION, interval=interval, i=index, seq=client.link.seq,
                sparse=[b64encode(blob).decode("ascii") for blob in counts],
                total=client.total, control=client.control, waits=sorted(client.waits.items()),
                confirmed=client.confirmed, cost=client.link.cost, op="E", reply="K")
    return zlib.compress(json.dumps(data, sort_keys=True, separators=(",", ":")).encode(), 1)


def record(db, interval):
    index, seq, trial, base = ORIGINAL(db, interval)
    if base:
        model = rebuilt([b64decode(v) for v in base["sparse"]])
        require(sum(model.all) == base["confirmed"], "checkpoint count")
        copy = snapshot.model_copy(model)
        base.update(model=copy, shadow=copy)
    return index, seq, trial, base
