"""Evaluate six frozen HIA programs with a vector interpreter and reconstruct head identities."""
import hashlib
import json
import re
from pathlib import Path
import struct

import numpy as np

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "fixtures"


def interpret(source, x):
    commands = {"bit.and": np.bitwise_and, "bit.or": np.bitwise_or, "compare.eq": np.equal,
                "compare.le": np.less_equal, "select": np.where}
    env = {"x": x}
    for line in source[4:-2]:
        name, kind, op, args, extra = re.fullmatch(
            r"  (\w+):(bool|u32) = ([.\w]+)\(([^)]*)\)(?: (.+))?", line).groups()
        assert name not in env
        v = np.uint32(json.loads(extra)["value"]) if op == "const" else commands[op](
            *(env[n] for n in args.split(",")))
        assert np.asarray(v).dtype == np.dtype("bool" if kind == "bool" else "uint32")
        env[name] = v
    return env[re.fullmatch(r"  ret\((\w+)\)", source[-2])[1]]


def main():
    fields = json.loads((DATA / "q24.json").read_text())
    x = ((np.arange(1 << 19, dtype="u4")[:, None] << 3) + np.array([1, 2, 4], "u4")).ravel()
    bits = [(x >> b) & 1 != 0 for b in range(22)]
    x = x[(~(bits[5] & bits[6]) | bits[2]) & (
        bits[21] == (bits[4] | bits[5] | bits[6] | bits[17] | bits[19]))]
    assert len(x) == fields["domain"] == 655360
    label = fields["cell"].encode()
    encoder = hashlib.sha256(b"r12.local.synchronized-bits-22.v1").digest()
    assert encoder.hex() == fields["encoder_label"]
    for g, name in enumerate([*fields["head_results"], "refined"], 1):
        head = "fused" if g == 6 else name
        raw = (DATA / f"{head}.q24").read_bytes()
        assert len(raw) == 3312
        data = (b"hepta.neuron.cell-head.v1" + struct.pack(">Q", len(label)) + label +
                struct.pack(">Q", g) + encoder + struct.pack(">4Q", 22, 16, 0, 396) +
                raw[:3168] + struct.pack(">Q", 18) + raw[3168:])
        h = hashlib.sha256(data).hexdigest()
        if g <= 5:
            assert h == fields["head_results"][head]["head_digest"]
        stream = "fused" if g == 6 else name
        y = interpret((DATA / f"{stream}.hia").read_text().splitlines(), x)
        assert y.max() < 65536
        digest = hashlib.sha256(y.astype("<u2").tobytes()).hexdigest()
        print(g, head, h, digest)
    y = interpret((DATA / "refined.hia").read_text().splitlines(), x)
    assert y.max() < 65536
    print("guard", hashlib.sha256(y.astype("<u2").tobytes()).hexdigest())


if __name__ == "__main__":
    main()
