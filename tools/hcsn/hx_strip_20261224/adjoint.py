"""Fused eight-step boundary operator. CPU reference and single-device CUDA launcher."""

import ctypes as ct
from functools import lru_cache
import json
from pathlib import Path
import subprocess
import tempfile
import time

import torch
from torch import nn

# BUNDLE
from balance import Balanced
from cohort import Table, evolve

CPP = (Path(__file__).parent / "adjoint.cpp").read_text()
PTR = ct.c_void_p


def checked(code, message):
    if code:
        raise RuntimeError(f"{message} failed ({code})")


class Kernel:
    def __init__(self, device, dtype):
        self.device = device
        self.scalar = ct.c_double if dtype == torch.float64 else ct.c_float
        self.sig = [PTR, PTR, PTR, PTR, ct.c_int, ct.c_int, self.scalar]
        source = ("#define HX_DOUBLE\n" if dtype == torch.float64 else "") + CPP
        if device.type == "cpu":
            with tempfile.TemporaryDirectory() as d:
                lib = str(Path(d) / "kernel.so")
                subprocess.run(
                    ["g++", "-std=c++17", "-O3", "-fPIC", "-shared", "-x", "c++", "-", "-o", lib],
                    check=True,
                    input=source,
                    text=True,
                )
                self.host = ct.CDLL(lib).hx
                self.host.argtypes = self.sig
                self.host.restype = None
            return
        if device.type != "cuda" or dtype != torch.float32:
            raise ValueError("supported formats: CPU float/double, CUDA float")
        with torch.cuda.device(device):
            cc = torch.cuda.get_device_capability(device)
            major = torch.version.cuda.split(".")[0]
            names = [f"libnvrtc.so.{major}", "libnvrtc.so"]
            for root in [
                Path(torch.__file__).resolve().parent.parent / "nvidia",
                Path("/usr/local/cuda"),
            ]:
                for folder in [
                    root / "cuda_nvrtc" / "lib",
                    root / f"cu{major}" / "lib",
                    root / "lib64",
                ]:
                    names.extend(str(p) for p in sorted(folder.glob(f"libnvrtc.so.{major}*")))
            for name in names:
                try:
                    nv = ct.CDLL(name)
                    break
                except OSError:
                    continue
            else:
                raise RuntimeError("CUDA runtime compiler unavailable")
            p = PTR()
            checked(
                nv.nvrtcCreateProgram(ct.byref(p), source.encode(), b"adjoint.cu", 0, None, None),
                "create",
            )
            try:
                options = (ct.c_char_p * 2)(
                    b"--std=c++17", f"--gpu-architecture=compute_{cc[0]}{cc[1]}".encode()
                )
                rc = nv.nvrtcCompileProgram(p, len(options), options)
                if rc:
                    n = ct.c_size_t()
                    nv.nvrtcGetProgramLogSize(p, ct.byref(n))
                    log = ct.create_string_buffer(n.value)
                    nv.nvrtcGetProgramLog(p, log)
                    raise RuntimeError(log.value.decode()[:1200])
                n = ct.c_size_t()
                checked(nv.nvrtcGetPTXSize(p, ct.byref(n)), "size")
                code = ct.create_string_buffer(n.value)
                checked(nv.nvrtcGetPTX(p, code), "PTX")
            finally:
                nv.nvrtcDestroyProgram(ct.byref(p))
            self.driver = ct.CDLL("libcuda.so.1")
            self.module = PTR()
            self.fn = PTR()
            checked(self.driver.cuModuleLoadData(ct.byref(self.module), code), "load")
            checked(self.driver.cuModuleGetFunction(ct.byref(self.fn), self.module, b"hx"), "entry")

    def __call__(self, x, table, anchor, grad=None):
        if x.ndim != 3 or x.shape[1] != 8 or not (0 < x.numel() < 2**31):
            raise ValueError("expected nonempty B x 8 x W")
        if table.shape != (769, 193, 2) or not table.is_contiguous():
            raise ValueError("invalid table")
        if grad is not None and grad.shape != x.shape:
            raise ValueError("invalid cotangent")
        real = torch.float32 if self.scalar == ct.c_float else torch.float64
        for v in [x, table, grad]:
            if v is not None and (
                v.dtype != real or v.device != self.device or v.layout != torch.strided
            ):
                raise ValueError("device, layout or type mismatch")
        x = x.contiguous()
        out = torch.empty_like(x)
        grad = None if grad is None else grad.contiguous()
        n = x.numel() // 8
        args = [
            x.data_ptr(),
            table.data_ptr(),
            None if grad is None else grad.data_ptr(),
            out.data_ptr(),
            n,
            x.size(2),
            anchor,
        ]
        if x.device.type == "cpu":
            self.host(*args)
        else:
            with torch.cuda.device(x.device):
                values = [typ(arg) for typ, arg in zip(self.sig, args, strict=True)]
                params = (PTR * len(values))(*(ct.addressof(v) for v in values))
                stream = torch.cuda.current_stream(x.device)
                checked(
                    self.driver.cuLaunchKernel(
                        self.fn,
                        (n + 127) // 128,
                        1,
                        1,
                        128,
                        1,
                        1,
                        0,
                        PTR(stream.cuda_stream),
                        params,
                        None,
                    ),
                    "launch",
                )
        return out


@lru_cache(4)
def kernel(device, dtype):
    return Kernel(device, dtype)


class Boundary(torch.autograd.Function):
    @staticmethod
    def forward(ctx, x, table, anchor):
        ctx.save_for_backward(x, table)
        ctx.anchor = anchor
        return kernel(x.device, x.dtype)(x, table, anchor)

    @staticmethod
    @torch.autograd.function.once_differentiable
    def backward(ctx, grad):
        x, table = ctx.saved_tensors
        return kernel(x.device, x.dtype)(x, table, ctx.anchor, grad), None, None


class FastLayer(nn.Module):
    def __init__(self, previous):
        super().__init__()
        self.register_buffer("offset", previous.offset.clone())
        self.register_buffer("mix", previous.mix.clone())
        fields = previous.transport.fields
        s, c, p = fields.bank[0].double()
        self.register_buffer("pairs", torch.stack([s, 8 * c + 6 * (p - s)], -1))
        self.anchor = float(6 - 8 * fields.rest[0] - 6 * fields.rest[1])

    def forward(self, x):
        b = Boundary.apply(x, self.pairs, self.anchor)
        return self.mix @ (b - self.offset)


class FastNet(Balanced):
    def __init__(self, features=8):
        super().__init__(features, "white_dual", 10)
        self.transport = FastLayer(self.transport)


def verification(device, dtype):
    torch.manual_seed(97)
    make = lambda *shape: torch.randn(*shape, dtype=dtype, device=device)
    ref = Balanced(8, "white_dual", 10)
    net = FastNet()
    with torch.no_grad():
        for p, q in zip(ref.parameters(), net.parameters(), strict=True):
            q.copy_(p)
    ref = ref.to(device=device, dtype=dtype)
    net = net.to(device=device, dtype=dtype)
    op = net.transport
    fields = ref.transport.transport.fields
    x = make(40, 8, 31).requires_grad_()
    v = make(*x.shape)
    a = evolve(fields, x, "dual")[0]
    b = Boundary.apply(x, op.pairs, op.anchor)
    da, db = [torch.autograd.grad((y * v).sum(), x)[0] for y in (a, b)]
    u = make(67, 8, 8).requires_grad_()
    y, z = ref(u), net(u)
    y.square().mean().backward()
    z.square().mean().backward()
    pa, pb = [torch.cat([p.grad.flatten() for p in m.parameters()]) for m in (ref, net)]

    def error(a, b):
        d = (a - b).detach()
        return [float(d.abs().max()), float(d.norm() / a.detach().norm())]

    errors = dict(boundary=error(a, b), vjp=error(da, db), score=error(y, z), params=error(pa, pb))
    r = {k: t[1] for k, t in errors.items()}
    if not all(0 <= v < (1e-8 if dtype == torch.double else 0.003) for v in r.values()):
        raise ArithmeticError(errors)
    if dtype == torch.double:
        small = make(2, 8, 3).requires_grad_()
        torch.autograd.gradcheck(
            lambda d: Boundary.apply(d, op.pairs, op.anchor), small, eps=1e-6, atol=1e-8, rtol=1e-5
        )
    return errors


if __name__ == "__main__":
    torch.set_num_threads(1)
    print(
        json.dumps(
            {str(t): verification("cpu", t) for t in [torch.double, torch.float]},
            indent=2,
            allow_nan=False,
        )
    )
