"""All-live serial verification and isolated perturbation controls."""
from dataclasses import replace
from hashlib import sha256

import numpy as np
from scipy.linalg import cho_factor, cho_solve

import hybrid as h
from ..hidden_aggregate import reference
from ..hidden_kernel import audit as baseline
from ..hidden_stream import audit as original, protocol as p
from . import codec as q


def independent(packet, cfg, n):
    # Decode via bit planes without using the production packing logic.
    scales = np.frombuffer(packet, "<f4", cfg.d, 1).astype(float)
    payload = np.frombuffer(packet, np.uint8, offset=1+cfg.d*4)
    plane = np.unpackbits(payload, bitorder="little")[:cfg.bits*cfg.n].reshape(-1, cfg.bits)
    top = 2**(cfg.bits-1)-1
    signed = plane.astype(float) @ (2.**np.arange(cfg.bits))-top
    rows, cols = np.triu_indices(cfg.d)
    r = np.zeros((cfg.d, cfg.d))
    r[rows, cols] = signed/top*scales[cols]
    g = np.rint((r.T @ r)*(336.9/n)*2.**32).astype(np.int64)
    right = np.zeros((cfg.d, 10), np.int64)
    right[:, packet[0]] = g[:, -1]
    return g, right


def packed(tables, live, cfg):
    g = sum(tables[t][0] for t in sorted(live))
    b = sum(tables[t][1] for t in sorted(live))
    upper = g[np.triu_indices(cfg.d)]
    check = sha256(upper.tobytes()+b.tobytes()).digest()
    a = g.astype(float)*2.**-32+cfg.ridge*np.eye(cfg.d)
    return cho_solve(cho_factor(a), b.astype(float)*2.**-32), check


def predict(x, model):
    return (x @ model).argmax(axis=1)


def diagnostics(feature, actual, ideal, dataset):
    z, y, mass, ridge = dataset
    residual = z.T @ ((y-z @ actual)*mass[:, None])-ridge*actual
    return dict(
        weight_frobenius=float(np.linalg.norm(actual-ideal)),
        posterior_bound=float(np.linalg.norm(residual)/ridge),
        loss_gap=baseline.loss(z, y, mass, ridge, actual)-baseline.loss(z, y, mass, ridge, ideal),
        changes={tag: int(np.sum(predict(a, actual) != predict(a, ideal))) for tag, a in feature.items()})


def kernels(raw, domains, reverse, cfg, mapping, raw_map, panels, models, logs, digests):
    z = {t: mapping.transform(x) for t, x in raw.items()}
    exact_x = {t: raw_map.transform(x) for t, x in raw.items()}
    mapped = {tag: mapping.transform(row[0]) for tag, row in panels.items()}
    exact_test = {tag: raw_map.transform(row[0]) for tag, row in panels.items()}
    y = {t: np.eye(10)[np.full(len(x), domains[t])] for t, x in raw.items()}
    thin = replace(cfg, bits=8)
    tables = {c.bits: {t: independent(q.encode(x, domains[t], c), c, len(x)) for t, x in z.items()}
              for c in (cfg, thin)}
    output = {name: {tag: [] for tag in panels} for name in ("compressed", "int8", "centers", "exact")}
    checks = []
    for phase, (live, _, _) in enumerate(p.stages(reverse)):
        ref, verify = packed(tables[cfg.bits], live, cfg)
        low, _ = packed(tables[8], live, thin)
        target = np.vstack([y[t] for t in live])
        mass = np.concatenate([np.full(len(y[t]), 336.9/len(y[t])) for t in live])
        inputs = np.vstack([z[t] for t in live]), target, mass, cfg.ridge
        exact = np.vstack([exact_x[t] for t in live]), target, mass, cfg.ridge
        float_model = baseline.batch(*inputs)
        ideal = baseline.batch(*exact)
        diag = dict(int8=diagnostics(mapped, low, float_model, inputs),
                    compressed=diagnostics(mapped, ref, float_model, inputs),
                    changed_dictionary={}, total_changes={})
        for tag in panels:
            orig = predict(exact_test[tag], ideal)
            mid = predict(mapped[tag], float_model)
            current = predict(mapped[tag], ref)
            diag["changed_dictionary"][tag] = int(np.sum(orig != mid))
            diag["total_changes"][tag] = int(np.sum(orig != current))
            for key, choice in (("exact", orig), ("centers", mid), ("int8", predict(mapped[tag], low))):
                output[key][tag].append(np.broadcast_to(choice, (len(h.SEEDS), len(choice))))
            output["compressed"][tag].append(np.stack([
                predict(mapped[tag], models[s][phase][0]) for s in h.SEEDS]))
        for seed in h.SEEDS:
            b = models[seed][phase][0]
            gap = float(np.abs(b-ref).max())
            error = abs(baseline.loss(*inputs, b)-baseline.loss(*inputs, ref))
            same = digests[seed][phase] == verify
            count = sum(int(np.count_nonzero(predict(x, ref) != predict(x, b))) for x in mapped.values())
            logs[str(seed)]["steps"][phase].update(integer=same, difference=gap, loss_error=error,
                serial_changes=count, verified=(same and gap < 1e-7 and error < 1e-9 and count == 0))
        checks.append(diag)
    return {arm: {tag: np.stack(states, axis=1) for tag, states in panel.items()}
            for arm, panel in output.items()}, checks


def replay(raw, domains, reverse, panels, models, logs):
    y = {t: np.eye(10)[np.full(len(x), domains[t])] for t, x in raw.items()}
    order = p.batches(reverse)
    predictions = {tag: [] for tag in panels}
    for seed in h.SEEDS:
        states = original.replay(raw, y, seed, order, "replay_bp")
        states.append(original.replay(raw, y, seed, order[:1]+order[2:], "replay_bp")[-1])
        per_seed = {tag: [] for tag in panels}
        for phase, (live, _, _) in enumerate(p.stages(reverse)):
            x = np.vstack([raw[t] for t in live])
            labels = np.vstack([y[t] for t in live])
            model, ref = models[seed][phase], states[phase]
            gap = float(max(np.abs(a-b).max() for a, b in zip(model, ref, strict=True)))
            loss_diff = abs(reference.loss(model, x, labels)-reference.loss(ref, x, labels))
            differences = 0
            for tag, (u, _, _) in panels.items():
                pred = reference.predict(u, model)
                per_seed[tag].append(pred)
                differences += int(np.count_nonzero(pred != reference.predict(u, ref)))
            logs[str(seed)]["steps"][phase].update(difference=gap, loss_error=loss_diff,
                serial_changes=differences, verified=(gap < 1e-7 and loss_diff < 1e-9 and not differences))
        for tag in panels:
            predictions[tag].append(per_seed[tag])
    return {tag: np.array(v) for tag, v in predictions.items()}
