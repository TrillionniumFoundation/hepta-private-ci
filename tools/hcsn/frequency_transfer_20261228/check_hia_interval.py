"""Native HIA two-event switching on the held-out panel of saved F32 states."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import tempfile

import numpy as np

from tools.hcsn.online_cell_20261228.audit_online import NativeAffine, WIDTH, ensure, equal
from tools.hcsn.online_cell_20261228.check_native_stream import digest, directions, q24_changing_oracle
from tools.hcsn.online_cell_20261228.native_experts import ExpertCore
from tools.hcsn.online_cell_20261228.native_switch import Switch, U
from tools.hcsn.online_cell_20261228.expert_replay import execute
from tools.hcsn.frequency_transfer_20261228.protocol import REPOS
if __package__:
    from .native_interval import IntervalCore, Interval
else:
    from native_interval import IntervalCore, Interval


PANEL = "6a4aef62981063a8306e8658d0410face5721aac23195509d5c6c2f5f8d1e011"
FREEZE = "b606bee149cb08b48739093fe7bae61b70354307b62048368697cfbb9fe08073"
PRIMARY = ("parent", "live", "always", "compact_live", "compact_gated",
           "no_stem_live", "ema", "constant")
MATCHED = ("parent", "live", "always", "gated")


def load(folder, replays, decisions, size, pin):
    card = json.loads((folder/(size+".json")).read_bytes())
    meta = json.loads((replays/(size+".json")).read_bytes())
    ensure(card["size"] == meta["size"] == size and card["panel"] == meta["panel"] == PANEL
           and card["parent"] == meta["parent"] == pin["parent"]
           and card["drive"] == meta["pin"] == pin["manifest"], "panel or model identity")
    path = decisions/(size+".npz")
    ensure(sha256(path.read_bytes()).hexdigest() == card["measured_sha256"], "decision archive")
    with np.load(path, allow_pickle=False) as archive:
        ref = {k: archive[k] for k in archive.files}
    keys = ("h", "weight", "mass", "mem", "learn", "bias", "base", "inside")
    with np.load(replays/(size+".npz"), allow_pickle=False) as archive:
        saved = {k: archive[k] for k in keys}
    ensure(all(digest(v) == meta["outputs"][k] and np.isfinite(v).all() for k, v in saved.items()),
           "replay arrays")
    ensure(saved["h"].shape == (33, 128, WIDTH[size]) and saved["h"].dtype == np.float32
           and ref["coefficients"].shape == (1573, 3)
           and all(p.shape == (3135,) and np.all((p >= 0) & (p <= 1))
                   for k, p in ref.items() if k != "coefficients"), "array bounds")
    heads = directions(WIDTH[size])
    ensure(all(np.array_equal(saved[k.lower()], heads[k][0]) for k in ("MEM", "LEARN")),
           "readout identity")
    equal(saved["inside"], ref["live"], 2.e-6, "full-panel live alignment")
    w, bias = heads["PRED"]
    parent = saved["h"].reshape(-1, WIDTH[size]) @ w.T + bias
    equal(parent.reshape(saved["base"].shape), saved["base"], 2.e-6, "F32 parent direction")
    return card, saved, ref


def branches(y, parent, shadow, integer=False):
    """Beginning at event j, only use outcomes at j-2 and j-1. Initial adoption is fixed."""
    ensure(len(parent) == len(shadow) == len(y) and len(y) > 0, "interval sizes")
    def word(x):
        return round(float(x)*U) if integer else float(x)
    def loss(p, j):
        return sum((word(p[i])-word(y[i]))**2 for i in (j-2, j-1))
    margins = [loss(parent, j)-loss(shadow, j) for j in range(2, len(y), 2)]
    take = np.repeat([True]+[margin > 0 for margin in margins], 2)[:len(y)]
    return take, np.asarray(margins)


def native_sequence(core, rows, pair, parent, y):
    ensure(len(rows) == len(parent) == len(pair) == len(y), "native history sizes")
    gate = Interval(core)
    flags, held, selected = [], [], []
    for t, (row, features, base) in enumerate(zip(rows, pair, parent, strict=True)):
        active, candidate, result = gate.issue(row, features, base)
        flags.append(active)
        held.append(candidate/U)
        selected.append(result/U)
        # No current label enters issue(), even when a previous decision rejected adoption.
        gate.feedback(y[t])
    flags = np.array(flags)
    selected, held = np.array(selected), np.array(held)
    quantized = np.rint(parent*U)/U
    control, _ = branches(y, quantized, held, True)
    ensure(np.array_equal(flags, control) and
           np.array_equal(selected, np.where(control, held, quantized)), "gate reference")
    return flags, dict(always=held, gated=selected, parent=quantized)


def score(panel, forecasts):
    losses = {}
    counts = {key: Counter() for key in forecasts}
    streams = {key: [] for key in forecasts}
    start = 0
    for s in panel:
        y = np.asarray(s["y"][8:], dtype=np.float64)
        end = start+len(y)
        for key, values in forecasts.items():
            p = values[start:end]
            ensure(len(p) == len(y) and np.all((p >= 0.) & (p <= 1.)), "invalid scores")
            errors = (p-y)**2
            streams[key].append((s["repo"], float(errors.mean()), float(errors.sum())))
            counts[key].update(hits=int(np.count_nonzero((p < .5) & (y == 0))),
                               missed=int(np.count_nonzero((p >= .5) & (y == 0))),
                               false_alarms=int(np.count_nonzero((p < .5) & (y == 1))))
        start = end
    repos = sorted({s["repo"] for s in panel})
    for key, rows in streams.items():
        ensure(len(forecasts[key]) == start, "extra probabilities")
        values = [np.mean([loss for name, loss, _ in rows if name == repo]) for repo in repos]
        losses[key] = dict(brier=float(np.mean(values)), workflow=float(np.mean([v[1] for v in rows])),
                           pooled=sum(v[2] for v in rows)/start, repo=np.array(values), **counts[key])
    return losses


def verdict(metrics):
    details = {}
    for key in PRIMARY:
        gap = metrics["gated"]["repo"] - metrics[key]["repo"]
        count = len(gap)
        mean = float(gap.mean())
        leads = int(np.count_nonzero(gap < -1.e-10))
        omitted = max(float(np.delete(gap, i).mean()) for i in range(count))
        accepted = count >= 6 and mean < 0. and leads*2 > count and omitted < 0.
        details[key] = dict(mean_minus=mean, wins=leads, max_loo=omitted, accepted=accepted)
    return dict(controls=details, passed=all(r["accepted"] for r in details.values()))


def assess(panel, original, native):
    def compact(m):
        return {k: v for k, v in m.items() if k != "repo"}
    baseline = score(panel, original)
    replaced = score(panel, {**original, **native})
    fixed = verdict({**baseline, "gated": replaced["gated"]})
    detail = {}
    for key in MATCHED:
        difference = native[key]-original[key]
        detail[key] = dict(frozen=compact(baseline[key]), hia=compact(replaced[key]),
                           max_abs=float(abs(difference).max()),
                           flips=int(np.count_nonzero((native[key] >= .5) != (original[key] >= .5))))
    return dict(losses=detail, against_frozen=fixed, against_matched=verdict(replaced)), baseline


def compare_size(panel, size, card, saved, ref, experts, switch, affine, interval):
    experts.reset()
    affine.reset()
    previous_calls = switch.calls
    offset = scored = segment = 0
    counts = Counter()
    scheduled = sha256()
    outputs = {k: [] for k in MATCHED}
    maxima = {}
    min_margin = float("inf")
    def update(key, value):
        maxima[key] = max(maxima.get(key, 0.), float(value))

    for i, s in enumerate(panel):
        history = s["y"][:-1]
        y = s["y"][8:]
        n, m = len(history), len(y)
        lane = i % 4
        row = card["streams"][i]
        ensure((row["repo"], row["workflow"], row["n"]) == (s["repo"], s["workflow"], m),
               "different workflow")
        selected = slice(offset, offset+n)
        ss = slice(scored, scored+m)
        h = saved["h"][i, :n]
        mem, learn = saved["mem"][lane], saved["learn"][lane]
        coeff, pred, signals, mass, _, pair = execute(experts, switch, affine, history, h,
                                                      np.stack((mem, learn)))
        active = coeff[7:]
        scheduled.update(active[::2].tobytes(order="C"))
        update("outside_native", np.max(abs(pred-(mass*signals).sum(axis=1))))
        parent = saved["base"][i, 7:n, lane].astype(float).clip(0, 1)
        decision, values = native_sequence(interval, active, pair[7:], parent, y)
        values["live"] = pred[7:].clip(0, 1)
        for name in MATCHED:
            outputs[name].append(values[name])

        # Rebuild the frozen F32 held rows and all decisions independently.
        src = np.arange(m)//2*2
        old_w = saved["weight"][selected][7:]
        old_b = saved["bias"][selected][7:]
        old_mass = saved["mass"][selected][7:]
        rows = np.column_stack((old_mass.sum(axis=1)/2, old_mass[:, 0]/2, old_b)).astype("<f4")
        n_segments = len(rows[::2])
        stored = ref["coefficients"][segment:segment+n_segments]
        ensure(np.array_equal(rows[::2], stored), "frozen coefficient order")
        update("three_coefficients", np.max(abs(active[::2].astype(float)/U-stored)))
        held32 = np.sum(h[7:]*old_w[src], axis=1)+old_b[src]
        held32 = held32.astype(float).clip(0, 1)
        live32 = np.sum(h[7:]*old_w, axis=1)+old_b
        ensure(np.array_equal(parent, ref["parent"][ss]) and
               np.array_equal(held32, ref["always"][ss]) and
               np.array_equal(live32.astype(float).clip(0, 1), ref["live"][ss]),
               "wrong F32 row, interval or event")
        frozen, margin = branches(y, parent, held32)
        ensure(np.array_equal(ref["gated"][ss], np.where(frozen, held32, parent)),
               "frozen gate reconstruction")
        # Older hia_always uses Q24 arithmetic with F32 writer coefficients.
        old_q24 = q24_changing_oracle(pair[7:], rows[src, :2], rows[src, 2]).astype(float).clip(0, 1)
        legacy, _ = branches(y, parent, old_q24)
        ensure(np.array_equal(old_q24, ref["hia_always"][ss]) and
               np.array_equal(np.where(legacy, old_q24, parent), ref["hia_gated"][ss]),
               "legacy HIA row identity")

        rounded, _ = branches(y, parent, held32, True)
        same_inputs, _ = branches(y, values["parent"], values["always"])
        counts.update(
            adopted_frozen=int(frozen[::2].sum()), adopted_hia=int(decision[::2].sum()),
            compared_prior_intervals=n_segments-1, final_singletons=m % 2,
            alternative_events=int(decision.sum()), parent_events=m-int(decision.sum()),
            branch_flips=int(np.count_nonzero(frozen[::2] != decision[::2])),
            affected_events=int(np.count_nonzero(frozen != decision)),
            legacy_vs_hia_branches=int(np.count_nonzero(legacy[::2] != decision[::2])),
            rounding_only_branches=int(np.count_nonzero(rounded[::2] != frozen[::2])),
            integer_vs_float_same_inputs=int(np.count_nonzero(same_inputs[::2] != decision[::2])),
            frozen_ties=int(np.count_nonzero(margin == 0)))
        # A squared error on [0,1] changes by at most twice the probability perturbation.
        per_event = 2*(abs(held32-values["always"])+abs(parent-values["parent"]))
        limits = per_event[:len(margin)*2].reshape(-1, 2).sum(axis=1)
        safe = abs(margin) > limits + 1.e-14
        ensure(not np.any(safe & (frozen[2::2] != decision[2::2])), "margin inconsistency")
        counts["strict_margin_certificate"] += int(safe.sum())
        # A tighter, label-conditioned estimate bounds each squared loss change individually.
        target = np.array(y, dtype=float)
        tighter = (abs(held32-values["always"])*abs(held32+values["always"]-2*target)
                   + abs(parent-values["parent"])*abs(parent+values["parent"]-2*target))
        conditioned = abs(margin) > tighter[:len(margin)*2].reshape(-1, 2).sum(axis=1)+1.e-14
        ensure(not np.any(conditioned & (frozen[2::2] != decision[2::2])), "tight margin")
        counts["label_conditioned_certificate"] += int(conditioned.sum())
        min_margin = min(min_margin, float(abs(margin).min()))
        segment += n_segments
        offset += n
        scored += m

    ensure(segment == card["prefixes"] == 1573 and offset == 3366 and scored == 3135
           and experts.basic_count == experts.factor_count == offset and experts.hazard_count == 2*offset
           and switch.calls-previous_calls == offset-len(panel) and affine.rows == 2*offset
           and affine.macs == 2*offset*WIDTH[size], "incomplete stream coverage")
    native = {k: np.concatenate(v) for k, v in outputs.items()}
    original = {k: ref[k] for k in (*PRIMARY, "gated")}
    summary, baseline = assess(panel, original, native)
    variable = [s for s in panel if len(set(s["y"])) == 2]
    mask = np.concatenate([np.full(len(s["y"])-8, len(set(s["y"])) == 2) for s in panel])
    subset, mixed = assess(variable, {k: v[mask] for k, v in original.items()},
                           {k: v[mask] for k, v in native.items()})
    ensure(len(variable) == card["variable"]["streams"]
           and int(mask.sum()) == card["variable"]["observations"]
           and verdict(mixed)["passed"] == card["variable"]["passes"], "mixed-stream scope")
    for key in MATCHED:
        equal(mixed[key]["brier"], card["variable"]["by_method"][key]["brier"], 1.e-12,
              "mixed-stream Brier")
    frozen_decision = verdict(baseline)
    ensure(frozen_decision["passed"] == card["all"]["passes"], "study decision")
    for key, metrics in baseline.items():
        previous = card["all"]["by_method"][key]
        equal(metrics["brier"], previous["brier"], 1.e-12, "historical Brier")
        ensure(all(metrics[k] == previous[k] for k in ("missed", "hits", "false_alarms")),
               "historical classifications")
        if key in PRIMARY:
            item = frozen_decision["controls"][key]
            ensure(item["accepted"] == previous["better"] and item["wins"] == previous["wins"],
                   "historical control")
            equal(item["max_loo"], previous["largest_loo"], 1.e-12, "historical omission")
    return dict(size=size, parent=card["parent"], pin=card["drive"], scored=scored,
                workflows=len(panel), repositories=len({s["repo"] for s in panel}),
                shadow_proposals=offset, published_intervals=segment,
                published_q30_sha256=scheduled.hexdigest(), issue_calls=scored, feedback_calls=scored,
                exact_head_dots=affine.rows, dense_products=affine.macs,
                hazard_updates=experts.hazard_count, hazard_candidates=experts.candidates,
                posterior_updates=switch.calls-previous_calls, max_abs=maxima,
                smallest_prior_frozen_loss_gap=min_margin, decisions=dict(counts),
                variable_only=dict(workflows=len(variable), scored=int(mask.sum()),
                                   repositories=len({s["repo"] for s in variable}), **subset),
                **summary)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("research", "replays", "decisions", "pins"):
        p.add_argument(key, type=Path)
    p.add_argument("sizes", nargs="+", choices=tuple(WIDTH))
    args = p.parse_args()
    raw = (args.research/"panel.json").read_bytes()
    ensure(sha256(raw).hexdigest() == PANEL and
           sha256((args.research/"FREEZE.md").read_bytes()).hexdigest() == FREEZE, "holdout identity")
    panel = json.loads(raw)
    ensure(len(panel) == 33 and len({s["repo"] for s in panel}) == 18, "holdout size")
    for s in panel:
        ensure(s["repo"] in REPOS and 48 <= len(s["y"]) <= 128
               and len(s["t"]) == len(s["y"]) == len(set(s["run_ids"]))
               and sorted(set(s["t"])) == s["t"] and all(type(v) is int and v in (0, 1)
                                                         for v in s["y"]), "holdout stream")
    pins = {r["size"]: r for r in map(json.loads, args.pins.read_text().splitlines())}
    with tempfile.TemporaryDirectory(prefix="hia-interval-") as tmp:
        experts, switch, affine = ExpertCore(tmp), Switch(tmp), NativeAffine(tmp)
        gate = IntervalCore(tmp)
        print(json.dumps(dict(panel=PANEL, freeze=FREEZE, numpy=np.__version__, gate=gate.report,
                              experts=experts.report, switch=switch.report, affine=affine.report,
                              scope="Saved F32 hidden states and parent. HIA experts and interval gate.")),
              flush=True)
        for size in args.sizes:
            card, saved, ref = load(args.research, args.replays, args.decisions, size, pins[size])
            result = compare_size(panel, size, card, saved, ref, experts, switch, affine, gate)
            print(json.dumps(result, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
