"""Persistent CUDA kernels for the HX free-boundary encoder, and paired checks.

The shared Hermite table is fixed. All model weights and inputs have ordinary
first derivatives; no surrogate, detached reset or truncated history is used.
"""
import ctypes as ct
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from sklearn.datasets import load_digits
import torch
import torch.nn.functional as F

import flow
from torch_check import model, tensor_map


# One resident block owns one sample for its entire sequence. SPLIT applies
# only to the dense recurrent projection. Rows of the weight tile are kept
# in registers across time. All barriers are unconditional across the block.
SOURCE = r"""
#ifdef DOUBLE
using R = double;
#define ACT tanh
#else
using R = float;
#define ACT tanhf
#endif

template<int H, int SPLIT>
__device__ __forceinline__ R dot(const R* m, const R* row, int s) {
    R v = 0;
    #pragma unroll
    for (int i = 0; i < H/SPLIT; ++i) v += row[i] * m[i*SPLIT+s];
    return v;
}

template<int H, int SPLIT>
__device__ __forceinline__ R reduce_rows(const R* part, int q) {
    R v = part[q];
    #pragma unroll
    for (int i = 1; i < SPLIT; ++i) v += part[i*H+q];
    return v;
}

extern "C" __global__ void __launch_bounds__(WIDTH*PARTS) forward_hx(const R* pre, const R* w, const R* table,
                                     R* wire, R* tape, int t, R c0, R p0) {
    constexpr int H = WIDTH, S = PARTS;
    __shared__ R m[H], part[H*S];
    const int q = threadIdx.x % H, s = threadIdx.x / H;
    const int stride = gridDim.x*t*H;
    R row[H/S];
    #pragma unroll
    for (int j = 0; j < H/S; ++j) row[j] = w[(j*S+s)*H+q];
    R x = R(.32), a = R(0.);
    if (!s) m[q] = 0;
    __syncthreads();
    for (int j = 0; j < t; ++j) {
        part[threadIdx.x] = dot<H,S>(m,row,s);
        __syncthreads();
        if (!s) {
            const int i = (blockIdx.x*t+j)*H+q;
            const R v = ACT(pre[i] + reduce_rows<H,S>(part,q));
            const R z = x < 0 ? R(0.) : x;
            // The bounded HX dynamics stay inside [0,5] after rectification.
            // Do not permit invalid input to address memory outside the table.
            const int cell = (z >= 0 && z < 5) ? int(z*1024) : 5119;
            const R d = z - R(cell)/R(1024);
            const R* h = table + cell*8;
            const R c = ((h[0]*d + h[2])*d + h[4])*d + h[6];
            const R p = ((h[1]*d + h[3])*d + h[5])*d + h[7];
            tape[i] = v;
            tape[stride+i] = x < 0 ? R(0.) : (3*h[0]*d+2*h[2])*d+h[4];
            tape[2*stride+i] = x < 0 ? R(0.) : (3*h[1]*d+2*h[3])*d+h[5];
            const R regen = R(.65)*(p-p0);
            x += R(.38)*(-(x-R(.32))-R(.8)*(c-c0)-regen+a+R(.45)*v);
            a += R(.152)*(regen-a);
            m[q] = R(.35)*m[q]+R(2.6)*(x-R(.32));
            wire[i] = m[q];
        }
        __syncthreads();
    }
}

extern "C" __global__ void __launch_bounds__(WIDTH*PARTS) backward_hx(const R* dm_in, const R* wt, const R* tape,
                                      R* du, int t) {
    constexpr int H = WIDTH, S = PARTS;
    __shared__ R local_du[H], part[H*S];
    const int q = threadIdx.x % H, s = threadIdx.x / H;
    const int stride = gridDim.x*t*H;
    R row[H/S];
    #pragma unroll
    for (int j = 0; j < H/S; ++j) row[j] = wt[(j*S+s)*H+q];
    R dx = 0, da = 0, dm = 0;
    for (int j = t-1; j >= 0; --j) {
        if (!s) {
            const int i = (blockIdx.x*t+j)*H+q;
            const R v = tape[i];
            const R dc = tape[stride+i], dp = tape[2*stride+i];
            dm += dm_in[i];
            const R adj = dx + R(2.6)*dm;
            local_du[q] = R(.45)*R(.38)*adj*(R(1.)-v*v);
            du[i] = local_du[q];
            dx = adj*(R(1.)-R(.38)*(R(1.)+R(.8)*dc+R(.65)*dp))
                + da*R(.152)*R(.65)*dp;
            da = R(.38)*adj + (R(1.)-R(.152))*da;
        }
        __syncthreads();
        part[threadIdx.x] = dot<H,S>(local_du,row,s);
        __syncthreads();
        if (!s) dm = R(.35)*dm + reduce_rows<H,S>(part,q);
    }
}
"""


def compiler():
    """Find NVRTC from the system, a PyTorch wheel or an NVIDIA wheel."""
    major = torch.version.cuda.split(".")[0]
    names = ["libnvrtc.so." + major, "libnvrtc.so"]
    for root in sys.path:
        for pattern in ("nvidia/*/lib/libnvrtc.so*", "torch/lib/libnvrtc*.so*"):
            names.extend(str(p) for p in Path(root).glob(pattern) if "builtins" not in p.name)
    for name in names:
        try:
            lib = ct.CDLL(name)
            if hasattr(lib, "nvrtcGetCUBIN"):
                return lib
        except OSError:
            pass
    raise RuntimeError("NVRTC with cubin support is required")


def check(code, operation):
    if code:
        raise RuntimeError(f"{operation} returned status {code}")


def compile_cuda(width, parts, double, device):
    lib = compiler()
    program = ct.c_void_p()
    check(lib.nvrtcCreateProgram(ct.byref(program), SOURCE.encode(), b"hx.cu",
                                 0, None, None), "nvrtcCreateProgram")
    try:
        major, minor = torch.cuda.get_device_capability(device)
        opts = [f"--gpu-architecture=sm_{major}{minor}", "--std=c++14",
                f"-DWIDTH={width}", f"-DPARTS={parts}"]
        if double:
            opts.append("-DDOUBLE=1")
        argv = (ct.c_char_p * len(opts))(*(arg.encode() for arg in opts))
        status = lib.nvrtcCompileProgram(program, len(opts), argv)
        size = ct.c_size_t()
        if status:
            lib.nvrtcGetProgramLogSize(program, ct.byref(size))
            log = ct.create_string_buffer(size.value)
            lib.nvrtcGetProgramLog(program, log)
            raise RuntimeError(log.value.decode(errors="replace"))
        check(lib.nvrtcGetCUBINSize(program, ct.byref(size)), "nvrtcGetCUBINSize")
        binary = ct.create_string_buffer(size.value)
        check(lib.nvrtcGetCUBIN(program, binary), "nvrtcGetCUBIN")
        return binary
    finally:
        lib.nvrtcDestroyProgram(ct.byref(program))


class Kernels:
    """Launch one of two device functions on the calling PyTorch CUDA stream."""

    def __init__(self, width, dtype, device):
        parts = 1 if width == 16 else 4
        self.threads = width * parts
        self.real = ct.c_double if dtype == torch.float64 else ct.c_float
        image = compile_cuda(width, parts, dtype == torch.float64, device)
        self.driver = ct.CDLL("libcuda.so.1")
        self.module = ct.c_void_p()
        check(self.driver.cuModuleLoadData(ct.byref(self.module), image), "cuModuleLoadData")
        self.fwd, self.bwd = ct.c_void_p(), ct.c_void_p()
        for fn, name in [(self.fwd, b"forward_hx"), (self.bwd, b"backward_hx")]:
            check(self.driver.cuModuleGetFunction(ct.byref(fn), self.module, name),
                  "cuModuleGetFunction")

    def launch(self, fn, arrays, t, offsets=()):
        values = [ct.c_void_p(a.data_ptr()) for a in arrays]
        values += [ct.c_int(t), *(self.real(v) for v in offsets)]
        argv = (ct.c_void_p * len(values))(*(ct.addressof(v) for v in values))
        stream = ct.c_void_p(torch.cuda.current_stream().cuda_stream)
        check(self.driver.cuLaunchKernel(fn, len(arrays[0]), 1, 1, self.threads, 1, 1,
                                         0, stream, argv, None), "cuLaunchKernel")


_KERNELS = {}


class Boundary(torch.autograd.Function):
    @staticmethod
    def forward(ctx, pre, w, table):
        n, t, h = pre.shape
        if (not pre.is_cuda or n < 1 or t < 1 or h not in (16, 128)
                or pre.numel() >= 2**31 // 3 or w.shape != (h, h)
                or table.shape != (5120, 4, 2) or table.requires_grad
                or pre.dtype not in (torch.float32, torch.float64)
                or any(a.device != pre.device or a.dtype != pre.dtype for a in (w, table))):
            raise ValueError("invalid HX layer dimensions, device, table or precision")
        with torch.cuda.device(pre.device):
            pre, w, table = pre.contiguous(), w.contiguous(), table.contiguous()
            key = (h, pre.dtype, pre.device)
            if key not in _KERNELS:
                _KERNELS[key] = Kernels(*key)
            ctx.kernel = _KERNELS[key]
            wire = torch.empty_like(pre)
            tape = pre.new_empty((3, n, t, h))
            ctx.kernel.launch(ctx.kernel.fwd, [pre, w, table, wire, tape], t, (flow.C0, flow.P0))
            ctx.save_for_backward(wire, tape, w)
            return wire

    @staticmethod
    @torch.autograd.function.once_differentiable
    def backward(ctx, grad):
        wire, tape, w = ctx.saved_tensors
        n, t, h = wire.shape
        with torch.cuda.device(wire.device):
            du = torch.empty_like(wire)
            ctx.kernel.launch(ctx.kernel.bwd, [grad.contiguous(), w.T.contiguous(), tape, du], t)
            # m[0] is fixed at zero. Do not join time across sample boundaries.
            prev = wire[:, :-1].reshape(n * (t - 1), h)
            post = du[:, 1:].reshape(n * (t - 1), h)
            dw = prev.T @ post
        return du, dw, None


def fused(p, x, coeff):
    wire = Boundary.apply(x @ p["win"] + p["b"], p["w"], coeff)
    features = torch.cat((wire.mean(1), wire[:, -1]), 1)
    return features @ p["out"] + p["bias"]


def check_gradients(x, coeff, h, seed):
    original = flow.init("hx", x.shape[-1], h, 10, np.random.default_rng(seed))
    dy = torch.tensor(np.random.default_rng(14).normal(size=(len(x), 10)) / len(x),
                      device=x.device, dtype=x.dtype)

    def evaluate(method):
        seq = x.detach().clone().requires_grad_()
        p = tensor_map(original, "cuda", x.dtype)
        out = method(p, seq, coeff)
        out.backward(dy)
        return dict(logits=out.detach(), x=seq.grad, **{k: v.grad for k, v in p.items()})

    ref, got = evaluate(model), evaluate(fused)
    err = {key: float((value - got[key]).abs().max().item()) for key, value in ref.items()}
    atol = 1e-9 if x.dtype == torch.float64 else 2e-5
    if not all(np.isfinite(v) and v <= atol for v in err.values()):
        raise AssertionError(err)
    return err


def begin():
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()
    return perf_counter(), torch.cuda.memory_allocated()


def finish(start, base):
    torch.cuda.synchronize()
    return dict(seconds=perf_counter() - start, peak_extra_bytes=torch.cuda.max_memory_allocated() - base)


def fit(method, x, y, c):
    rng = np.random.default_rng(1013)
    start = begin()
    p = tensor_map(flow.init("hx", 8, 16, 10, np.random.default_rng(13)), "cuda", torch.float32)
    opt = torch.optim.Adam(list(p.values()), lr=.005)
    best = float("inf")
    for epoch in range(1, 31):
        order = torch.tensor(rng.permutation(1078), device="cuda")
        for ix in order.split(48):
            opt.zero_grad(set_to_none=True)
            F.cross_entropy(method(p, x[ix], c), y[ix]).backward()
            opt.step()
        with torch.no_grad():
            val = F.cross_entropy(method(p, x[1078:1437], c), y[1078:1437]).item()
            if not np.isfinite(val):
                raise ValueError("nonfinite validation loss")
            if val < best:
                best, chosen = val, epoch
                selected = {k: v.detach().clone() for k, v in p.items()}
    with torch.no_grad():
        scores = method(selected, x[1437:], c)
        hits = int((scores.argmax(1) == y[1437:]).sum().item())
    record = dict(hits=hits, val=best, chosen=chosen, **finish(*start))
    record["test_ce"] = F.cross_entropy(scores, y[1437:]).item()
    return record, scores, selected


def profile(x, c, h, seed):
    """Alternate order. Pair synchronized wall clocks with CUDA event intervals."""
    p = tensor_map(flow.init("hx", x.shape[-1], h, 10, np.random.default_rng(seed)),
                   "cuda", torch.float32)
    events = [torch.cuda.Event(enable_timing=True) for _ in range(3)]
    methods = {"eager": model, "fused": fused}
    rows = {name: [] for name in methods}
    for trial in range(6):
        for name in (list(methods) if trial % 2 else list(methods)[::-1]):
            for v in p.values():
                v.grad = None
            start = begin()
            events[0].record()
            loss = methods[name](p, x, c).square().mean()
            events[1].record()
            loss.backward()
            events[2].record()
            timings = finish(*start)
            if not torch.isfinite(loss).item() or not all(
                    torch.isfinite(v.grad).all().item() for v in p.values()):
                raise ValueError("nonfinite scale probe")
            if trial:
                rows[name].append([round(1000 * timings["seconds"], 5),
                                   round(events[0].elapsed_time(events[1]), 5),
                                   round(events[1].elapsed_time(events[2]), 5),
                                   timings["peak_extra_bytes"]])
            del loss
    ratio = np.asarray(rows["eager"])[:, 0] / np.asarray(rows["fused"])[:, 0]
    return dict(shape=list(x.shape), params=sum(v.numel() for v in p.values()),
                median_paired_ratio=float(np.median(ratio)), **rows)


def main():
    if not torch.cuda.is_available():
        return dict(device="no_cuda")
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("highest")
    torch.manual_seed(47)
    result = dict(device=torch.cuda.get_device_name(), version=str(torch.__version__),
                  cuda=torch.version.cuda, verify={}, profile=[], train={},
                  columns=["wall_ms", "forward_event_ms", "backward_event_ms", "torch_peak_extra_bytes"])
    raw = load_digits()
    data = (raw.images - raw.images[:1078].mean((0, 1))) / (raw.images[:1078].std((0, 1)) + 1e-6)
    digits = torch.tensor(data, device="cuda", dtype=torch.float64)
    x = digits.float()
    y = torch.tensor(raw.target, device="cuda", dtype=torch.long)
    c64 = torch.tensor(np.stack([flow._CALL.c.T, flow._PANIC.c.T], axis=2),
                       device="cuda").contiguous()
    c = c64.float()
    long = torch.randn((32, 256, 128), device="cuda", dtype=torch.float32)
    start = begin()
    for h in (16, 128):
        for dtype in (torch.float64, torch.float32):
            key = (h, dtype, x.device)
            _KERNELS[key] = Kernels(*key)
    result["compile_load_s"] = finish(*start)["seconds"]
    for tag, batch, h, seed in [("digits", digits[:48], 16, 13), ("long", long, 128, 77)]:
        result["verify"][tag + "64"] = check_gradients(batch.double(), c64, h, seed)
        result["verify"][tag + "32"] = check_gradients(batch.float(), c, h, seed)
    for method in (model, fused):
        p = tensor_map(flow.init("hx", 8, 16, 10, np.random.default_rng(21)), "cuda", torch.float32)
        opt = torch.optim.Adam(list(p.values()), lr=.005)
        F.cross_entropy(method(p, x[:48], c), y[:48]).backward()
        opt.step()
        del opt, p
    result["train"]["eager"], logits_a, pa = fit(model, x, y, c)
    result["train"]["fused"], logits_b, pb = fit(fused, x, y, c)
    result["train"].update(seed=13, steps=690, test_n=360,
                           argmax_differences=int((logits_a.argmax(1) != logits_b.argmax(1)).sum().item()),
                           logits_max_abs=float((logits_a - logits_b).abs().max().item()),
                           weight_max_abs=max((pa[k] - pb[k]).abs().max().item() for k in pa))
    result["profile"].append(profile(x[:48], c, 16, 13))
    result["profile"].append(profile(long, c, 128, 77))
    return result


if __name__ == "__main__":
    output = json.dumps(main(), allow_nan=False, separators=(",", ":"))
    if len(output.encode()) >= 8000:
        raise RuntimeError("unexpected payload size")
    Path("result.json").write_text(output)
