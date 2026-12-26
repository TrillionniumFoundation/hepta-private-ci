"""One nonzero recursive saved-fit successor. All I/O is caller-owned.
One new fixed teacher, one200-update critic, actual quantized fit-table audit.
No encoder/task/P replay, calibration/test or production adoption.
"""
import json
import struct
from fractions import Fraction
from english_pair_math import (ACTIONS, HISTORIES, Q24, Q32, canonical, controls,
                               legal, need, nominal_budget, pin)
from english_pair_reference import critic_fit, key
from english_pair_fit import critic_projections, critic_scores
from english_recursive_saved_bridge import prepare_fit_problem, audited_actor
from english_pair_recursive import OBJECTIVE
from english_critic_conditioned import fit_matrix
from english_critic_certificates import quantization_certificate, teacher_rounding_certificate

FIXED_RECORDS = (
    "FIT_ACQUISITION.json", "FIT_P_STATES.json", "FIT_TEACHER_LEARNED_P.json",
    "FIT_TEACHER_P0.json", "PREFERENCE_Q32.json", "TASK_HEAD_left.json",
    "TASK_HEAD_right.json", "TRAINED_BUNDLE.json", "TRAIN_CRITIC.json", "CRITIC_Q24.json",
    "DATA_MANIFEST.json", "FIT_TASK_SCORES.json")
PACKETS = tuple("ENCODE_" + str(i).zfill(4) + "_PACKET.json" for i in range(256))
NAMES = FIXED_RECORDS + ("fit.owner_inputs.jsonl", "fit.outcomes.jsonl") + PACKETS


def no_duplicates(pairs):
    result = {}
    for k, value in pairs:
        need(k not in result, "duplicate original JSON key")
        result[k] = value
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=no_duplicates,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def run_recursive_fit(np, original_pins, read_original, persist, tick, state, *, final_tick, current_admission):
    """Same fit64 atoms/true-P; a new recursive objective and one new fit."""
    need(type(state) is dict and not state, "fresh fixed saved-refit state")
    state.update(schema="hepta.english384.saved-recursive-critic.v1", complete=False,
        first_error=None, cleanup_errors=[], source_reads_before={}, source_reads_after={},
        fits={}, trained_artifacts={}, actual_encoder_forwards=0,
        task_fits=0, preference_fits=0, critic_fit_attempts=0, critic_fit_returns=0,
        teacher_rebuilds=0, teacher_attempts=0, teacher_returns=0,
        calibration_rows_read=0, test_rows_read=0, fit_outcome_rows_read=0,
        operator_qualification_replayed=False, recursive_qualification_replayed=False,
        actual_task_reader_calls=0, actual_preference_steps=0,
        original_native_or_Cell_executed=False, production_adopted=False,
        phases={"input": "running", "teacher": "not_run", "fit": "not_run",
                "typed_export": "not_run", "readout": "not_run", "audit": "not_run"})
    try:
        need(type(current_admission) is dict and set(current_admission) ==
             {"source_freeze", "runtime_epoch_before", "recursive_objective"},
             "three explicit current execution/objective pins")
        for name, binding in current_admission.items():
            need(type(binding) is dict and set(binding) == {"bytes", "sha256"}
                 and type(binding["bytes"]) is int and 0 < binding["bytes"] <= 2 << 20
                 and type(binding["sha256"]) is str and len(binding["sha256"]) == 64
                 and binding["sha256"] != "0" * 64
                 and all(c in "0123456789abcdef" for c in binding["sha256"]),
                 "admitted current source/runtime pin:" + name)
        state["current_admission"] = dict(current_admission)
        need(type(original_pins) is dict and set(original_pins) == set(NAMES),
             "all270 exact source pins; no undeclared original member")
        for name, binding in original_pins.items():
            need(type(binding) is dict and set(binding) == {"bytes", "sha256"}
                 and type(binding["bytes"]) is int and 0 < binding["bytes"] <= 1 << 20
                 and type(binding["sha256"]) is str and len(binding["sha256"]) == 64
                 and all(c in "0123456789abcdef" for c in binding["sha256"]),
                 "complete full-byte input pin:" + name)
        need(sum(b["bytes"] for b in original_pins.values()) <= 16 << 20,
             "bounded selected original input bytes")
    except BaseException as exc:
        state["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
        raise
    primary = None
    def original_receipt(name):
        return dict(original_pins[name], name=name)
    def save(name, value):
        raw = value if type(value) is bytes else canonical(value) + b"\n"
        receipt = persist(name, value)
        need(receipt == dict(pin(raw), name=name), "exact original-shaped output receipt:" + name)
        return receipt
    def read(name, after=False):
        (final_tick if after else tick)()
        need(name in original_pins, "fixed original read name")
        raw = read_original(name, after=after)
        need(type(raw) is bytes and pin(raw) == original_pins[name],
             "original full-byte identity:" + name)
        state["source_reads_after" if after else "source_reads_before"][name] = pin(raw)
        return raw
    try:
        records = {name: decode(read(name)) for name in FIXED_RECORDS}
        rows = [decode(line) for line in read("fit.owner_inputs.jsonl").splitlines()]
        data_manifest = records["DATA_MANIFEST.json"]
        need(len(rows) == 64 and all(row["split"] == "fit" for row in rows)
             and data_manifest["files"]["fit.owner_inputs.jsonl"] == original_pins["fit.owner_inputs.jsonl"],
             "original fit owner rows only; no label/test rendering")
        acquisition = records["FIT_ACQUISITION.json"]
        need(acquisition["complete"] is True and acquisition["rows"] == 64
             and acquisition["forwards"] == 256 and acquisition["source_labels_opened"] is False
             and len(acquisition["packets"]) == 256, "original fit acquisition facts")
        ids = [row["episode_id"] for row in rows]
        need(len(set(ids)) == 64, "unique original fit IDs")
        cache = {episode: [[None, None], [None, None]] for episode in ids}
        for i, (name, item) in enumerate(zip(PACKETS, acquisition["packets"])):
            raw = read(name)
            data = decode(raw)
            row, side, level = i // 4, (i % 4) // 2, i % 2
            need(item == {"episode_id": ids[row], "side": side, "level": level,
                          "packet_pin": original_receipt(name)}, "exact original fit packet order")
            feature = data["feature_q24"]
            need(data["schema"] == "hepta.minilm-text.packet.v1"
                 and type(feature) is list and len(feature) == 384
                 and all(type(q) is int and abs(q) <= Q24 for q in feature),
                 "full384 saved original Q24 feature")
            cache[ids[row]][side][level] = {"feature_q24": feature,
                                           "packet_pin": original_receipt(name)}
        teacher = records["FIT_TEACHER_LEARNED_P.json"]
        prior_teacher = records["FIT_TEACHER_P0.json"]
        states = records["FIT_P_STATES.json"]
        need(set(teacher) == set(prior_teacher) == set(states) == set(ids),
             "same complete64 source support")
        targets = []
        for episode in ids:
            need(set(teacher[episode]) == set(prior_teacher[episode]) == set(states[episode])
                 == {key(h) for h in HISTORIES}, "all five ordered histories retained")
            for history in HISTORIES:
                expected = legal(history)
                value = teacher[episode][key(history)]
                q = value["q"]
                need(value["history"] == list(history) and len(q) == 4
                     and [x is not None for x in q] == expected
                     and q == prior_teacher[episode][key(history)]["q"],
                     "original f0 legal teacher, not newly constructed labels")
                for x in q:
                    need(x is None or (len(x) == 2 and all(type(n) is int for n in x)
                         and x[1] > 0 and abs(x[0]) <= 4*x[1]), "original utility rational range")
                p = states[episode][key(history)]
                need(type(p) is list and len(p) == 2
                     and all(type(v) is int and abs(v) <= Q32 for v in p),
                     "unchanged saved true P states")
                targets.append(q)
        bundle = records["TRAINED_BUNDLE.json"]
        need(bundle["schema"] == "hepta.english-pair.reference-learned-bundle.v1"
             and bundle["immutable_during_calibration_and_test"] is True
             and bundle["teacher_P0"] == original_receipt("FIT_TEACHER_P0.json")
             and bundle["teacher_learned_P"] == original_receipt("FIT_TEACHER_LEARNED_P.json"),
             "original trained-bundle provenance")
        for name in ("PREFERENCE_Q32.json", "TASK_HEAD_left.json", "TASK_HEAD_right.json",
                     "TRAIN_CRITIC.json", "CRITIC_Q24.json"):
            need(bundle["artifacts"][name] == original_receipt(name), "original artifact join:" + name)
        need(records["TRAIN_CRITIC.json"]["complete"] is True
             and records["TRAIN_CRITIC.json"]["completed_updates"] == 200,
             "old negative fit retained as completed original evidence")
        need(bundle["provenance"]["dataset_manifest_sha256"] == original_pins["DATA_MANIFEST.json"]["sha256"],
             "unchanged original dataset manifest")
        need(current_admission["source_freeze"]["sha256"] != bundle["provenance"]["training_source_sha256"],
             "new fitting source is not the old training-source identity")
        provenance = dict(bundle["provenance"])
        provenance.update(training_source_sha256=current_admission["source_freeze"]["sha256"],
                          numeric_epoch_sha256=current_admission["runtime_epoch_before"]["sha256"],
                          objective_sha256=current_admission["recursive_objective"]["sha256"])
        bindings = {"provenance": provenance, "head_identity": dict(bundle["identity"])}
        state["original_task_heads"] = {name: original_receipt(name) for name in (
                                      "TASK_HEAD_left.json", "TASK_HEAD_right.json")}
        state["original_preference"] = original_receipt("PREFERENCE_Q32.json")
        state["old_negative_fit"] = {name: original_receipt(name) for name in (
                                    "TRAIN_CRITIC.json", "CRITIC_Q24.json")}
        state["trained_artifacts"]["PREFERENCE_Q32.json"] = original_receipt("PREFERENCE_Q32.json")
        state["old_teacher"] = original_receipt("FIT_TEACHER_LEARNED_P.json")
        label_rows = [decode(line) for line in read("fit.outcomes.jsonl").splitlines()]
        need(len(label_rows) == 64 and [x["episode_id"] for x in label_rows] == ids
             and data_manifest["files"]["fit.outcomes.jsonl"] ==
                 original_pins["fit.outcomes.jsonl"], "same64 original offline fit outcomes")
        labels = {x["episode_id"]: x["terminal"] for x in label_rows}
        need(len(labels) == 64 and all(type(y) is list and len(y) == 2
             and all(type(v) is int and v in (0, 1) for v in y) for y in labels.values()),
             "two exact original fit outcomes")
        state["fit_outcome_rows_read"] = 64
        features = {e: [[cache[e][side][level]["feature_q24"] for level in (0, 1)]
                       for side in (0, 1)] for e in ids}
        task_scores = records["FIT_TASK_SCORES.json"]
        need(set(task_scores) == set(ids), "same saved task-score support")
        for field in ("value_q24", "bias_q24"):
            need(records["TASK_HEAD_left.json"][field] ==
                 records["TASK_HEAD_right.json"][field], "original shared task model")
        state["saved_task_scores"] = original_receipt("FIT_TASK_SCORES.json")
        state["fit_outcomes"] = original_receipt("fit.outcomes.jsonl")
        state["true_P_states"] = original_receipt("FIT_P_STATES.json")
        state["phases"].update(input="completed", teacher="running")
        tick()
        state["teacher_attempts"] = 1
        problem = prepare_fit_problem(rows, labels, task_scores, features, states)
        state["teacher_returns"] = 1
        state["problem_prefix"] = problem
        tick()
        need(problem["complete"] is True and problem["first_error"] is None
             and problem["kernel"]["objective"] == OBJECTIVE
             and problem["teacher"]["objective"] == OBJECTIVE,
             "new nonzero teacher and design complete")
        state["teacher_rebuilds"] = 1
        state["teacher_work"] = problem["teacher"]["work"]
        state["prepare_work"] = problem["work"]
        tw = state["teacher_work"]
        need(tw["terminal_atoms"] == 320 and tw["refine_atoms"] == tw["phi_calls"] == 256
             and tw["risk_atoms"] == 1152 and tw["feature_words"] == 98304
             and tw["target_slots"] == 896 and 1 <= tw["groups"] <= 320
             and problem["work"]["feature_words"] == 256000
             and problem["work"]["target_slots"] == 896
             and problem["work"]["risk_atoms"] == 640, "one complete recursive teacher work")
        state["recursive_teacher"] = save("RECURSIVE_TEACHER.json", problem["teacher"])
        state["recursive_problem"] = save("RECURSIVE_FIT_PROBLEM.json", problem)
        unscaled, raw_targets = {}, []
        target_join = {"unscaled_slots": 0, "exact_div64_comparisons": 0,
                       "integer_string_parses": 0, "complete": False}
        state["target_unit_join"] = target_join
        for row_index, e in enumerate(ids):
            unscaled[e] = {}
            for h_index, history in enumerate(HISTORIES):
                i = row_index * len(HISTORIES) + h_index
                join = problem["joins"][i]
                need(join["episode_id"] == e and join["history"] == list(history),
                     "same ordered fit design")
                q = problem["teacher"]["teacher"][e][key(history)]["q"]
                converted = [None if v is None else (int(v[0]), int(v[1])) for v in q]
                target_join["integer_string_parses"] += 2 * sum(v is not None for v in q)
                need([v is not None for v in converted] == problem["legal_rows"][i]
                     == legal(history), "unchanged legal target menu")
                for a, v in enumerate(converted):
                    public_scaled = problem["target_rows"][i][a]
                    if v is None:
                        need(public_scaled is None, "unavailable is not a training label")
                    else:
                        target_join["unscaled_slots"] += 1
                        target_join["integer_string_parses"] += 2
                        target_join["exact_div64_comparisons"] += 1
                        need(Fraction(*v) / 64 == Fraction(int(public_scaled[0]),
                                                         int(public_scaled[1])),
                             "Qstar divided by64 exactly once")
                unscaled[e][key(history)] = {"q": converted}
                raw_targets.append(converted)
        need((target_join["unscaled_slots"], target_join["exact_div64_comparisons"],
              target_join["integer_string_parses"]) == (896, 896, 3584),
             "complete unscaled-to-scaled unit join")
        target_join["complete"] = True
        state["teacher_learned_P_pin"] = save("RECURSIVE_TARGETS.json", unscaled)
        state["problem_prefix"] = {"complete": True,
            "teacher": state["recursive_teacher"], "problem": state["recursive_problem"],
            "targets": state["teacher_learned_P_pin"]}
        state["phases"]["teacher"] = "completed"
        state["target_rounding"] = teacher_rounding_certificate(raw_targets)
        design = {"complete": False, "feature_words": 0, "target_slots": 0,
                  "mask_slots": 0, "scale": 64, "target_is_unscaled_Qstar_at_parent": True}
        state["design_join"] = design
        def joined_fit(np_arg, X, Y, M, blocks, bias_bound, trace, tick_arg):
            need(np_arg is np and len(X) == len(Y) == len(M) == 320
                 and blocks == [(0, 384, "l2", 1 / 8), (384, 768, "l2", 1 / 8),
                                (768, 800, "l1", 1 / 2)] and bias_bound == 1 / 8,
                 "original stable-fit shape and coefficient constraints")
            for i in range(320):
                tick()
                need(len(X[i]) == 800 and len(Y[i]) == len(M[i]) == 4,
                     "full original design row")
                for a, b in zip(X[i], problem["feature_rows_q24"][i]):
                    need(struct.pack("<d", a) == struct.pack("<d", b / Q24),
                         "same exact full800 dyadic design")
                    design["feature_words"] += 1
                for a, q in enumerate(raw_targets[i]):
                    expected_y = 0.0 if q is None else (q[0] / q[1]) / 64
                    need(struct.pack("<d", Y[i][a]) == struct.pack("<d", expected_y)
                         and M[i][a] == int(q is not None), "actual F64 target and mask join")
                    design["mask_slots"] += 1
                    design["target_slots"] += int(q is not None)
            need((design["feature_words"], design["target_slots"], design["mask_slots"]) ==
                 (256000, 896, 1280), "complete fitting design join")
            design["complete"] = True
            return fit_matrix(np_arg, X, Y, M, blocks, bias_bound, trace, tick_arg)
        state["phases"].update(fit="running", typed_export="coupled_with_fit_pending")
        state["critic_fit_attempts"] = 1
        model = critic_fit(np, rows, cache, unscaled, states, bindings, save, state, tick,
                           fit_kernel=joined_fit)
        state["critic_fit_returns"] = 1
        state["phases"].update(fit="completed", typed_export="completed")
        trace = state["fits"]["critic"]
        columns = [[struct.unpack("<d", bytes.fromhex(w))[0] for w in column]
                   for column in trace["weights_f64_le_columns"]]
        weights = [list(row) for row in zip(*columns)]
        bias = [struct.unpack("<d", bytes.fromhex(w))[0] for w in trace["bias_f64_le"]]
        certificate = quantization_certificate(weights, bias, model)
        state["quantization_certificate"] = save("CRITIC_QUANTIZATION_CERTIFICATE.json", certificate)
        state["target_rounding_certificate"] = save("TEACHER_F64_ROUNDING.json", state["target_rounding"])
        artifact = state["trained_artifacts"]["CRITIC_Q24.json"]
        need(pin(canonical(model) + b"\n") == {k: artifact[k] for k in ("bytes", "sha256")},
             "persisted executing critic coefficients")
        state["trained_bundle"] = save("RECURSIVE_TRAINED_BUNDLE.json", {
            "schema": "hepta.english384.nonzero-trained-bundle.v1",
            "artifacts": dict(state["trained_artifacts"]), "identity": bindings["head_identity"],
            "provenance": provenance, "recursive_objective": current_admission["recursive_objective"],
            "teacher": state["recursive_teacher"], "targets": state["teacher_learned_P_pin"],
            "problem": state["recursive_problem"], "true_P_states": state["true_P_states"],
            "original_task_heads": state["original_task_heads"],
            "target_rounding": state["target_rounding_certificate"],
            "quantization": state["quantization_certificate"],
            "same_true_P": True, "new_fit_count": 1, "production_adopted": False})
        score_rows, selected_rows = [], []
        readout = {"schema": "hepta.english384.nonzero-fit-scores.v1", "complete": False,
            "rows": [], "work": {}, "model": artifact, "problem": state["recursive_problem"],
            "representation": "true-P", "selector": "original_unique_else_abstain",
            "actual_encoder_forwards": 0, "live_episodes_executed": 0}
        state["readout_prefix"] = readout
        state["phases"]["readout"] = "running"
        for i, join in enumerate(problem["joins"]):
            tick()
            e, history = join["episode_id"], tuple(join["history"])
            current = [features[e][side][int(side in history)] for side in (0, 1)]
            c = controls(history, states[e][key(history)], nominal_budget(history), len(history))
            need(current[0] + current[1] + c == problem["feature_rows_q24"][i],
                 "only current observable full384 and original32 controls")
            row = {"episode_id": e, "history": list(history), "complete": False,
                   "projection_returned": False, "control_returned": False,
                   "feature_pin": pin(canonical(current)), "P_q32": list(states[e][key(history)]),
                   "scores_q32": None, "selected": None}
            readout["rows"].append(row)
            projected = critic_projections(model, current, readout["work"])
            row["projection_returned"] = True
            scores = critic_scores(model, projected, c, readout["work"])
            row["control_returned"] = True
            available = [a for a, active in enumerate(legal(history)) if active]
            best = max(scores[a] for a in available)
            ties = [a for a in available if scores[a] == best]
            action = ties[0] if len(ties) == 1 else 3
            row.update(scores_q32=scores, selected=action, action=ACTIONS[action],
                       ties=ties, complete=True)
            score_rows.append(scores)
            selected_rows.append(action)
        work = readout["work"]
        need(len(score_rows) == 320 and work["head_attempts"] == work["head_returns"] == 2560
             and work["projection_multiplies"] == 3932160 and work["attention_pairs"] == 2560
             and work["control_multiplies"] == 40960 and work["control_returns"] == 1280,
             "all actual post-export integer readout work")
        need(pin(canonical(model) + b"\n") == {k: artifact[k] for k in ("bytes", "sha256")},
             "critic unchanged after fixed readout")
        readout["complete"] = True
        state["score_table"] = save("QUANTIZED_FIT_SCORES.json", readout)
        state["readout_prefix"] = {"complete": True, "rows": 320,
                                   "pin": state["score_table"], "work": dict(work)}
        state["phases"].update(readout="completed", audit="running")
        tick()
        audit = audited_actor(problem, score_rows, selected_rows, representation="true-P")
        state["audit_prefix"] = audit
        tick()
        need(audit["complete"] is True and audit["first_error"] is None,
             "exact nonzero same-law actor audit")
        state["actor_audit"] = save("RECURSIVE_ACTOR_AUDIT.json", audit)
        state["comparison"] = audit["comparison"]
        state["audit_prefix"] = {"complete": True, "pin": state["actor_audit"],
            "work": audit["work"], "candidate_operator": audit["candidate"]["operator_work"],
            "baseline_operator": audit["baseline"]["operator_work"]}
        state["work_receipt"] = save("RECURSIVE_WORK.json", {
            "teacher": state["teacher_work"], "prepare": state["prepare_work"],
            "target_unit_join": target_join, "design_join": design,
            "readout": dict(work), "audit": state["audit_prefix"],
            "teacher_rebuild_attempts": 1, "teacher_rebuild_returns": 1,
            "critic_fit_attempts": 1, "critic_fit_returns": 1,
            "fit_completed_updates": trace["completed_updates"],
            "original_task_reader_calls": 0, "original_P_step_calls": 0,
            "encoder_forwards": 0, "calibration_rows": 0, "test_rows": 0,
            "numeric_training_and_integer_readout_are_new_work": True,
            "nominal_policy_program": "common-scored-paid, not original cheap baseline",
            "nominal_fees_in_values": "original terminal_utility and true-P Phi",
            "live_physical_paid_Emit": False, "production_failure_law": None,
            "physical_energy_or_billing": None})
        state["phases"]["audit"] = "completed"
        state["original_encoder_calls_replayed"] = False
        state["conditional_source_admission_complete"] = True
        state["negative_quality_is_retained"] = True
    except BaseException as exc:
        primary = exc
        state["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
    finally:
        for name in tuple(state["source_reads_before"]):
            try:
                read(name, after=True)
            except BaseException as exc:
                state["cleanup_errors"].append({"name": name, "type": type(exc).__name__,
                                                "message": str(exc)[:2000]})
                if primary is None:
                    primary = exc
                    state["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
    if primary is not None:
        raise primary
    need(state["source_reads_before"] == state["source_reads_after"]
         and set(state["source_reads_before"]) == set(NAMES), "complete selected-input before/after")
    state["complete"] = True
    return model
