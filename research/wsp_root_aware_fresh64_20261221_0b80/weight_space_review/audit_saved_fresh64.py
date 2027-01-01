"""Read-only audit of saved fresh64 artifacts; never imports execution modules.

No model, optimizer, sampler, or dynamic-programming recurrence is run.
Only frozen bytes, input assembly, stored score/action consistency, saved exact
value comparisons, and summary arithmetic are inspected. The sole write is a
new exclusive-created audit receipt selected by --output.
"""
import argparse
import ast
from collections import Counter
from fractions import Fraction
import gzip
import hashlib
import json
from pathlib import Path
import struct
import sys
import time
import traceback


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def load(path):
    path = Path(path)
    raw = path.read_bytes()
    if path.name.endswith(".gz"):
        raw = gzip.decompress(raw)
    return json.loads(raw)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def signature(public):
    return canonical({k: v for k, v in public.items()
                      if k not in ("id", "packets", "packet_sha256")})


def check(condition, description):
    if not condition:
        raise ValueError(description)


def compare_saved(values, base):
    differences = [a - b for a, b in zip(values, base)]
    return {"root_delta_exact": str(differences[0]),
            "root_delta_display": float(differences[0]),
            "negative_states": sum(d < 0 for d in differences),
            "positive_states": sum(d > 0 for d in differences),
            "negative_state_indices": [i for i, d in enumerate(differences) if d < 0],
            "minimum_delta_display": float(min(differences))}


def expected_public_features(public, state):
    pending = state["pending"]
    values = [state["tick"] / 6, state["budget"] / 3, state["elapsed"] / 9,
              state["charges"], float(state["broken"]), float(pending is not None),
              (pending["due_tick"] - state["tick"]) / 2 if pending else 0.,
              state["last_symbol"], state["last_reliability"], public["latency_price"],
              public["repair_price"], public["failure_probability"]]
    for i in range(6):
        values.extend([public["duration"][i] / 2, public["reliability"][i],
                       public["read_price"][i], public["read_delay"][i] / 2])
    values.extend(public["drive"])
    values.append(public["prior_distance"])
    return struct.pack("<43d", *values)


def inspect(protocol_path, report):
    protocol_path = Path(protocol_path)
    p = load(protocol_path)
    root = Path(p["output"])
    source_root = Path(p["source_root"])
    report["protocol"] = {"path": str(protocol_path), **identity(protocol_path)}
    report["inputs"] = []
    for name, wanted in p["inputs"].items():
        actual = identity(name)
        check(actual == wanted, "protocol input mismatch: " + name)
        report["inputs"].append({"path": name, **actual})

    manifest = load(root / "OUTPUT_MANIFEST.json")
    check(len({r["name"] for r in manifest}) == len(manifest), "duplicate manifest name")
    for row in manifest:
        check(identity(root / row["name"]) == {k: row[k] for k in ("bytes", "sha256")},
              "saved output mismatch: " + row["name"])
    report["full_output_identity_check"] = {"files": len(manifest),
        "bytes": sum(r["bytes"] for r in manifest), "all_match": True}
    report["result_identities"] = [{"path": str(root / n), **identity(root / n)} for n in
        ("RESULT.json", "OUTPUT_MANIFEST.json", "ALL_CASE_SUMMARIES.json",
         "IDENTITY_BEFORE_ENTROPY.json", "SAMPLING_RECEIPT.json",
         "ALL64_GRAPHS_BEFORE_ANY_ACTOR.json")]
    result = load(root / "RESULT.json")
    check(result["completed"] is True, "event not complete")
    check(result["protocol"] == identity(protocol_path), "result protocol binding")
    receipt = load(root / "SAMPLING_RECEIPT.json")

    history_file = source_root / "known_history/NEXT_KNOWN4240.private.jsonl"
    history = [json.loads(line) for line in history_file.read_text().splitlines()]
    check(len(history) == 4240 and len(set(history)) == 4240 and all(type(s) is str for s in history),
          "history must be 4240 decoded unique JSON strings")
    check(all(canonical(json.loads(s)) == s for s in history), "canonical physical history signature")
    mirror = b"".join(hashlib.sha256(s.encode()).digest() for s in history)
    check(mirror == (source_root / "known_history/NEXT_KNOWN4240.sha256.bin").read_bytes(),
          "decoded history mirror")
    known = frozenset(history)
    proposals = load(root / "ALL_PROPOSALS.json.gz")
    rows = load(root / "ALL64_PUBLICS_BEFORE_GRAPH_OR_ACTOR.json.gz")
    domain_definition = load(source_root / "selected/event/inputs/original_sources/joint_protocol.json")
    accepted = []
    domains = {}
    for split in ("iid", "ood"):
        records = [r for r in proposals if r["split"] == split]
        domain = domain_definition["train_domain" if split == "iid" else "ood_domain"]
        kept = []
        for slot, item in enumerate(records):
            public = item["public"]
            sig = signature(public)
            old = sig in known
            check(item["slot"] == slot and item["signature"] == sig,
                  "proposal order or physical signature")
            check(item["historical_match"] == old and item["accepted"] == (not old),
                  "history-rejection flags")
            check(public["id"] == p["namespace"] + "/" + split + "/" + str(slot), "metadata id")
            for field, choices in (("duration", "durations"), ("drive", "drives"),
                    ("reliability", "reliabilities"), ("read_price", "prices"), ("read_delay", "delays")):
                check(len(public[field]) == 6 and all(v in domain[choices] for v in public[field]),
                      "proposal domain: " + field)
            for field in ("latency_price", "repair_price", "failure_probability"):
                check(public[field] == domain[field], "fixed domain parameter: " + field)
            check(public["prior_distance"] in domain_definition["prior_distances"], "public prior support")
            if not old:
                kept.append({"split": split, "index": len(kept), "global_index": len(accepted),
                             "slot": slot, "signature": sig, "public": public})
                accepted.append(kept[-1])
        check(len(kept) == 32, "exactly32 historically unseen accepted draws")
        domains[split] = {"accepted": len(kept), "proposed": len(records),
                         "historical_rejections": len(records) - len(kept)}
    check(accepted == rows, "saved accepted rows equal original accepted proposals")
    check(domains == receipt["domains"], "sampling domain receipt")
    check(len(rows) == 64 and all(r["signature"] not in known for r in rows), "fresh historical exclusion")
    duplicates = len(rows) - len({r["signature"] for r in rows})
    check(duplicates == receipt["retained_peer_duplicates"], "peer duplicate count")
    tape = identity(root / "ENTROPY_TAPE.bin")
    check(tape["bytes"] == 131072 and tape["sha256"] == receipt["tape_sha256"], "saved tape identity")
    check(result["counts"]["entropy_calls_started"] == result["counts"]["entropy_calls_completed"] == 1,
          "one recorded tape acquisition")
    tree = ast.parse((protocol_path.parent / "run.py").read_text())
    os_calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and
                isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) and
                n.func.value.id == "os" and n.func.attr == "urandom"]
    check(len(os_calls) == 1, "single explicit os.urandom source call")
    next_history = [json.loads(line) for line in (root / "NEXT_KNOWN.private.jsonl").read_text().splitlines()]
    next_expected = history + list(dict.fromkeys(r["signature"] for r in rows))
    check(next_history == next_expected and len(next_history) == len(set(next_history)) == 4304,
          "next history preserves all historical and accepted physical signatures")
    check((root / "NEXT_KNOWN.sha256.bin").read_bytes() ==
          b"".join(hashlib.sha256(s.encode()).digest() for s in next_history), "next decoded mirror")
    report["sampling"] = {"known_count": len(known), "historical_matches_in_accepted": 0,
        "domains": domains, "peer_duplicates_retained": duplicates, "next_known_count": len(next_history),
        "tape": tape, "explicit_entropy_calls_in_source": len(os_calls),
        "no_sampler_replayed": True, "six_choice_calls_are_five_vectors_of_six_plus_one_scalar": True}

    names = [r["name"] for r in manifest]
    graph_marker = names.index("ALL64_GRAPHS_BEFORE_ANY_ACTOR.json")
    graph_rows = [r for r in manifest if r["name"].endswith("/INPUTS.json.gz")]
    graph_receipt = load(root / "ALL64_GRAPHS_BEFORE_ANY_ACTOR.json")
    check(len(graph_rows) == 64 and graph_rows == graph_receipt["graph_manifest"], "complete graph manifest")
    check(graph_receipt["actor_calls"] == 0, "pre-actor receipt")
    check(all(names.index(r["name"]) < graph_marker for r in graph_rows), "all graph writes before marker")
    check(all(names.index(n) > graph_marker for n in names if n.endswith("_FORWARD50.f64le.gz")),
          "all Actor-output writes follow graph marker")
    summaries = load(root / "ALL_CASE_SUMMARIES.json")
    check(len(summaries) == 64, "complete world summaries")
    state_keys = {"tick", "budget", "pending", "broken", "last_symbol", "last_reliability",
                  "history", "elapsed", "charges", "terminal", "submitted"}
    total_states = 0
    comparisons_checked = 0
    bp_identical = Counter()
    changed_total = Counter()
    for index, (row, saved) in enumerate(zip(rows, summaries)):
        folder = root / ("world_" + str(index).zfill(2))
        world = load(folder / "INPUTS.json.gz")
        n = len(world["states"])
        total_states += n
        check(world["public"] == row["public"] and saved["signature"] == row["signature"] and
              saved["world"] == index and saved["split"] == row["split"] and saved["states"] == n,
              "saved world/public/summary axes")
        check(load(folder / "SUMMARY.json") == saved, "per-world and combined summary match")
        forwards = {a: gzip.decompress((folder / (a + "_FORWARD50.f64le.gz")).read_bytes()) for a in ("e6", "r3")}
        xs = gzip.decompress((folder / "E6_X85.f64le.gz").read_bytes())
        acts = {a: (folder / (a + "_ACTIONS.u8")).read_bytes() for a in ("e6", "r3", "lp_linf", "bp_relu", "bp_linear")}
        qs = {a: gzip.decompress((folder / (a + "_Q6.f64le.gz")).read_bytes()) for a in p["parameters"]}
        check(len(xs) == n * 680 and all(len(v) == n * 400 for v in forwards.values()) and
              all(len(v) == n for v in acts.values()) and all(len(v) == n * 48 for v in qs.values()), "saved binary shapes")
        for i, state in enumerate(world["states"]):
            check(set(state) == state_keys, "policy state has only declared observable fields")
            check(all(0 <= h["source_tick"] < h["observation_tick"] <= state["tick"] and
                      h["observation"] in (0, 1) for h in state["history"]), "causal completed history")
            e6 = forwards["e6"][i * 400:(i + 1) * 400]
            x = xs[i * 680:(i + 1) * 680]
            check(x[:344] == expected_public_features(world["public"], state), "actual public43 input assembly")
            check(x[344:] == e6[64:], "actual x85 mass/bank share original E6 output")
            legal = [a for a, allowed in enumerate(world["masks"][i]) if allowed]
            for name in acts:
                q = forwards[name][i * 400:i * 400 + 48] if name in forwards else qs[name][i * 48:(i + 1) * 48]
                values = struct.unpack("<6d", q)
                selected = max(legal, key=lambda a: values[a])
                check(acts[name][i] == selected, "saved action obeys first-legal maximum of saved Q")
                if name in qs:
                    check(q[:8] == e6[:8] and q[16:] == e6[16:48], "residual preserves all non-WAIT Q words")
                    check(values[1] >= struct.unpack("<6d", e6[:48])[1], "nonnegative stored WAIT addition")
        for arm in p["parameters"]:
            changed = [i for i, (a, b) in enumerate(zip(acts[arm], acts["e6"])) if a != b]
            check(saved["arms"][arm]["changed_actions"] == len(changed) and
                  saved["arms"][arm]["changed_state_indices"] == changed, "actual changed-state list")
            changed_total[arm] += len(changed)
            if arm.startswith("bp_") and acts[arm] == acts["e6"]:
                bp_identical[arm + "_actions"] += 1
        for law in ("independent", "learned"):
            value_bytes = {a: (folder / (a + "_" + law + "_VALUES.json.gz")).read_bytes() for a in acts}
            values = {a: list(map(Fraction, json.loads(gzip.decompress(raw))["values_exact"]))
                      for a, raw in value_bytes.items()}
            check(all(len(v) == n for v in values.values()), "complete saved exact values")
            for base in ("e6", "r3"):
                check(saved["baseline"][law][base]["root_value_exact"] == str(values[base][0]), "baseline root value")
            for arm in p["parameters"]:
                details = saved["arms"][arm]["laws"][law]
                check(details["root_value_exact"] == str(values[arm][0]), "candidate root value")
                calls = Fraction(details["expected_calls_exact"])
                check(1 <= calls <= 7, "saved expected decision count within declared horizon")
                check(details["break_even_per_call_exact"] == str((values[arm][0] - values["e6"][0]) / calls),
                      "conditional gate-price arithmetic")
                for base in ("e6", "r3"):
                    check(details["comparisons"][base] == compare_saved(values[arm], values[base]),
                          "saved exact value comparison")
                    comparisons_checked += 1
                if arm.startswith("bp_") and value_bytes[arm] == value_bytes["e6"]:
                    bp_identical[arm + "_" + law + "_values"] += 1
    check(total_states == graph_receipt["states"] == result["counts"]["graph_states"] == 28416,
          "total graph states")
    check(result["counts"]["actor_predict_completed"] == 2 * total_states and
          result["counts"]["actor_predict_started"] == 2 * total_states and
          result["counts"]["gate_calls"] == 3 * total_states and
          result["value_counts"]["backward_states"] == 10 * total_states and
          result["value_counts"]["combined_backward_passes"] == 640, "complete five-arm exposure counts")
    report["saved_arrays_audit"] = {"worlds": len(rows), "states": total_states,
        "public43_rows_bitwise_checked": total_states, "x85_E6_mass_bank_rows_bitwise_checked": total_states,
        "stored_Q_action_rules_checked": 5 * total_states, "saved_exact_comparison_tables_checked": comparisons_checked,
        "bp_bytes_identical_to_E6_by_world": dict(bp_identical), "actual_changed_actions": dict(changed_total),
        "new_model_forwards": 0, "new_DP_passes": 0}

    compact = {}
    for arm in p["parameters"]:
        compact[arm] = {}
        for split in ("all", "iid", "ood"):
            selected = [r for r in summaries if split == "all" or r["split"] == split]
            rr = result["aggregate"][arm][split]
            check(rr["worlds"] == len(selected) and rr["changed_actions"] ==
                  sum(r["arms"][arm]["changed_actions"] for r in selected), "aggregate axes and changed count")
            out = {"worlds": len(selected), "states": sum(r["states"] for r in selected),
                   "changed_actions": rr["changed_actions"], "laws": {}}
            for law in ("independent", "learned"):
                out["laws"][law] = {}
                for base in ("e6", "r3"):
                    comps = [r["arms"][arm]["laws"][law]["comparisons"][base] for r in selected]
                    roots = [Fraction(c["root_delta_exact"]) for c in comps]
                    expected = {"negative_states": sum(c["negative_states"] for c in comps),
                        "positive_states": sum(c["positive_states"] for c in comps),
                        "negative_roots": sum(d < 0 for d in roots), "positive_roots": sum(d > 0 for d in roots),
                        "zero_roots": sum(d == 0 for d in roots), "mean_root_delta_exact": str(sum(roots) / len(roots)),
                        "mean_root_delta_display": float(sum(roots) / len(roots)), "worst_root_delta_display": float(min(roots)),
                        "all_state_nonregression": all(c["negative_states"] == 0 for c in comps)}
                    check(rr["laws"][law][base] == expected, "aggregate exact arithmetic")
                    out["laws"][law][base] = {k: v for k, v in expected.items() if not k.endswith("_exact")}
                    out["laws"][law][base]["worlds_with_any_negative_state"] = sum(c["negative_states"] > 0 for c in comps)
                    if base == "e6":
                        out["laws"][law][base]["negative_root_worlds"] = [r["world"] for r, d in zip(selected, roots) if d < 0]
                        out["laws"][law][base]["any_negative_state_worlds"] = [r["world"] for r, c in zip(selected, comps) if c["negative_states"] > 0]
                arm_details = [r["arms"][arm]["laws"][law] for r in selected]
                gain = sum(Fraction(r["comparisons"]["e6"]["root_delta_exact"]) for r in arm_details)
                calls = sum(Fraction(r["expected_calls_exact"]) for r in arm_details)
                check(rr["laws"][law]["cost"]["equal_mixture_break_even_per_call_exact"] == str(gain / calls), "cost aggregate")
                out["laws"][law]["cost"] = {k: v for k, v in rr["laws"][law]["cost"].items() if not k.endswith("_exact")}
            compact[arm][split] = out
        gate = all(compact[arm]["all"]["laws"][law]["e6"]["all_state_nonregression"] and
                   compact[arm]["all"]["laws"][law]["e6"]["positive_roots"] > 0 for law in ("independent", "learned"))
        check(gate == result["aggregate"][arm]["fresh_gate_vs_e6"], "frozen acceptance Boolean")
        compact[arm]["fresh_gate_vs_e6"] = gate
    report["saved_result_aggregate_reconciled"] = compact
    report["statistical_scope"] = {
        "unit": "accepted world proposal draw; no state, law, or arm pseudoreplication",
        "design": "32 conditional IID-domain draws and32 conditional OOD-domain draws, history fixed; all64 is fixed50/50 stratified mixture",
        "zero_failures_32_one_sided_pointwise_95pct_upper_example": 1 - 0.05 ** (1 / 32),
        "interval_example_was_not_preregistered_acceptance_gate": True,
        "exact_DP_scope": "exact rational arithmetic on normalized stored binary64 laws/rewards; not exact underlying continuous process or a population guarantee"}
    for name, wanted in p["inputs"].items():
        check(identity(name) == wanted, "input changed during audit: " + name)
    report["frozen_inputs_unchanged_after_audit"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    sys.set_int_max_str_digits(50000)
    start, cpu = time.monotonic(), time.process_time()
    report = {"event": "wsp0b80-fresh64-independent-readonly-review-20261221-r1", "completed": False,
              "scope": "New audit receipt only. All original sources/results are read-only. No Actor, model, optimizer, random sampler, or DP is run."}
    try:
        inspect(args.protocol, report)
        report["completed"] = True
    except BaseException as error:
        report["error"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
    report["audit_cpu_seconds"] = time.process_time() - cpu
    report["audit_wall_seconds"] = time.monotonic() - start
    output = Path(args.output)
    with output.open("x") as stream:
        json.dump(report, stream, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"completed": report["completed"], "path": str(output), **identity(output),
                      "error": report.get("error"), "audit_wall_seconds": report["audit_wall_seconds"]}))
    return 0 if report["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
