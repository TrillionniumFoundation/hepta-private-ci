"""Randomized paired GPU costs using the frozen HX and attention implementations."""
from contextlib import nullcontext
import json
from pathlib import Path
import traceback

import numpy as np
import torch
import torch.nn.functional as F
from torch.nn.attention import SDPBackend, sdpa_kernel

import cuda_hx as hx
import torch_compare as tc


KINDS = {"F": "hx", "E": "hx", "A": "wide", "B": "transformer"}
REPEATS = 5
CAP = 11 * 2**29  # 5.5 GiB, leaving headroom for the driver and libraries.


def params(tag, d, h, seed):
    src = hx.flow if tag in "EF" else tc.baselines
    source = src.init(KINDS[tag], d, h, 10, np.random.default_rng(seed))
    return hx.tensor_map(source, "cuda", torch.float32)


def run(tag, p, x, c, pos):
    if tag == "F":
        return hx.fused(p, x, c)
    return tc.predict(KINDS[tag], p, x, c, pos)


def order(rng, tags):
    return "".join(rng.permutation(list(tags)))


def check(tag, loss, p):
    if not torch.isfinite(loss).item() or not all(
            w.grad is not None and torch.isfinite(w.grad).all().item() for w in p.values()):
        raise ValueError(f"nonfinite loss or missing/nonfinite gradient for {tag}")


def train(tag, seed, x, y, c, pos):
    rng = np.random.default_rng(1000 + seed)
    start = hx.begin()
    p = params(tag, 8, 16, seed)
    opt = torch.optim.Adam(list(p.values()), lr=.005)
    best = float("inf")
    for epoch in range(1, 31):
        order_gpu = torch.tensor(rng.permutation(1078), device="cuda")
        for ix in order_gpu.split(48):
            opt.zero_grad(set_to_none=True)
            loss = F.cross_entropy(run(tag, p, x[ix], c, pos), y[ix])
            loss.backward()
            opt.step()
        with torch.no_grad():
            valid = run(tag, p, x[1078:1437], c, pos)
            val = F.cross_entropy(valid, y[1078:1437]).item()
            if not np.isfinite(val):
                raise ValueError("nonfinite validation loss")
            if val < best:
                best, chosen = val, epoch
                selected = {k: v.detach().clone() for k, v in p.items()}
    with torch.no_grad():
        test = run(tag, selected, x[1437:], c, pos)
        hits = int((test.argmax(1) == y[1437:]).sum().item())
    cost = hx.finish(*start)
    ce = F.cross_entropy(test, y[1437:]).item()
    return [round(cost["seconds"]*1e6), cost["peak_extra_bytes"], chosen,
            round(best, 8), hits, round(ce, 8)], selected, test


def digit_runs(rng, c):
    digits = hx.load_digits()
    x = (digits.images - digits.images[:1078].mean((0, 1))) / (
        digits.images[:1078].std((0, 1)) + 1e-6)
    x = torch.tensor(x, device="cuda", dtype=torch.float32)
    y = torch.tensor(digits.target, device="cuda", dtype=torch.long)
    pos = torch.tensor(tc.baselines._positions(8, 16), device="cuda", dtype=x.dtype)
    parity = max(hx.check_gradients(x[:48], c, 16, 13).values())
    for tag in KINDS:
        p = params(tag, 8, 16, 21)
        opt = torch.optim.Adam(list(p.values()), lr=.005)
        F.cross_entropy(run(tag, p, x[:48], c, pos), y[:48]).backward()
        opt.step()
        del p, opt
    rows = []
    for seed in (13, 41, 97):
        sequence = order(rng, KINDS)
        fits = {k: train(k, seed, x, y, c, pos) for k in sequence}
        _, pe, ze = fits["E"]
        _, pf, zf = fits["F"]
        row = {k: v[0] for k, v in fits.items()}
        row.update(seed=seed, order=sequence,
                   mismatches=int((ze.argmax(1) != zf.argmax(1)).sum().item()),
                   weights_max=max((pe[k]-pf[k]).abs().max().item() for k in pe),
                   logits_max=(ze-zf).abs().max().item())
        rows.append(row)
        del fits, pe, ze, pf, zf
    return parity, rows


def efficient():
    return sdpa_kernel([SDPBackend.EFFICIENT_ATTENTION, SDPBackend.FLASH_ATTENTION])


def timed_step(tag, p, x, c, pos, events, use_efficient):
    for v in p.values():
        v.grad = None
    with efficient() if use_efficient else nullcontext():
        start = hx.begin()
        events[0].record()
        loss = run(tag, p, x, c, pos).square().mean()
        events[1].record()
        loss.backward()
        events[2].record()
        cost = hx.finish(*start)
    check(tag, loss, p)
    for v in p.values():
        v.grad = None
    return [round(cost["seconds"]*1e6), round(events[0].elapsed_time(events[1])*1000),
            round(events[1].elapsed_time(events[2])*1000), cost["peak_extra_bytes"]]


def probe(batch, steps, c, rng):
    # One resident contiguous input, shared across all methods and repeats.
    torch.cuda.empty_cache()
    gen = torch.Generator(device="cuda").manual_seed(47000 + batch * 10000 + steps)
    x = torch.randn((batch, steps, 128), generator=gen, device="cuda", dtype=torch.float32)
    pos = torch.tensor(tc.baselines._positions(steps, 128), device="cuda", dtype=x.dtype)
    p = {k: params(k, 128, 128, 77) for k in "FAB"}
    events = [torch.cuda.Event(enable_timing=True) for _ in range(3)]
    active = "FAB"
    row = dict(b=batch, t=steps, orders=[], policy={}, skip={})
    # Require a memory-efficient backend for large attention scores. A fallback
    # to the automatic dispatcher is allowed only for small, bounded workloads.
    for k in order(rng, active):
        restrict = k != "F"
        try:
            try:
                timed_step(k, p[k], x, c, pos, events, restrict)
            except RuntimeError as error:
                if not restrict or "no available kernel" not in str(error).lower():
                    raise
                heads = 4 if k == "A" else 1
                if 5 * batch * heads * steps**2 * 4 > 3 * 2**30:
                    row["skip"][k] = "no_mem_efficient_backend"
                    active = active.replace(k, "")
                    continue
                restrict = False
                timed_step(k, p[k], x, c, pos, events, restrict)
            row["policy"][k] = ("efficient_or_flash" if restrict else "auto" if k != "F" else "hx")
            row[k] = []
        except torch.cuda.OutOfMemoryError:
            row["skip"][k] = "allocation_limit"
            active = active.replace(k, "")
    torch.cuda.empty_cache()
    for trial in range(REPEATS+1):
        seq = order(rng, active)
        if trial:
            row["orders"].append(seq)
        for k in seq:
            try:
                result = timed_step(k, p[k], x, c, pos, events,
                                    row["policy"][k] == "efficient_or_flash")
            except torch.cuda.OutOfMemoryError:
                row["skip"][k] = "allocation_limit"
                active = active.replace(k, "")
                continue
            if trial:
                row[k].append(result)
    row["reserved_end"] = torch.cuda.memory_reserved()
    return row


def main():
    if not torch.cuda.is_available():
        return {"device": "no_cuda"}
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("highest")
    torch.manual_seed(47)
    props = torch.cuda.get_device_properties(0)
    cap = min(CAP, int(.8 * props.total_memory))
    torch.cuda.set_per_process_memory_fraction(cap / props.total_memory, 0)
    c = torch.tensor(np.stack([hx.flow._CALL.c.T, hx.flow._PANIC.c.T], axis=2),
                     device="cuda", dtype=torch.float32).contiguous()
    compile_timer = hx.begin()
    for h in (16, 128):
        key = (h, torch.float32, c.device)
        hx._KERNELS[key] = hx.Kernels(*key)
    result = dict(device=props.name, torch=str(torch.__version__), cuda=torch.version.cuda,
                  allocator_cap=cap, compile_ms=round(1000 * hx.finish(*compile_timer)["seconds"], 3),
                  models={"F": "fused_hx", "E": "eager_hx", "A": "full_sdpa", "B": "bottleneck_sdpa"},
                  params128={k: sum(v.numel() for v in params(k, 128, 128, 77).values()) for k in "FAB"},
                  profile_fields=["wall_us", "forward_event_us", "backward_event_us", "extra_bytes"],
                  train_fields=["wall_us", "extra_bytes", "chosen", "val_ce", "hits", "test_ce"],
                  train_steps=690, test_n=360, order_seed=3295, profile=[])
    rng = np.random.default_rng(result["order_seed"])
    result["digits_grad_and_logits_max"], result["train"] = digit_runs(rng, c)
    long = torch.randn((32, 256, 128), device="cuda")
    result["long_grad_and_logits_max"] = max(hx.check_gradients(long, c, 128, 77).values())
    del long
    shapes = [(b, t) for b in (8, 32) for t in (64, 256, 1024, 4096)]
    for ix in rng.permutation(len(shapes)):
        result["profile"].append(probe(*shapes[ix], c, rng))
    return result


if __name__ == "__main__":
    try:
        text = json.dumps(main(), allow_nan=False, separators=(",", ":"))
        if len(text.encode()) >= 9500:
            raise ValueError(f"unexpected result length {len(text)}")
    except Exception as exc:
        text = json.dumps(dict(failure=type(exc).__name__, context=traceback.format_exc()[-3000:]))
    Path("result.json").write_text(text)
