"""HIA expert directions, changing row construction and readout on saved states."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile

import numpy as np

from tools.hcsn.online_cell_20261228.audit_online import (
    BASE, REQUIRED, WIDTH, NativeAffine, ensure, mixture, native_rows,
    online, score, validate)
from tools.hcsn.online_cell_20261228.check_native_stream import (
    PANEL, digest, directions, q24_affine_oracle, q24_changing_oracle, verify_record)


if __package__:
    from .native_switch import Switch, U
else:
    from native_switch import Switch, U


def project(core, switch, obs, hidden, basis):
    """HIA fused probabilities and affine operations. Six scalar experts remain on the host."""
    ensure(hidden.ndim == 2 and hidden.shape[0] == len(obs) and
           basis.shape == (2, hidden.shape[1]) and np.isin(obs, [0, 1]).all(),
           "writer dimensions")
    n, width = hidden.shape
    core.reset()
    intercept = np.full(2, .5, "<f4")
    traces = core.linear(hidden[None], basis, intercept)[0]
    ensure(np.array_equal(traces, q24_affine_oracle(hidden, basis, intercept)), "expert dot")
    prior = None
    native_prior = np.full(8, U//8, dtype="<i8")
    previous_experts = None
    steps = switch.calls
    mass_error = 0.
    probabilities = np.empty((n, 8), float)
    mass = np.empty_like(probabilities)
    outside = np.empty(n)
    exact = np.empty(n)
    for t, (forecast, pair, offset) in enumerate(online(obs, traces)):
        entries = [forecast[k] for k in BASE] + traces[t].astype(float).tolist()
        # The current observation scores the previous proposal, never its own forecast.
        weights = mixture(prior, entries, obs[t], t)
        prior = weights, entries
        ensure(weights[-2:] == pair, "unexpected expert order")
        probabilities[t] = entries[:6] + [.5, .5]
        ensure(abs(float(weights @ probabilities[t])-offset) < 1.e-12, "intercept composition")
        # Only previous forecasts and the current outcome may enter this HIA call.
        if t:
            native_prior = switch.step(native_prior, previous_experts, obs[t], t)
        previous_experts = np.asarray(entries)
        mass[t] = native_prior/U
        mass_error = max(mass_error, float(np.max(abs(mass[t]-weights))))
        outside[t] = mass[t] @ previous_experts
        exact[t] = forecast["outside"]
    ensure(switch.calls-steps == n-1, "posterior call count")
    ensure(np.isfinite(mass).all() and mass.min() >= 0 and mass.max() <= 1 and
           np.max(abs(mass.sum(axis=1)-1)) <= 8/U, "posterior probabilities")

    # HIA matrix times a two-component vector writes all width coefficients of each row.
    neutral = np.zeros(width, "<f4")
    rows = core.linear(mass[None, :, -2:], basis.T, neutral)[0]
    ensure(np.array_equal(rows, q24_affine_oracle(mass[:, -2:], basis.T, neutral)),
           "dynamic coefficients")
    # The bias is the eight-way dot with both HCSN expert values replaced by one half.
    zero = np.zeros(1, "<f4")
    bias = np.array([core.linear(p[None, None], a[None], zero)[0, 0, 0]
                     for p, a in zip(probabilities, mass, strict=True)], "<f4")
    ensure(np.array_equal(bias, q24_changing_oracle(probabilities, mass, np.zeros(n))),
           "dynamic bias")
    result, _, _, _ = native_rows(core, hidden, rows, bias)
    ensure(np.array_equal(result, q24_changing_oracle(hidden, rows, bias)), "native row dot")
    ensure(core.rows == n*(width+4) and core.macs == n*(5*width+8), "missing native operation")
    return rows, bias, result, outside, mass[:, -2:], mass_error, exact


def review(panel, streams, saved, core, switch, native=None):
    row_count = score_count = rebuilt = 0
    forecasts = {kind: [] for kind in (*REQUIRED, "inside")}
    counters = dict(products=0, exact_signed_rows=0, changed_weights=0, changed_intercepts=0,
                    scored_threshold_flips=0)
    errors = dict(max_abs_raw=0., max_abs_outside=0., max_abs_mass=0.,
                  max_f64_posterior_error=0., max_abs_f64_outside=0.)
    before = switch.calls
    row_digest, bias_digest = sha256(), sha256()
    for i in streams:
        history = panel[i]["y"]
        lane = i % 4
        n = len(history)-1
        rp = sum(len(s["y"])-1 for s in panel[:i])
        sp = sum(len(s["y"])-8 for s in panel[:i])
        rs = slice(rp, rp+n)
        ss = slice(sp, sp+n-7)
        basis = np.stack(((saved["mem"][lane]+saved["learn"][lane])/2, saved["mem"][lane]/2))
        hidden = saved["h"][i, :n] if native is None else native[0, :n]
        row, offset, output, outside, mass, posterior_err, exact = project(
            core, switch, history[:-1], hidden, basis)
        errors["max_f64_posterior_error"] = max(errors["max_f64_posterior_error"], posterior_err)
        row_count += n
        score_count += n-7
        row_digest.update(row.tobytes())
        bias_digest.update(offset.tobytes())
        reference = np.sum(saved["h"][i, :n]*saved["weight"][rs], axis=1)+saved["bias"][rs]
        ensure(np.array_equal(reference[7:].clip(0, 1), saved["inside"][ss]), "panel index")
        counters["products"] += core.macs
        counters["exact_signed_rows"] += core.rows
        dw = row.view("<u4") != saved["weight"][rs].view("<u4")
        db = offset.view("<u4") != saved["bias"][rs].view("<u4")
        counters["changed_weights"] += int(dw.sum())
        counters["changed_intercepts"] += int(db.sum())
        counters["scored_threshold_flips"] += int(np.count_nonzero((output[7:] >= .5)
                                                                    != (reference[7:] >= .5)))
        rebuilt += int(np.count_nonzero(dw.any(axis=1) | db))
        for key, difference in (("max_abs_raw", output-reference),
                                ("max_abs_outside", output-outside),
                                ("max_abs_f64_outside", output-exact),
                                ("max_abs_mass", mass-saved["mass"][rs])):
            ensure(np.isfinite(difference).all(), "nonfinite difference")
            errors[key] = max(errors[key], float(abs(difference).max()))
        forecasts["inside"].extend(np.clip(output[7:], 0, 1).tolist())
        for kind in REQUIRED:
            forecasts[kind].extend(saved[kind][ss].tolist())
    scores = score([panel[i] for i in streams], forecasts, "inside")
    reported = scores["methods"]["inside"]
    result = dict(workflows=len(streams), proposals=row_count, scored=score_count,
                  posterior_updates=switch.calls-before, checked_posterior_scalars=8*(switch.calls-before),
                  changed_rows=rebuilt, **counters, **errors, weight_sha256=row_digest.hexdigest(),
                  bias_sha256=bias_digest.hexdigest(), outside_ok=max(
                      errors["max_abs_outside"], errors["max_abs_f64_outside"]) <= 1.e-5,
                  repository_brier=reported["repository_mean"], pooled_brier=reported["pooled"])
    if native is None:
        result.update(meets_numeric_gate=scores["meets_numeric_gate"] and result["outside_ok"],
                      controls={k: dict(mean_difference=scores["methods"][k]["inside_minus"],
                                        wins=scores["methods"][k]["inside_wins"],
                                        max_omission=max(scores["methods"][k]["leave_one_out"]))
                                for k in REQUIRED})
    else:
        result.update(stream=streams[0], above_threshold=int(sum(x >= .5 for x in forecasts["inside"])))
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("panel", "pins", "replays"):
        p.add_argument(key, type=Path)
    p.add_argument("sizes", nargs="+", choices=tuple(WIDTH))
    p.add_argument("--one-native", type=Path, nargs=2, metavar=("STATES", "RECEIPTS"))
    args = p.parse_args()
    raw = args.panel.read_bytes()
    ensure(sha256(raw).hexdigest() == PANEL, "unexpected panel")
    panel = json.loads(raw)
    validate(panel)
    pins = {r["size"]: r for r in map(json.loads, args.pins.read_text().splitlines())}
    source = "saved HIA stream" if args.one_native else "full panel on saved F32 hidden states"
    with tempfile.TemporaryDirectory(prefix="hia-writer-") as tmp:
        core, switch = NativeAffine(tmp), Switch(tmp)
        print(json.dumps(dict(panel=PANEL, scope=source, build=core.report,
                              posterior=switch.report, numpy=np.__version__)), flush=True)
        for size in args.sizes:
            card = json.loads((args.replays/(size+".json")).read_bytes())
            ensure(card["size"] == size and card["panel"] == PANEL
                   and pins[size]["parent"] == card["parent"]
                   and pins[size]["manifest"] == card["pin"], "version mismatch")
            with np.load(args.replays/(size+".npz"), allow_pickle=False) as a:
                saved = {k: a[k] for k in a.files}
            ensure(all(digest(value) == card["outputs"][k] for k, value in saved.items()),
                   "damaged replay")
            expected = directions(WIDTH[size])
            ensure(all(np.array_equal(saved[k.lower()], expected[k][0]) for k in ("MEM", "LEARN")),
                   "unexpected expert basis")
            states = None
            streams = list(range(len(panel)))
            if args.one_native:
                folder, receipts = args.one_native
                records = [row for row in map(json.loads, receipts.read_text().splitlines())
                           if row["size"] == size]
                ensure(len(records) == 1, "native stream receipt")
                check = verify_record(size, records[0], panel, args.replays, folder, pins[size], core)
                streams = [check["stream"]]
                with np.load(folder/(size+".npz"), allow_pickle=False) as a:
                    states = a["h"]
                ensure(check["artifact_sha256"] == sha256((folder/(size+".npz")).read_bytes()).hexdigest(),
                       "stream artifact changed")
            result = review(panel, streams, saved, core, switch, states)
            print(json.dumps(dict(size=size, parent=card["parent"], pin=card["pin"], **result),
                             allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
