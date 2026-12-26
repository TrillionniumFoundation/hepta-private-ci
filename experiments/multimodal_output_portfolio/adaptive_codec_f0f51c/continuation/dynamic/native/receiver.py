"""Parse a self-delimiting paid history and deliver files from the available packets only."""

import argparse
import hashlib
import io
import json
import os
import sys
from pathlib import Path

import causal_wire as cw
import numpy as np
import optimum
import receive as single
import reservation as pr
import torch
from quantize_ieo import FILES

import dispatcher as dp

HERE = Path(__file__).resolve().parent
REFERENCE = HERE / "reference_v1.json"
PRIOR = Path(single.__file__).with_name("deliveries_v1.json")


def frozen_template(raw, plans):
    meta = json.loads(REFERENCE.read_text())
    if (
        len(raw) != 24576
        or meta["bytes"] != len(raw)
        or meta["dtype"] != "<f8"
        or meta["shape"] != [32, 32, 3]
        or hashlib.sha256(raw).hexdigest() != meta["training_template"]
    ):
        raise ValueError("invalid no-image template")
    for tag in ("P", "G"):
        offset = plans[tag, 384].fixed.astype("<f8", copy=False).tobytes()
        if hashlib.sha256(offset).hexdigest() != meta["codec_offset"]:
            raise ValueError("invalid codec offset")
    return np.frombuffer(raw, dtype="<f8").reshape(32, 32, 3)


def consume(stream, count):
    raw = stream.read(count)
    if len(raw) != count:
        raise ValueError("truncated transmission")
    return raw


def parse(stream, fn, table, header):
    b, idx = divmod(header, 64)
    if b >= 4 or idx > 1:
        raise ValueError("bad header")
    key = optimum.TICK + idx
    slot = spent = 0
    path = ()
    packets = []
    failed = False
    while True:
        selected, mode, code = dp.decode(dp.call(fn, table, b, key, slot))
        if selected != idx or mode not in "EL":
            raise ValueError("wrong plan")
        if not packets:
            packets.append(consume(stream, 64 if mode == "E" else 16))
        if code < 99:
            action = pr.MENU[code]
            revisions = sum(g != 0 for g in action.source)
            if path != action.path or spent + revisions > 8:
                raise ValueError("out-of-budget terminal")
            return mode, path, code, packets
        if failed or not 200 <= code <= 203:
            raise ValueError("unexpected continuation")
        g = 1 + (code - 200) // 2
        read = bool(code & 1)
        if g in path or spent + 2 * g > 8:
            raise ValueError("duplicate or over-budget")
        spent += 2 * g
        msg = consume(stream, 1)[0]
        if msg not in ((0, 2, 3) if read else (0, 1)):
            raise ValueError("invalid feedback message")
        slot = 4 * slot + 1 + msg
        if not msg:
            failed = True
        else:
            packets.append(consume(stream, 64 if cw.still(mode, g) else 16))
            path = (*path, g)


@torch.inference_mode()
def serve(fn, table, model, plans, template, raw, batch):
    data = io.BytesIO(raw)
    parsed = []
    while True:
        header = data.read(1)
        if not header:
            break
        parsed.append(parse(data, fn, table, header[0]))
    if not parsed or not 1 <= batch <= 128:
        raise ValueError("empty input or batch")
    result = [None] * len(parsed)
    for mode, path in sorted({(r[0], r[1]) for r in parsed}):
        ids = [i for i, row in enumerate(parsed) if row[:2] == (mode, path)]
        for first in range(0, len(ids), batch):
            subset = ids[first : first + batch]
            routes = {}
            state = None
            for t, g in enumerate((0, *path)):
                wire = tuple(parsed[i][3][t] for i in subset)
                state, out = cw.receive(plans, model, template, mode, g, wire, state)
                routes[pr.PATHS.index(path[:t])] = out
            for j, i in enumerate(subset):
                row = {k: single.split(x, j) for k, x in routes.items()}
                result[i] = single.frame(FILES.encode(FILES.combine(row, parsed[i][2])))
    return result


def run(library, snapshot, name, encoded, batch):
    fn, records = dp.opened(library)
    data = bytes.fromhex(encoded)
    if hashlib.sha256(data).hexdigest() != records[name]:
        raise ValueError("schedule changed")
    seed, rate, arm, c = name.split("-")
    if rate != "1024" or c != "99" or arm not in ("joint", "naive"):
        raise ValueError("unsupported delivery contract")
    prior = json.loads(PRIOR.read_text())["decoders"][seed]
    model, plans = single.shared(snapshot, prior["decoder"])
    template = frozen_template((library.parent / "mean.f64").read_bytes(), plans)
    for blob in serve(fn, data, model, plans, template, sys.stdin.buffer.read(), batch):
        sys.stdout.buffer.write(blob)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("library", type=Path)
    p.add_argument("snapshot", type=Path)
    p.add_argument("name")
    p.add_argument("encoded")
    p.add_argument("batch", type=int)
    args = p.parse_args()
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    run(args.library, args.snapshot, args.name, args.encoded, args.batch)
