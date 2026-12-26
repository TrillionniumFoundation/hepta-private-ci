"""Receive a stream of fixed-width initial states and emit four framed files per request."""

import argparse
import hashlib
import struct
import sys
from pathlib import Path

import numpy as np
import packet
import state_mux as mux
import torch
from allocate import Plan
from media import Outputs
from process import Process
from quantize_ieo import FILES, render


def shared(path, checksum):
    if hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
        raise ValueError("wrong decoder")
    model = Process("H", 0)
    model.encode = None
    model.eval()
    plans = {}
    with np.load(path, allow_pickle=False) as data:
        weights = {k: torch.from_numpy(data["w_" + k]) for k in model.state_dict()}
        model.load_state_dict(weights, strict=True)
        for k in ("P", "G"):
            plans[k, 384] = Plan(
                k,
                384,
                data["fixed"],
                *[data[k + "_" + f] for f in ("basis", "index", "widths", "clip")],
            )
    return model, plans


def split(out, i):
    return Outputs(
        out.script[i : i + 1],
        out.audio[i : i + 1],
        out.video[i : i + 1],
        out.image[i : i + 1],
        np.empty(0),
        np.empty(0),
    )


def frame(parts):
    return struct.pack("<4I", *map(len, parts)) + b"".join(parts)


@torch.inference_mode()
def serve(params, checksum, inp, outp, batch):
    model, plans = shared(params, checksum)
    if not 1 <= batch <= 128:
        raise ValueError("batch")
    received = 0
    while True:
        raw = inp.read(64 * batch)
        if not raw:
            break
        if len(raw) % 64:
            raise ValueError("truncated packet")
        wire = tuple(raw[i : i + 64] for i in range(0, len(raw), 64))
        b, image, _ = mux.read(plans, wire)
        predicted = render(packet.heads(model, b), plans["P", 384].fixed, image)
        for j in range(len(wire)):
            outp.write(frame(FILES.encode(split(predicted, j))))
        received += len(wire)
    if received == 0:
        raise ValueError("empty stream")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("shared", type=Path)
    parser.add_argument("checksum")
    parser.add_argument("batch", type=int)
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    serve(args.shared, args.checksum, sys.stdin.buffer, sys.stdout.buffer, args.batch)
