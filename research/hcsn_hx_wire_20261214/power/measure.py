"""Paired warm-run Digits training with optional, read-only NVML telemetry."""
import ctypes as ct
import json
from pathlib import Path
from threading import Event, Thread
from time import perf_counter as now, sleep
import traceback

import numpy as np
import torch
from torch.nn.functional import cross_entropy

import sweep_cuda as sc


TARGET = .45
SEEDS = (13, 41, 97)
BUDGET = 210
FIELDS = ("seconds", "counter_J", "integrated_J", "samples", "power_changes",
          "max_gap_ms", "util_max", "temp_C_max", "compute_min", "compute_max",
          "graphics_max", "boundary_ms", "resets", "counter_changes")


class Meter:
    """Single-device scope only. All nulls mean unknown, never zero."""
    def __init__(self):
        self.lib = self.handle = None
        self.status = "unavailable"
        try:
            lib = ct.CDLL("libnvidia-ml.so.1")
            if lib.nvmlInit_v2():
                return
            self.lib = lib
            n, h = ct.c_uint(), ct.c_void_p()
            if (lib.nvmlDeviceGetCount_v2(ct.byref(n)) or n.value != 1
                    or torch.cuda.device_count() != 1):
                self.status = "ambiguous_device"
                return
            if lib.nvmlDeviceGetHandleByIndex_v2(0, ct.byref(h)):
                return
            name = ct.create_string_buffer(128)
            if lib.nvmlDeviceGetName(h, name, ct.sizeof(name)) or (
                    name.value.decode(errors="replace") != torch.cuda.get_device_name(0)):
                self.status = "device_name_mismatch"
                return
            self.handle = h
            self.status = "nvml"
        except (OSError, AttributeError):
            pass

    def close(self):
        if self.lib:
            self.lib.nvmlShutdown()

    def get(self, suffix, ty=ct.c_uint, *args):
        if self.handle is None:
            return None
        fn = getattr(self.lib, "nvmlDeviceGet" + suffix, None)
        value = ty()
        if fn is None or fn(self.handle, *args, ct.byref(value)):
            return None
        return value[0] if isinstance(value, ct.Array) else value.value

    def processes(self, kind):
        if self.handle is not None:
            # v2/v3 nvmlProcessInfo_t: uint, uint64, uint, uint.
            # Use aligned oversized storage. Only the count is read/reported.
            buf = (ct.c_ulonglong * (8 * 64))()
            for version in ("_v3", "_v2"):
                name = "nvmlDeviceGet" + kind + "RunningProcesses" + version
                fn = getattr(self.lib, name, None)
                n = ct.c_uint(64)
                if fn and not fn(self.handle, ct.byref(n), buf):
                    return n.value
        return None

    def sample(self):
        t = now()
        e = self.get("TotalEnergyConsumption", ct.c_ulonglong)
        p = self.get("PowerUsage")
        stamp = (now() + t) * .5
        util = self.get("UtilizationRates", ct.c_uint * 2)
        temp = self.get("Temperature", ct.c_uint, 0)
        return stamp, e, p, util, temp, self.processes("Compute"), self.processes("Graphics")


def stats(rows, start, stop):
    t, e, p, util, temp, jobs, graphics = zip(*sorted(rows, key=lambda row: row[0]))
    dt = [b - a for a, b in zip(t, t[1:])]
    dE = [b - a for a, b in zip(e, e[1:]) if a is not None and b is not None]
    counter = (e[-1]-e[0]) / 1e3 if None not in (e[0], e[-1]) else None
    integ = changes = None
    if None not in p and min(p) > 0:
        integ = sum(gap * (a + b) / 2e3 for gap, a, b in zip(dt, p, p[1:]))
        changes = sum(a != b for a, b in zip(p, p[1:]))
    peak = lambda xs: max(xs) if None not in xs else None
    span_ms = (abs(start - t[0]) + abs(stop - t[-1])) * 1000
    return [round(stop-start, 6), counter, None if integ is None else round(integ, 4),
            len(t), changes, round(max(dt)*1000, 2), peak(util), peak(temp),
            min(jobs) if None not in jobs else None, peak(jobs), peak(graphics),
            round(span_ms, 3), sum(d < 0 for d in dE), sum(d > 0 for d in dE)]


def window(meter, job):
    done, readings = Event(), []

    def poll():
        while not done.wait(.05):
            readings.append(meter.sample())

    torch.cuda.synchronize()
    worker = Thread(target=poll, daemon=True)
    first = meter.sample()
    worker.start()
    start = now()
    try:
        out = job()
        torch.cuda.synchronize()
        stop = now()
    finally:
        done.set()
        worker.join()
    last = meter.sample()
    return [stats([first, *readings, last], start, stop), out]


def train(tag, seed, data, goal):
    """Same optimizer and checkpoint rule as sweep_cuda.train, optional early stop."""
    x, y, c, pos = data
    rng = np.random.default_rng(1000 + seed)
    p = sc.params(tag, 8, 16, seed)
    opt = torch.optim.Adam(list(p.values()), lr=.005)
    best = float("inf")
    for epoch in range(1, 31):
        order_gpu = torch.tensor(rng.permutation(1078), device="cuda")
        for ix in order_gpu.split(48):
            opt.zero_grad(set_to_none=True)
            loss = cross_entropy(sc.run(tag, p, x[ix], c, pos), y[ix])
            loss.backward()
            opt.step()
        with torch.no_grad():
            valid = sc.run(tag, p, x[1078:1437], c, pos)
            val = cross_entropy(valid, y[1078:1437]).item()
            if not np.isfinite(val):
                raise ValueError("nonfinite validation CE")
            if val < best:
                best, chosen = val, epoch
                selected = {k: v.detach().clone() for k, v in p.items()}
            if goal and best <= TARGET:
                break
    with torch.no_grad():
        test = sc.run(tag, selected, x[1437:], c, pos)
        hits = int((test.argmax(1) == y[1437:]).sum().item())
        ce = cross_entropy(test, y[1437:]).item()
    return [epoch, chosen, round(best, 8), hits, round(ce, 8), int(best <= TARGET)]


def control():
    a = torch.randn((2048, 2048), device="cuda")
    b = torch.empty_like(a)
    start = now()
    count = 0
    while now() - start < 2.5:
        for _ in range(8):
            torch.mm(a, a, out=b)
            count += 1
        torch.cuda.synchronize()
    return count


def measure(meter):
    start = now()
    hx = sc.hx
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("highest")
    torch.manual_seed(47)
    digits = hx.load_digits()
    x = (digits.images - digits.images[:1078].mean((0, 1))) / (
        digits.images[:1078].std((0, 1)) + 1e-6)
    x = torch.tensor(x, device="cuda", dtype=torch.float32)
    y = torch.tensor(digits.target, device="cuda", dtype=torch.long)
    pos = torch.tensor(sc.tc.baselines._positions(8, 16), device="cuda", dtype=x.dtype)
    c = torch.tensor(np.stack([hx.flow._CALL.c.T, hx.flow._PANIC.c.T], axis=2),
                     device="cuda", dtype=x.dtype).contiguous()
    data = x, y, c, pos
    compile_start = hx.begin()
    key = 16, torch.float32, c.device
    hx._KERNELS[key] = hx.Kernels(*key)
    rows = []
    result = dict(device=torch.cuda.get_device_name(0), torch=str(torch.__version__),
                  cuda=torch.version.cuda, meter=meter.status, budget_s=BUDGET,
                  compile_ms=round(hx.finish(*compile_start)["seconds"]*1000, 3),
                  seeds=SEEDS, target_val_ce=TARGET, test_n=360, steps_per_epoch=23,
                  params={}, fields=FIELDS, fits=["epochs", "chosen", "val_ce", "hits",
                                                 "test_ce", "target_reached"],
                  grad_logits_max=max(hx.check_gradients(x[:48], c, 16, 13).values()),
                  rows=rows, complete=False)
    for tag in "FBA":
        p = sc.params(tag, 8, 16, 21)
        result["params"][tag] = sum(v.numel() for v in p.values())
        opt = torch.optim.Adam(list(p.values()), lr=.005)
        cross_entropy(sc.run(tag, p, x[:48], c, pos), y[:48]).backward()
        opt.step()
        del p, opt
    rows.append(["load", 0, "-", *window(meter, control)])

    def idle(i):
        sleep(1.5)
        rows.append(["idle", i, "-", *window(meter, lambda: sleep(2.5))])

    rng = np.random.default_rng(3295)
    idle(0)
    for ix, mode in enumerate(("fixed", "goal")):
        labels = sc.order(rng, "FBA")
        seeds = SEEDS * (1 + ix)
        for block in range(3):
            for tag in labels[block:] + labels[:block]:
                if now() - start > BUDGET:
                    result["wall_s"] = round(now()-start, 3)
                    return result
                sleep(1.0)
                def job():
                    return [train(tag, seed, data, mode == "goal") for seed in seeds]
                rows.append([mode, block, tag, *window(meter, job)])
        idle(ix+1)
    result.update(complete=True, wall_s=round(now()-start, 3))
    return result


def main():
    if not torch.cuda.is_available():
        return dict(device="no_cuda", complete=False)
    meter = Meter()
    try:
        return measure(meter)
    finally:
        meter.close()


if __name__ == "__main__":
    try:
        text = json.dumps(main(), separators=(",", ":"), allow_nan=False)
        if len(text.encode()) >= 11000:
            raise ValueError(f"unexpected result length {len(text)}")
    except Exception as exc:
        text = json.dumps(dict(failure=type(exc).__name__, context=traceback.format_exc()[-2500:]))
    Path("result.json").write_text(text)
