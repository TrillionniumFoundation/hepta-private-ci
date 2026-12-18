"""Independent, zero-forward audit of the frozen draw and exact aggregate statistics.

This does not replace the Rust/Fraction full graph checks recorded by the runner.
It imports none of the runner, sampler, DP, or statistics implementation.
"""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import math
import sys
import time


def encode(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(b):
    return hashlib.sha256(b).hexdigest()


def run(root):
    start = time.perf_counter()
    checks = 0

    def need(test, description):
        nonlocal checks
        checks += 1
        if not test:
            raise AssertionError(description)

    def get(name):
        return json.loads((root / name).read_bytes())

    expected = {
        "EXECUTION_PLAN.json": "abf503afac9b0ee4e4c6f156aea1c0828dddd2118036f35a7fb5136f610b69fe",
        "draw/RESULT.json": "867489f6335645f9791dfb179f5368c620db13ce2e07ddef7a1e40178c6eb49d",
        "draw/SCHEDULES.json": "bf3dbaa6baa3a323d7542f3acdbbdead139dfabbefaa0b720b6151fbad3cd604",
        "draw/ENTROPY.jsonl": "14cac7e5d1a147b34625298fe2cd8c8a5897d8e2e29c4f25c45efac95ad788cc",
        "evaluation/RESULT.json": "c7a6685248c32abe99e8579b615b6891683de415903186170e8ce9c8d5069a8b",
    }
    for name, sha in expected.items():
        need(digest((root / name).read_bytes()) == sha, "sealed bytes: " + name)

    manifest = get("REMOTE_FILE_MANIFEST.json")
    need(len(manifest) == len({r["path"] for r in manifest}) == 2582, "unique full manifest")
    for row in manifest:
        path = root / row["path"]
        if path.is_file():
            raw = path.read_bytes()
            need(len(raw) == row["bytes"] and digest(raw) == row["sha256"], "compact bytes " + row["path"])
    plan, draw, schedules, result = [get(n) for n in
        ("EXECUTION_PLAN.json", "draw/RESULT.json", "draw/SCHEDULES.json", "evaluation/RESULT.json")]
    binding = get("evaluation/PRE_FORWARD_BINDING.json")
    for item in (draw, schedules, result, binding):
        need(item["plan_sha256"] == expected["EXECUTION_PLAN.json"], "plan binding")
    for key, name in (("draw_result", "draw/RESULT.json"), ("entropy", "draw/ENTROPY.jsonl"), ("schedules", "draw/SCHEDULES.json")):
        need(binding[key]["sha256"] == expected[name], "pre-forward " + key)
    need(result["draw_binding"] == binding, "result draw binding")
    need(binding["feature_calls"] == binding["policy_calls"] == 0, "binding before model calls")
    need(draw["model_calls"] == draw["optimizer_calls"] == 0, "draw has no model/fit interface")
    need(result["optimizer_calls"] == result["new_draws"] == 0 and not result["candidate_selection"], "frozen candidates")

    fields = ("schema", "deadline", "initial_budget", "target_tick", "duration", "drive", "reliability", "read_price", "read_delay", "prior_distance", "latency_price", "repair_price", "failure_probability")
    known = set(get("inputs/known_history.json"))
    need(len(known) == 17076, "original known history")
    previous = get("inputs/previous_exposed64.json")["worlds"]
    need(len(previous) == 64, "previous exposed batch retained")
    for old in previous:
        sha = digest(encode({k: old["public"][k] for k in fields}))
        need(sha == old["schedule13_sha256"], "exposed schedule identity")
        known.add(sha)
    need(known == set(plan["excluded_schedule13"]) and len(known) == plan["excluded_count"] == 17140, "fixed exclusion union")
    need(not draw["missing512_exclusion_proven"], "missing history not silently erased")

    proto = get("inputs/protocol.json")
    worlds = schedules["worlds"]
    need(len(worlds) == 256, "draw cardinality")
    entropy = [json.loads(line) for line in (root / "draw/ENTROPY.jsonl").read_text().splitlines()]
    need(len(entropy) % 2 == 0, "paired entropy/decision records")
    accepted = []
    selected = set()
    per_domain = {"iid": 0, "ood": 0}
    for request, (ent, dec) in enumerate(zip(entropy[::2], entropy[1::2])):
        need(ent["kind"] == "entropy" and dec["kind"] == "decision" and ent["request"] == dec["request"] == request, "entropy precedes its decision")
        domain = ent["domain"]
        need(domain in per_domain, "domain")
        cfg = proto["train_domain" if domain == "iid" else "ood_domain"]
        groups = [(k, cfg[v]) for k, v in (("duration", "durations"), ("drive", "drives"), ("reliability", "reliabilities"), ("read_price", "prices"), ("read_delay", "delays"))]
        support = len(proto["prior_distances"])
        for _, choices in groups:
            support *= len(choices) ** 6
        need(support == (36691771392 if domain == "iid" else 417942208512), "declared marginal support")
        e = bytes.fromhex(ent["hex"])
        need(len(e) == 32, "entropy width")
        integer = int.from_bytes(e, "little")
        threshold = (1 << 256) // support * support
        if integer >= threshold:
            need(dec["reason"] == "modulo_tail", "unbiased modulo rejection")
            continue
        rank = integer % support
        need(dec["rank"] == rank, "entropy maps to recorded rank")
        # Independently encode the public menu choices back into a mixed-radix rank.
        # No call to the sampler's rank decoder or schedule-hash implementation.
        if dec["reason"] == "accepted":
            world = worlds[len(accepted)]
            pub = world["public"]
            actual_rank = 0
            for key, choices in groups:
                need(len(pub[key]) == 6, "six public boundary choices")
                for value in pub[key]:
                    need(value in choices, "legal menu choice")
                    actual_rank = actual_rank * len(choices) + choices.index(value)
            choices = proto["prior_distances"]
            actual_rank = actual_rank * len(choices) + choices.index(pub["prior_distance"])
            need(actual_rank == rank == world["rank"], "public reconstructs sampled rank")
            need(pub["schema"] == "joint-current-at-due-fixed-deadline-v1" and pub["deadline"] == pub["target_tick"] == 6 and pub["initial_budget"] == 3, "target contract")
            for key in ("latency_price", "repair_price", "failure_probability"):
                need(pub[key] == cfg[key], "fixed domain cost/law " + key)
            need(pub["packets"] == [f"not_read_{j}.json" for j in range(6)] and pub["packet_sha256"] == ["0" * 64] * 6, "public packet placeholders")
            ordinal = per_domain[domain]
            need(pub["id"] == f"hepta-safe-q79-blind256-20261204/v1/{domain}/{ordinal:04d}", "fixed namespace")
            need(world["domain"] == dec["domain"] == domain and world["ordinal"] == dec["ordinal"] == ordinal and world["entropy_request"] == request, "draw order")
            sh = digest(encode({key: pub[key] for key in fields}))
            need(sh == world["schedule13_sha256"] == dec["schedule13_sha256"], "schedule byte hash")
            need(digest(encode(pub) + b"\n") == world["public_sha256"], "public byte hash")
            need(sh not in known and sh not in selected, "known/duplicate exclusions")
            selected.add(sh)
            accepted.append(world)
            per_domain[domain] += 1
        else:
            need(dec["reason"] in ("known_history", "duplicate"), "only frozen rejection rules")
            # This actual draw has no such rejection. Reject unsupported history rather
            # than pretending to verify a schedule absent from the compact evidence.
            raise AssertionError("unexpected rejection requires independent decoding")
    need(per_domain == {"iid": 128, "ood": 128} and len(accepted) == len(worlds), "all accepted worlds")
    need(draw["entropy_requests"] == len(entropy) // 2 == 256, "actual one-draw entropy count")

    need(result["status"] == "COMPLETE_ALL_FIXED_CANDIDATES_AND_WORLDS" and result["inputs_unchanged"], "full terminal result")
    need(result["feature_calls"] == 128 and result["policy_calls"] == 384 and len(result["calls"]) == 512, "fixed call count")
    full = {r["path"]: r for r in manifest}
    for idx, call in enumerate(result["calls"]):
        first = idx // 4 * 2
        label = ("features", "safe_q79", "fista", "adam")[idx % 4]
        need(call["exit_code"] == 0 and call["child_reaped"], "call completed/reaped")
        for kind in ("request", "response"):
            pin = call[kind]["compressed"]
            name = f"evaluation/{first:03d}_{label}.{kind}.json.gz"
            need(pin["path"].endswith("/" + name) and pin["bytes"] == full[name]["bytes"] and pin["sha256"] == full[name]["sha256"], "retained raw file manifest " + name)
        need(call["stderr"]["bytes"] == 0, "empty stderr")
    need(len(result["worlds"]) == 256, "all quality worlds")
    for w, raw in zip(result["worlds"], worlds):
        for key in ("domain", "ordinal", "public_sha256", "schedule13_sha256"):
            need(w[key] == raw[key], "quality/draw identity " + key)
        need(set(w["models"]) == {"safe_q79", "fista", "adam"}, "all candidates retained")
        for row in w["models"].values():
            native = row["native"]
            lo, hi = F(row["independent_gain"]["lo"]), F(row["independent_gain"]["hi"])
            need(F(native["root_gross_gain"]["lo"]) <= lo <= hi <= F(native["root_gross_gain"]["hi"]), "independent exact gain enclosed by native")
            need(native["states_enumerated"] == native["states_checked"] == w["states"], "complete state graph")
            need(native["changed_actions"] == row["changed_actions"], "changed action count")
            need(row["all_state_retention"] == (native["accepted"] and row["negative_states"] == row["unresolved_states"] == 0), "all-state retention includes every defect")

    # Derive the predeclared 10-contrast Hoeffding/union-bound calculation directly.
    need(sum(F(6 ** i, math.factorial(i)) for i in range(20)) > 400, "exp(6)>400")
    root_bound = F(153093109, 10 ** 9)
    need(root_bound ** 2 > F(6, 2 * 128), "rational square-root upper bound")
    contrasts = (("safe_q79", "original"), ("fista", "original"), ("adam", "original"), ("safe_q79", "fista"), ("safe_q79", "adam"))
    summary = {}
    for domain, charge in (("iid", F(616, 1000)), ("ood", F(1201, 1000))):
        rows = [r for r in result["worlds"] if r["domain"] == domain]
        bound = 2 + charge
        radius = 2 * bound * root_bound
        observed = result["statistics"]["domains"][domain]
        summary[domain] = {"worlds": len(rows), "states": sum(r["states"] for r in rows), "contrasts": [], "models": {}}
        for (a, b), archived in zip(contrasts, observed["contrasts"]):
            need((archived["candidate"], archived["baseline"]) == (a, b), "contrast order")
            intervals = []
            for row in rows:
                left = row["models"][a]["independent_gain"]
                right = {"lo": "0", "hi": "0"} if b == "original" else row["models"][b]["independent_gain"]
                intervals.append((F(left["lo"]) - F(right["hi"]), F(left["hi"]) - F(right["lo"])))
            lo = sum(x for x, _ in intervals) / 128
            hi = sum(x for _, x in intervals) / 128
            mean = archived["finite_mean_gain"]
            need((F(mean["lo"]), F(mean["hi"])) == (lo, hi), "exact independent mean")
            ci = archived["simultaneous_95_percent_population_interval"]
            need((F(ci["lo"]), F(ci["hi"])) == (max(-bound, lo - radius), min(bound, hi + radius)), "familywise interval")
            positive = sum(x > 0 for x, y in intervals)
            negative = sum(y < 0 for x, y in intervals)
            zero = sum(x == y == 0 for x, y in intervals)
            unresolved = 128 - positive - negative - zero
            need((positive, negative, zero) == (archived["positive_roots"], archived["negative_roots"], archived["zero_roots"]), "root classifications")
            need(F(ci["lo"]) <= 0 <= F(ci["hi"]) and not archived["positive_population_gain_certified"], "no unsupported population improvement")
            summary[domain]["contrasts"].append({"candidate": a, "baseline": b, "mean": [float(lo), float(hi)], "population_95_simultaneous": [float(F(ci["lo"])), float(F(ci["hi"]))], "roots_positive_negative_zero_unresolved": [positive, negative, zero, unresolved]})
        for label in ("safe_q79", "fista", "adam"):
            derived = {key: sum(row["models"][label][key] for row in rows) for key in ("changed_actions", "negative_states", "unresolved_states")}
            derived["all_state_retention"] = all(row["models"][label]["all_state_retention"] for row in rows)
            need(derived == observed["models"][label], "all-state aggregate")
            summary[domain]["models"][label] = derived
    collision = 512 * 128 * sum(F(1, n - 17140 - 128 + 1) for n in (36691771392, 417942208512))
    need(collision == F(result["statistics"]["constants"]["conditional_lost_history_collision_upper"]), "missing-history conditional union bound")
    return {"status": "PASS_COMPACT_DRAW_AND_STATISTICS_AUDIT", "checks": checks,
            "model_calls": 0, "optimizer_calls": 0, "entropy_calls": 0,
            "full_graph_replay_performed_by_this_script": False,
            "full_graph_checks_recorded_by_original_runner": result["independent_graph_checks"],
            "wall_seconds": time.perf_counter() - start, "summary": summary,
            "known_excluded": len(known), "lost_history_fully_excluded": False,
            "conditional_collision_upper": str(collision)}


if __name__ == "__main__":
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "evidence"
    print(json.dumps(run(p), indent=2, sort_keys=True))
