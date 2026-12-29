"""Verify a complete saved HIA stream and connect the native states to changing rows."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import tempfile

import numpy as np

from tools.hcsn.online_cell_20261228.audit_online import (
    NativeAffine, Q, WIDTH, ensure, equal, native_rows, online, validate)
from tools.hcsn.renewal_evidence_20261228.native_fields import H

LAYERS = {"0.1B": 24, "0.5B": 30, "1B": 38}
NAMES = ("PERC", "MEM", "PRED", "CTRL", "VERIFY", "ACT", "LEARN")
PANEL = "fb65fc1a328662a672f7bef9c340536cc50183801ddcb41f70cdcc1c2ad7612a"


def digest(a):
    return sha256(a.tobytes(order="C")).hexdigest()


def identity(panel, record):
    i = next(j for j, s in enumerate(panel)
             if len(s["y"]) == 128 and 0 < sum(s["y"]) < 128)
    stream = panel[i]
    lane = i % 4
    ensure((record["stream"], record["repo"], record["workflow"], record["n"],
            record["active_lane"], record["panel_hash"]) ==
           (i, stream["repo"], stream["workflow"], 128, lane, PANEL), "different stream")
    x = np.zeros((1, 128, 32), dtype="<f4")
    x[0, :, lane] = 2*np.array(stream["y"])-1
    x[0, :, 4+lane] = 1
    x[0, :, 12+lane] = 1
    # For the finite input alphabet sqrt(1-z^2) is exactly 1-|z|.
    x[:, :, 16:] = 1-abs(x[:, :, :16])
    ensure(record["inputs"] == digest(x), "different event sequence")
    return i, lane, x


def directions(width):
    # Construct the seven signed DCT readout maps from public coordinates.
    m = np.arange(40, dtype=np.int64)[:, None]
    j = np.arange(width, dtype=np.int64)[None, :]
    c = np.cos((math.pi/width)*(j+.5)*m)*math.sqrt(2/width)
    c[((2*j+1)*m) % (2*width) == width] = 0.
    c[0] = 1/math.sqrt(width)
    c /= math.sqrt(width)/8
    fast, slow, fee, allow = c[32:36], c[36:40], c[8:12], c[12:16]
    pred = (fast+slow)/4
    maps = dict(PERC=(c[:4], 0.), MEM=(slow, 0.), PRED=(pred, .5),
                CTRL=(pred-fee, .5), VERIFY=(allow, -.5),
                ACT=(pred-fee+4*allow, -3.5), LEARN=(fast-slow, 0.))
    return {k: (w.astype("<f4"), np.full(4, b, "<f4")) for k, (w, b) in maps.items()}


def q24_affine_oracle(hidden, weights, bias):
    a, b, c = [np.rint(t.astype(np.float64)*Q).astype("<i8") for t in (hidden, weights, bias)]
    bound = int(abs(a).max())*a.shape[-1]*int(abs(b).max()) + Q*int(abs(c).max())
    ensure(bound < 1 << 63, "Q48 sum bound")
    return ((a @ b.T + c*Q).astype(np.float64)/(Q*Q)).astype("<f4")


def q24_changing_oracle(hidden, weights, bias):
    # Independent one-to-one signed projections, including the varying intercept.
    a, b, c = [np.rint(t.astype(np.float64)*Q).astype("<i8") for t in (hidden, weights, bias)]
    ensure(a.shape == b.shape and c.shape == (len(a),), "dynamic row dimensions")
    bound = int(abs(a).max())*a.shape[1]*int(abs(b).max()) + Q*int(abs(c).max())
    ensure(bound < 1 << 63, "dynamic Q48 sum bound")
    acc = np.einsum("ij,ij->i", a, b, dtype=np.int64)+c*Q
    return (acc.astype(float)/(Q*Q)).astype("<f4")


def coverage(record, size):
    d, depth = WIDTH[size], LAYERS[size]
    rows = d*(4*depth+1)+28
    products = 32*d + 4*depth*d*d + 28*d
    ensure(record["tensors"] == 2*(1+4*depth+7) and record["products"] == 128*products
           and record["verified_rows"] == 128*rows and record["state_pairs"] == 128*d*depth,
           "inconsistent coverage counts")
    peaks = np.asarray(record["peak_drive_clock_gate"])
    ensure(peaks.shape == (3,) and np.all((peaks >= 0) & (peaks <= [4, 16, 16])),
           "drive, clock or gate outside declared domain")


def decisions(scores, allow):
    ensure(scores.shape == allow.shape and np.isfinite(scores).all()
           and np.all(allow.sum(axis=1) == 1), "action dimensions")
    candidates = np.where(allow, scores, -np.inf)
    return np.argmax(np.column_stack((np.zeros(len(candidates)), candidates)), axis=1)


def brier(values, truth):
    ensure(values.shape == (127,) and len(truth) == 120 and np.isfinite(values).all(),
           "forecast domain")
    return math.fsum((max(0., min(1., float(v)))-y)**2
                     for v, y in zip(values[7:], truth, strict=True))/120


def changes(left, right):
    return int(np.count_nonzero((left[7:] >= .5) != (right[7:] >= .5)))


def describe(values, expected, y):
    scored = values[7:]
    chosen = scored >= .5
    labels = np.asarray(y, dtype=bool)
    return dict(brier=brier(values, y), flips_vs_panel=changes(values, expected),
                max_abs_vs_panel=float(abs(values.astype(float)-expected).max()),
                min_margin=float(np.min(abs(scored.astype(float)-.5))),
                positives=int(np.count_nonzero(chosen)),
                true_positives=int(np.count_nonzero(chosen & labels)),
                false_positives=int(np.count_nonzero(chosen & ~labels)),
                true_negatives=int(np.count_nonzero(~chosen & ~labels)),
                false_negatives=int(np.count_nonzero(~chosen & labels)),
                clipped=int(np.count_nonzero((scored < 0) | (scored > 1))))


def predictions(core, obs, hidden, directions):
    # Read both experts directly from this stream, using its actual HIA hidden states.
    traces = core.linear(hidden[None], directions, np.full(2, .5, "<f4"))[0]
    ensure(np.array_equal(traces, q24_affine_oracle(hidden, directions, np.full(2, .5, "<f4"))),
           "expert Q24 mismatch")
    stage = list(online(obs, traces))
    mass = np.asarray([entry[1] for entry in stage])
    weights = (mass @ directions).astype("<f4")
    bias = np.array([entry[2] for entry in stage], "<f4")
    external = np.array([entry[0]["outside"] for entry in stage])
    ensure(np.all((mass >= 0) & (mass <= 1)) and np.max(mass.sum(axis=1)) <= 1.
           and np.all(np.isfinite(weights)) and np.all(np.isfinite(bias)), "adaptive row domain")
    return weights, bias, external, mass


def read_arrays(directory, size, expected_keys):
    with np.load(directory/(size+".npz"), allow_pickle=False) as archive:
        ensure(set(archive.files) == set(expected_keys), "archive keys")
        arrays = {k: archive[k] for k in expected_keys}
    ensure(all(np.isfinite(v).all() for v in arrays.values()), "non-finite stored arrays")
    return arrays


def verify_record(size, record, panel, saved_dir, native_dir, parent, core):
    i, lane, x = identity(panel, record)
    d, depth = WIDTH[size], LAYERS[size]
    coverage(record, size)
    card = json.loads((saved_dir/(size+".json")).read_bytes())
    ensure(card["panel"] == PANEL and record["size"] == card["size"] == size
           and record["parent"] == parent["parent"] == card["parent"]
           and record["drive_manifest"] == parent["manifest"] == card["pin"], "parent identity")
    saved = read_arrays(saved_dir, size, card["outputs"])
    ensure(all(digest(a) == card["outputs"][name] for name, a in saved.items()),
           "saved panel fingerprint")
    arrays = read_arrays(native_dir, size, (*NAMES, "h", "reference", "terminal",
                                          "reference_terminal", "host"))
    h, f32 = arrays["h"], arrays["reference"]
    state, state32 = arrays["terminal"], arrays["reference_terminal"]
    ensure(h.shape == f32.shape == (1, 128, d) and h.dtype == np.float64 and f32.dtype == np.float32
           and np.max(abs(h)) <= 16 and np.max(abs(f32)) <= 16
           and np.array_equal(h*H, np.rint(h*H)), "hidden layout or Q27 domain")
    ensure(state.shape == state32.shape == (depth, 2, 1, d) and state.dtype == np.float64
           and state32.dtype == np.float32 and np.array_equal(state*Q, np.rint(state*Q))
           and state.min() >= 0 and state.max() <= 1 and state32.min() >= 0
           and state32.max() <= 1, "terminal state layout or Q24 domain")
    hidden_error = equal(h, f32, 1.e-4, "native hidden")
    terminal_error = equal(state, state32, 1.e-4, "terminal states")
    panel_error = equal(saved["h"][i], f32[0], 1.e-4, "saved panel hidden")
    for observed, key in ((hidden_error, "hidden_error"), (terminal_error, "state_error"),
                          (panel_error, "saved_vs_reference")):
        equal(observed, record[key], 1.e-10, "reported " + key)

    # No dense model loads. Exact signed integer head replay plus separate F32 projections.
    heads = directions(d)
    prior, errors = {}, {}
    for label, (w, b) in heads.items():
        actual = arrays[label]
        ensure(actual.shape == (1, 128, 4) and actual.dtype == np.float32
               and np.array_equal(actual, q24_affine_oracle(h, w, b)), "Q24 head " + label)
        prior[label] = f32[0] @ w.T + b
        errors[label] = equal(actual[0], prior[label], 1.e-4, "F32 head " + label)
        equal(errors[label], record["head_max"][label], 2.e-6, "reported maximum " + label)
    ensure(np.array_equal(saved["mem"], heads["MEM"][0])
           and np.array_equal(saved["learn"], heads["LEARN"][0]), "panel readout directions")
    equal(saved["base"][i], saved["h"][i] @ heads["PRED"][0].T + .5, 1.e-5, "panel PRED")

    allow = x[0, :, 12:16] > 0
    actual_actions = decisions(arrays["ACT"][0], allow)
    expected_actions = decisions(prior["ACT"], allow)
    panel_actions = decisions(saved["h"][i] @ heads["ACT"][0].T + heads["ACT"][1], allow)
    ensure(np.array_equal(actual_actions, np.where(arrays["ACT"][0, :, lane] > 0, lane+1, 0))
           and np.array_equal(actual_actions, expected_actions)
           and np.array_equal(expected_actions, panel_actions)
           and record["changed_actions"] == 0, "different ACT decisions")
    actual_pred = arrays["PRED"][0, :-1, lane]
    float_pred = prior["PRED"][:-1, lane]
    flips = changes(actual_pred, float_pred)
    ensure(flips == record["actual_forecast_flips"], "PRED threshold count")

    # Replay the dynamic rows at exactly their offsets, excluding seven warm-up proposals.
    history = panel[i]["y"]
    target = history[8:]
    first = sum(len(s["y"])-1 for s in panel[:i])
    score_start = sum(len(s["y"])-8 for s in panel[:i])
    sl = slice(first, first+127)
    w, b = saved["weight"][sl], saved["bias"][sl]
    ref = saved["h"][i, :-1]
    ensure(w.shape == ref.shape == (127, d) and b.shape == (127,)
           and w.dtype == b.dtype == ref.dtype == np.float32, "row slice")
    expected = np.sum(ref*w, axis=1)+b
    ensure(np.array_equal(np.clip(expected[7:], 0, 1),
                          saved["inside"][score_start:score_start+120]), "wrong scoring offset")
    equal(brier(expected, target), card["streams"][i]["loss"]["inside"], 1.e-12,
          "recorded stream Brier")
    ensure((card["streams"][i]["repo"], card["streams"][i]["workflow"]) ==
           (record["repo"], record["workflow"]), "panel workflow mismatch")
    active = h[0, :-1]
    host = arrays["host"]
    host_check = np.einsum("ij,ij->i", active, w.astype(np.float64))+b
    equal(host, host_check, 1.e-12, "saved per-event host projection")
    check = record["host_replayed_rows"]
    ensure(check["count"] == 127 and check["flips"] == changes(host, expected),
           "host replay count or flips")
    equal(brier(expected, target), check["saved_hidden_brier"], 1.e-12, "saved Brier")
    equal(brier(host, target), check["native_hidden_brier"], 1.e-12, "host Brier")
    equal(float(abs(host-expected).max()), check["max_error"], 1.e-12, "host discrepancy")

    core.reset()
    directed = np.stack(((saved["mem"][lane]+saved["learn"][lane])/2,
                         saved["mem"][lane]/2))
    # First hold the panel writer fixed, then regenerate it from the HIA expert traces.
    frozen, fixed_error, fixed_bound, _ = native_rows(core, active, w, b)
    nw, nb, outside, mass = predictions(core, history[:-1], active, directed)
    adaptive, fresh_error, fresh_bound, _ = native_rows(core, active, nw, nb)
    ensure(core.rows == 4*127 and core.macs == core.rows*d, "incomplete HIA readout")
    ensure(np.array_equal(frozen, q24_changing_oracle(active, w, b)) and
           np.array_equal(adaptive, q24_changing_oracle(active, nw, nb)),
           "dynamic Q24 mismatch")
    adaptive_agreement = equal(adaptive, outside, 1.e-5, "new row versus outside")
    return dict(size=size, parent=card["parent"], stream=i, repo=record["repo"],
                workflow=record["workflow"], active_lane=lane, inputs=digest(x),
                artifact_sha256=sha256((native_dir/(size+".npz")).read_bytes()).hexdigest(),
                row_start=first, scored_start=score_start, events=128, proposals=127, scored=120,
                observed_successes=sum(target), observed_failures=len(target)-sum(target),
                hidden_error=hidden_error, terminal_error=terminal_error,
                panel_vs_reference_hidden=panel_error, exact_q24_head_values=128*7*4,
                head_error=errors, actions_checked=len(actual_actions),
                nonzero_actions=int(np.count_nonzero(actual_actions)), changed_actions=0,
                min_action_margin=float(abs(arrays["ACT"][0, :, lane]).min()),
                original_pred_flips=flips, pred=describe(actual_pred, float_pred, target),
                fresh_vs_original_pred_flips=changes(adaptive, actual_pred),
                original_pred_f32_brier=brier(float_pred, target),
                panel_brier=brier(expected, target), host=describe(host, expected, target),
                native_panel_rows=describe(frozen, expected, target),
                native_fresh_rows=describe(adaptive, expected, target),
                fresh_vs_fixed_flips=changes(adaptive, frozen), fresh_vs_outside=adaptive_agreement,
                fresh_vs_fixed_max=float(abs(adaptive-frozen).max()),
                changed_rows=int(np.count_nonzero((nw.view("<u4") != w.view("<u4")).any(axis=1)
                                                   | (nb.view("<u4") != b.view("<u4")))),
                fresh_weight_sha256=digest(nw), fresh_bias_sha256=digest(nb),
                posterior_mass_error=float(abs(mass-saved["mass"][sl]).max()),
                max_affine_error=max(fixed_error, fresh_error), affine_bound=max(fixed_bound, fresh_bound),
                native_q48_rows=core.rows, native_products=core.macs)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("panel", "pins", "replays", "native", "receipts"):
        p.add_argument(key, type=Path)
    p.add_argument("sizes", nargs="+", choices=tuple(WIDTH))
    args = p.parse_args()
    raw = args.panel.read_bytes()
    ensure(sha256(raw).hexdigest() == PANEL, "unrecognized external snapshot")
    panel = json.loads(raw)
    validate(panel)
    def records(path):
        rows = [json.loads(line) for line in path.read_bytes().splitlines()]
        by_size = {x["size"]: x for x in rows}
        ensure(len(rows) == len(by_size), "duplicate run")
        return by_size
    receipts, pins = records(args.receipts), records(args.pins)
    with tempfile.TemporaryDirectory(prefix="hia-stream-readout-") as tmp:
        core = NativeAffine(tmp)
        print(json.dumps(dict(panel=PANEL, hia=core.report, numpy=np.__version__,
                              scope="Saved HIA states. Seven head oracles and dynamic readout only.")),
              flush=True)
        for size in args.sizes:
            result = verify_record(size, receipts[size], panel, args.replays, args.native,
                                   pins[size], core)
            print(json.dumps(result, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
