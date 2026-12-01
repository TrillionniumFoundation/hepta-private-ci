"""Input-box preservation for the fixed native dual-price quantized model.

The interval rule is a sufficient real-arithmetic condition under the proved
price monotonicity. This float64 implementation is not an outward-rounded
hardware certificate. It does not fit the encoder or select edits using test data.
"""
import hashlib
import json
import platform
import sys
from pathlib import Path
from time import perf_counter

import numpy as np
import scipy
import sklearn
from scipy.special import expit
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from quantized_edits import (Bank, CHANGED, FEATURE_HEADROOM, WEIGHT_HEADROOM,
                            inverse_hit, metrics, quantize, ridge, sha,
                            solve_box_qp, solve_integer_grid, split, target_matrix)
from pair_grid import refine_pairs

NATIVE = HERE.parents[2] / "hcsn_stopped_voltage_20261201" / "deep-native-direct"
sys.path.insert(0, str(NATIVE))
from native_graph import CELL, prices

SEEDS = (10559, 19013, 20921)
RADII = (1 / 1024, 1 / 256, 1 / 64, 1 / 16)
SLACK = 1e-8
SAMPLES = 32


def key_box(bank, center, radius, scale, bits):
    """Exact linear extrema, monotone prices/quantizers; FP64 evaluation."""
    radius = np.broadcast_to(np.asarray(radius), (len(center),))[:, None]
    low_input = np.maximum(0.0, center - radius)
    high_input = np.minimum(1.0, center + radius)
    positive, negative = np.maximum(bank.projection, 0), np.minimum(bank.projection, 0)
    low = ((low_input - bank.mean) / bank.sd @ positive
           + (high_input - bank.mean) / bank.sd @ negative + bank.bias)
    high = ((high_input - bank.mean) / bank.sd @ positive
            + (low_input - bank.mean) / bank.sd @ negative + bank.bias)
    left = prices(.08 + .72 * expit(low))
    right = prices(.08 + .72 * expit(high))
    low_raw = np.column_stack((left[0], right[1]))
    high_raw = np.column_stack((right[0], left[1]))
    lo = np.column_stack(((low_raw - bank.shift) / bank.unit, np.ones(len(center))))
    hi = np.column_stack(((high_raw - bank.shift) / bank.unit, np.ones(len(center))))
    lo, _ = quantize(lo, scale, bits)
    hi, _ = quantize(hi, scale, bits)
    if np.min(hi - lo) < -1e-10:
        raise AssertionError("price or quantizer interval ordering")
    return lo, hi


def margin_vectors(weights, winner):
    return weights[:, winner].T[:, :, None] - weights[None, :, :]


def linear_lower(lo, hi, vectors, winner):
    values = (np.einsum("nd,ndc->nc", lo, np.maximum(vectors, 0))
              + np.einsum("nd,ndc->nc", hi, np.minimum(vectors, 0)))
    values[np.arange(len(winner)), winner] = np.inf
    return values.min(axis=1)


def bounds(bank, center, radius, scale, bits, parent_vectors, edit_vectors, winner, fraction):
    lo, hi = key_box(bank, center, radius, scale, bits)
    parent = linear_lower(lo, hi, parent_vectors, winner)
    retained = linear_lower(lo, hi, edit_vectors - fraction * parent_vectors, winner)
    return np.minimum(parent, retained)


def radius_search(bank, center, scale, bits, pv, ev, winner, fraction):
    def lower(radius):
        return bounds(bank, center, radius, scale, bits, pv, ev, winner, fraction)
    zero = lower(0.0)
    if not np.all(zero > SLACK):
        raise AssertionError("pointwise protection did not imply positive initial slack")
    lo = np.zeros(len(center))
    hi = np.full(len(center), .25)
    capped = lower(hi) > SLACK
    for _ in range(32):
        mid = (lo + hi) / 2
        good = lower(mid) > SLACK
        lo = np.where(good, mid, lo)
        hi = np.where(good, hi, mid)
    lo[capped] = .25
    fixed = [{"radius": radius, "passing": int(np.sum(lower(radius) > SLACK))}
             for radius in RADII]
    return lo, dict(fraction=fraction, radius=lo.tolist(),
                    minimum=float(lo.min()), median=float(np.median(lo)),
                    maximum=float(lo.max()), capped=int(capped.sum()),
                    minimum_returned_bound=float(lower(lo).min()),
                    fixed_radii=fixed)


def probe(bank, center, radius, scale, bits, parent, edited, winner, rng, fraction=None):
    radius = np.broadcast_to(np.asarray(radius), (len(center),))[:, None]
    lo_x, hi_x = np.maximum(0., center-radius), np.minimum(1., center+radius)
    u = rng.uniform(size=(len(center), SAMPLES, center.shape[1]))
    u[:, 0] = 0.
    u[:, 1] = 1.
    points = lo_x[:, None] + (hi_x-lo_x)[:, None]*u
    keys, _ = quantize(bank.keys(points.reshape(-1, center.shape[1])), scale, bits)
    shaped = keys.reshape(len(center), SAMPLES, -1)
    low, high = key_box(bank, center, radius[:, 0], scale, bits)
    excess = float(max(np.max(low[:, None]-shaped), np.max(shaped-high[:, None])))
    pa, ed = (keys @ parent).reshape(len(center), SAMPLES, 10), (keys @ edited).reshape(len(center), SAMPLES, 10)
    parent_class, edit_class = pa.argmax(2), ed.argmax(2)
    record = dict(points=len(center)*SAMPLES, key_enclosure_excess=excess,
                  parent_anchor_winner_changes=int(np.sum(parent_class != winner[:, None])),
                  edited_anchor_winner_changes=int(np.sum(edit_class != winner[:, None])),
                  edited_parent_disagreements=int(np.sum(edit_class != parent_class)))
    if fraction is not None:
        pi = np.take_along_axis(pa, winner[:, None, None], 2)-pa
        ei = np.take_along_axis(ed, winner[:, None, None], 2)-ed
        gap = ei-fraction*pi
        gap[np.arange(len(center)), :, winner] = np.inf
        record["minimum_fraction_slack"] = float(gap.min())
        assert record["parent_anchor_winner_changes"] == 0
        assert record["edited_anchor_winner_changes"] == 0
        assert record["minimum_fraction_slack"] > 0
        assert excess < 1e-10
    return record


def case(seed, ds):
    started = perf_counter()
    x, y = ds.data / 16., ds.target
    rng = np.random.default_rng(seed)
    p, e, ai, test = split(y, rng)
    anchors = ai[:128]
    bank = Bank(prices, rng, x[p])
    kp, ke, ka, kt = [bank.keys(x[ix]) for ix in (p, e, anchors, test)]
    weights = ridge(kp, inverse_hit(target_matrix(y[p])), 1.)
    new_y = np.where(np.isin(y[test], CHANGED), 11-y[test], y[test])
    goal = inverse_hit(target_matrix(11-y[e])[:, CHANGED])
    setup_seconds = perf_counter()-started
    records = []
    for bits in (4, 8):
        qmax = 2**(bits-1)-1
        fs = np.maximum(abs(kp).max(0)*FEATURE_HEADROOM, 1e-12)/qmax
        fs[-1] = 1./qmax
        ws = np.maximum(abs(weights).max(0)*WEIGHT_HEADROOM, 1e-12)/qmax
        qe, _ = quantize(ke, fs, bits)
        qa, _ = quantize(ka, fs, bits)
        qt, _ = quantize(kt, fs, bits)
        parent, _ = quantize(weights, ws, bits)
        pa, pt = qa @ parent, qt @ parent
        residual = goal-qe @ parent[:, CHANGED]
        begin = perf_counter()
        if bits == 4:
            initial, initial_diagnostic = solve_integer_grid(qe, residual, qa, pa, parent, ws, bits)
            delta, diagnostic = refine_pairs(qe, residual, qa, pa, parent, ws, initial)
            diagnostic["initial_coordinate"] = initial_diagnostic
            method = "single_then_pair"
        else:
            delta, diagnostic = solve_box_qp(qe, residual, qa, pa, parent, ws, bits,
                                             np.arange(len(parent)), True)
            method = "robust_qp"
        proposed = parent.copy()
        proposed[:, CHANGED] += delta
        edited, clipped = quantize(proposed, ws, bits)
        assert clipped == 0
        edit_seconds = perf_counter()-begin
        measured = metrics(edited, qa, qt, pa, pt, y[test], new_y)
        assert measured["anchor_retained"] == 128
        assert measured["minimum_original_margin_fraction"] >= .5-1e-7
        winner = pa.argmax(1)
        pv, ev = margin_vectors(parent, winner), margin_vectors(edited, winner)
        begin = perf_counter()
        regions = []
        for fraction in (0., .5):
            radii, record = radius_search(bank, x[anchors], fs, bits, pv, ev, winner, fraction)
            record["independent_probe"] = probe(bank, x[anchors], radii, fs, bits,
                                                parent, edited, winner, rng, fraction)
            regions.append(record)
        outside = [{"radius": radius, **probe(bank, x[anchors], radius, fs, bits,
                                               parent, edited, winner, rng)}
                   for radius in (1/16, 1/8)]
        region_seconds = perf_counter()-begin
        records.append(dict(bits=bits, method=method, diagnostic=diagnostic,
                            edit_seconds=edit_seconds, region_and_probe_seconds=region_seconds,
                            metrics=measured, feature_scale=fs.tolist(), weight_scale=ws.tolist(),
                            parent_weights=parent.tolist(), edited_weights=edited.tolist(),
                            regions=regions, outside=outside))
        print(json.dumps(dict(seed=seed, bits=bits, method=method,
                              radius_medians=[r["median"] for r in regions],
                              outside_disagreements=[r["edited_parent_disagreements"] for r in outside],
                              edit_seconds=edit_seconds, region_seconds=region_seconds)), flush=True)
    if seed == 10559:
        reference = json.loads((HERE.parent/"pair_grid_results.json").read_text())
        previous = next(row for row in reference["runs"] if row["seed"] == seed)
        expected = next(r for r in previous["records"] if r["method"] == "single_then_pair")
        assert abs(records[0]["metrics"]["changed_test_accuracy"]-expected["changed_test_accuracy"]) < 1e-14
        assert sha(test.astype("<i8")) == previous["test_split_sha256"]
    return dict(seed=seed, development_seed=seed == 10559, setup_seconds=setup_seconds,
                total_seconds=perf_counter()-started,
                splits={k:{"indices":ix.tolist(),"sha256":sha(ix.astype("<i8"))}
                        for k,ix in (("parent",p),("edit",e),("anchors",anchors),("test",test))},
                bank={k:getattr(bank,k).tolist() for k in ("mean","sd","projection","bias","shift","unit")},
                records=records)


if __name__ == "__main__":
    start = perf_counter()
    assert CELL.amortized >= CELL.recovery_value and CELL.face >= CELL.recovery_value
    ds = load_digits()
    with threadpool_limits(limits=1):
        rows = [case(seed, ds) for seed in SEEDS]
    paths = [Path(__file__), HERE/"PROTOCOL.zh.md",
             *[HERE.parent/n for n in ("edit_sensitivity.py","decision_edit.py","quantized_edits.py","pair_grid.py")],
             NATIVE/"native_graph.py", NATIVE/"native_contract.py"]
    result = dict(scope="Fixed native price bank, quantized feature/weight representations, FP64 arithmetic.",
                  numerical_limit="Real-arithmetic sufficient condition; no outward-rounded hardware certificate.",
                  source_sha256={str(p.relative_to(HERE.parents[3])):hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in paths},
                  dataset={"data_sha256":sha(ds.data.astype("<f8")),"target_sha256":sha(ds.target.astype("<i8")),
                           "source":"sklearn bundled digits, normalized pixels in [0,1]"},
                  environment={"python":platform.python_version(),"numpy":np.__version__,
                               "scipy":scipy.__version__,"sklearn":sklearn.__version__},
                  monotonic_contract={"annuity":CELL.amortized,"recovery":CELL.recovery_value,"face":CELL.face},
                  runs=rows, total_seconds=perf_counter()-start)
    (HERE/"results.json").write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
    print(json.dumps({"completed_seeds":len(rows),"total_seconds":result["total_seconds"]}),flush=True)
