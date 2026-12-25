"""Compile the paired HIA unit and exercise both directions on the full HAR panel."""

import ctypes
import hashlib
import itertools
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile

import torch

from deploy import restore
from paired import RHO, speed
from sensors import data

PIN = "62649f3b05e84ef1309837de52958ca6df8fb923"
HERE = Path(__file__).resolve().parent
Q, BAD = 1 << 30, (1 << 63) - 1


def require(ok, what):
    if not ok:
        raise ValueError(what)


def build(src, tmp):
    src = Path(src).resolve()
    head = subprocess.check_output(
        ["git", "-C", str(src), "rev-parse", "HEAD"], text=True
    ).strip()
    require(head == PIN, "assembler commit")
    subprocess.run(
        [
            "git",
            "-C",
            str(src),
            "diff",
            "--quiet",
            "HEAD",
            "--",
            "hepta",
            "docs/HIA_CORE_LOWERING_ABI.json",
        ],
        check=True,
    )
    obj, so = tmp / "pair.o", tmp / "pair.so"
    code = "from hepta.cli import hia_main;raise SystemExit(hia_main())"
    meta = json.loads(
        subprocess.check_output(
            [
                sys.executable,
                "-c",
                code,
                "build",
                str(HERE / "pair.hepta"),
                "--backend",
                "native",
                "-o",
                str(obj),
            ],
            cwd=src,
            env=dict(os.environ, PYTHONPATH=str(src)),
        )
    )
    sha = hashlib.sha256(obj.read_bytes()).hexdigest()
    claims = meta["claims"]
    require(
        claims["direct_machine_code"]
        and not claims["fallback_used"]
        and not claims["c_codegen_used"]
        and not claims["llvm_codegen_used"]
        and meta["artifact_sha256"] == sha,
        "direct object",
    )
    subprocess.run(["cc", "-shared", str(obj), "-o", str(so)], check=True)
    lib = ctypes.CDLL(str(so))
    for f in [lib.pair_step, lib.pair_decode]:
        f.argtypes, f.restype = [ctypes.c_uint64] * 4, ctypes.c_uint64
    return lib, dict(
        source=hashlib.sha256((HERE / "pair.hepta").read_bytes()).hexdigest(),
        compiler=PIN,
        object_sha256=sha,
        bytes=obj.stat().st_size,
        direct_object=True,
        backend_refinement_proved=claims["backend_refinement_proved"],
    )


def guards(lib):
    rng = random.Random(2512)
    cases = list(
        itertools.product([0, 1, Q // 2, Q - 1, Q, Q + 1, 2**64 - 1], repeat=4)
    )
    cases.extend(tuple(rng.randrange(Q + 1) for _ in range(4)) for _ in range(20000))
    a = b = 0
    for p, m, x, y in cases:
        good = max(p, m, x, y) <= Q
        reachable = good and p <= 2 * x <= p + Q + 1 and m <= 2 * y <= m + Q + 1
        packet = ((p + x + 1) // 2 << 32) + (m + y + 1) // 2 if good else BAD
        inverse = 2 * (x + y) - p - m if reachable else BAD
        require(lib.pair_step(p, m, x, y) == packet, "step guard")
        require(lib.pair_decode(p, m, x, y) == inverse, "decoder guard")
        a += int(not good)
        b += int(not reachable)
    return dict(each=len(cases), rejected_step=a, rejected_decode=b)


@torch.no_grad()
def test(lib, raw):
    net = restore().double()
    x, y = data("cpu", raw)[2]
    h = x.double()
    ref = net(h)
    calls = 0
    maxima = []
    for layer in net.body:
        v = speed(layer(h), net.table)
        end = v.cumsum(1)
        diff = RHO / (2 * torch.pi) * torch.sin(2 * torch.pi * end)

        def pulses(s):
            j = torch.diff(s, dim=1, prepend=torch.zeros_like(s[:, :1]))
            q = (j * Q).round().long()
            require(int(q.min()) >= 0 and int(q.max()) <= Q, "pulse bounds")
            return q

        jp, jm = pulses(end + diff), pulses(end - diff)
        last = [(Q // 2, Q // 2)] * (len(v) * v.size(-1))
        states = []
        recovered = []
        for px, mx in zip(jp.unbind(1), jm.unbind(1)):
            new = []
            obs = []
            for (p, m), i, j in zip(last, px.flatten().tolist(), mx.flatten().tolist()):
                packet = lib.pair_step(p, m, i, j)
                a, b = divmod(packet, 2**32)
                require(
                    a == (p + i + 1) // 2 and b == (m + j + 1) // 2, "step mismatch"
                )
                r = lib.pair_decode(p, m, a, b)
                require(
                    r == 2 * (a + b) - p - m and 0 <= r - i - j <= 2, "inverse mismatch"
                )
                new.append((a, b))
                obs.append(r)
                calls += 1
            states.append(new)
            recovered.append(obs)
            last = new
        z = torch.tensor(states, dtype=v.dtype).reshape(v.size(1), len(v), v.size(2), 2)
        h = torch.cat(z.transpose(0, 1).unbind(-1), -1) * (2 / Q) - 1
        estimate = torch.tensor(recovered, dtype=v.dtype).reshape(
            v.size(1), len(v), -1
        ).transpose(0, 1) / (2 * Q)
        err = float((estimate - v).abs().max())
        require(err <= 1.5 / Q + 1e-14, "pulse inverse error")
        maxima.append(err)
    result = net.head(h.mean(1))
    err = float((ref - result).abs().max())
    changed = int((ref.argmax(1) != result.argmax(1)).sum())
    require(not changed and err < 1e-6, "decision parity")
    return dict(
        windows=len(y),
        correct=int((result.argmax(1) == y).sum()),
        per_direction=calls,
        decoder_max_by_layer=maxima,
        conditional_limit=1.5 / Q,
        integer_mismatches=0,
        max_logit_error=err,
        changed=changed,
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    with tempfile.TemporaryDirectory() as tmp:
        lib, record = build(sys.argv[1], Path(tmp))
        record["stress"] = guards(lib)
        record["har"] = test(lib, Path(sys.argv[2]).read_bytes())
        print(json.dumps(record, indent=2, allow_nan=False))
