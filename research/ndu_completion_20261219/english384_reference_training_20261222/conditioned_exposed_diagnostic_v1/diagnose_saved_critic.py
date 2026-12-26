"""One fixed, exposure-aware diagnostic over saved calibration and test packets.

No encoder, tokenizer, fit, new teacher or policy selection. Original rollout and
comparison functions perform the fixed Q24/Q32 actor and the same f=0 utility.
Original paid fees remain in each trace; physical saved-data work is counted apart.
"""
from english_pair_math import (ACTIONS, Q24, Q32, canonical, invariant, legal,
                               need, pin, r, sub)
from english_pair_reference import rollout, compare
from diagnostic_fit_admission import (FIT_NAMES, admit_artifacts, admit_manifest, decode)

INITIAL_RECORDS = (
    "CALIBRATION_ACQUISITION.json", "CAL_OUTPUTS.json", "TEST_OUTPUTS.json", "CAL_TASK_SCORES.json",
    "PREFERENCE_Q32.json", "TASK_HEAD_left.json", "TASK_HEAD_right.json", "TRAINED_BUNDLE.json",
    "DATA_MANIFEST.json", "CRITIC_Q24.json", "TRAIN_CRITIC.json")
LATE_RECORDS = ("CAL_COMPARISON.json", "TEST_COMPARISON.json",
                "calibration.outcomes.jsonl", "test.outcomes.jsonl")
OWNER_NAMES = ("calibration.owner_inputs.jsonl", "test.owner_inputs.jsonl")
PACKETS = tuple("ENCODE_" + str(i).zfill(4) + "_PACKET.json" for i in range(256, 640))
NAMES = INITIAL_RECORDS + LATE_RECORDS + OWNER_NAMES + PACKETS


def forbidden_encode(*args, **kwargs):
    raise RuntimeError("diagnostic encoder boundary must never be called")


def stripped_baseline(value):
    """Only physical/cache representation changes; every semantic field stays."""
    out = decode(canonical(value))
    out.pop("mode")
    for event in out["events"]:
        if event["kind"] == "encode":
            event["physical"] = False
    return out


def check_head(typed, identity, side):
    need(type(typed) is dict and set(typed) == {"schema", "cell_id", *identity,
         "modality", "attention", "query_q24", "key_q24", "value_q24", "local_q24", "bias_q24"}
         and typed["schema"] == "hepta.sequence-reader.head.v1"
         and typed["cell_id"] == "english-" + side + "-task"
         and all(typed[k] == value for k, value in identity.items())
         and typed["modality"] == "text" and typed["attention"] == "causal"
         and typed["query_q24"] == typed["key_q24"] == [0] * 384
         and typed["value_q24"] == typed["local_q24"]
         and len(typed["value_q24"]) == 384
         and all(type(x) is int and abs(x) <= Q24 for x in typed["value_q24"])
         and sum(map(abs, typed["value_q24"])) <= 3 * Q24
         and type(typed["bias_q24"]) is int and abs(typed["bias_q24"]) <= Q24 // 8,
         "unchanged full384 typed task head:" + side)


def check_old_runs(rows, old, split):
    need(old["complete"] is True and old["labels_opened"] is False
         and set(old["runs"]) == {"baseline", "learned", "P0"}, "original full unlabeled output table")
    for policy in ("baseline", "learned", "P0"):
        events = old["runs"][policy]
        need(len(events) == 32, "original fixed32 rows, no dropping")
        for row, event in zip(rows, events):
            need(event["episode_id"] == row["episode_id"] and event["split"] == split
                 and event["policy"] == policy and event["complete"] is True
                 and event["original_native_Emit_executed"] is False,
                 "original complete matched policy row")
            invariant(event["budget"])
            need(all(v == 0 for v in event["budget"]["held"].values()), "original no held terminal work")
            if policy == "baseline":
                need(event["history"] == [0, 1] and event["decisions"] == 0
                     and event["P_q32"] == [0, 0] and event["paid_mask"] == [1, 1]
                     and event["abstained"] is False and len(event["events"]) == 6
                     and event["budget"]["used"] == {"encoder": 4, "task_reader": 2,
                         "critic_reader": 0, "control": 0, "preference": 0},
                     "same cheap original fixed-LR baseline")
            else:
                critics = [x for x in event["events"] if x["kind"] == "critic"]
                need(event["history"] == [] and event["decisions"] == 1
                     and event["P_q32"] == [0, 0] and event["paid_mask"] == [0, 0]
                     and event["outputs"] == [None, None] and event["abstained"] is True
                     and len(event["events"]) == 3 and len(critics) == 1
                     and critics[0]["returned"] is True and critics[0]["q32_scores"] == [4 * Q32] * 4
                     and critics[0]["ties"] == [0, 1, 2, 3] and critics[0]["selected"] == "Abstain"
                     and critics[0]["disposition"] == "reference_tie_abstain",
                     "retain the actual old all-upper-bound root abstention, not predicted new behavior")


def packet_cache(rows, records, packets, receipts, state):
    cache = {split: {row["episode_id"]: [[None, None], [None, None]] for row in items}
             for split, items in rows.items()}
    evidence = records["CALIBRATION_ACQUISITION.json"]
    need(evidence["complete"] is True and evidence["rows"] == 32 and evidence["forwards"] == 128
         and evidence["source_labels_opened"] is False and len(evidence["packets"]) == 128,
         "original complete saved calibration acquisition")
    def bind(name, row, side, level, split, duplicate=False):
        value = packets[name]
        feature = value["feature_q24"]
        text = row["sides"][side]["full" if level else "prefix"]
        need(value["schema"] == "hepta.minilm-text.packet.v1"
             and value["raw_input_sha256"] == pin(text.encode("utf-8"))["sha256"]
             and type(feature) is list and len(feature) == 384
             and all(type(x) is int and abs(x) <= Q24 for x in feature)
             and type(value["embedding_f64_be"]) is list and len(value["embedding_f64_be"]) == 384
             and all(type(x) is str and len(x) == 16
                     and set(x) <= set("0123456789abcdef") for x in value["embedding_f64_be"])
             and value["work"] == {"native_batch": 1, "tokenizer_attempts": 1, "tokenizer_returns": 1,
                 "forward_attempts": 1, "forward_returns": 1, "pooled_returns": 1, "quantized_words": 384},
             "whole saved single-forward384 packet, not a new forward:" + name)
        slot = cache[split][row["episode_id"]][side]
        if duplicate:
            prior = slot[level]
            need(prior is not None and feature == prior["feature_q24"]
                 and value["embedding_f64_be"] == packets[prior["packet_pin"]["name"]]["embedding_f64_be"],
                 "actual saved test duplicate word equality")
            state["saved_duplicate_word_pairs"] += 384
        else:
            need(slot[level] is None, "unique saved feature slot")
            slot[level] = {"feature_q24": feature, "packet_pin": receipts(name)}
        state["saved_packet_validations"] += 1
    for i, item in enumerate(evidence["packets"]):
        row, side, level = rows["calibration"][i // 4], (i % 4) // 2, i % 2
        name = PACKETS[i]
        need(item == {"episode_id": row["episode_id"], "side": side, "level": level,
                      "packet_pin": receipts(name)}, "original calibration side/level order")
        bind(name, row, side, level, "calibration")
    original = records["TEST_OUTPUTS.json"]["runs"]
    for i, row in enumerate(rows["test"]):
        events = [x for x in original["baseline"][i]["events"] if x["kind"] == "encode"]
        need(len(events) == 4, "all four original baseline test packets")
        for j, (side, level) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1))):
            name = "ENCODE_" + str(384 + 4 * i + j).zfill(4) + "_PACKET.json"
            need(events[j] == {"kind": "encode", "side": side, "level": level,
                 "physical": True, "returned": True, "packet_pin": receipts(name)},
                 "exact original live test packet identity")
            bind(name, row, side, level, "test")
        for policy, first in (("learned", 512), ("P0", 576)):
            events = [x for x in original[policy][i]["events"] if x["kind"] == "encode"]
            need(len(events) == 2, "old root-abstain test prefix has two packets")
            for side in (0, 1):
                name = "ENCODE_" + str(first + 2 * i + side).zfill(4) + "_PACKET.json"
                need(events[side] == {"kind": "encode", "side": side, "level": 0,
                     "physical": True, "returned": True, "packet_pin": receipts(name)},
                     "exact old negative test duplicate")
                bind(name, row, side, 0, "test", duplicate=True)
    need(state["saved_packet_validations"] == 384 and state["saved_duplicate_word_pairs"] == 49152
         and all(all(all(x is not None for x in side) for side in pair)
                 for table in cache.values() for pair in table.values()), "complete fixed saved cache")
    return cache


def selector_table(runs):
    table = []
    for split in ("calibration", "test"):
        for policy in ("learned", "P0"):
            for episode in runs[split][policy]:
                for event in episode["events"]:
                    if event["kind"] != "critic":
                        continue
                    need(event["returned"] is True, "completed diagnostic critic observation")
                    scores, allowed = event["q32_scores"], event["legal"]
                    need(len(scores) == len(allowed) == 4
                         and all(type(x) is int and abs(x) <= 4 * Q32 for x in scores)
                         and allowed == legal(tuple(event["history"])), "original clipped score/legal domain")
                    maximum = max(x for x, ok in zip(scores, allowed) if ok)
                    ties = [i for i, ok in enumerate(allowed) if ok and scores[i] == maximum]
                    selected = ties[0] if len(ties) == 1 else 3
                    need(event["ties"] == ties and event["selected"] == ACTIONS[selected],
                         "original unique-max or explicit tie-abstain rule")
                    table.append({"split": split, "policy": policy, "episode_id": episode["episode_id"],
                        "history": event["history"], "q32_scores": scores, "legal": allowed,
                        "selected": ACTIONS[selected], "ties": ties,
                        "selected_gap_utility": r(maximum - scores[selected], Q32),
                        "scores_at_upper_bound": sum(x == 4 * Q32 for x in scores),
                        "scores_at_lower_bound": sum(x == -4 * Q32 for x in scores),
                        "teacher_error_bound": None, "calibration_or_test_regret_bound": None})
    return table


def run_saved_diagnostic(original_pins, fitted_actual, expected_fit_freeze, read_original,
                         read_fitted, persist, tick, state, *, final_tick, current_admission):
    need(type(state) is dict and not state, "fresh caller-owned diagnostic state")
    state.update(schema="hepta.english384.saved-critic-diagnostic.v1", complete=False,
        first_error=None, cleanup_errors=[], source_reads_before={}, source_reads_after={},
        fit_reads_before={}, fit_reads_after={}, reference_work={}, episodes=[], phases={},
        actual_encoder_forwards=0, constructors=0, tokenizer_calls=0,
        task_fits=0, preference_fits=0, critic_fits=0, teacher_rebuilds=0,
        calibration_source_rows=32, test_source_rows=32,
        calibration_trajectory_returns=0, test_trajectory_returns=0, labels_opened=[], output_commits={},
        saved_packet_validations=0, saved_duplicate_word_pairs=0,
        baseline_replay_checks=[], per_episode_physical_work=[],
        prior_calibration_and_test_exposed=True, new_IID_evidence=False,
        original_native_or_Cell_executed=False, production_adopted=False)
    primary, fit_pins = None, {"OUTPUT_MANIFEST.json": fitted_actual["manifest_pin"]}
    def receipt(name):
        return dict(original_pins[name], name=name)
    def save(name, value):
        raw = value if type(value) is bytes else canonical(value) + b"\n"
        out = persist(name, value, cap=2 << 20)
        need(out == dict(pin(raw), name=name), "full exact diagnostic output receipt:" + name)
        return out
    def read(name, after=False):
        (final_tick if after else tick)()
        need(name in original_pins, "fixed old diagnostic read")
        raw = read_original(name, after=after)
        need(type(raw) is bytes and pin(raw) == original_pins[name], "whole original diagnostic input:" + name)
        state["source_reads_after" if after else "source_reads_before"][name] = pin(raw)
        return raw
    def fitted(name, after=False):
        (final_tick if after else tick)()
        need(name in fit_pins, "declared actual fit artifact")
        raw = read_fitted(name, expected=fit_pins[name], after=after)
        need(type(raw) is bytes and pin(raw) == fit_pins[name], "whole accepted new fit artifact:" + name)
        state["fit_reads_after" if after else "fit_reads_before"][name] = pin(raw)
        return raw
    try:
        need(set(original_pins) == set(NAMES) and len(original_pins) == 401
             and sum(x["bytes"] for x in original_pins.values()) == 5072520,
             "all401 exact old inputs, no fit packet or teacher")
        state["current_admission"] = dict(current_admission)
        state["phases"]["inputs"] = "running"
        records = {name: decode(read(name)) for name in INITIAL_RECORDS}
        rows = {split: [decode(line) for line in read(split + ".owner_inputs.jsonl").splitlines()]
                for split in ("calibration", "test")}
        for split, prefix in (("calibration", "cal"), ("test", "test")):
            ids = [prefix + "-" + str(family).zfill(2) + "/" + str(case).zfill(2)
                   for family in range(4) for case in range(8)]
            need(len(rows[split]) == 32 and [x["episode_id"] for x in rows[split]] == ids
                 and all(x["split"] == split for x in rows[split])
                 and records["DATA_MANIFEST.json"]["files"][split + ".owner_inputs.jsonl"] ==
                     original_pins[split + ".owner_inputs.jsonl"], "fixed original owner rows and order")
            check_old_runs(rows[split], records["CAL_OUTPUTS.json" if split == "calibration" else "TEST_OUTPUTS.json"], split)
        bundle = records["TRAINED_BUNDLE.json"]
        need(bundle["schema"] == "hepta.english-pair.reference-learned-bundle.v1"
             and bundle["immutable_during_calibration_and_test"] is True
             and all(bundle["artifacts"][name] == receipt(name) for name in
                     ("TASK_HEAD_left.json", "TASK_HEAD_right.json", "PREFERENCE_Q32.json",
                      "CRITIC_Q24.json", "TRAIN_CRITIC.json"))
             and bundle["provenance"]["dataset_manifest_sha256"] == original_pins["DATA_MANIFEST.json"]["sha256"],
             "same original task/P and preserved negative critic bundle")
        for side in ("left", "right"):
            check_head(records["TASK_HEAD_" + side + ".json"], bundle["identity"], side)
        left, right = records["TASK_HEAD_left.json"], records["TASK_HEAD_right.json"]
        need(left["value_q24"] == right["value_q24"] and left["bias_q24"] == right["bias_q24"],
             "same original shared two-output task classifier")
        task_model = (left["value_q24"], left["bias_q24"])
        pref_model = records["PREFERENCE_Q32.json"]
        need(len(pref_model["weights_q32"]) == len(pref_model["bias_q32"]) == 2
             and all(len(row) == 32 and all(type(x) is int for x in row) for row in pref_model["weights_q32"])
             and all(type(x) is int for x in pref_model["bias_q32"]), "original frozen P weights, no P training")
        need(records["TRAIN_CRITIC.json"]["complete"] is True
             and records["TRAIN_CRITIC.json"]["completed_updates"] == 200, "old negative200 fit remains original")
        packets = {name: decode(read(name)) for name in PACKETS}
        cache = packet_cache(rows, records, packets, receipt, state)
        manifest = decode(fitted("OUTPUT_MANIFEST.json"))
        fit_pins = admit_manifest(manifest, fitted_actual)
        new = {name: decode(fitted(name)) for name in FIT_NAMES if name != "OUTPUT_MANIFEST.json"}
        critic = admit_artifacts(new, fit_pins, fitted_actual, expected_fit_freeze, records, state)
        state["phases"]["inputs"] = "completed"
        save("INPUT_ADMISSION.json", {"complete": True, "current_admission": current_admission,
            "old_inputs": original_pins, "actual_fit_inputs": fit_pins,
            "old_negative_rows": 128, "cache_validations": state["saved_packet_validations"],
            "duplicate_word_pairs": state["saved_duplicate_word_pairs"], "coefficients_checked": 3204,
            "typed_heads_checked": 8, "labels_parsed_here": False,
            "old_P_states_for_calibration_test_exist": False,
            "old_TEST_complete_task_score_table_exists": False})
        runs = {}
        state["phases"]["rollout"] = "running"
        for split in ("calibration", "test"):
            runs[split] = {}
            old = records["CAL_OUTPUTS.json" if split == "calibration" else "TEST_OUTPUTS.json"]["runs"]
            for policy in ("baseline", "learned", "P0"):
                runs[split][policy] = []
                for index, row in enumerate(rows[split]):
                    tick()
                    before = dict(state["reference_work"])
                    trace = None
                    try:
                        trace = rollout(row, index, split, policy, task_model, pref_model, critic,
                            forbidden_encode, cache[split], None, None, state, tick)
                        runs[split][policy].append(trace)
                    finally:
                        state["per_episode_physical_work"].append({"split": split, "policy": policy,
                            "episode_id": row["episode_id"], "complete": trace is not None,
                            "delta": {k: value - before.get(k, 0)
                                      for k, value in state["reference_work"].items()}})
                    if policy == "baseline":
                        need(stripped_baseline(trace) == stripped_baseline(old[policy][index]),
                             "exact unchanged baseline semantics despite saved rather than physical encoder")
                        state["baseline_replay_checks"].append({"split": split, "episode_id": row["episode_id"],
                            "equal_except_mode_and_encode_physical": True,
                            "actual_Python_task_readouts": 2, "new_trial_claim": False})
                    if split == "calibration":
                        for event in trace["events"]:
                            if event["kind"] == "paid-reference-Emit":
                                side = event["side"]
                                need(event["score_q24"] == records["CAL_TASK_SCORES.json"][row["episode_id"]]
                                     [side][int(side in trace["history"])],
                                     "recomputed task readout matches saved calibration score at actual visible level")
                    state["calibration_trajectory_returns" if split == "calibration" else "test_trajectory_returns"] += 1
            name = "CAL_NEW_OUTPUTS.json" if split == "calibration" else "TEST_NEW_OUTPUTS.json"
            state["output_commits"][split] = save(name, {"complete": True, "runs": runs[split],
                "labels_opened": False, "mode": "saved exposed diagnostic; original nested mode text is retained",
                "actual_encoder_forwards": 0, "physical_P_and_task_and_critic_recomputed": True})
        need(len(state["episodes"]) == 192 and all(x["complete"] for x in state["episodes"])
             and len(state["baseline_replay_checks"]) == 64, "all192 fixed diagnostic trajectories before outcomes")
        state["phases"]["rollout"] = "completed"
        save("BASELINE_REPLAY_CHECKS.json", state["baseline_replay_checks"])
        commit = save("NEW_OUTPUT_COMMIT.json", {"complete": True, "outputs": dict(state["output_commits"]),
            "rows_per_split_policy": 32, "all192_complete": True,
            "labels_parsed_in_this_diagnostic": False, "historical_exposure": True})
        state["phases"]["comparison"] = "running"
        results = {}
        for split, old_name, comparison_name in (
                ("calibration", "CAL_OUTPUTS.json", "CAL_COMPARISON.json"),
                ("test", "TEST_OUTPUTS.json", "TEST_COMPARISON.json")):
            outcome_name = split + ".outcomes.jsonl"
            label_rows = [decode(line) for line in read(outcome_name).splitlines()]
            need(records["DATA_MANIFEST.json"]["files"][outcome_name] == original_pins[outcome_name]
                 and len(label_rows) == 32
                 and [x["episode_id"] for x in label_rows] == [x["episode_id"] for x in rows[split]],
                 "exact already-exposed outcome table after all output commits")
            labels = {x["episode_id"]: x["terminal"] for x in label_rows}
            need(len(labels) == 32 and all(type(y) is list and len(y) == 2
                 and all(type(v) is int and v in (0, 1) for v in y) for y in labels.values()),
                 "same two binary outcomes")
            state["labels_opened"].append({"split": split, "after_all_output_commit": commit,
                "pin": original_pins[outcome_name], "already_exposed_before_this_diagnostic": True})
            old_comparison = decode(read(comparison_name))
            reproduced = compare(rows[split], records[old_name]["runs"], labels)
            need(canonical(reproduced) == canonical(old_comparison), "same original f0 utility and common root law")
            actual = compare(rows[split], runs[split], labels)
            changes = {}
            for policy in ("baseline", "learned", "P0"):
                before, after = old_comparison["policies"][policy], actual["policies"][policy]
                changes[policy] = {"error_count_change": [after["error_counts"][i] - before["error_counts"][i]
                                                         for i in (0, 1)],
                    "same_row_mean_utility_change": sub(after["mean_utility"], before["mean_utility"]),
                    "old_all_abstain_negative": policy != "baseline"}
            need(changes["baseline"]["error_count_change"] == [0, 0]
                 and changes["baseline"]["same_row_mean_utility_change"][0] == 0,
                 "unchanged old cheap baseline comparison")
            results[split] = {"schema": "hepta.english384.exposed-f0-comparison.v1", "split": split,
                "new": actual, "old": old_comparison, "change_from_old": changes,
                "historical_exposure": True, "new_IID_evidence": False, "adoption": False,
                "fixed_old_clip_and_tie": True, "new_fit_selected_or_tuned_using_this_table": False,
                "true_P_statement": "learned uses original P dynamics; P0 preserves original explicit reset-to-zero f0 ablation",
                "nonzero_recursive_NDU_qualification": False}
            save("CAL_DIAGNOSTIC.json" if split == "calibration" else "TEST_DIAGNOSTIC.json", results[split])
        selectors = selector_table(runs)
        work = state["reference_work"]
        critic_calls = len(selectors)
        paid = sum(sum(e["kind"] == "paid-reference-Emit" and e["readout_returned"]
                       for e in row["events"]) for row in state["episodes"])
        preferences = sum(sum(e["kind"] == "preference" and e["returned"]
                              for e in row["events"]) for row in state["episodes"])
        cache_serves = sum(sum(e["kind"] == "encode" and e["returned"]
                               for e in row["events"]) for row in state["episodes"])
        need(128 <= critic_calls <= 384 and 128 <= paid <= 384 and 0 <= preferences <= 256
             and 512 <= cache_serves <= 768
             and work.get("head_attempts", 0) == work.get("head_returns", 0) == 8 * critic_calls + paid
             and work.get("projection_multiplies", 0) == 1536 * (8 * critic_calls + paid)
             and work.get("control_multiplies", 0) == 128 * critic_calls
             and work.get("control_returns", 0) == 4 * critic_calls
             and work.get("preference_attempts", 0) == work.get("preference_returns", 0) == preferences
             and work.get("preference_multiplies", 0) == 64 * preferences, "actual saved diagnostic work and nominal trace linkage")
        cost = {"actual_reference_work": dict(work), "per_episode": state["per_episode_physical_work"],
            "cached_packet_serves": cache_serves, "actual_encoder_forwards": 0, "new_fits": 0,
            "task_reader_returns": paid, "critic_decisions": critic_calls, "P_step_returns": preferences,
            "nominal_fee_policy": "original rollout charges encoder/critic/P/paid-Emit fees unchanged despite cached physical inputs",
            "Python_integer_reference_not_Rust_Cell": True,
            "physical_energy": None, "billing": None, "selectors": selectors,
            "at_clip_bound_is_not_by_itself_a_clipping_event": True,
            "actual_clip_events": work.get("critic_value_clips", 0),
            "calibration_test_approximation_error_certificate": None}
        save("COST_AND_SELECTOR.json", cost)
        save("DIAGNOSTIC_BUNDLE.json", {"schema": "hepta.english384.diagnostic-consumption-bundle.v1",
            "complete": True, "new_conditioned_fit_manifest": fitted_actual["manifest_pin"],
            "new_critic": fit_pins["CRITIC_Q24.json"], "new_trace": fit_pins["TRAIN_CRITIC.json"],
            "all_eight_HEADs": {n: p for n, p in fit_pins.items() if n.endswith("_HEAD.json")},
            "old_trained_bundle": original_pins["TRAINED_BUNDLE.json"],
            "old_task": {n: original_pins[n] for n in ("TASK_HEAD_left.json", "TASK_HEAD_right.json")},
            "old_P": original_pins["PREFERENCE_Q32.json"], "new_outputs": state["output_commits"],
            "new_weights_written_or_exported": False, "production_adopted": False})
        state["phases"]["comparison"] = "completed"
        state["diagnostic_quality"] = {split: {policy: {
            "per_output_non_degradation": results[split]["new"]["policies"][policy]
                ["per_output_non_degradation_on_this_finite_table"],
            "same_f0_mean_nonnegative_difference": results[split]["new"]["policies"][policy]
                ["reference_same_law_nonnegative_mean_difference"]}
            for policy in ("learned", "P0")} for split in ("calibration", "test")}
        state["negative_outcomes_are_successfully_recorded_diagnostics"] = True
    except BaseException as exc:
        primary = exc
        state["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
    finally:
        for collection, before_key in ((read, "source_reads_before"), (fitted, "fit_reads_before")):
            for name in tuple(state[before_key]):
                try:
                    collection(name, after=True)
                except BaseException as exc:
                    state["cleanup_errors"].append({"name": name, "type": type(exc).__name__,
                                                    "message": str(exc)[:2000]})
                    if primary is None:
                        primary = exc
                        state["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
    if primary is not None:
        raise primary
    need(state["source_reads_before"] == state["source_reads_after"]
         and set(state["source_reads_before"]) == set(NAMES)
         and state["fit_reads_before"] == state["fit_reads_after"]
         and set(state["fit_reads_before"]) == set(FIT_NAMES), "whole original/new-fit two-pass equality")
    state["complete"] = True
    return state
