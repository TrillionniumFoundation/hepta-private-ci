"""Causal inference on the ordered Rust session and compiled HIA node programs."""

import json
import struct
from pathlib import Path

import numpy as np
import torch
from delivery import append
from dispatch import packet_digests, receive
from live_request import root, symbol, vector
from media import Outputs
from outcome import decode, encode, render
from policy_tree import MENU, PATHS
from select_rule import sha

import lower

HERE = Path(__file__).resolve().parent
EMIT = 64 * 393
REFINE = 265 * 96 + 96 * 64 + 64 * 5 + 72 * 64 + EMIT
BEGIN = REFINE + 8 * 5
FIELDS = ("script", "image", "audio", "video")
PARTS = (slice(9), slice(73, 137), slice(9, 73), slice(137, 393))


def header(model, n):
    if model.kind != "hepta" or type(n) is not int or not 1 <= n <= 8192:
        raise ValueError("unsupported stream")
    parameters = dict(model.named_parameters())
    order = [
        k + "." + s
        for k in (
            "encoder.0",
            "encoder.2",
            "encoder.3",
            "drive",
            "join.0",
            "text",
            "sound",
            "pixels",
        )
        for s in ("weight", "bias")
    ]
    order += ["physical.p", "physical.adapter"]
    if set(order) != set(parameters):
        raise ValueError("invalid model")
    w = torch.cat([parameters[k].detach().ravel().cpu() for k in order])
    if w.numel() != 62538 or not torch.isfinite(w).all():
        raise ValueError("unexpected weights")
    return b"NDU90001" + struct.pack("<I", n) + w.numpy().astype("<f8").tobytes()


def readout(proc):
    block = np.frombuffer(receive(proc, 393 * 8), dtype="<f8")
    if not np.isfinite(block).all():
        raise ValueError("nonfinite readout")
    return block


def heads(words):
    x = torch.from_numpy(words.copy())
    return x[None, :9], x[9:73].reshape(1, 4, 16), x[73:].reshape(1, 5, 8, 8)


def tools(directory):
    meta = json.loads((HERE / "build_v1.json").read_bytes())
    if (
        any(sha(HERE / name) != digest for name, digest in meta["code"].items())
        or meta["compiler"] != lower.check_toolchain()
    ):
        raise ValueError("build version")
    binary = directory / "ordered"
    if sha(binary) != meta["owner"]:
        raise ValueError("wrong native owner")
    return binary, lower.Program(directory, "credits", lower.charge(), meta["credits"])


class Controller:
    def __init__(self, directory, name, receipt, plan, table):
        self.nodes, tables = lower.index(plan)
        self.levels = lower.price_proof(self.nodes, table)
        self.program = lower.Program(directory, name, tables, receipt)

    def propose(self, node):
        item = self.program.call("order", node, 0)
        j, now, go = self.levels[node]
        if item < lower.BUY:
            if item != j or now != go:
                raise ArithmeticError("leaf disagreement")
            return 0, False, j, now, go
        if item >= lower.BUY + 4 or not go > now + 1e-12:
            raise ArithmeticError("unsupported refinement")
        return 1 + (item - lower.BUY) // 2, bool(item % 2), j, now, go

    def advance(self, node, event):
        return self.program.call("advance", node, 1 if event is None else 2 + event)


@torch.no_grad()
def serve(proc, gate, control, stats, cut, initial, account):
    obs = initial.open()
    selected = root(initial, obs, cut)
    history = ()
    observations = {}
    candidates = {}
    previous = bytes(32)
    remaining = EMIT + 2 * REFINE
    bits = 0
    while True:
        x, allowed = vector(obs, stats)
        proc.stdin.write(x.numpy().astype("<f8").tobytes())
        proc.stdin.flush()
        i = PATHS.index(history)
        observations[i] = obs
        candidates[i] = readout(proc)
        digest = receive(proc, 32)
        left = struct.unpack("<Q", receive(proc, 8))[0]
        if previous == digest or not any(digest) or remaining != left:
            raise ValueError("state or budget mismatch")
        previous = digest
        g, watch, fallback, now, go = control.propose(selected)
        action = MENU[fallback]
        if gate.call("credits", i, fallback) != action.cost or action.path != history:
            raise ValueError("wrong terminal sources")
        proc.stdin.write(struct.pack("<Bdd4B", g, now, go, *action.source))
        proc.stdin.flush()
        grant = receive(proc, 1)[0]
        if grant != g:
            raise ValueError("different Rust decision")
        if grant == 0:
            break
        block = account.purchase(grant)
        event = symbol(grant, obs, block, cut) if watch else None
        bits += int(watch)
        selected = control.advance(selected, event)
        obs = append(obs, grant, block)
        history = (*history, grant)
        remaining -= REFINE
    last, cost = receive(proc, 2)
    if last != i or cost != action.cost:
        raise ArithmeticError("native charge")
    account.settle(fallback)
    final = readout(proc)
    delivered = {}
    for k, part, source in zip(FIELDS, PARTS, action.source, strict=True):
        np.testing.assert_array_equal(final[part], candidates[source][part])
        delivered[k] = getattr(render(observations[source], allowed, heads(final)), k)
    package = Outputs(**delivered, prob=np.empty(0), design=np.empty(0))
    payload = encode(package)
    version, credit, used, seals = packet_digests(proc, payload)
    if (version, credit, used) != (
        len(history) + 1,
        remaining - EMIT,
        BEGIN + len(history) * REFINE + EMIT,
    ):
        raise ArithmeticError("ledger mismatch")
    actual = decode(payload)
    for key in FIELDS:
        np.testing.assert_array_equal(getattr(actual, key), delivered[key])
    return fallback, bits, actual, seals, used
