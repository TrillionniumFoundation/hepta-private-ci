"""Validate frozen outputs only. No scientific code import, random draws or inference."""
import argparse
import base64
from decimal import Decimal, ROUND_HALF_EVEN
import json
import lzma
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from capture import HISTORY, TAGS, CITATIONS, SOURCE, check, formatted, pin, project, sha

S = 10**12
HEADER = dict(batch=2048, horizon=64, updates=60, scale=S, training_rows=0, old_stream=False,
              production=False, profile="synthetic-two-context-64-v1",
              rng="Python Random getrandbits(64) LE pairs", prec_and_reversed=[[48, False], [72, True]])
D = r"[a-f0-9]{64}"
STAMP = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ"
VERSIONS = {"colab": "3.13.18", "desktop": "3.12.3", "rog": "3.14.4"}
PINS = {
    "colab": "cb62fbd1dafbd99bfb0a85e4847b76bdfe3c52db4b53b5a2dcf2f3a98c14609d",
    "desktop": "0b22aadd91cf17f2eecf9a9a7949627a3fe308a4a932c1ec2a7b1509064224a5",
    "rog": "973272d30cc9c04de3d3117ab93e9e3b6018404c526f2285f522e7623e79c447",
}
TRACE = "72e7494cdab05d923a446f2e708390e85fb4159fee27ddaeab879f89099442c3"
SEEDS = (281311, 281312, 281313, 281314)
MODES = ("full_score_and_pathwise", "omit_score_ablation")
DIGESTS = ("tape", "thresholds", "histogram", "moments")


def enc(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def next_tick(t, g):
    # Integer-only reconstruction of round_even(t - g / 2), then projection.
    floor, rem = divmod(2*t-g, 2)
    val = floor + (floor % 2 if rem else 0)
    return max(-3*S, min(3*S, val)), val


def summarize(traces):
    ordered = [(seed, full) for seed in SEEDS for full in (True, False)]
    check(type(traces) is list and len(traces) == len(ordered), "trace count")
    rows = []
    for i, ((seed, full), r) in enumerate(zip(ordered, traces)):
        check(set(r) == {"seed", "full", "states", "cost_ticks", "gradient_ticks", *DIGESTS},
              "trace columns")
        check(type(r["seed"]) is int and r["seed"] == seed and r["full"] is full, "seed and mode")
        for k in DIGESTS:
            check(type(r[k]) is str and re.fullmatch(D, r[k]), "missing digest")
        for k, n in (("states", 61), ("cost_ticks", 61), ("gradient_ticks", 60)):
            ar = r[k]
            check(type(ar) is list and len(ar) == n and all(type(v) is int for v in ar), k)
        ts, costs, g = r["states"], r["cost_ticks"], r["gradient_ticks"]
        check(ts[0] == 400_000_000_000 and all(abs(v) <= 3*S for v in ts), "states")
        check(costs[0] == traces[0]["cost_ticks"][0] and all(0 <= v <= S for v in costs),
              "cost bounds")
        # Absolute bound from |pathwise| <= 1/8, |score| <= 64. No model evaluation.
        limit = S//8 + ((2*64*S + 2)//3 if full else 0)
        check(all(abs(v) <= limit for v in g), "gradient range")
        clipped = 0
        for j, delta in enumerate(g):
            result, before = next_tick(ts[j], delta)
            check(ts[j+1] == result, f"transition {i} {j+1}")
            clipped += int(before != result)
        if not full:
            check(traces[i-1]["tape"] == r["tape"], "within-seed random tape")
        rows.append(dict(seed=seed, full=full, transitions=len(g), half_ties=sum(v % 2 for v in g),
                         clipped=clipped, cost_increases=sum(a < b for a,b in zip(costs, costs[1:])),
                         first_gradient_ticks=g[0], initial_cost_ticks=costs[0],
                         final_state_ticks=ts[-1], final_cost_ticks=costs[-1]))
    distinct = {k:len({r[k] for r in traces}) for k in DIGESTS}
    check(distinct == dict(tape=4, histogram=8, moments=8, thresholds=8), "digest cardinalities")
    grouped = {}
    for mode in MODES:
        subset = [r for r in rows if r["full"] == (mode == MODES[0])]
        a = {k:sum(r[k] for r in subset)
             for k in ("transitions", "half_ties", "clipped", "cost_increases")}
        a["final_mean_cost"] = str(Decimal(sum(r["final_cost_ticks"] for r in subset))/(4*S))
        grouped[mode] = a
    triplets = {(t,g,next_t) for r in traces
                for t,g,next_t in zip(r["states"], r["gradient_ticks"], r["states"][1:])}
    check(len(triplets) == sum(r["transitions"] for r in rows) == 480, "transition coverage")
    return dict(by_trace=rows, by_mode=grouped, distinct_digests=distinct,
                unique_transitions=len(triplets))


def validate_wire(raw, version):
    obj = json.loads(raw)
    check(enc(obj) == raw, "canonical wire")
    traces = obj["traces"]
    check(obj["traces_sha256"] == sha(enc(traces)), "trace integrity")
    check(enc({k:v for k,v in obj.items() if k not in {"traces", "traces_sha256"}})
          == enc({**HEADER, "python":version}), "header")
    return obj, summarize(traces)


def compare(raw):
    check(set(raw) == set(VERSIONS), "three machines")
    reference = summary = None
    for host, version in VERSIONS.items():
        wire, stats = validate_wire(raw[host], version)
        wire.pop("python")
        if reference is None:
            reference, summary = wire, stats
        else:
            check(enc(reference) == enc(wire) and stats == summary, "cross-machine mismatch")
    check(reference["traces_sha256"] == TRACE, "trace pin")
    return reference["traces"], summary


def logs(data, raw, traces):
    executions = data["executions"]
    check(set(executions) == set(TAGS), "execution count")
    for key, (a,b) in TAGS.items():
        e = executions[key]
        check(e["state"] == "succeeded" and type(e["exit"]) is int and e["exit"] == 0, "outer exit")
        check(e["log_sha256"] == a and e["wrapper_sha256"] == b, "log and wrapper pins")
    def lines(name):
        return [v for v in executions[name]["output"].splitlines() if v]
    plan = lines("rog-s180ticks")
    check(len(plan) == 4 and plan[3] == "dispatch [True, False]", "dispatch")
    phases = {}
    for line, label, prefix in zip(plan, ("kaggle_plan","colab_plan","colab_execute"),
            ("kaggle plan False NO_READY_ACCOUNT None", "colab plan True None PLANNED",
             "colab execute True None REMOTE_TERMINAL")):
        m = re.fullmatch(re.escape(prefix)+rf" ({D}) ({STAMP})", line)
        check(m, "cloud dispatch stage")
        phases[label] = m.group(2)
    cloud = raw["colab"]
    record = "source "+SOURCE+" manifest "+repr(dict(sha256=sha(cloud), size=len(cloud)))
    check(lines("rog-s180receipt") == [
            "state inspect 0 True None REMOTE_TERMINAL succeeded",record,
            "state collect 0 True None COLLECTED succeeded",record,
            f"frozen collected180.json {len(cloud)} {sha(cloud)}"], "cloud inspect/collection")
    descriptors = [(r["seed"],r["full"],r["states"][-1],r["cost_ticks"][-1]) for r in traces]
    for name, host in (("rog-s180rog","rog"), ("desktop-s180desk","desktop")):
        line0, line1, line2 = lines(name)
        token = f"{len(raw[host])} {sha(raw[host])} {TRACE}"
        check(line1 == "ticks "+token and line2 == f"summary {token} {len(traces)} {descriptors}",
              "local output and terminal summary")
        m = re.fullmatch(re.escape(f"start {VERSIONS[host]} {SOURCE} ")+rf"({STAMP})", line0)
        check(m, "local source")
        phases[host+"_start"] = m.group(1)
    check(phases["kaggle_plan"] <= phases["colab_plan"] <= min(phases["rog_start"], phases["desktop_start"])
          and max(phases["rog_start"], phases["desktop_start"]) < phases["colab_execute"],
          "recorded cloud plan and mirror order")
    return dict(outer_exits_zero=len(executions), kaggle="NO_READY_ACCOUNT", colab="COLLECTED",
                colab_provider_terminal="succeeded", recorded_utc=phases,
                local_interpreter_arguments=["python3","-IBO","ticks180.py"])


def tick(x):
    return int((Decimal(x)*S).to_integral_value(rounding=ROUND_HALF_EVEN))


def compare_old(doc, traces):
    check(doc["source_base_sha"] == "dcf21de7635ae7f295f87748bee040bc49f62bd5" and
          doc["protocol"] == "sampled-root-training-v1", "legacy version")
    for name in ("experiment.py", "sampled_root.py"):
        check(doc["sources_sha256"][name] == CITATIONS[name][0], "legacy source")
    check(doc["input_law"] == {"contexts":[Decimal("-.8"),Decimal(".6")],
          "probabilities":[Decimal(".3"),Decimal(".7")], "fixed":True}, "legacy context")
    runs = doc["training"]["runs"]
    indexed = {(r["mode"], r["seed"]): r for r in runs}
    check(len(indexed) == len(runs) == 8, "legacy unique pairs")
    out = []
    for tr in traces:
        key = (MODES[0 if tr["full"] else 1], tr["seed"])
        check(key in indexed, "legacy mode and seed")
        r = indexed[key]
        check((r["updates"],r["batch"],r["learning_rate"],r["projection"],r["initial_theta"])
              == (60,2048,Decimal(".5"),[-3,3],Decimal(".4")), "legacy update conditions")
        old_loss, old_gradient = r["exact_loss_trace"], r["gradient_trace"]
        check((len(old_loss),len(old_gradient)) == (61,60), "legacy dimensions")
        check(tick(old_loss[0]) == tr["cost_ticks"][0] and tick(r["initial_theta"]) == tr["states"][0],
              "legacy initial value")
        gradient_diff = [i+1 for i,g in enumerate(old_gradient) if tick(g) != tr["gradient_ticks"][i]]
        cost_diff = [i for i,c in enumerate(old_loss) if tick(c) != tr["cost_ticks"][i]]
        check(gradient_diff and cost_diff and gradient_diff[0] == cost_diff[0] == 1,
              "different first draw results")
        out.append(dict(seed=tr["seed"], full=tr["full"], initial_cost_same_ticks=True,
                        first_gradient_different_step=gradient_diff[0], first_cost_different_step=cost_diff[0],
                        first_old_gradient_ticks=tick(old_gradient[0]), first_old_cost_after_step_ticks=tick(old_loss[1]),
                        unequal_gradient_ticks=len(gradient_diff), unequal_cost_ticks=len(cost_diff)))
    return out


def audit(source=False):
    if source:
        # Compressed streams need not be byte-identical across liblzma versions.
        for key, val in project().items():
            local = (HERE / key).read_bytes()
            if key == "old.xz64":
                local, val = [lzma.decompress(base64.b64decode(t.strip(), validate=True)) for t in (local,val)]
            check(local == val, "working set changed: "+key)
    pin(HERE / "ticks180.py", SOURCE)
    receipt = json.loads(pin(HERE / "receipts.json",
        "557b8accd3db6c7875adbd3652358d4a4e925dd39e2922f08bed42eb73acd981"))
    for key,(digest,spans) in CITATIONS.items():
        ref = receipt["citations"][key]
        check(ref["sha256"] == digest and [(i,j) for i,j,h in ref["lines"]] == spans, "source map")
    raw = {h:pin(HERE / (h+".json"), digest) for h,digest in PINS.items()}
    traces, summary = compare(raw)
    evidence = logs(receipt,raw,traces)
    payload = pin(HERE / "old.xz64", "971711c258543c679ea50fc00ccddcd6055a0f908e488267a0b87430658271b8")
    old = json.loads(lzma.decompress(base64.b64decode(payload.strip(),validate=True)))
    check(set(old) == set(HISTORY), "legacy coverage")
    comparisons = {}
    for h,digest in HISTORY.items():
        check(sha(old[h].encode()) == digest, "legacy bytes")
        comparisons[h] = compare_old(json.loads(old[h],parse_float=Decimal),traces)
    old_counts = {h:dict(gradient_mismatches=sum(r["unequal_gradient_ticks"] for r in rows),
                         post_update_cost_mismatches=sum(r["unequal_cost_ticks"] for r in rows),
                         initial_cost_matches=sum(r["initial_cost_same_ticks"] for r in rows))
                  for h,rows in comparisons.items()}
    return dict(old_vs_new_ticks=old_counts, profile=HEADER, source_sha256=SOURCE, trace_sha256=TRACE,
                receipts={h:dict(bytes=len(raw[h]),python=VERSIONS[h],sha256=PINS[h]) for h in VERSIONS},
                only_wire_difference="python", execution=evidence, shared_trajectory=summary,
                old_rounded_comparison=comparisons, old_outputs_sha256=HISTORY,
                regenerated_random_tapes=False, recomputed_gradients=False, certified_rounding=False,
                old_stream_reproduced=False, new_independent_tasks=0, update_decision="HOLD")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", action="store_true", help="also verify the original working files")
    parser.add_argument("--check", action="store_true", help="compare with the frozen report")
    options = parser.parse_args()
    encoded = formatted(audit(options.source))
    if options.check:
        check(encoded == (HERE/"verified.json").read_bytes(), "report drift")
        print("OK: 3 runtimes, 8 matching traces, 480 distinct transitions, HOLD", sha(encoded))
    else:
        sys.stdout.buffer.write(encoded)
