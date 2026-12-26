"""Compare fixed-duration mass, both counts and gradients with a separate dense exponential."""

import torch, time, statistics, json
from pathlib import Path
from hashlib import sha256
from renewal_bench import sample
from span_fixed import uniform, augmented, tail, LIMIT, OMEGA


def evaluate(inputs, kind, back):
    params = [x.detach().requires_grad_(back) for x in inputs]
    m, q = kind(*params)
    if not back:
        return m, q
    a = (m * torch.linspace(-0.5, 1.5, 33, dtype=m.dtype)).sum()
    b = (q * q.new_tensor([0.19, -0.43])).sum()
    return (m.detach(), q.detach(), *torch.autograd.grad(a + b, params))


def case():
    torch.set_num_threads(1)
    states = sample(32, 128)
    times = torch.linspace(0, 1.5, 128, dtype=torch.float64)
    times[:16] = times.new_tensor([0.05, 1.5, 0.05, 1.5] * 4)
    times[16] = 0
    pack = (*states, times)
    vals = evaluate(pack, uniform, True)
    ref = evaluate(pack, augmented, True)
    gaps = [float((x - y).abs().max()) for x, y in zip(vals, ref, strict=True)]
    assert max(gaps) < 1e-8 and vals[0].min() >= -1e-14
    times = []
    for bp in (False, True):
        records = []
        for j in range(5):
            out = {}
            for kind in [uniform, augmented][:: 1 if j % 2 == 0 else -1]:
                stamp = time.perf_counter()
                evaluate(pack, kind, bp)
                out[kind.__name__] = time.perf_counter() - stamp
            records.append(out)
        times.append(
            dict(
                raw=records,
                median={
                    k: statistics.median(item[k] for item in records)
                    for k in records[0]
                },
            )
        )
    paths = ["span_check.py", "span_fixed.py", "renewal_bench.py"]
    return dict(
        source={k: sha256(Path(k).read_bytes()).hexdigest() for k in paths},
        torch=str(torch.__version__),
        batch=128,
        omega=OMEGA,
        limit=LIMIT,
        tail=tail(),
        gaps=gaps,
        normalization=float((vals[0].sum(-1) - 1).abs().max()),
        seconds=times,
    )


if __name__ == "__main__":
    print(json.dumps(case(), separators=(",", ":"), allow_nan=False))
