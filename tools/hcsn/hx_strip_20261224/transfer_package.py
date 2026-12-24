"""Construct a five-model replay with isolated, reversible contract transplantation."""

from pathlib import Path
import sys
import torch

from contract_package import build_chart, change


# SHARED
def transport_map():
    curve, anchor = contract_grid()
    bank = curve[:-3].reshape(769, 193, 5).numpy()
    base = np.r_[-anchor, curve[-3:].numpy()]
    rows = []
    for i in (8, 43):
        w = np.array([0.125, 0.75, 0.125])
        rows.append(np.einsum("i,j,ijk->k", w, w, bank[i - 1 : i + 2, 95:98, 1:]) - base)
    chart = np.stack(rows)
    inv = np.linalg.inv(chart[:, 1:3])
    return chart, inv, inv @ chart[:, 3]


def receive(boundaries, bits):
    # The receiver has no reference parameters, raw examples, labels or loss values.
    chart, inv, ab = transport_map()
    pq = (np.arctanh(boundaries / 0.08775) - chart[:, 0]) @ inv.T
    if not np.isfinite(pq).all() or (abs(pq) > SCALES).any():
        raise ArithmeticError("unrepresentable probe")
    if bits:
        peak = 2 ** (bits - 1) - 1
        quant = np.rint(pq * peak / SCALES)
        pq = quant * (SCALES / peak)
    value, clipped = decode(pq, ab)
    return value, clipped


def as_logits(value):
    lo, hi = np.array(RANGES).T

    def unscale(v):
        x = np.clip((v - lo) / (hi - lo), 1e-7, 1 - 1e-7)
        return np.log(x / (1 - x))

    return unscale(value) - unscale(np.array(nominal()))


@torch.no_grad()
def probes(model):
    w = model.contract_logit.detach()
    cols = coefficients(w).flatten(0, 1)
    d = cols.new_zeros((2, 8, len(cols)))
    d[:, 0, :] = d.new_tensor(np.arctanh((np.array([8.0, 43.0])[:, None] / 256 - 0.1) / 0.07))
    fp = Adaptive.apply(d, model.curve, model.anchor, cols)[:, 0].T.double().cpu().numpy()
    chart, _, _ = transport_map()
    exact = coefficients(w.double().cpu()).reshape(-1, 3).numpy()
    ref = 0.08775 * np.tanh(chart[None, :, 0] + exact @ chart[:, 1:].T)
    return ref, fp


@torch.no_grad()
def interventions(model, x, y, pred):
    target = model.contract_logit
    source = target.detach().clone()
    start = time.perf_counter()
    high, low = probes(model)
    candidates = {}
    for mode, b in (("reference", high), ("native", low)):
        for bits in [0, 8, 12, 16]:
            estimate, clip = receive(b, bits)
            v = as_logits(estimate)
            candidates[mode + str(bits)] = (source.new_tensor(v).view_as(source), clip)
    # Additional controls have access to the original parameters.
    lo, hi = np.array(RANGES).T
    position = (np.array(nominal()) - lo) / (hi - lo)
    ratio = 1 / (1 + np.exp(-source.double().cpu().numpy() - np.log(position / (1 - position))))
    for bits in [8, 12, 16]:
        n = 2**bits - 1
        q = lo + np.rint(n * ratio) * (hi - lo) / n
        candidates["parameter" + str(bits)] = (source.new_tensor(as_logits(q)), 0)
    candidates["permuted"] = (source.roll(1, dims=1), 0)
    candidates["nominal"] = (torch.zeros_like(source), 0)
    sync(x.device.type)
    cost = time.perf_counter() - start
    base = torch.cat([model(b) for b in x.split(2048)])
    assert torch.equal(base.argmax(1), pred)
    results = {}
    try:
        for key, (weights, clipped) in candidates.items():
            target.copy_(weights)
            score = torch.cat([model(b) for b in x.split(2048)])
            if not score.isfinite().all():
                raise ArithmeticError("invalid intervention")
            new = score.argmax(1)
            results[key] = dict(
                clipped=clipped,
                correct=int((new == y).sum()),
                changed=int((new != pred).sum()),
                max_score=float((score - base).abs().max()),
                pred=hashlib.sha256(new.cpu().numpy().astype("u1").tobytes()).hexdigest(),
            )
    finally:
        target.copy_(source)
    if not torch.equal(torch.cat([model(b) for b in x.split(2048)]), base):
        raise ArithmeticError("restore failed")
    return dict(probe_and_candidates=cost, restored=True, results=results)


# BUILD
def build_transfer():
    here = Path(__file__).resolve().parent
    extra = (here / "pair_codec.py").read_text()
    decoder = extra[extra.index("def decode(") : extra.index("@torch.no_grad()")]
    body = Path(__file__).read_text().split("# SHARED\n", 1)[1].split("# BUILD\n", 1)[0]
    add = "SCALES=np.array([.18,.032])\n\n" + decoder + body
    code = change(
        build_chart(),
        [
            ("def make_net(name):", add + "def make_net(name):"),
            ('modes = ["locked","learn","quadratic","attention"]', 'modes = ["learn"]'),
            (
                "    for level in (95, 97):\n        if linear:",
                """        edit["transfer"]=interventions(model,e,z,pred)
    for level in (95, 97):
        if linear:""",
            ),
            ('with open("chart.json",', 'with open("transfer.json",'),
        ],
    )
    compile(code, "transfer.py", "exec")
    return code


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build_transfer())
