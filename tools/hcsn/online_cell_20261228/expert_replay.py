"""All eight HIA experts and a changing three-number readout on saved F32 states."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from time import perf_counter

import numpy as np

from tools.hcsn.online_cell_20261228.audit_online import (
    BASE, REQUIRED, WIDTH, NativeAffine, ensure, mixture, online, score, validate)
from tools.hcsn.online_cell_20261228.check_native_stream import (
    PANEL, digest, directions, q24_affine_oracle)
from tools.hcsn.online_cell_20261228.native_switch import Switch, U
if __package__:
    from .native_experts import ExpertCore, History, NP, V
else:
    from native_experts import ExpertCore, History, NP, V


def execute(core, switch, affine, obs, hidden, basis):
    n = len(obs)
    ensure(1 <= n <= 127 and hidden.ndim == 2 and hidden.shape[0] == n
           and basis.shape == (2, hidden.shape[1]), "stream dimensions")
    zero = np.zeros(2, dtype="<f4")
    # Each row is independent. Only t's pair enters the step for t.
    features = affine.linear(hidden[None], basis, zero)[0]
    ensure(np.array_equal(features, q24_affine_oracle(hidden, basis, zero)), "MEM/LEARN")
    history = History(core)
    weights = np.full(8, U//8, dtype=NP)
    prior = None
    rows = np.empty((n, 3), dtype="<i4")
    signals = np.empty((n, 8))
    unrounded = np.empty((n, 6))
    masses = np.empty((n, 8))
    output = np.empty(n)
    for t, event in enumerate(obs):
        if t:
            weights = switch.step(weights, prior, event, t)
        base = history.step(event)
        result = core.factors(weights, base, features[t])
        ensure(result[:3].min() >= 0 and result[:3].max() < 1 << 31, "coefficient width")
        rows[t] = result[:3]
        output[t] = result[5]/U
        signals[t, :6] = result[6:]/U
        signals[t, 6:] = result[3:5]/U
        prior = signals[t]
        masses[t] = weights/U
        unrounded[t] = base/V
    return rows, output, signals, masses, unrounded, features


def verify_inputs(size, folder, replays, pin, panel):
    card = json.loads((folder/(size+".json")).read_bytes())
    ensure(card["size"] == size and card["panel"] == PANEL and card["pin"] == pin["manifest"]
           and card["parent"] == pin["parent"], "unexpected model")
    required = ("h", "mem", "learn", "weight", "mass", "bias", "inside", *REQUIRED, *BASE)
    with np.load(replays/(size+".npz"), allow_pickle=False) as a:
        saved = {k: a[k] for k in required}
    ensure(all(np.isfinite(x).all() and digest(x) == card["outputs"][k] for k, x in saved.items()),
           "invalid saved reference")
    d = WIDTH[size]
    heads = directions(d)
    ensure(saved["h"].shape == (len(panel), 128, d) and saved["h"].dtype == np.float32
           and np.array_equal(saved["mem"], heads["MEM"][0])
           and np.array_equal(saved["learn"], heads["LEARN"][0]), "hidden or head identity")
    return saved


def review(size, panel, data, core, switch, affine, destination):
    core.reset()
    affine.reset()
    before = switch.calls
    rows = []
    output = []
    actual_experts = []
    max_base = np.zeros(6)
    errors = {}
    counter = dict(changed_intercept=0, changed_a=0, changed_b=0, flips=0)
    offset = scored = 0
    native_seconds = 0.

    def compare(name, delta):
        err = float(np.max(np.abs(delta)))
        ensure(np.isfinite(err), "non-finite error " + name)
        errors[name] = max(errors.get(name, 0.), err)

    for i, stream in enumerate(panel):
        obs = stream["y"][:-1]
        n, lane = len(obs), i % 4
        hidden = data["h"][i, :n]
        basis = np.stack((data["mem"][lane], data["learn"][lane]))
        start = perf_counter()
        coeff, pred, signals, masses, basic, pair = execute(core, switch, affine, obs, hidden, basis)
        native_seconds += perf_counter()-start
        # From this point on, only diagnostics. The native writer has not consumed
        # any of the panel's original weights, posterior traces or expert predictions.
        seq = list(online(obs, signals[:, 6:]))
        scalar_ref = np.array([[row[0][name] for name in BASE] for row in seq])
        max_base = np.maximum(max_base, np.max(abs(basic-scalar_ref), axis=0))
        compare("six_after_q30", signals[:, :6]-scalar_ref)
        compare("native_outside", pred-np.sum(masses*signals, axis=1))
        compare("float_outside_same_pair", pred-np.asarray([row[0]["outside"] for row in seq]))
        compare("pair_vs_float", pair-hidden@basis.T)
        prior = None
        for t in range(n):
            entries = signals[t].tolist()
            prob = mixture(prior, entries, obs[t], t)
            compare("posterior_same_inputs", masses[t]-prob)
            prior = prob, entries
        span = slice(offset, offset+n)
        target = slice(scored, scored+n-7)
        p = data["mass"][span]
        reference = np.column_stack((p.sum(axis=1)/2, p[:, 0]/2, data["bias"][span]))
        compare("three_coefficients_vs_panel", coeff.astype(float)/U-reference)
        compare("posterior_pair_vs_panel", masses[:, 6:]-p)
        for j, key in enumerate(("changed_a", "changed_b", "changed_intercept")):
            counter[key] += int(np.count_nonzero(coeff[:, j] != np.rint(reference[:, j]*U)))
        full = np.sum(hidden*data["weight"][span], axis=1)+data["bias"][span]
        ensure(np.array_equal(full[7:].clip(0, 1), data["inside"][target]), "panel event order")
        compare("forecast_vs_panel_raw", pred-full)
        counter["flips"] += int(np.count_nonzero((pred[7:] >= .5) != (full[7:] >= .5)))
        rows.append(coeff)
        output.append(pred[7:].clip(0, 1))
        actual_experts.append(signals[7:, :6])
        offset += n
        scored += n-7
    ensure(offset == 1924 and scored == 1805 and switch.calls-before == offset-len(panel)
           and core.factor_count == core.basic_count == offset and core.hazard_count == 2*offset
           and affine.rows == 2*offset and affine.macs == 2*offset*WIDTH[size],
           "incomplete numerical path")
    raw_coefs = np.concatenate(rows)
    if destination is not None:
        destination.mkdir(parents=True, exist_ok=True)
        with (destination/(size+".npy")).open("xb") as f:
            np.save(f, raw_coefs, allow_pickle=False)
    forecasts = {k: data[k] for k in REQUIRED}
    forecasts["inside"] = np.concatenate(output)
    controls = score(panel, forecasts, "inside")
    all_six = np.concatenate(actual_experts)
    baseline = score(panel, {**forecasts, **{k: all_six[:, j] for j, k in enumerate(BASE)}}, "inside")
    internal = controls["methods"]["inside"]
    outside = max(errors["native_outside"], errors["float_outside_same_pair"]) <= 1.e-5
    six = {}
    for j, key in enumerate(BASE):
        d = all_six[:, j]
        six[key] = dict(q48_max_abs=float(max_base[j]),
                        q30_max_abs_vs_saved=float(abs(d-data[key]).max()),
                        forecast_flips=int(np.count_nonzero((d >= .5) != (data[key] >= .5))),
                        repository_brier=baseline["methods"][key]["repository_mean"])
    return dict(size=size, width=WIDTH[size], workflows=len(panel), proposals=offset, scored=scored,
                checked_native_seconds=native_seconds, signed_q24_rows=affine.rows,
                dense_readout_products=affine.macs, hazard_updates=core.hazard_count,
                hazard_candidates=core.candidates, q48_max_mass_error_units=core.max_mass_error,
                switch_updates=switch.calls-before, native_factor_writes=core.factor_count,
                coefficient_bytes=raw_coefs.nbytes, coefficient_payload_sha256=digest(raw_coefs),
                coefficient_dtype="little-endian signed int32 Q30", experts=six, max_abs=errors,
                **counter, outside_ok=outside, repository_brier=internal["repository_mean"],
                pooled_brier=internal["pooled"], workflow_brier=internal["stream_mean"],
                against_saved_controls=controls["checks"],
                meets_numeric_gate=controls["meets_numeric_gate"] and outside)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("research", "replays", "pins"):
        p.add_argument(key, type=Path)
    p.add_argument("sizes", nargs="+", choices=tuple(WIDTH))
    p.add_argument("--coefficients", type=Path, help="write local int32 rows to new files")
    args = p.parse_args()
    payload = (args.research/"panel.json").read_bytes()
    ensure(sha256(payload).hexdigest() == PANEL, "frozen panel changed")
    panel = json.loads(payload)
    validate(panel)
    pins = {r["size"]: r for r in map(json.loads, args.pins.read_text().splitlines())}
    with tempfile.TemporaryDirectory(prefix="hia-experts-") as tmp:
        core, switch, affine = ExpertCore(tmp), Switch(tmp), NativeAffine(tmp)
        print(json.dumps(dict(scope="Saved F32 hidden states, six Q48 experts, Q30 switching, "
                                    "Q24 MEM/LEARN and three Q30 coefficients per step.",
                              panel=PANEL, numpy=np.__version__, experts=core.report,
                              switch=switch.report, affine=affine.report)), flush=True)
        for size in args.sizes:
            saved = verify_inputs(size, args.research, args.replays, pins[size], panel)
            result = review(size, panel, saved, core, switch, affine, args.coefficients)
            print(json.dumps(dict(parent=pins[size]["parent"], pin=pins[size]["manifest"], **result),
                             allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
