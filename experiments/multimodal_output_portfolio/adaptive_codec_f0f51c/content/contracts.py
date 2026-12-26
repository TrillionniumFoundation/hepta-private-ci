"""Forced routes test lawful delivery, separate from the learned decisions."""

import argparse
import json
import struct
import subprocess
from pathlib import Path

import numpy as np
import torch
from hia_order import Order
from media import subset

from joint import Joint
from native import Account, deliver, one_check, reference, request, wire
from panel import design, normalize, paired
from revision import Revision
from test_joint import synthetic


def force(model, g, k):
    with torch.no_grad():
        for layer, chosen in ((model.root, g), (model.child, k)):
            layer.weight.zero_()
            layer.bias.zero_()
            layer.bias[chosen] = 1.0


def fault_cases(binary, model):
    force(model, 1, 2)
    x = np.zeros(257, dtype="<f8")
    one = wire(model, 1)
    grant = bytes([1])
    first = one + x.tobytes()
    valid = first + grant + x.tobytes()

    def changed(index, v):
        a = x.copy()
        a[index] = v
        return a.tobytes()

    failures = {
        "version": b"NONATIVE" + valid[8:],
        "zero_count": one[:8] + bytes(4),
        "max_count": one[:8] + struct.pack("<I", 4097),
        "weight_nan": one[:12] + struct.pack("<d", float("nan")) + one[20:],
        "weight_outside": one[:12] + struct.pack("<d", 10001.0) + one[20:],
        "missing_vector": one[:-8],
        "feature_nan": one + changed(91, np.nan),
        "feature_infinite": one + changed(1, np.inf),
        "not_normalized": one + changed(92, -5.01),
        "unsupported_cue": one + changed(256, 0.25),
        "unpaid": first,
        "wrong_channel": first + bytes([2]) + x.tobytes(),
        "revised_cue": first + grant + changed(256, 1.0),
        "bad_child": first + grant + changed(0, 6.0),
        "truncated_child": valid[:-1],
        "trailing": valid + b"\0",
    }
    for label, b in [("ok", valid), *failures.items()]:
        reply = subprocess.run(
            [binary], input=b, check=False, capture_output=True, timeout=20
        )
        if label == "ok":
            if reply.returncode or len(reply.stdout) != (789 + 791) * 8:
                raise ValueError("valid stream")
        elif reply.returncode != 1 or not reply.stderr.startswith(b"Error:"):
            raise ValueError(label)
    return list(failures)


def main(root):
    torch.set_num_threads(1)

    def digest(name):
        return json.loads((root / (name + "-v1.json")).read_bytes())["shared_sha256"]

    order = Order(root / "order-v1.so", digest("order"))
    revise = Revision(root / "revision-v1.so", digest("revision"))
    binary = root / "joint-forward"
    model = Joint("qvi", 71).eval()
    row = subset(synthetic(), slice(0, 1))
    raw = design(row)
    stats = (np.zeros((3, 256)), np.ones((3, 256)))
    x = paired(normalize(raw, *stats), row["script"])
    err = {}
    refused = 0
    routes = []
    for route in range(11):
        g = 0 if route == 0 else (route - 1) // 5 + 1
        k = 0 if route == 0 else (route - 1) % 5
        force(model, g, k)
        account = Account(row)
        obs, letter = request(row, 0)
        truth = reference(model, x[:1])[0]
        with subprocess.Popen(
            [binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE
        ) as proc:
            proc.stdin.write(wire(model, 1))
            outcome = deliver(proc, order, revise, stats, obs, letter, account.read)
            proc.stdin.close()
            if proc.stdout.read() or proc.wait(timeout=10):
                raise ValueError("native status")
        if outcome[0] != route:
            raise ValueError("forced route")
        account.settle(route)
        one_check(outcome, truth, row, letter, err)
        routes.append(route)
        for fn, argument in [(account.read, 1), (account.settle, route)]:
            try:
                fn(argument)
            except ValueError:
                refused += 1
            else:
                raise ValueError("reopened delivery")
    for g in (1, 2):
        acc = Account(row)
        acc.read(g)
        try:
            acc.read(3 - g)
        except ValueError:
            refused += 1
        else:
            raise ValueError("second payment allowed")
    return {
        "synthetic_forced_paths": routes,
        "max_abs": err,
        "rejected_streams": fault_cases(binary, model),
        "denied_reuse": refused,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("report", type=Path)
    a = p.parse_args()
    r = main(a.root)
    with a.report.open("x") as f:
        print(json.dumps(r, indent=2), file=f)
    print(r)
