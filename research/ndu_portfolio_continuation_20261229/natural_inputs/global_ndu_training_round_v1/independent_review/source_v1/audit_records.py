"""Independent public arithmetic and complete four-arm trajectory checks; no root solver."""
import math
from pathlib import Path
from audit_support import ARMS, KINDS, SPLITS, CAPS, is_sha, pin

def content(a, label, row):
    y = row["continuation"]
    if type(y) is not list or len(y) != 128:
        raise ValueError("128 public continuation values")
    a.check("content-support:" + label, all(type(v) is float and -2.25 <= v <= -.25 for v in y))
    for offset, kind in enumerate(KINDS):
        stats = row[kind]
        values = stats["per_example_mse"]
        if type(values) is not list or len(values) != 64:
            raise ValueError("64 per-modality public MSE values")
        a.check("mse-support:" + label + "." + kind, all(
            type(v) is float and 0. <= v <= (1. if kind == "image" else 4.) for v in values))
        a.near("mse-mean:" + label + "." + kind, stats["mean_mse"], math.fsum(values) / 64)
        ordered = sorted(values)
        for q, field in ((.5, "p50_mse"), (.9, "p90_mse"), (.95, "p95_mse"), (1., "maximum_mse")):
            position = 63 * q
            low = int(position)
            high = min(low + 1, 63)
            expected = ordered[low] + (position - low) * (ordered[high] - ordered[low])
            a.near("mse-quantile:" + label + "." + kind + "." + field, stats[field], expected)
        for i, value in enumerate(values):
            a.near("continuation-mse:" + label + "." + kind + "." + str(i),
                y[64 * offset + i], -.25 - (1. if kind == "image" else .5) * value,
                atol=2e-15, rtol=2e-14)
    return y

def law(a, label, row, y, beta):
    mean = math.fsum(y) / 128
    variance = math.fsum((value - mean) ** 2 for value in y) / 128
    scale = math.sqrt(1. + variance)
    rhs = mean - beta * (scale - 1.)
    for key, value in (("mean", mean), ("variance", variance), ("scale", scale), ("rhs", rhs)):
        a.near("law-moments:" + label + "." + key, row[key], value)
    for key, expected in (("atoms", 128), ("beta", beta),
            ("fixed_task_probability_image", .5), ("fixed_task_probability_speech", .5)):
        a.check("law-profile:" + label + "." + key, row[key], expected)
    u = row["value"]
    a.check("law-value-domain:" + label, type(u) is float and -4. <= u <= 0.)
    h = 1.02 * u + .005 * math.log1p(2. * math.sinh(.5 * u) ** 2)
    a.check("law-residual-diagnostic:" + label, abs(h - rhs) <= 2e-12 + 32 * math.ulp(h))
    denominator = 1.02 + .005 * math.tanh(u)
    a.near("law-denominator:" + label, row["denominator"], denominator, atol=2e-15, rtol=2e-14)
    if "cotangent_sum" in row:
        alpha = [(1. - beta * (value - mean) / scale) / (128 * denominator) for value in y]
        a.near("cotangent-mass:" + label, row["cotangent_sum"], 1. / denominator)
        a.near("cotangent-minimum:" + label, row["cotangent_min"], min(alpha))
        a.check("cotangent-nonnegative:" + label, row["cotangent_min"] >= 0.)
        a.check("cotangent-law-digest:" + label, is_sha(row["law_digest"]))
    return dict(mean=mean, variance=variance, rhs=rhs, value=u)

def value_row(a, label, row, beta):
    """Check a scalar row without inventing unavailable private continuations."""
    a.check("scalar-row-atoms:" + label, row["atoms"], 128)
    a.check("scalar-row-beta:" + label, row["beta"], beta)
    a.near("scalar-row-scale:" + label, row["scale"], math.sqrt(1. + row["variance"]))
    a.near("scalar-row-rhs:" + label, row["rhs"], row["mean"] - beta * (row["scale"] - 1.))
    u = row["value"]
    a.near("scalar-row-denominator:" + label, row["denominator"], 1.02 + .005 * math.tanh(u))
    a.check("scalar-row-residual:" + label,
        abs(1.02 * u + .005 * math.log1p(2. * math.sinh(.5 * u) ** 2) - row["rhs"]) <= 2e-12)

def baselines(a, q, results):
    document = a.load(results / "BASELINES.json")
    a.check("baseline-original-document", q["baselines"], document)
    for key, expected in (("training_samples_per_modality", 64), ("fitted_from_split", "train"),
            ("neural_calls", 0), ("dataset_cpu_work_in_host_time", True)):
        a.check("baseline-contract:" + key, document[key], expected)
    expected = [(split, name) for split in ("train", "validation", "test")
                for name in ("mean_image_silence", "mean_image_mean_speech")]
    a.check("baseline-order", [(r["split"], r["name"]) for r in document["rows"]], expected)
    lookup = {}
    for row in document["rows"]:
        name = row["name"] + "." + row["split"]
        y = content(a, "baseline." + name, row["content"])
        law(a, "baseline." + name, row["common_ndu_objective"], y, .1)
        lookup[(row["name"], row["split"])] = row
    upper = document["target_copy_upper_bound"]
    law(a, "target_copy_upper_bound", upper["common_ndu_objective"], [-.25] * 128, .1)
    a.check("target-copy-mse", upper["per_example_mse"], 0.)
    a.check("target-copy-neural", upper["neural_calls"], 0)
    return lookup

def preflight(a, records):
    a.check("preflight-count", len(records), 2)
    for index, row in enumerate(records):
        beta = (0., .1)[index]
        a.check("preflight-beta:" + str(index), row["beta"], beta)
        a.check("preflight-declared-pass:" + str(index), row["passed"], True)
        a.check("preflight-no-model:" + str(index), row["new_model_calls"], 0)
        a.check("preflight-replication:" + str(index), row["atom_replication"], 8)
        a.near("preflight-value:" + str(index), row["value16"], row["value128"])
        a.check("preflight-alpha-length:" + str(index),
            [len(row["alpha16"]), len(row["aggregated_alpha128"])], [16, 16])
        diffs = [abs(x - y) for x, y in zip(row["alpha16"], row["aggregated_alpha128"])]
        a.near("preflight-max-weight-difference:" + str(index),
            row["max_aggregated_weight_difference"], max(diffs))
        for j, (x, y) in enumerate(zip(row["alpha16"], row["aggregated_alpha128"])):
            a.near("preflight-weight:" + str(index) + "." + str(j), x, y)
            a.check("preflight-weight-positive:" + str(index) + "." + str(j), x >= 0 and y >= 0)
        for j, error in enumerate(row["mass_normalization_absolute_errors"]):
            a.check("preflight-mass-gate:" + str(index) + "." + str(j), 0. <= error <= 2e-12)

def trajectory(a, arm, record, events):
    architecture, beta = ARMS[arm]
    a.check("arm-contract:" + arm, (record["architecture"], record["beta"]), (architecture, beta))
    a.check("arm-paired-declaration:" + arm, record["paired_initialization_exact"], True)
    rows = record["updates"]
    a.check("arm-update-count:" + arm, (0 < len(rows) <= 6) if record.get("completed") else (0 <= len(rows) <= 6))
    accepted = 0
    retained = {"CURRENT." + arm + ".pt": pin(record["initial_checkpoint"])}
    last_value = None
    for i, row in enumerate(rows):
        label = arm + ".update." + str(i)
        a.check("update-index:" + label, row["step"], i)
        a.check("update-generation:" + label, is_sha(row["generation"]))
        value_row(a, label + ".old", row["old_value"], beta)
        if last_value is not None:
            a.near("accepted-update-continuity:" + label, row["old_value"]["value"], last_value["value"])
            a.near("accepted-rhs-continuity:" + label, row["old_value"]["rhs"], last_value["rhs"])
        if i == 0:
            a.check("initial-own-reuse:" + arm, record["initial_train_own"], row["old_value"])
            a.check("initial-common-reuse:" + arm, record["initial_train_common"], row["initial_common"])
        groups = row["direction_groups"]
        expected_groups = {kind + "." + group for kind in KINDS
            for group in ("input_encoder", "recurrent_body", "output_decoder") +
            (("context_head",) if architecture == "context" else ())}
        a.check("direction-groups:" + label, sorted(groups), sorted(expected_groups))
        slopes = []
        for group, data in groups.items():
            n, p = data["gradient_f_l2"], data["parameter_l2"]
            scale = max(1., p)
            a.check("direction-norm-positive:" + label + "." + group, n >= 0 and p >= 0)
            a.near("direction-scale:" + label + "." + group, data["scale"], scale)
            a.near("direction-length:" + label + "." + group, data["direction_l2"], n * scale / max(n, 1e-8))
            slopes.append(scale * n * n / max(n, 1e-8))
        a.near("direction-slope:" + label, row["slope"], math.fsum(slopes))
        trials = row["trials"]
        a.check("trial-count:" + label, 0 <= len(trials) <= 6)
        for j, trial in enumerate(trials):
            a.check("trial-index:" + label + "." + str(j), trial["trial"], j)
            eta = 2. ** (-6 - j)
            a.check("trial-fixed-step:" + label + "." + str(j), trial["eta"], eta)
            value_row(a, label + ".trial." + str(j), trial["actual_trial_value"], beta)
            gain = trial["actual_trial_value"]["rhs"] - row["old_value"]["rhs"]
            required = 1e-4 * eta * row["slope"] + 8e-12
            a.check("trial-F-gain:" + label + "." + str(j), trial["observed_F_gain"], gain)
            a.check("trial-Armijo-threshold:" + label + "." + str(j), trial["required_F_gain"], required)
            a.check("trial-decision:" + label + "." + str(j), trial["accepted"], gain >= required)
            a.check("trial-U-gain:" + label + "." + str(j), trial["observed_U_gain"],
                trial["actual_trial_value"]["value"] - row["old_value"]["value"])
            if trial["accepted"]:
                a.check("first-accepted-trial-last:" + label + "." + str(j), j, len(trials) - 1)
                a.check("accepted-U-gain-positive:" + label, trial["observed_U_gain"] > 0)
        expected_accept = bool(trials) and trials[-1]["accepted"]
        a.check("update-accepted:" + label, row["accepted"], expected_accept)
        expected_status = ("NO_ASCENT_DIRECTION" if row["slope"] <= 0.
            else "ACCEPTED" if expected_accept else "LINE_SEARCH_EXHAUSTED")
        a.check("update-status:" + label, row["status"], expected_status)
        if expected_accept:
            accepted += 1
            a.check("accepted-final-generation:" + label, row["final_generation"], trials[-1]["generation"])
            retained["CURRENT." + arm + ".pt"] = pin(row["accepted_checkpoint"])
            last_value = trials[-1]["actual_trial_value"]
        else:
            a.check("stopping-at-first-no-update:" + label, i, len(rows) - 1)
            a.check("rejected-generation-restored:" + label, row["final_generation"], row["generation"])
            if row["slope"] > 0.:
                a.check("exhausted-all-six:" + label, len(trials), 6)
            last_value = row["old_value"]
        if "final_value" in row:
            a.check("update-final-value:" + label, row["final_value"], last_value)
        retained["GRADIENT_POINT." + arm + ".pt"] = pin(row["gradient_point"])
        retained["GRADIENT." + arm + ".pt"] = pin(row["gradient"])
        matches = [r["payload"] for r in events if r["phase"] in
            ("optimizer.update_complete", "optimizer.no_ascent_direction") and r["payload"].get("step") == i
            and r["payload"].get("generation") == row["generation"]]
        a.check("update-durable-event:" + label, matches, [row])
    a.check("arm-accepted-count:" + arm, record["accepted_updates"], accepted)
    if record.get("completed"):
        a.check("final-train-reused-value:" + arm, record["final_train"]["own_objective"], last_value)
        a.check("final-train-reuse-no-forward:" + arm,
            record["final_train"]["new_forward_for_this_summary"], False)
        a.check("final-train-generation-check:" + arm,
            record["final_train"]["reused_last_actual_same_value_generation"], True)
    return retained

def records(a, q, results, events):
    a.check("result-schema", q["schema"], "hepta.global-ndu-training-round.v1")
    for key, expected in (("native_calls", 0), ("whole_network_global_optimum_claim", False),
            ("simultaneous_multimodal_semantic_claim", False), ("heldout_kind", "development_heldout"),
            ("quality_is_separate_from_functional_update", True), ("no_automatic_scientific_retry", True)):
        a.check("result-scope:" + key, q[key], expected)
    preflight(a, q.get("scalar_replication_preflight", []))
    baseline = baselines(a, q, results) if "baselines" in q else {}
    arms = q["arms"]
    a.check("fixed-arm-order", [r["arm"] for r in arms], list(ARMS)[:len(arms)])
    paired, paired_evaluations, kept, quality = {}, {}, {}, []
    for record in arms:
        arm = record["arm"]
        a.check("arm-original-document:" + arm, a.load(results / ("ARM." + arm + ".json")), record)
        if "initial_parameter_identities" not in record:
            a.notes.append(dict(arm=arm, incomplete_before_parameter_identity=True)); continue
        architecture, beta = ARMS[arm]
        initial = record["initial_parameter_identities"]
        if architecture in paired:
            a.check("paired-identical-initialization:" + architecture, initial, paired[architecture])
        else:
            paired[architecture] = initial
        if "updates" in record:
            references = trajectory(a, arm, record, events)
            if record.get("completed"):
                kept.update(references)
            else:
                a.notes.append(dict(arm=arm, final_private_versions_may_include_unrecorded_failed_work=True))
        if record.get("completed"):
            final = record["final_parameter_identities"]
            a.check("parameter-registry-preserved:" + arm, sorted(final), sorted(initial))
            movement = record["parameter_movements"]
            inactive = movement["inactive_squared_l2_by_tensor"]
            a.check("inactive-tensor-count:" + arm, len(inactive), 8)
            a.check("inactive-unchanged-declaration:" + arm, movement["inactive_unchanged"], True)
            for name, value in inactive.items():
                a.check("inactive-zero-movement:" + arm + "." + name, value, 0.)
                a.check("inactive-value-identity:" + arm + "." + name, final[name], initial[name])
            a.check("active-movement-nonnegative:" + arm,
                all(v >= 0 for v in movement["active_squared_l2_by_group"].values()))
            if record["accepted_updates"]:
                a.check("real-parameter-movement:" + arm,
                    any(v > 0 for v in movement["active_squared_l2_by_group"].values()))
            y = content(a, arm + ".final_train", record["final_train"]["content"])
            law(a, arm + ".final_train.own", record["final_train"]["own_objective"], y, beta)
            law(a, arm + ".final_train.common", record["final_train"]["common_ndu_objective"], y, .1)
        else:
            a.notes.append(dict(arm=arm, retained_failed_record=True,
                failed_partial_updates_not_inferred_zero=True, status=record["status"]))
        for phase in ("initial", "final"):
            for split, ev in record.get(phase, {}).items():
                a.check("eval-original-document:" + ev["label"],
                    a.load(results / ("EVALUATION." + ev["label"] + ".json")), ev)
                a.check("eval-no-selection:" + ev["label"], ev["used_for_step_selection"], False)
                if phase == "initial":
                    paired_key = architecture + "." + split
                    observed = dict(content=ev["content"], common=ev["common_ndu_objective"])
                    if paired_key in paired_evaluations:
                        a.check("paired-initial-evaluation:" + paired_key, observed, paired_evaluations[paired_key])
                    else:
                        paired_evaluations[paired_key] = observed
                y = content(a, ev["label"], ev["content"])
                law(a, ev["label"] + ".own", ev["own_objective"], y, beta)
                law(a, ev["label"] + ".common", ev["common_ndu_objective"], y, .1)
                for item in ev.get("private_predictions", {}).values():
                    kept[item["file"]] = pin(item)
                if phase == "final":
                    start = record["initial"][split]
                    gain = ev["common_ndu_objective"]["value"] - start["common_ndu_objective"]["value"]
                    a.check("reported-heldout-gain:" + arm + "." + split, record["common_ndu_change"][split], gain)
                    quality.append(dict(arm=arm, split=split, common_U=ev["common_ndu_objective"]["value"],
                        common_U_change=gain, image_mse=ev["content"]["image"]["mean_mse"],
                        speech_mse=ev["content"]["speech"]["mean_mse"],
                        baseline_differences={name:dict(
                            common_U=ev["common_ndu_objective"]["value"] - baseline[(name, split)]["common_ndu_objective"]["value"],
                            image_mse=ev["content"]["image"]["mean_mse"] - baseline[(name, split)]["content"]["image"]["mean_mse"],
                            speech_mse=ev["content"]["speech"]["mean_mse"] - baseline[(name, split)]["content"]["speech"]["mean_mse"])
                            for name in ("mean_image_silence", "mean_image_mean_speech")}))
    accepted = sum(r["accepted_updates"] for r in arms)
    a.check("recorded-accepted-update-count", q["recorded_accepted_updates"], accepted)
    a.check("reported-obtained-update-gate", q.get("all_arms_obtained_update", False),
        len(arms) == 4 and all(r["accepted_updates"] > 0 for r in arms))
    if q["execution_complete"]:
        a.check("complete-four-arms", len(arms) == 4 and all(r["completed"] for r in arms))
        a.check("complete-source-input-rng-gates", all(q[k] for k in
            ("sources_unchanged", "inputs_unchanged", "rng_unchanged", "active_deadline_satisfied")))
        a.check("reported-actual-work-sum", q["actual_work"],
            {key:sum(r["actual_work"][key] for r in arms) for key in CAPS})
    expected_pass = q["execution_complete"] and q.get("all_arms_obtained_update", False) and not q["evidence"]["retention_errors"]
    a.check("functional-pass-definition", q["passed"], bool(expected_pass))
    comparisons = []
    lookup = {(row["arm"], row["split"]):row for row in quality}
    pairs = [("original_ndu", "original_mean"), ("context_ndu", "context_mean"),
             ("context_mean", "original_mean"), ("context_ndu", "original_ndu")]
    for left, right in pairs:
        for split in SPLITS:
            if (left, split) in lookup and (right, split) in lookup:
                x, y = lookup[(left, split)], lookup[(right, split)]
                comparisons.append(dict(left=left, right=right, split=split,
                    common_U_difference=x["common_U"] - y["common_U"],
                    image_mse_difference=x["image_mse"] - y["image_mse"],
                    speech_mse_difference=x["speech_mse"] - y["speech_mse"],
                    equal_update_cap_is_not_equal_actual_compute=True))
    a.summary["all_predeclared_between_arm_comparisons"] = comparisons
    a.summary.update(scientific_functional_pass=q["passed"], execution_complete=q["execution_complete"],
        quality_improvement_not_a_gate=True, heldout_comparisons=quality, accepted_updates=accepted,
        retained_current_and_gradient_refs=kept,
        gradient_point_is_last_attempt_preproposal_not_necessarily_final_weights=True,
        superseded_CURRENT_and_GRADIENT_versions_are_identity_history_not_retained_snapshots=True)
    return kept
