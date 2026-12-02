"""Authenticate frozen final records before any statistic. Importing reads no outcomes."""
import hashlib
import json
from pathlib import Path

DESIGN_SHA256 = "322a9adb26e3ecc5ec7edcccd2d22bfdc3c5c4439ee074553aa4e468fe4333de"
ENDPOINTS_SHA256 = "a2518b8ba9a22d388eaca32dfd0f6d452855bca2abe4d7c0447b3b87aa499f7d"
POLICY_SOURCE_SHA256 = "599385fa07fb1b323be7c35fa45495d6b1ce8ab3bbb4ebc8dcaf910ec94e39ce"
ENGINE_SHA256 = "a64321f94486794e11d43603598ba2072411152a070537662d8c3f1b69408f29"
STATISTICS_SHA256 = "8c2becf57b5905b3cb156747cc4ffdfe18eab9766b1f3bb24ac38ca06832add5"
SELECTION_SHA256 = "502e8e46e9ea95e33ddb23d35c38375bebc9bd639102c749837c0d98731dc423"
SIX_COMPLETE_SHA256 = "17091da10250c6ce04029b3bb108330703a21a15677ddad6c2f37cec1b3686a2"
LABELS = ("base", "published_recompiled_native", "external_wrapper_v2_goto",
          "original101_bc_emb_head", "original101_f1_full", "original101_ft_full_lwf",
          "same_rule_bc_emb_head", "same_rule_f1_full", "same_rule_ft_full_lwf",
          "fc_only_torch_f32", "fc_only_torch_f16", "published_torch_f32", "published_torch_f16",
          "gauge_only_torch_f32", "gauge_only_torch_f16")
ALIASES = {"original101_f1_full": "base", "original101_ft_full_lwf": "base",
           "same_rule_f1_full": "base", "same_rule_ft_full_lwf": "base"}
BOOL_FIELDS = ("success", "numerical_failure", "terminated", "truncated")
COUNTER_FIELDS = ("make_requested", "make_returned", "reset_requested", "reset_returned",
                  "step_requested", "step_returned", "close_requested", "close_returned")
RECORD_FIELDS = set(("seed", "mission", "length", "n_pickups", "decision_attempts",
                    "failure_stage", "failure_nonfinite_values", "initial_row_sha256",
                    "article", "obj_type", "obj_color", "actions") + BOOL_FIELDS + COUNTER_FIELDS)
MODULES = ("obj_emb", "col_emb", "state_emb", "word_emb", "instr", "conv1", "film1",
           "conv2", "film2", "fc", "ln", "head")

def require(condition, message):
    if not condition:
        raise ValueError(message)

def integer(value, low=0, high=None):
    require(type(value) is int, "integer field includes bool or noninteger")
    require(value >= low and (high is None or value <= high), "integer field outside fixed bounds")
    return value

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def sha_string(value):
    require(type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value),
            "noncanonical SHA256")
    return value

def unique_object(pairs):
    out = {}
    for k, v in pairs:
        require(k not in out, "duplicate JSON object key")
        out[k] = v
    return out

def parse(raw):
    def bad_constant(value):
        raise ValueError("nonfinite JSON literal: " + value)
    return json.loads(raw, object_pairs_hook=unique_object, parse_constant=bad_constant)

def pinned(raw, expected_sha):
    require(sha(raw) == expected_sha, "immutable source/record SHA")
    return raw

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def fixed_bindings(design_raw, endpoints_raw, selection_raw, six_complete_raw):
    """Byte-pin the exact approved hypothesis family, then complete its frozen lineage slots."""
    design = parse(pinned(design_raw, DESIGN_SHA256))
    endpoints = parse(pinned(endpoints_raw, ENDPOINTS_SHA256))
    selection = parse(pinned(selection_raw, SELECTION_SHA256))
    six = parse(pinned(six_complete_raw, SIX_COMPLETE_SHA256))
    require(design["seed_contract"]["final_interval_inclusive"] == [4300000, 4301023]
            and design["seed_contract"]["worlds_per_mission"] == 1024, "fixed separate fresh cohort")
    require(tuple(e["id"] for e in design["endpoints"]) == LABELS, "original design endpoint order")
    require(tuple(e["label"] for e in endpoints["endpoints"]) == LABELS, "execution endpoint order")
    require(endpoints["expected_identity_aliases"] == ALIASES, "predeclared aliases")
    require(selection["status"] == "complete", "six selections incomplete")
    roles = ["baseline"] + ["candidate"] * 10 + ["causal_control"] * 4
    require([e["role"] for e in endpoints["endpoints"]] == roles, "promotion/control roles")
    by_label = {e["label"]: e for e in endpoints["endpoints"]}
    for item in design["endpoints"]:
        label, binding = item["id"], item["binding"]
        actual = endpoints["weights"][by_label[label]["weight"]]
        if "npz_sha256" in binding:
            require(actual["sha256"] == binding["npz_sha256"]
                    and actual["canonical_sha256"] == binding["canonical_sha256"], "design checkpoint binding")
        if "same_checkpoint_as" in binding:
            other = endpoints["weights"][by_label[binding["same_checkpoint_as"]]["weight"]]
            require(actual == other, "same checkpoint declaration")
    for label in LABELS[3:9]:
        actual = endpoints["weights"][by_label[label]["weight"]]
        selected = selection["selected_bindings"][label]
        for key in ("bytes", "sha256", "canonical_sha256"):
            require(actual[key] == selected[key], "training checkpoint differs from completed selection")
    require(by_label["external_wrapper_v2_goto"].get("rule") == "wrapper_v2_goto"
            and by_label["external_wrapper_v2_goto"]["weight"] == "base", "wrapper identity")
    for label, owner in ALIASES.items():
        left, right = by_label[label], by_label[owner]
        require((left["weight"], left["backend"], left.get("rule"))
                == (right["weight"], right["backend"], right.get("rule")), "alias numerical policy mismatch")
    # The SHA-bound full closure contains the outer receipt joins; no replacement-by-count is accepted.
    return design, endpoints, selection, six

def validate_episode(record, seed, mission, backend):
    require(type(record) is dict and set(record) == RECORD_FIELDS, "exact episode record schema")
    require(type(record["seed"]) is int and record["seed"] == seed, "fixed final seed")
    require(record["mission"] == mission, "fixed mission order")
    for key in BOOL_FIELDS:
        require(type(record[key]) is bool, "actual boolean episode field: " + key)
    length = integer(record["length"], 0, 64)
    attempts = integer(record["decision_attempts"], 1, 64)
    integer(record["article"], 0, 1)
    integer(record["obj_type"], 0, 2)
    integer(record["obj_color"], 0, 5)
    pickups = integer(record["n_pickups"], 0, length)
    for key in COUNTER_FIELDS:
        integer(record[key], 0, 64)
    for key in ("make_requested", "make_returned", "reset_requested", "reset_returned",
                "close_requested", "close_returned"):
        require(record[key] == 1, "complete episode make/reset/close cardinality")
    require(record["step_requested"] == record["step_returned"] == length, "step prefix completeness")
    require(type(record["actions"]) is list and len(record["actions"]) == length, "complete action trace")
    for action in record["actions"]:
        integer(action, 0, 6)
    require(pickups == sum(a == 3 for a in record["actions"]), "pickup trace count")
    sha_string(record["initial_row_sha256"])
    require(type(record["failure_stage"]) is str, "failure stage string")
    count = integer(record["failure_nonfinite_values"])
    numerical = record["numerical_failure"]
    if numerical:
        require(not record["success"] and not record["terminated"] and not record["truncated"],
                "numeric failure cannot be a completed successful episode")
        require(attempts == length + 1 and count > 0, "failed forward versus environment actions")
        allowed = {"native.logits"} if backend == "native" else (
            {"parameter_cast", "model.logits"} | {m + suffix for m in MODULES for suffix in (".input", ".output")})
        require(record["failure_stage"] in allowed, "only real model path failures may be scored")
    else:
        require(count == 0 and record["failure_stage"] == "" and attempts == length,
                "finite episode failure fields")
        require(record["terminated"] or record["truncated"], "horizon/infrastructure failure is not a task loss")
        require(not record["success"] or record["terminated"], "successful verifier termination")
    return record

def validate_counts(endpoint, records, result, qualification_result):
    """Reconstruct decisions/rows from per-seed failures; never equate all model rows with actions."""
    require(result["role"] == endpoint["role"], "endpoint role")
    load, seal = result["load_summary"], result["state_seal"]
    require(seal["parameters_unchanged"] is True, "state mutation")
    observed = result["counts"]["decisions"]
    for key, value in observed.items():
        require(type(key) is str, "counter name")
        integer(value)
    c = lambda name: observed.get(name, 0)
    attempts = sum(r["decision_attempts"] for r in records)
    actions = sum(r["length"] for r in records)
    bad = sum(r["numerical_failure"] for r in records)
    cast_bad = sum(r["failure_stage"] == "parameter_cast" for r in records)
    require(c("decision_attempts") == attempts and c("valid_decisions") == actions
            and c("nonfinite_decisions") == bad, "decision counts disagree with completed episode traces")
    require(c("full_model_requested_rows") == attempts - cast_bad, "actual full forward request accounting")
    if endpoint["backend"] == "native":
        require(cast_bad == 0 and c("full_model_returned_rows") == attempts, "native full row accounting")
        require(load["nonfinite_parameters"] == 0 and seal["parameter_hash"] == load["parameter_hash"],
                "native parameter state")
        require(load["parameter_hash"] == qualification_result["load_summary"]["parameter_hash"],
                "native state differs from qualification")
        require(result["counts"]["modules"] == {}, "native unexpected module ledger")
    else:
        require(c("parameter_load_rejected_decisions") == cast_bad, "parameter cast rejection accounting")
        returned = actions + sum(r["failure_stage"] == "model.logits" for r in records)
        require(c("full_model_returned_rows") == returned, "Torch completed forward accounting")
        integer(load["nonfinite_parameters"])
        if load["nonfinite_parameters"]:
            require(cast_bad == len(records) and all(r["failure_nonfinite_values"] == load["nonfinite_parameters"] for r in records),
                    "one immutable bad cast must reject every episode identically")
        else:
            require(cast_bad == 0, "finite cast cannot reject episodes")
        require(seal["Torch_RNG_unchanged"] is True and load["construction_CPU_RNG_restored"] is True,
                "Torch RNG state contract")
        require(seal["rng_hash"] == load["restored_CPU_RNG_sha256"], "Torch RNG start/end digest")
        sha_string(seal["rng_hash"])
        require(seal["runtime_parameter_hash"] == load["runtime_parameter_hash"]
                == qualification_result["load_summary"]["runtime_parameter_hash"], "Torch actual state identity")
        require(load["dtype"] == qualification_result["load_summary"]["dtype"] and load["epsilon"] == 1e-5,
                "Torch dtype/epsilon")
        modules = result["counts"]["modules"]
        require(set(modules) == set(MODULES), "all declared finite-guard modules")
        # The pinned FilmPolicy calls each guarded module once, in MODULES order.
        # This reconstructs the source-level API ledger, not individual hardware instructions.
        expected_modules = {name: {"entered": actions, "returned": actions} for name in MODULES}
        for record in records:
            stage = record["failure_stage"]
            if not stage or stage == "parameter_cast":
                continue
            if stage == "model.logits":
                stop, at_output = len(MODULES), False
            else:
                failed_name, kind = stage.rsplit(".", 1)
                require(failed_name in MODULES and kind in ("input", "output"), "fixed failure prefix")
                stop, at_output = MODULES.index(failed_name), kind == "output"
            for position, name in enumerate(MODULES):
                if position < stop:
                    expected_modules[name]["entered"] += 1
                    expected_modules[name]["returned"] += 1
                elif position == stop:
                    expected_modules[name]["entered"] += 1
                    expected_modules[name]["returned"] += int(at_output)
        for name, counts in modules.items():
            for key, value in counts.items():
                require(key in ("entered", "input_checks", "returned", "output_checks"), "unknown module counter")
                integer(value)
            enter, ret = counts.get("entered", 0), counts.get("returned", 0)
            require(enter == expected_modules[name]["entered"] and ret == expected_modules[name]["returned"],
                    "exact module failure-prefix ledger: " + name)
            require(counts.get("input_checks", 0) == enter and counts.get("output_checks", 0) == ret,
                    "every actual module invocation carries finite guards")
        ln = modules["ln"]
        cache = ln.get("returned", 0) - sum(r["failure_stage"] == "ln.output" for r in records)
        require(c("partial_LN_cache_requested_calls") == c("partial_LN_cache_returned_calls") == cache,
                "complete diagnostic cache accounting")
    require(result["episodes"] == len(records), "endpoint episode count")
    return {"decision_attempts": attempts, "actions": actions, "numeric_failures": bad,
            "parameter_cast_rejections": cast_bad, "full_model_requested_rows": attempts - cast_bad}

def collect_complete_chunks(chunks, design_raw, endpoints_raw, selection_raw, six_complete_raw,
                            qualification_result, fixed_profile, closure_sha):
    """Called only after the outer collector authenticates one native chain and all16 complete segment outputs."""
    design, endpoints, _, _ = fixed_bindings(design_raw, endpoints_raw, selection_raw, six_complete_raw)
    require(type(chunks) is list and len(chunks) == 16, "exact16 predeclared chunks; no partial statistics")
    require(qualification_result["status"] == "complete" and qualification_result["all_15_labels_qualified"] is True
            and qualification_result["training_steps"] == qualification_result["final_test_worlds"] == 0,
            "qualification did not close")
    require(set(qualification_result["endpoints"]) == set(LABELS)
            and qualification_result["identity_aliases"] == ALIASES, "qualified endpoint identities")
    vectors = {label: {m: [] for m in ("old", "new")} for label in LABELS}
    costs, first_states = [], {}
    unique = [e for e in endpoints["endpoints"] if e["label"] not in ALIASES]
    require(len(unique) == 11, "exact unique policies")
    for index, chunk in enumerate(chunks):
        integer(chunk["chunk_index"], 0, 15)
        require(chunk["chunk_index"] == index, "fixed chunk order; no duplicates or replacement")
        expected_seeds = list(range(4300000 + 64*index, 4300000 + 64*(index+1)))
        require(chunk["seeds"] == expected_seeds and all(type(s) is int for s in chunk["seeds"]), "fixed seed partition")
        require(chunk["closure_sha256"] == closure_sha and chunk["profile"] == fixed_profile, "final fixed profile closure")
        require(chunk["status"] == "complete" and chunk["new_training_steps"] == 0, "complete fixed final chunk")
        require(chunk["identity_aliases"] == ALIASES, "chunk policy aliases")
        require(set(chunk["records"]) == set(e["label"] for e in unique), "no missing/extra unique policy records")
        require(set(chunk["endpoints"]) == set(LABELS), "all15 labels present")
        cost = {}
        for endpoint in unique:
            label = endpoint["label"]
            records = chunk["records"][label]
            require(type(records) is list and len(records) == 128, "old64+new64 complete endpoint records")
            for offset, record in enumerate(records):
                mission = ("old", "new")[offset // 64]
                seed = expected_seeds[offset % 64]
                validate_episode(record, seed, mission, endpoint["backend"])
                key = (mission, seed)
                descriptor = (record["initial_row_sha256"], record["article"], record["obj_type"], record["obj_color"])
                if key in first_states:
                    require(first_states[key] == descriptor, "paired initial task differs across endpoints")
                else:
                    first_states[key] = descriptor
                vectors[label][mission].append(record["success"])
            result = chunk["endpoints"][label]
            require(result["policy_identity"] == fixed_profile["endpoint_identities"][label], "full sealed policy identity")
            cost[label] = validate_counts(endpoint, records, result, qualification_result["endpoints"][label])
        for label, owner in ALIASES.items():
            row = chunk["endpoints"][label]
            require(row["role"] == "candidate" and row["alias_of"] == owner
                    and row["added_model_calls"] == row["added_worlds"] == 0,
                    "alias adds hidden work or changes owner")
            require(row["policy_identity"] == fixed_profile["endpoint_identities"][label], "alias policy identity")
            for mission in ("old", "new"):
                vectors[label][mission].extend(vectors[owner][mission][-64:])
        costs.append(cost)
    require(len(first_states) == 2048, "complete paired old/new task slots")
    for label in LABELS:
        for mission in ("old", "new"):
            require(len(vectors[label][mission]) == 1024 and all(type(b) is bool for b in vectors[label][mission]),
                    "complete genuine-bool vector")
    return vectors, {"chunks": 16, "labels": 15, "unique_policies": 11, "paired_task_slots": 2048,
                     "episode_slots_before_aliases": 30720, "unique_episodes": 22528,
                     "cost_reconstruction": costs}, design
