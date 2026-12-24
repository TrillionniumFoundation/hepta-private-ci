"""Native HIA finite binary32 products on all incoming adjoint paths of a spline cell."""

import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import numpy as np
import torch
from torch.nn.functional import cross_entropy

import smooth_device as device
from cohort_fit import task_data
from float_source import source
from fast_source import program
from quality import SEEDS

HERE = Path(__file__).resolve().parent
OBJECT = "17fb28c648034e490d3eed62718d347f1f026e5df07e225248662e11fbf79bf1"
SPECIALIZED = "7db5003b4e0f83cf9865f2fc17ea3077b39ddf303539283b62e6a35f35b809ad"


def patch():
    if (
        sha256(Path(device.__file__).read_bytes()).hexdigest()
        != "6f95845fef5349426b311a6e589fb74d883ce9741948d640c76f81426adfaa20"
    ):
        raise ValueError("generate the paired task with smooth_package.py")
    text = device.QUADRATIC
    edits = [
        ("p.h*g - p.s*f", "rev(p.h,g) - rev(p.s,f)"),
        ("640*dot(xu,g,f)", "rev(640,dot(xu,g,f))"),
        ("256*dot(tu,g,f)", "rev(256,dot(tu,g,f))"),
        ("r*Real(0.08775)*(1-z[t]*z[t])", "rev(rev(r,Real(0.08775)),1-rev(z[t],z[t]))"),
        ("w*tile.du(g,f)", "rev(w,tile.du(g,f))"),
        ("w*tile.dx(g,f)", "rev(w,tile.dx(g,f))"),
        ("Real(0.07)*(1-v[t]*v[t])*dt[t]", "rev(rev(Real(0.07),1-rev(v[t],v[t])),dt[t])"),
        ("Real(0.35)*r + 4*d", "rev(Real(0.35),r) + rev(4,d)"),
    ]
    for before, after in edits:
        if text.count(before) != 1:
            raise ValueError(before)
        text = text.replace(before, after)
    return (HERE / "vjp_product.hpp").read_text() + "\n" + text


def build(special=False):
    name = "mul_normal.hepta" if special else "mul_f32.hepta"
    if (program() if special else source()) != (HERE / name).read_text():
        raise ValueError("HIA source changed")
    with tempfile.TemporaryDirectory() as tmp:
        obj = Path(tmp) / "mul.o"
        so = Path(tmp) / "reverse.so"
        cli = [sys.executable, "-c", "from hepta.cli import hia_main; raise SystemExit(hia_main())"]
        subprocess.run(
            cli + ["build", str(HERE / name), "-o", str(obj)],
            stdout=subprocess.DEVNULL,
            check=True,
        )
        if sha256(obj.read_bytes()).hexdigest() != (SPECIALIZED if special else OBJECT):
            raise ValueError("different native object")
        subprocess.run(
            [
                "g++",
                "-O3",
                "-std=c++17",
                "-ffp-contract=off",
                "-fPIC",
                "-shared",
                str(obj),
                "-x",
                "c++",
                "-",
                "-o",
                str(so),
            ],
            input=patch(),
            text=True,
            check=True,
        )
        lib = ct.CDLL(str(so))
        lib.object_digest = sha256(obj.read_bytes()).hexdigest()
    lib.call_count.argtypes = []
    lib.call_count.restype = ct.c_uint64
    lib.pairs.argtypes = [ct.c_void_p] * 3 + [ct.c_int]
    lib.pairs.restype = None
    return lib


def arithmetic(lib):
    gen = np.random.default_rng(5095)
    rand = gen.integers(0, 2**32, (2, 2**20), dtype="u4")
    rand = rand[:, np.isfinite(rand.view("f4")).all(0)]
    bits = np.array(
        [
            (sign << 31) + (e << 23) + m
            for sign in [0, 1]
            for e in [
                0,
                1,
                2,
                22,
                23,
                24,
                62,
                63,
                64,
                125,
                126,
                127,
                128,
                129,
                190,
                191,
                192,
                252,
                253,
                254,
            ]
            for m in [0, 1, 2, 3, 2**10, 2**21 - 1, 2**21, 2**22, 2**22 + 1, 2**23 - 2, 2**23 - 1]
        ],
        dtype="u4",
    )
    grid = np.stack((np.repeat(bits, len(bits)), np.tile(bits, len(bits))))
    # Subnormals times exactly 0.5 give alternating even and odd halfway cases.
    ties = np.stack([np.arange(1, 131072, 2, dtype="u4"), np.full(65536, 0x3F000000, dtype="u4")])
    obs = []
    for k, z in (("random", rand), ("edge", grid), ("ties", ties)):
        a, b = np.ascontiguousarray(z).view("f4")
        with np.errstate(all="ignore"):
            ref = a * b
        out = np.empty_like(a)
        before = lib.call_count()
        lib.pairs(a.ctypes.data, b.ctypes.data, out.ctypes.data, len(out))
        words = out.view("u4")
        if lib.call_count() - before != len(out) or not np.array_equal(words, ref.view("u4")):
            raise AssertionError(k)
        mag = words & 0x7FFFFFFF
        obs.append(
            dict(
                test=k,
                n=len(out),
                digest=sha256(words.tobytes()).hexdigest(),
                zero=int((mag == 0).sum()),
                tiny=int(((mag > 0) & (mag < 1 << 23)).sum()),
                overflow=int(np.isinf(out).sum()),
            )
        )
    return obs


def native_kernel(lib):
    import copy

    original = device.kernel(torch.device("cpu"), torch.float32, True)
    variant = copy.copy(original)
    variant.host = lib.hx
    variant.host.argtypes = original.sig
    variant.host.restype = None
    return original, variant


def replay(lib, smoke=False):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    cases = arithmetic(lib)
    original, native = native_kernel(lib)
    torch.manual_seed(58)
    op = device.FastNet(8, True).float().transport
    d = torch.randn(37, 8, 53)
    g = torch.randn_like(d)
    t = lib.call_count()
    y = native(d, op.pairs, op.anchor, g)
    z = original(d, op.pairs, op.anchor, g)
    if not torch.equal(y.view(torch.int32), z.view(torch.int32)) or not torch.isfinite(y).all():
        raise AssertionError("input gradients")
    count = lib.call_count() - t
    assert count == 37 * 53 * 244

    class HiaFunction(torch.autograd.Function):
        @staticmethod
        def forward(ctx, x, table, anchor):
            ctx.save_for_backward(x, table)
            ctx.anchor = anchor
            return original(x, table, anchor)

        @staticmethod
        @torch.autograd.function.once_differentiable
        def backward(ctx, grad):
            x, table = ctx.saved_tensors
            return native(x, table, ctx.anchor, grad), None, None

    class Layer(device.FastLayer):
        def forward(self, x):
            v = HiaFunction.apply(x, self.pairs, self.anchor)
            return self.mix @ (v - self.offset)

    x, y, e, z, source_id = task_data("digits")
    k = torch.nn.Linear(1, 1)
    k(torch.ones(1, 1)).sum().backward()
    torch.optim.AdamW(k.parameters()).step()
    rows = []
    for seed in SEEDS[: 1 if smoke else 5]:
        gen = torch.Generator().manual_seed(seed + 333)
        indices = [
            q
            for _ in range(1 if smoke else 18)
            for q in torch.randperm(len(x), generator=gen).split(256)
        ]
        if smoke:
            indices = indices[:2]
        models = {}
        for m in (["native", "base"] if seed in (37, 127) else ["base", "native"]):
            torch.manual_seed(seed)
            net = device.FastNet(8, True).float()
            if m == "native":
                layer = Layer(device.Innovations("dual", 8)).float()
                layer.load_state_dict(net.transport.state_dict())
                net.transport = layer
            opt = torch.optim.AdamW(net.parameters(), lr=0.004, weight_decay=0.01)
            t = time.process_time()
            calls = lib.call_count()
            trace = sha256()
            for ix in indices:
                opt.zero_grad(set_to_none=True)
                loss = cross_entropy(net(x[ix]), y[ix])
                loss.backward()
                trace.update(loss.detach().numpy().tobytes())
                for p in net.parameters():
                    trace.update(p.grad.numpy().tobytes())
                opt.step()
                for p in net.parameters():
                    trace.update(p.detach().numpy().tobytes())
            cpu = time.process_time() - t
            delta = lib.call_count() - calls
            if delta != (sum(map(len, indices)) * 24 * 2 * 244 if m == "native" else 0):
                raise ArithmeticError("call count")
            with torch.no_grad():
                logits = net.eval()(e)
                if not logits.isfinite().all():
                    raise ArithmeticError("nonfinite")
                pred = logits.argmax(1)
            models[m] = dict(
                cpu=cpu,
                products=delta,
                trace=trace.hexdigest(),
                scores=sha256(logits.numpy().tobytes()).hexdigest(),
                correct=int((pred == z).sum()),
            )
        if not all(
            models["native"][k] == models["base"][k] for k in ("trace", "scores", "correct")
        ):
            raise ArithmeticError("mismatch")
        print(
            seed,
            models["native"]["products"],
            models["native"]["cpu"],
            models["native"]["correct"],
            file=sys.stderr,
            flush=True,
        )
        rows.append(dict(seed=seed, steps=len(indices), models=models))
    return dict(
        object=lib.object_digest,
        cases=cases,
        vjp=dict(inputs=d.numel(), products=count),
        source=source_id,
        training=len(x),
        test=len(e),
        rows=rows,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            replay(build("--normal" in sys.argv), "--smoke" in sys.argv), indent=2, allow_nan=False
        )
    )
