"""Completion-event scheduling and deterministic audit of the earlier optical chain.

The integer scheduler and aggregate checks need only Python's standard library.
The full rebuild uses the original frozen chain, optical inputs and Rust reader.
No visual, motion or audio media are written, and the scheduler has no actuator.
"""
from fractions import Fraction
from hashlib import sha256
from math import ceil, isclose
from pathlib import Path
import argparse
import json
import os
import tempfile

HERE = Path(__file__).resolve().parent
ORIGINAL_SHA = "54444ccec33d0625626cd3b33c7adc2a0706d6832b31d6558aa80eff66b975a0"
PROGRAM_SHA = "845edffb814970038d3fa90258dc68cdc9ec5a33b26cfd7d76b89ba066b04b48"
FS = 8000
TOL = 400      # 50 ms at 8 kHz, unchanged
SLOT = 80      # host scheduling grid, 10 ms
RESERVE = 160  # maximum combined relative completion error, 20 ms
TASKS = {"scan_theta": (1796, 1469, 327), "agreement": (1514, 1346, 168),
         "static": (1796, 1470, 326)}
COUNTS = (178, 182, 177, 183, 181, 182, 181, 179, 174, 180)


def require(ok, label):
    if not ok:
        raise ValueError(label)


def digest(data):
    return sha256(data).hexdigest()


def prior():
    raw = (HERE/"optical_chain_results.json").read_bytes()
    require(digest(raw) == ORIGINAL_SHA, "old aggregate changed")
    require(digest((HERE/"optical_chain_eval.py").read_bytes()) == PROGRAM_SHA,
            "old program changed")
    return json.loads(raw)


def audit(data):
    """Independent invariants; validating a deposited summary alone is not a rerun."""
    require(data["program_sha256"] == PROGRAM_SHA, "program")
    require(data["physical_playback_or_actions"] == 0 and data["reused_uci_80"], "scope")
    require(data["timing_tolerance_seconds"] == TOL/FS, "changed timing goal")
    require(data["repeat_cautious_identical"] == 1514, "independent repeat")
    require(set(data["routes"]) == set(TASKS), "routes")
    totals = {"generated": 0, "motion_checked": 0, "same_start_end_ok": 0,
              "translation_ok": 0, "speed_infeasible": 0, "decoder_pairs_checked": 0}
    for key, (issued, correct, wrong) in TASKS.items():
        r = data["routes"][key]
        g, k, t = r["generation"], r["kinematics"], r["timing"]
        require(r["total"] == issued+r["suppressed"] == sum(COUNTS), "denominator")
        require(r["issued"] == k["n"] == g["episodes"] == sum(g["condition_counts"]) == issued,
                "emissions")
        require(g["unique_output_digest_count"] == 120 and g["unique_pen_packets"] == 10,
                "independent condition count")
        require(k["joint"] == issued and not any(k["failed"].values()), "kinematic check")
        require(k["worst"]["speed_ratio"] <= 1+1.e-8 and
                k["worst"]["acceleration_ratio"] <= 1+1.e-8, "kinematic limit")
        require(t["common_start_end_within_tolerance"] == 0 and
                t["optimal_translation_both_within_tolerance"] == 0 and
                t["impossible_even_without_pauses_at_speed_cap"] == issued, "old negative lost")
        for field in ("min", "max", "median", "mean", "p95"):
            require(isclose(t["same_start_end_skew_s"][field],
                            2*t["least_possible_max_skew_s"][field], abs_tol=1.e-12), "minimax")
        require(t["chord_speed_lower_bound_s"]["min"] - t["speech_s"]["max"] > 2*TOL/FS,
                "speed lower bound")
        p = r["reads"][r["primary"]]
        require(p["intent_correct"] == p["all_stages_correct"] == correct and
                p["wrong_input_repeated_faithfully"] == p["agree_wrong_image"] == wrong and
                p["agree"] == issued, "primary reconstructed errors")
        require(dict(r["symbolic_identity"], accuracy_all_images=correct/sum(COUNTS)) == p,
                "intended symbolic control")
        require(len(r["reads"]) == 5 and len(r["by_digit"]) == 3, "readers")
        for name, v in r["reads"].items():
            require(v["issued"] == issued and v["intent_correct"] == correct, "route identity")
            losses = sum(v["right_input_lost_"+m] for m in ("audio_only","motion_only","both"))
            n = v["all_stages_correct"]
            require(n + losses == correct, "input loss partition")
            require(v["both_match_image"] == n + v["wrong_input_accidentally_corrected_twice"],
                    "accidental agreement")
            require(v["both_match_intent"] == n + v["wrong_input_repeated_faithfully"],
                    "faithful agreement")
            require(v["agree"] == v["both_match_intent"] + v["agree_wrong_intent"] ==
                    v["both_match_image"] + v["agree_wrong_image"], "agreement count")
            for metric, a, b in (("accuracy_all_images", n, sum(COUNTS)),
                                 ("all_correct_given_issued", n, issued),
                                 ("truth_given_agreement", v["both_match_image"], v["agree"]),
                                 ("both_faithful_given_right_input", n, correct)):
                require(isclose(v[metric], a/b, abs_tol=1.e-13), "conditional denominator")
            if name in r["by_digit"]:
                by = r["by_digit"][name]
                require(tuple(by[str(i)]["inputs"] for i in range(10)) == COUNTS, "labels")
                for metric, count in (("issued", issued), ("intent_right", correct),
                                      ("all_right", n), ("wrong_coherence", v["agree_wrong_image"])):
                    require(sum(u[metric] for u in by.values()) == count, "digit partition")
            totals["decoder_pairs_checked"] += 1
        totals["generated"] += issued
        totals["motion_checked"] += k["joint"]
        totals["speed_infeasible"] += t["impossible_even_without_pauses_at_speed_cap"]
        totals["same_start_end_ok"] += t["common_start_end_within_tolerance"]
        totals["translation_ok"] += t["optimal_translation_both_within_tolerance"]
    return totals


def release(motion_end_samples, samples, reserve=RESERVE, slot=SLOT):
    """Return the earliest nonnegative grid slot with sufficient end reserve.

    Input motion end time is an exact rational in audio sample units, not
    seconds. None is the honest infeasibility result for the declared budget.
    """
    require(type(samples) is int and samples > 0 and
            type(slot) is int and slot > 0 and type(reserve) is int and reserve >= 0,
            "bad scheduler input")
    end = Fraction(motion_end_samples)
    require(end > 0, "nonpositive motion time")
    first = max(0, ceil((end+reserve-samples)/slot))*slot
    return first if first+samples-end+reserve <= TOL else None


def span(q):
    v = sorted(float(x)*1000/FS for x in q)
    return {"min_ms": v[0], "max_ms": v[-1], "mean_ms": sum(v)/len(v)}


def schedules(timed):
    """A pair is (unaltered speech sample count, motion duration, chord/vmax)."""
    sent, offsets, gaps, bounds, old = [], [], [], [], []
    exact_end, early_if_unreserved, reserve_21, same_goal = 0, 0, 0, 0
    for samples, seconds, chord_time in timed:
        end = Fraction.from_float(seconds)*FS
        gap = end-samples
        at = release(end, samples)
        require(at is not None, "need explicit infeasible route handling")
        d = at-gap
        require(at % SLOT == 0 and at >= 0 and RESERVE <= d and d+RESERVE <= TOL,
                "release window")
        require(at == 0 or d-SLOT < RESERVE, "not the first robust slot")
        # The independent test suite also enumerates all integer error cases.
        # The continuum follows separately from monotonicity in delay.
        require(d-RESERVE >= 0 and d+RESERVE <= TOL, "budget")
        plain = release(end, samples, reserve=0)
        require(plain is not None, "ceil reference unavailable")
        early_if_unreserved += int(plain-gap-RESERVE < 0)
        exact_end += int(plain-gap == 0)
        reserve_21 += int(release(end, samples, reserve=168) is not None)
        same_goal += int(at <= TOL and abs(d) <= TOL)
        sent.append(at)
        offsets.append(d)
        gaps.append(abs(gap)/2)
        bounds.append((Fraction.from_float(chord_time)*FS-samples)/2)
        old.append(abs(gap) <= 2*TOL)
    require(not any(old) and min(bounds) > TOL and same_goal == 0, "old result contradicted")
    return {
        "n": len(timed), "simultaneous_start_and_end_possible": sum(old),
        "new_plan_meets_old_goal": same_goal, "new_completion_window_robust_ok": len(sent),
        "release_from_start": span(sent), "nominal_completion_lag": span(offsets),
        "earliest_completion_error": span([x-RESERVE for x in offsets]),
        "latest_completion_error": span([x+RESERVE for x in offsets]),
        "best_possible_joint_skew": span(gaps), "speed_only_joint_lower_bound": span(bounds),
        "grid_unreserved_exact_coincidence": exact_end,
        "unreserved_plan_can_finish_early": early_if_unreserved,
        "feasible_with_21ms_combined_uncertainty": reserve_21,
    }


def run(root, data):
    import numpy as np
    import optical_chain_eval as c
    old = prior()
    checks = audit(old)
    checked = c.validate()
    raw = data.read_bytes()
    require(digest(raw) == checked["file_sha256"] == old["prior_inputs"], "wrong test file")
    require(c.utter_cell.FS == FS, "unexpected sample rate")
    lines = raw.splitlines()
    x = c.optical_eval.pixels(lines)
    # Recheck optical scores cheaply against the frozen HIA-backed prediction
    # seals; no regeneration of the 5,106 original output arrays.
    tags = {k: [] for k in c.MODES}
    for i in range(0, len(x), 48):
        tile = x[i:i+48]
        _, costs = c.optic.classify_block(tile)
        pred = {k: c.optic.decisions(v) for k, v in costs.items()}
        first, second = np.sort(costs[c.optic.MAIN], axis=1)[:, :2].T
        win = pred[c.optic.MAIN]
        eligible = ((win == pred["static"]) & ((win == pred["nearest_image"]) |
                    (win == pred["edge"])) &
                    (100*(second-first) >= c.optic.P["ambiguous_min_gap_pct"]*second))
        pred[c.optic.SAFE] = np.where(eligible, win, -1)
        for k in tags:
            tags[k].extend(pred[k].tolist())
    for name in tags:
        tags[name] = np.asarray(tags[name])
        require(digest(tags[name].astype("i1").tobytes()) ==
                checked["prediction_i8_sha256"][name], "changed intent")
    keys = [(d, j, plain) for plain in (False, True) for d in range(10) for j in range(12)]
    rows = {}
    for i in range(0, len(keys), 24):
        part = keys[i:i+24]
        rows.update(zip(part, c.batch(part), strict=True))
    with tempfile.TemporaryDirectory() as tmp:
        reader = c.native.Reader(root, Path(tmp))
        external = {k:int(z[0]) for k, z in zip(keys, reader.read([rows[k][3] for k in keys]), strict=True)}
        require(reader.proof["allowed_winner_count"] == 8, "reference verification")
    durations = {k:(r[8], r[4][1], r[4][2]) for k, r in rows.items()}
    require(all(durations[d,j,True] == durations[d,j,False]
                for d in range(10) for j in range(12)), "control time differs")
    distinct = [durations[d,j,False] for d in range(10) for j in range(12)]
    require(len({rows[k][6] for k in keys if k[2] is False}) == 120, "coverage")
    # This is a replay of the same test set. Labels enter only the audit.
    y = np.array([int(line.rsplit(b",", 1)[1]) for line in lines])
    expanded = {}
    for route in c.MODES:
        indices = np.flatnonzero(tags[route] >= 0)
        tasks = [(int(tags[route][i]), c.condition(x[i]), route == "static") for i in indices]
        require(len(set(tasks)) == 120, "missing combinations")
        examples = [rows[k] for k in tasks]
        pred = {key: np.array([v[col] for v in examples]) for key, col in (
            ("edited", 0), ("voice", 1), ("plain_voice", 2), ("pen", 9), ("dtw", 10))}
        pred["external_rust"] = np.array([external[k] for k in tasks])
        counts = dict(episodes=len(examples), pen_frames=sum(r[7] for r in examples),
                      audio_samples=sum(r[8] for r in examples),
                      condition_counts=np.bincount([k[1] for k in tasks], minlength=12).tolist(),
                      unique_output_digest_count=len(set(r[6] for r in examples)),
                      unique_pen_packets=len(set(r[3] for r in examples)))
        full = (pred, c.timing(np.array([z[4] for z in examples])),
                c.check.geometry([z[5] for z in examples]), counts)
        recomputed = c.assess(y, tags[route], full, route == "static")
        require(recomputed == old["routes"][route], "route metrics did not replay")
        require(digest(b"".join(r[6] for r in examples)) == old["outputs_sha256"][route],
                "generated output fingerprint changed")
        expanded[route] = schedules([durations[k] for k in tasks])
    return {
        "schema": "optical.chain.completion.v1", "original_results_sha256": ORIGINAL_SHA,
        "program_sha256": digest(Path(__file__).read_bytes()), "audit": checks,
        "source_conditions": 120, "emitter_implementations": 2, "renders": len(rows),
        "reconstructed_route_metrics_and_ordered_hashes": sorted(expanded),
        "grid_samples": SLOT, "relative_error_budget_samples": RESERVE,
        "end_tolerance_samples": TOL, "sample_rate_hz": FS, "controlled": schedules(distinct),
        "reused_route_weighting": expanded, "physical_actions_or_playback": 0,
        "output_duration_or_signal_changes": 0,
        "interpretation": "Logical clock only. The word starts after pen onset and before pen release. Completion timing alone cannot assess recognition, intelligibility, or physical clock error.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("rust_root", type=Path)
    parser.add_argument("data", type=Path)
    args = parser.parse_args()
    os.environ["CARGO_NET_OFFLINE"] = "true"
    print(json.dumps(run(args.rust_root, args.data), indent=2, sort_keys=True, allow_nan=False))
