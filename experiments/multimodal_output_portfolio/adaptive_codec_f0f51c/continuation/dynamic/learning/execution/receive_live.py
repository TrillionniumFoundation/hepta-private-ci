"""Restore one of nine fixed decoders. No source media, questions, actor IDs or test labels."""

import argparse
import hashlib
import io
import json
import os
import sys
from pathlib import Path

import causal_wire as cw
import dispatcher as dp
import empirical as e
import numpy as np
import optimum as op
import receive as single
import reservation as pr
import torch
from allocate import Plan
from process import Process
from quantize_ieo import FILES

import prepare_live as pre
import schedule6 as sch


def read(stream, n):
    part = stream.read(n)
    if len(part) != n:
        raise ValueError("packet truncated")
    return part


def parse(fn, table, stream, header):
    b, idx = divmod(header, 64)
    if idx >= sch.BOUND:
        raise ValueError("ticket")
    slot = charged = 0
    path = ()
    packets = []
    failed = False
    for _ in range(3):
        i, mode, code = sch.read(dp.call(fn, table, b, op.TICK + idx, slot))
        if i != idx or mode != "E":
            raise ValueError("unsupported delivery")
        if not packets:
            packets.append(read(stream, 64))
        if code < 99:
            action = pr.MENU[code]
            if action.path != path or charged + sum(t != 0 for t in action.source) > 8:
                raise ValueError("unsupported delivery or fee")
            return path, code, packets
        if failed or not 200 <= code <= 203:
            raise ValueError("unexpected continuation")
        g = 1 + (code - 200) // 2
        charged += 2 * g
        if g in path or charged > 8:
            raise ValueError("duplicate or unfunded")
        msg = read(stream, 1)[0]
        if msg not in ((0, 2, 3) if code % 2 else (0, 1)):
            raise ValueError("signal outside information set")
        slot = 4 * slot + 1 + msg
        if msg:
            path = (*path, g)
            packets.append(read(stream, 16))
        else:
            failed = True
    raise ValueError("too many attempts")


def installed(directory, name):
    stamp = json.loads(pre.LOCK.read_text())["installed"][name]
    path = directory / "decoders" / (name + ".npz")
    if e.digest(path) != stamp["decoder"]:
        raise ValueError("decoder digest")
    model = Process(name[-2], 0)
    model.encode = None
    model.eval()
    plans = {}
    with np.load(path, allow_pickle=False) as f:
        if any(key.startswith("w_encode.") for key in f.files):
            raise ValueError("sender inside receiver")
        model.load_state_dict(
            {k: torch.from_numpy(f["w_" + k]) for k in model.state_dict()}, strict=True
        )
        for key in "PG":
            plans[key, 384] = Plan(
                key,
                384,
                f["fixed"],
                *[f[key + "_" + n] for n in ("basis", "index", "widths", "clip")],
            )
        return model, plans, f["default"]


@torch.inference_mode()
def run(directory, name, encoded):
    fn, hashes = sch.opened(directory / "six.so")
    table = bytes.fromhex(encoded)
    if name not in pre.KEYS or hashlib.sha256(table).hexdigest() != hashes[name]:
        raise ValueError("installed plan")
    model, plans, template = installed(directory, name)
    stream = io.BytesIO(sys.stdin.buffer.read())
    jobs = []
    while h := stream.read(1):
        jobs.append(parse(fn, table, stream, h[0]))
    if not jobs:
        raise ValueError("empty request")
    outputs = [None] * len(jobs)
    for path in pr.PATHS:
        which = [i for i, item in enumerate(jobs) if item[0] == path]
        for start in range(0, len(which), 96):
            subset = which[start : start + 96]
            forecasts = {}
            state = None
            for t, g in enumerate((0, *path)):
                payload = tuple(jobs[i][2][t] for i in subset)
                state, view = cw.receive(plans, model, template, "E", g, payload, state)
                forecasts[pr.PATHS.index(path[:t])] = view
            for j, i in enumerate(subset):
                out = {k: single.split(v, j) for k, v in forecasts.items()}
                outputs[i] = single.frame(FILES.encode(FILES.combine(out, jobs[i][1])))
    for blob in outputs:
        sys.stdout.buffer.write(blob)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("name")
    parser.add_argument("encoded")
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    os.umask(0o077)
    run(**vars(parser.parse_args()))
