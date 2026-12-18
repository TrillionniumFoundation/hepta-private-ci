"""Admit one completed TT producer artifact and recover its exact native words.

This module performs byte/schema and rational-integer checks only. It neither
loads a physical row nor evaluates a CDF, LP, exponential, logarithm or actor.
"""
from decimal import Decimal
from fractions import Fraction
import hashlib
import json

MATH_MANIFEST = {"bytes": 3327,
    "sha256": "dd074629c1e481196c722cbfc2d90c79475d09f8a87c1cf603db36aa5732c684",
    "git_blob": "b68b3bc2fe763a9e14c1ec5e01a5bfaf7f9eb66c"}
MATH_INDEX = {"bytes": 3690,
    "sha256": "ae3618917692a808ffb96ac2523b354d752837a42fae38c20b0d05eb0b8b7dea",
    "git_blob": "3ef4bcd259ab43180c7bfb4d5247076fbd4f9112"}
MATH_TASK = "/Users/qianqi/HeptaRuntimeTasks/ndu-teacher-tt-action-values-20261217-v1"
MODULES = ["strict_intervals", "bounded_policy_partition_plan", "partition_rows",
           "tighten_ttt_pairs", "rational_odds_oracle", "tt_value_rows", "tt_action_values"]
LAYOUT = "ndu.rational-odds.u64.n22-d17-mask5.v1"
WORK = {"physical_rows": 160, "tail_image_exp": 160, "cached_CDF_reads": 320,
        "nine_probability_LP": 168, "LP_extrema": 336, "states": 1152,
        "legal_action_values": 4608, "selector_requests": 2304, "reference_corners": 36864}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def decode(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            need(key not in value, "duplicate input JSON key")
            value[key] = item
        return value
    def bad(unused):
        raise ValueError("nonfinite input JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_float=Decimal, parse_constant=bad)


def word(value):
    need(type(value) is str and 1 <= len(value) <= 20 and value.isascii()
         and value.isdigit() and (len(value) == 1 or value[0] != "0"), "canonical u64 word")
    result = int(value)
    need(result < 1 << 64, "u64 word range")
    return result


def prefix(q, odds):
    order = sorted((0, 1, 2, 4), key=lambda j: (q[j], j))
    choices = []
    for k in range(5):
        high = order[:k]
        n = 1000 * sum(q[j] for j in order) + (odds - 1000) * sum(q[j] for j in high)
        d, mask = 4000 + (odds - 1000) * k, sum(1 << j for j in high)
        choices.append(((Fraction(n, d), k), (n, d, mask, (n << 22) + (d << 5) + mask)))
    return min(choices)[1]


def admit(directory, index_raw, expected_index_sha, manifest_raw, original_index_raw, read):
    """The caller pins index_raw before this function; every actual file is hashed."""
    need(type(expected_index_sha) is str and len(expected_index_sha) == 64
         and identity(index_raw)["sha256"] == expected_index_sha, "external actual-data index SHA")
    need(identity(manifest_raw) == MATH_MANIFEST and identity(original_index_raw) == MATH_INDEX,
         "frozen producer source/index identities")
    manifest, original_index, index = map(decode, (manifest_raw, original_index_raw, index_raw))
    names = ["result.json"] + ["prompt_%02d.json" % i for i in range(16)]
    names += ["child_receipt.json", "parent_receipt.json", "artifact_manifest.json"]
    need(index["schema"] == "hepta.tt-native.actual-input-index.v1"
         and index["producer_task_root"] == MATH_TASK
         and index["producer_source_manifest"] == MATH_MANIFEST
         and index["original_physical_input_index"] == MATH_INDEX
         and set(index["files"]) == set(names), "one exact completed TT artifact")
    raw = {name: read(directory / name, index["files"][name], cap=65536) for name in names}
    need(sum(map(len, raw.values())) <= 1280 * 1024, "bounded twenty-file actual artifact")
    data = {name: decode(value) for name, value in raw.items()}
    parent, child = data["parent_receipt.json"], data["child_receipt.json"]
    result, inventory = data["result.json"], data["artifact_manifest.json"]
    sources, inputs = manifest["source_files"], original_index["files"]
    need(manifest["task_root"] == MATH_TASK and len(sources) == 11 and len(inputs) == 17,
         "producer closure shape")
    need(parent["passed"] is True and parent["returncode"] == 0
         and parent["child_launches"] == 1 and parent["child_reaped"] is True
         and parent["group_absent"] is True and parent["automatic_retry"] is False,
         "original parent successful process closure")
    need(parent["wall_limit_seconds"] == 60 and parent["cleanup_limit_seconds"] == 2
         and parent["new_output_limit_bytes"] == 2 * 1024 ** 2
         and parent["original_input_bytes_separately_retained"] == 5202602
         and parent["hard_AS_or_cgroup_limit"] is False, "original producer resource scope")
    need(child["passed"] is True and child["compiled_modules"] == MODULES
         and child["cpu"] == [30, 31] and child["core"] == [0, 0] and child["nice"] == 15,
         "original child completion")
    for record in (parent, child):
        need(record["source_before"] == record["source_after"] == sources
             and record["input_before"] == record["input_after"] == inputs
             and record["manifest_identity"] == MATH_MANIFEST, "original immutable sources/inputs")
    for key in ("CDF_calls_attempted", "KernelRow_calls_attempted", "old_native_cohort_calls_attempted"):
        need(type(child[key]) is int and child[key] == 0, "original zero forbidden work")
    need(child["result_identity"] == identity(raw["result.json"])
         and len(child["completed_prompts"]) == 16, "complete actual producer bytes")
    for name in ["result.json", "child_receipt.json"] + names[1:17]:
        need(inventory["files"]["run_01/calculation/" + name] == identity(raw[name]),
             "original complete artifact inventory")
    for name, pin in sources.items():
        need(inventory["files"]["run_01/source_snapshot/" + name] == pin, "original source snapshot")
    need(result["schema"] == "hepta.teacher.tt-terminal-action-values.v1"
         and result["arithmetic_complete"] is True and result["host_reference_only"] is True
         and result["ideal_real_constants_only"] is True
         and result["input_index_sha256"] == MATH_INDEX["sha256"]
         and result["original_result_identity"] == inputs["result.json"]
         and result["work"] == WORK, "fixed actual Q producer result")
    for key in ("accepted", "statistical_acceptance", "training_modified", "F64_sampler_error_verified",
                "covers_all_reachable_states", "shared85_representability_verified"):
        need(result[key] is False, "original scientific scope: " + key)
    for key in ("native_calls", "new_CDF_calls", "actor_calls", "RNG_calls", "mesh_refinements"):
        need(type(result[key]) is int and result[key] == 0, "original forbidden work: " + key)
    requests, tau = {20085: [], 20086: []}, []
    need(len(result["prompt_summaries"]) == 16, "all actual prompt summaries")
    for p, summary in enumerate(result["prompt_summaries"]):
        name = "prompt_%02d.json" % p
        row = data[name]
        completed = child["completed_prompts"][p]
        need(row["index"] == summary["index"] == completed["index"] == p
             and {k: completed[k] for k in ("bytes", "sha256", "git_blob")} == identity(raw[name])
             and summary["record_identity"] == identity(raw[name])
             and row["prompt"] == summary["prompt"] and row["target"] == summary["target"]
             and row["original_identity"] == inputs[name], "prompt provenance/order")
        need(row["state_before_policy"] == {"step": 2, "total_remaining": 6, "decoder_reserve": 2,
             "free_remaining": 4, "other_counts": [0, 0, 0]}
             and row["legal_mask"] == "23" and row["inactive_VIDEO_word"] == "65535"
             and row["wire_layout"] == LAYOUT and row["eta"] == "7/10"
             and row["Delta"] == "1/65535" and row["exact_q_domain"] == ["1/3", "1"]
             and row["host_reference_only"] is True and row["native_calls"] == 0, "same-state q domain")
        catalog, qwords = row["q_catalog"], []
        need(1 <= len(catalog) <= 33 and summary["q_catalog_size"] == len(catalog), "bounded q catalog")
        for item in catalog:
            bounds = item["interval"]
            need(type(bounds) is list and len(bounds) == 2
                 and all(type(x) is str and len(x) <= 512 for x in bounds), "interval strings")
            lo, hi = (Decimal(x) for x in bounds)
            need(lo.is_finite() and hi.is_finite() and lo <= hi, "finite q interval")
            lo, hi = max(Fraction(1, 3), Fraction(lo)), min(Fraction(1), Fraction(hi))
            need(lo <= hi, "q exact-domain intersection")
            a, b = 65535 * lo, 65535 * hi
            lower, upper = word(item["lower_word"]), word(item["upper_word"])
            need(lower == a.numerator // a.denominator and upper == -((-b.numerator) // b.denominator)
                 and 21845 <= lower <= upper <= 65535, "unchanged outward quantization")
            qwords.append((lower, upper))
        need(len(row["state_records"]) == 72, "nine bins times eight counts")
        for j, state in enumerate(row["state_records"]):
            need(type(state) is list and len(state) == 6, "complete state record")
            gap, n, refs, optimistic, feasible, tau_word = state
            need(type(gap) is int and type(n) is int and gap == j // 8 and n == j % 8
                 and type(refs) is list and len(refs) == 4
                 and all(type(k) is int and 0 <= k < len(qwords) for k in refs), "fixed state/refs")
            need(type(tau_word) is str and len(tau_word) <= 512, "recorded local regret bound")
            t = Decimal(tau_word)
            need(t.is_finite() and 0 <= t <= 3, "finite unchanged tau")
            tau.append(t)
            slots = refs[:3] + [None, refs[3]]
            for odds, column, expected in ((20086, 0, optimistic), (20085, 1, feasible)):
                q = tuple(65535 if k is None else qwords[k][column] for k in slots)
                need(type(expected) is list and len(expected) == 4, "full host reference")
                integers = tuple(map(word, expected))
                need(integers == prefix(q, odds), "independent exact prefix reference")
                requests[odds].append({"state": [p, gap, n], "arguments": q + (23,),
                                       "expected": integers, "tau_upper": tau_word})
    need(all(len(v) == 1152 for v in requests.values()), "exact2304 original requests")
    return requests, {"input_index": identity(index_raw), "input_files": {n: identity(r) for n, r in raw.items()},
        "producer_manifest": MATH_MANIFEST, "original_physical_input_index": MATH_INDEX,
        "states": 1152, "requests": 2304, "prefix_checks": 2304,
        "q_LP_recomputed": False, "CDF_recomputed": False, "tau_log_recomputed": False,
        "tau_upper_range": [str(min(tau)), str(max(tau))], "accepted": False}
