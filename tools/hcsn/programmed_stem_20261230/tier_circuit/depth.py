"""Post-hoc projection-only factorial check of depth, clock count and RMS width."""
import argparse
from itertools import product
import json
from pathlib import Path

from circuit import (HERE, WIN, LOSE, P, BASE, GAIN, KAPPA, STRONG, WEAK, H, reference, np,
                     flow, sig, durations, digest, require)
from trial import load, by_length, protect


def projected(x, ids, d, stages, clocks):
    """Only RMS depends on d here. Some combinations cannot fit a physical d-wide block."""
    q = x[:, :7].astype(float)
    r, z = np.zeros_like(q), np.zeros((len(x), clocks, 7))
    ref = 7/64+1.e-6
    prior = (stages+1)/(2*stages)
    signal = []
    for i in range(stages):
        for write in (True, False):
            rho = np.sqrt(ref/(ref+(r*r).sum(1)/d+(z*z).mean((1, 2))/256))[:, None]
            v = q*rho
            drive = BASE*v
            if not write:
                term = GAIN*rho*(z.mean(1)@H.T)
                drive += term
                signal.append(float(abs(term).max()))
            stim = np.hstack((drive, -drive))
            r += flow(stim, P["base_durations"][0 if write else 1], ids)/(2*stages)
            if write:
                g1 = sig(KAPPA*(v[:, LOSE]-WEAK))-sig(-KAPPA*WEAK)
                g2 = sig(KAPPA*(v[:, WIN]-STRONG))-sig(-KAPPA*STRONG)
                for j, t in enumerate(durations(clocks)):
                    m = flow(stim, float(t), ids)
                    z[:, j] += (2/stages)*(m[:, WIN]*g1+m[:, LOSE]*g2)
    return 4*r, {"ideal_average_fraction_if_identical_writes": prior, "feedback_peaks": signal}


def run(folder):
    raw, labels = load(folder)
    x, groups = reference.pack(raw)
    records = []
    for d, n, m in product((64, 1024), (1, 12), (1, 24)):
        values, detail = projected(x, groups, d, n, m)
        pool, _ = by_length(values, groups)
        pred = protect("smoke", raw, reference.classify(pool, raw))
        checkpoint = {(64, 1, 1): "SMOKE.json", (1024, 12, 24): "0.1B.json"}.get((d, n, m))
        detail.update(denominator_width=d, clocks=m, layer_pairs=n,
                      fits_hidden_rows=bool(d>=14+42*m and d-7>=32+7*m), endpoint=checkpoint)
        for name, choice in zip(("parent", "both"), pred):
            detail[name] = dict(correct=int(np.sum(choice==labels)), predictions=digest(choice.tobytes()),
                                by_class=np.bincount(labels[choice==labels], minlength=7).tolist())
            if checkpoint:
                expected = json.loads((HERE/checkpoint).read_bytes())["grades"]["compact_same"][name]
                require(detail[name]["predictions"]==expected["predictions"], "projection endpoint")
        records.append(detail)
    return dict(post_hoc=True, projected_only=True, grid=records, source={f:digest((HERE/f).read_bytes())
                for f in ("depth.py", "SMOKE.json", "0.1B.json", "circuit.py", "trial.py")})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("data", type=Path)
    p.add_argument("--save", type=Path)
    args = p.parse_args()
    output = json.dumps(run(args.data), sort_keys=True, allow_nan=False, indent=2)+"\n"
    if args.save:
        with args.save.open("x") as f:
            f.write(output)
    else:
        require((HERE/"DEPTH.json").read_text()==output)
    print("Verified both projection endpoints and retained all eight diagnostic combinations.")
