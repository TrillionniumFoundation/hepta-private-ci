"""Check single-state writes, endpoint integrals and dependent-threshold counterexamples."""

import numpy as np
import torch
from roll_switch import read
from roll_dither import WIDTH, DELAYS, issue, hold, value, endpoint


def coupled():
    # Eight positive targets. First coordinate is not the smallest write probability.
    n = 1024
    d = WIDTH
    length = 1 + 2 * d
    mesh = (torch.arange(n, dtype=torch.double) + 0.5) * length / n - d
    x = torch.tensor([0.65, 0.18, 0.76, 0.71, 0.82, 0.56, 0.93, 0.85], dtype=torch.double)
    step = 4 * length / n
    u = mesh.unsqueeze(0).expand(8, n)

    def terminal(p, r):
        z = issue(p, r, torch.zeros((8, 4, n), dtype=torch.double))
        z = hold(z, torch.zeros((8, 16, n), dtype=torch.double))
        return value(z)

    # Independent thresholds factor the expected product into marginal integrals.
    # The shared threshold instead gives one integral of a product.
    lines = []
    response = terminal(x[:, None], u)
    for delta in (-step, step):
        shifted = x.clone()
        shifted[0] += delta
        r = terminal(shifted[:, None], u)
        lines.append([float(r.mean(1).prod()), float(r.prod(0).mean())])
    fd = (np.array(lines[1]) - np.array(lines[0])) / (2 * step)
    expected = float(response[1:].mean(1).prod()) / length
    invalid = float(response[1:].prod(0).mean()) / length
    assert abs(fd[0] - expected) < 1e-11 and abs(fd[1]) < 1e-12 and invalid > 0.1
    # Also force the two actual conditional endpoint commands with other bits fixed.
    fixed = u.clone()
    fixed[1:] = 0.02
    pts = []
    for boundary in (-d, 1 + d):
        fixed[0] = boundary
        pts.append(float(terminal(x[:, None], fixed).prod(0).mean()))
    assert pts == [1.0, 0.0]
    print("byte, independent, predicted, common, misapplied", fd[0], expected, fd[1], invalid)


def commands():
    p = torch.tensor([[0.0, 0.001, 0.5, 0.999, 1.0]], dtype=torch.double)
    z = torch.zeros(1, 21, 5, dtype=torch.double)
    assert torch.equal(endpoint(p, z, amplitude=0.0), torch.zeros(2, 1, 5, dtype=p.dtype))
    for i in (8, 64, 512):
        w = 1 / i
        for sign in (-1, 1):
            eps = z + sign * 0.2
            old = issue(p, torch.full_like(p, -w if sign < 0 else 1 + w), eps[:, :4], width=w)
            pair = endpoint(p, eps, w, state=old)
            torch.testing.assert_close(pair[0], torch.full_like(p, 1 / (1 + 2 * w)))
            assert pair[1].min() > 0 and pair[1].max() < 1 / (1 + 2 * w)
    bad = z.clone()
    bad[:, 6] = 0.201
    try:
        endpoint(p, bad)
    except ValueError:
        pass
    else:
        raise AssertionError("bad disturbance")


def archives():
    for width in (8, 64, 512):
        data = read("roll_dither_grad_" + str(width))
        for k in map(str, DELAYS):
            a = data["ordinary"][k]
            assert a["n"] == 65536 and a["median"] == 0
            assert 0 <= a["nonzero"] <= a["active"] <= a["n"]
            if k != "0":
                assert a["pending"] == a["nonzero"] == 0
            b = data["integral"][k]
            for name in ("pressure", "plateau"):
                assert abs(b[name]["quadrature"] - b[name]["endpoint"]) < 1e-11
            assert abs(b["plateau"]["endpoint"] - 1 / (1 + 2 / width)) < 1e-14
            assert abs(b["plateau"]["antithetic"] - 0.38) < 2e-4
            c = data["singular"][k]
            if k != "4096":
                assert abs(c["log10"] - c["bp_log10"]) < 1e-8
            else:
                assert c["log10"] > 308 and c["bp_log10"] is None
    for power in (1, 64):
        mass = read("roll_mass_av_64_" + str(power))["rows"]["4096"]
        for i in range(4):
            doc = read(f"roll_dither_av_{power}_{i}")
            assert doc["words"] == 1812 * 8 * 4 * doc["n"]
            assert doc["reference"]["byte"] == mass["hits"]
            for k in map(str, DELAYS):
                v = doc["rows"][k]
                b = np.array(v["byte"])
                y = np.array(v["bit"])
                assert b.shape == y.shape == (2, 151) and (b >= 0).all() and (b <= 6).all()
                assert (y >= 8 * b).all() and (y <= 42 + b).all()
                if doc["kind"] == "strata":
                    assert v["max_error"] <= 1 / doc["n"] + 2 * WIDTH / (1 + 2 * WIDTH) + 1e-12
            print(power, doc["kind"], doc["n"], b.sum(), y.sum(), v["rmse"])


if __name__ == "__main__":
    torch.set_num_threads(1)
    commands()
    coupled()
    archives()
