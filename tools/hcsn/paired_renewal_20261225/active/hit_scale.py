"""Two-price transport of discounted competing risks with an explicit survival residual."""

from pathlib import Path
from hashlib import sha256
import torch, json, math
from dual_hit import moments, rates, DISCOUNT
from hit_precision import assess, digest, sample
from quotes import Q0, DQ, boundary
from abandonment import quotes_to_coordinates


def support(n):
    hi = 2.4 / n
    k = math.atanh(1.1 * hi / 0.35**2)
    g = math.acosh((1 + DISCOUNT * (hi / 0.35) ** 2) * math.cosh(k))
    limit = (n - 1) * k + math.log(math.sinh(n * g) / math.sinh(g))
    lack = math.log1p((0.8 * n / 1.6) ** 2 / DISCOUNT)
    assert limit < 54 and lack < 9
    return [limit, lack]


def unit(logp, scheme):
    if scheme == "linear":
        return logp.exp()
    if scheme == "log":
        return 1 + logp / 54
    if scheme == "odds":
        rest = torch.log1p(-logp.exp().sum(-1, keepdim=True))
        return (logp - rest + 54) / 63
    raise ValueError("unsupported transformation")


def inverse(x, scheme):
    if scheme == "linear":
        return x
    if scheme == "log":
        return ((x - 1) * 54).exp()
    if scheme == "odds":
        logits = x * 63 - 54
        return torch.cat([logits, torch.zeros_like(logits[..., :1])], -1).softmax(-1)[
            ..., :2
        ]
    raise ValueError("unsupported transformation")


def quote(x):
    if not bool(((x >= 0) & (x <= 1)).all()):
        raise ArithmeticError("out of support")
    return boundary(Q0 + DQ * 0.95 * (2 * x - 1))


def quantize(p, bits):
    if bits is None:
        return p
    if bits not in (16, 24):
        raise ValueError("unsupported precision")
    lo, hi = boundary(p.new_tensor([Q0 - DQ, Q0 + DQ]))
    levels = 2**bits - 1
    return lo + ((p - lo) / (hi - lo) * levels).round() * ((hi - lo) / levels)


def read(p):
    return (quotes_to_coordinates(p) / 0.95 + 1) / 2


def run():
    torch.set_num_threads(1)
    paths = [
        "hit_scale.py",
        "hit_precision.py",
        "dual_hit.py",
        "hit_cpu.json",
        "abandonment.py",
        "../quotes.py",
    ]
    old = json.loads(Path("hit_cpu.json").read_text())
    rows = []
    for original in old["rows"]:
        n, size, kind = (original[k] for k in ("n", "size", "kind"))
        raw = sample(n, size, kind)
        assert original["hash"] == [digest(x) for x in raw]
        mu, s, b, w = raw
        h = moments(rates(mu, s, b, n), w)[0]
        modes = {}
        for scheme in ("linear", "log", "odds"):
            u = unit(h, scheme)
            p = quote(u)
            tests = {}
            for bits in (None, 16, 24):
                code = quantize(p, bits)
                v = read(code)
                pred = inverse(v, scheme)
                report = assess(pred, w, mu, s, b, kind == "center")
                if scheme == "linear":
                    assert (
                        json.loads(json.dumps(report)) == original["tests"][str(bits)]
                    )
                tests[str(bits)] = report
            modes[scheme] = dict(min=float(u.min()), max=float(u.max()), tests=tests)
        rows.append(dict(n=n, kind=kind, size=size, support=support(n), modes=modes))
    return dict(
        torch=str(torch.__version__),
        source={f: sha256(Path(f).read_bytes()).hexdigest() for f in paths},
        rows=rows,
    )


if __name__ == "__main__":
    print(json.dumps(run(), allow_nan=False, separators=(",", ":")))
