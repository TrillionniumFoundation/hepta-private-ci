"""Hardware check using SHD training projections. No labels, optimization or model export."""

from time import perf_counter
import torch
from renewal_tensor import TensorWalk, reference
from renewal_speech import motion
from renewal_native import reprice
from hit_label import table


def tensor_test(X, coeff, device):
    torch.set_num_threads(1)
    gen = torch.Generator().manual_seed(3301)

    def sync():
        if device == "cuda":
            torch.cuda.synchronize()

    def run(key, dtype, part, vec, probe=None):
        data = X.to(device=device, dtype=dtype)
        co = coeff.to(device=device, dtype=dtype)
        if probe is not None:
            data = probe
        t = motion(table(data * 0.75, co)) if part == "motion" else data
        v = vec.to(device=device, dtype=dtype)

        def compute(x):
            p = x if part == "motion" else motion(table(x * 0.75, co))
            y = reference(p) if key == "auto" else TensorWalk.apply(p, key == "save")
            if part == "full":
                return reprice(y)
            return y

        if probe is not None:
            return (compute(t) * v).sum()
        t = t.detach().requires_grad_(True)
        sync()
        if device == "cuda":
            torch.cuda.reset_peak_memory_stats()
            before = int(torch.cuda.memory_allocated())
        start = perf_counter()
        res = compute(t)
        grad = torch.autograd.grad(res, t, v)[0]
        sync()
        seconds = perf_counter() - start
        peak = (
            int(torch.cuda.max_memory_allocated()) - before
            if device == "cuda"
            else None
        )
        if not bool(torch.isfinite(res).all() & torch.isfinite(grad).all()):
            raise ArithmeticError("non-finite")
        return res.detach().cpu(), grad.detach().cpu(), seconds, peak

    outputs = []
    methods = ("auto", "save", "redo")

    def err(x, y):
        return float((x.double() - y.double()).abs().max())

    for part in ["motion", "full"]:
        shape = (*X.shape[:2], 12, 2) if part == "motion" else X.shape
        directions = [
            torch.randn(shape, dtype=torch.float64, generator=gen) for _ in range(3)
        ]
        high = {}
        for dtype in [torch.float64, torch.float32]:
            stats = {key: dict(check=[], seconds=[], peaks=[]) for key in methods}
            for j in range(10):
                v = directions[j % 3]
                rows = {}
                for key in methods[j % 3 :] + methods[: j % 3]:
                    val, grad, time, peak = run(key, dtype, part, v)
                    rows[key] = (val, grad)
                    if j:
                        stats[key]["seconds"].append(time)
                        stats[key]["peaks"].append(peak)
                if j < 3:
                    if dtype == torch.float64:
                        high[j] = rows["auto"]
                    for k, (x, y) in rows.items():
                        a, b = rows["auto"]
                        c, d = high[j]
                        stats[k]["check"].append(
                            dict(
                                value=err(x, a),
                                grad=err(y, b),
                                reference_x=err(x, c),
                                reference_g=err(y, d),
                                norm=float(y.abs().max()),
                            )
                        )
            outputs.append(dict(part=part, precision=str(dtype), methods=stats))
        if part == "full":
            direction = torch.randn(X.shape, dtype=torch.double, generator=gen)
            # Common centered perturbation for all three computational graphs.
            finite = []
            for i, key in enumerate(methods):
                step = 2e-6
                a, b = [
                    run(
                        key,
                        torch.float64,
                        part,
                        directions[0],
                        (X + s * step * direction).to(device),
                    )
                    for s in (1, -1)
                ]
                fd = float((a - b) / (2 * step))
                bp = float((high[0][1] * direction).sum())
                finite.append(dict(key=key, fd=fd, reference_bp=bp, error=abs(fd - bp)))
    return dict(
        torch=str(torch.__version__), device=device, records=outputs, finite=finite
    )
