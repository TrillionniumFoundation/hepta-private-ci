"""Independent numerical checks of v8 derivatives, curvature, bounds, missing-label extrema and readback."""
from calibrated import Path, load, np, norm, require, expit, audit
from calibrated_tradeoff import curvature, solve
from run import dump
from tempfile import TemporaryDirectory
import csv
import itertools
import sys


def check(ref):
    rng = np.random.default_rng(43186)
    a, _, panels = load(ref)
    for panel in panels.values():
        v = panel.v0
        for metric in ("nll", "pair"):
            lo = panel.extreme(metric, 1)["bound"]
            hi = panel.extreme(metric, -1)["bound"]
            for _ in range(12):
                x, u = rng.normal(size=(2,768))
                x = panel.r*x/norm(x)
                u /= norm(u)
                val, g = panel.fixed_value(x, metric)
                require(lo <= val <= hi, "fixed envelope")
                eps = 1.e-6
                plus, g1 = panel.fixed_value(x+eps*u, metric)
                minus, g2 = panel.fixed_value(x-eps*u, metric)
                require(abs((plus-minus)/(2*eps) - g@u) < 2.e-9, "directional derivative")
                h = (g1-g2)@u/(2*eps)
                require(-panel.bnds[metric,1] <= h <= panel.bnds[metric,-1], "curvature")
    panel = panels["test"]
    result = solve(panel)
    mu = result["trade_mu"]
    _, q, _ = panel.fixed(panel.v0)
    c = -panel.yone/panel.n + mu*panel.pairs.transpose(
        -panel.pairs.weights*expit(-panel.pairs.margin(np.log(q))))
    B = curvature(panel, c)
    for _ in range(24):
        v = rng.normal(size=768)
        v *= panel.r/norm(v)
        p, _, rho = panel.fixed(v)
        u = rng.normal(size=768)
        u /= norm(u)
        h = panel.x @ u
        r = h - (p*h).sum(1, keepdims=True)
        second = (c*rho*((1-rho)*r**2 - (p*r**2).sum(1,keepdims=True))).sum()
        require(second + 1e-12 >= u@B@u, "matrix curvature")
    missing = (a.y<0) & (a.day>a.days[2])
    require(missing.sum() == 6, "missing labels")
    labels = np.array(list(itertools.product(range(7), repeat=6)))
    from scipy.special import softmax
    prior = load(ref)[1]["early177"]
    q = a.beta + a.alpha*softmax(a.z0[missing], axis=1)
    regret = (np.log(prior)-np.log(q))[np.arange(6),labels].sum(1)
    gap = panel.n*result["source_nll"] + np.log(prior[panel.y]).sum()
    root = Path(__file__).resolve().parent/"calibrated_results"
    with (root/"calibrated_missing.csv").open() as f:
        for i, row in enumerate(csv.DictReader(f)):
            ok = ((labels==0)|(labels==6)).sum(1) <= i
            require(abs((gap+regret[ok].min())/232-float(row["v8_nll_minus_prior_source_worst"])) < 1e-12,
                    "completion enumeration")
    with TemporaryDirectory() as tmp:
        audit(ref, Path(tmp))
        dump(Path(tmp)/"calibrated_tradeoff.csv", [result])
        for file in root.glob("*.csv"):
            require(file.read_bytes() == (Path(tmp)/file.name).read_bytes(), "mismatch "+file.name)
    print("72 derivative and scalar-bound checks, 24 matrix checks, 117649 label completions, five CSVs verified.")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
