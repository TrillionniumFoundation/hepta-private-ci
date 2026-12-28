"""SOURCE_ONLY single-case paired control. No target imports or top-level execution.

A separately admitted entry must verify every input/source/profile and inject
the original rounds/network modules, NumPy, frozen control and an evidence sink.
No CLI is enabled here. Existing producer success is not execution permission.
"""
from __future__ import annotations
import contextlib
import json
import math
import time

CASES = (
    ("churn", "churn_split4", 3333),
    ("credit_g", "credit-g_split4", 667),
    ("blood", "blood-transfusion-service-center_split4", 499),
)
COLD_ARM_CPU_NS = 20_000_000_000

class PairedFailure(RuntimeError):
    pass

class BudgetExceeded(PairedFailure):
    pass

def need(ok, message):
    if not bool(ok):
        raise PairedFailure(message)

def canonical_pre(pre):
    return json.dumps(pre, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False, default=float).encode()

class Costs:
    """Exclusive S/W/G measurements; logical cold arms each reference shared S."""
    def __init__(self):
        self.cpu_ns = {k: 0 for k in ("S", "W", "G")}
        self.wall_ns = {k: 0 for k in ("S", "W", "G")}
        self.active = None
        self.begin_cpu_ns = self.begin_wall_ns = None
        self.events = []

    def snapshot(self):
        cpu = dict(self.cpu_ns)
        wall = dict(self.wall_ns)
        if self.active is not None:
            cpu[self.active] += time.process_time_ns() - self.begin_cpu_ns
            wall[self.active] += time.monotonic_ns() - self.begin_wall_ns
        return {"exclusive_cpu_ns": cpu, "exclusive_wall_ns": wall,
                "logical_W_cold_cpu_ns": cpu["S"] + cpu["W"],
                "logical_G_cold_cpu_ns": cpu["S"] + cpu["G"],
                "physical_instrumented_cpu_ns": sum(cpu.values()),
                "overlapping_logical_totals_must_not_be_added": True,
                "cooperative_limit_per_logical_arm_ns": COLD_ARM_CPU_NS,
                "events": list(self.events)}

    def check(self):
        s = self.snapshot()
        if max(s["logical_W_cold_cpu_ns"], s["logical_G_cold_cpu_ns"]) > COLD_ARM_CPU_NS:
            raise BudgetExceeded("precommitted paired-arm CPU ceiling exceeded")

    @contextlib.contextmanager
    def phase(self, label):
        need(label in self.cpu_ns and self.active is None, "nested cost phase")
        self.check()
        self.active = label
        self.begin_cpu_ns = time.process_time_ns()
        self.begin_wall_ns = time.monotonic_ns()
        try:
            yield
        finally:
            cpu = time.process_time_ns() - self.begin_cpu_ns
            wall = time.monotonic_ns() - self.begin_wall_ns
            self.cpu_ns[label] += cpu
            self.wall_ns[label] += wall
            self.events.append({"phase": label, "cpu_ns": cpu, "wall_ns": wall})
            self.active = self.begin_cpu_ns = self.begin_wall_ns = None
        self.check()

def add(counts, key, value=1):
    counts[key] = counts.get(key, 0) + int(value)

def checked_array(np, x, shape, name):
    need(x.shape == shape and x.dtype == np.dtype("float64"), name + " shape/dtype")
    need(bool(np.isfinite(x).all()), name + " finite")
    return x

def matrix_layers(np, network, net):
    return [(np.ascontiguousarray(w, dtype=np.float64),
             np.ascontiguousarray(b, dtype=np.float64))
            for w, b in network.layers(net)]

def observe_historical_fold(np, network, control, fields, net, reference, sink, fold, counts):
    """Observation after current model capture; historical equality is not this new domain gate."""
    current_pre, reference_pre = canonical_pre(net["pre"]), canonical_pre(reference["pre"])
    prefix = "fold_%d/history" % fold
    sink._put(prefix + "/current_pre.json", current_pre)
    sink._put(prefix + "/reference_pre.json", reference_pre)
    current_words = fields.weight_words(np, network, net)
    reference_words = fields.weight_words(np, network, reference)
    sink.json(prefix + "/current_weight_words.json", current_words)
    sink.json(prefix + "/reference_weight_words.json", reference_words)
    pre = fields.pre_fields(current_pre, reference_pre)
    weights = fields.compare_weight_words(current_words, reference_words)
    sink.json(prefix + "/pre_comparison.json", pre)
    sink.json(prefix + "/weight_comparison.json", weights)
    add(counts, "historical_pre_nodes_compared", pre["nodes_compared"])
    add(counts, "historical_weight_slots_compared", weights["compared_slots"])
    add(counts, "historical_fold_observations_completed")
    now = matrix_layers(np, network, net)
    old = matrix_layers(np, network, reference)
    architecture_same = control.shape_signature(now) == control.shape_signature(old)
    relation = {"historical_pre_bytes_equal": current_pre == reference_pre,
                "historical_weights_shapes_words_equal": weights["all_array_shapes_and_words_equal"],
                "architecture_same_as_original_fold": architecture_same,
                "all_different_pre_paths": pre["different_node_paths"],
                "full_fields_words_preserved_before_architecture_gate": True,
                "historical_reference_is_not_used_to_select_current_parameters": True}
    sink.json(prefix + "/RELATION.json", relation)
    need(architecture_same, "fixed original fold architecture must remain unchanged")
    return relation, current_pre

def run_case(np, rounds, network, control, fields, binding, sink, profile_gate):
    """Run one frozen case only; outer entry still owns final success/collection."""
    counts, costs, errors = {}, Costs(), []
    state = {"science_body_completed": False, "paper_exact_reproduction": False,
             "final_parent_entry_closeout_required": True, "errors": errors,
             "new_agent_generation_calls": 0, "historical_agent_cost": None,
             "historical_agent_cost_status": "unmeasured_not_zero",
             "counts": counts, "folds": [], "fits": [], "metrics": {},
             "new_question_current_pre_shared_by_both_arms": True,
             "original_historical_reproduction_passed": False,
             "historical_gate_failure_is_not_removed": True,
             "arm_completion": {k: {"predictions_complete": False,
                                    "metrics_and_oof_preserved": False,
                                    "completed_within_cold_cap": False}
                                for k in ("W", "G")}}
    t_cpu, t_wall = time.process_time_ns(), time.monotonic_ns()
    try:
        need(binding["schema"] == "corewsp-credit-currentpre-bound-case-v1", "binding")
        need(binding["ready_for_science"] is True, "SOURCE_ONLY or unbound request")
        need(binding["synthetic_qualification_passed"] is True, "gradient gate")
        profile_gate()
        ordinal = binding["case_ordinal"]
        need(ordinal == 1, "only fixed Credit-g ordinal")
        short, name, n = CASES[ordinal]
        need(binding["case_id"] == short, "case identity")
        refs = binding["reference_fold_models"]
        need(len(refs) == 5 and all("full_development" not in v for v in refs),
             "five qualified fold-specific models required")
        state.update(case_id=short, case_name=name, rows=n, seeds=list(control.SEEDS),
                     steps=control.STEPS, initializer="explicit_PCG64_Glorot_uniform")
        with costs.phase("S"):
            add(counts, "task_load_started")
            x, labels, folds, meta = rounds.load_task(binding["task_dir"])
            add(counts, "task_load_completed")
            need(len(x) == len(labels) == len(folds) == n, "fixed rows")
            need(labels.dtype == np.dtype("int64"), "hard binary source labels")
            need(bool(np.isin(labels, (0, 1)).all()), "binary label support")
            need(np.unique(folds).tolist() == [0, 1, 2, 3, 4], "original five folds")
            need(meta["name"] == name and meta["n_rows"] == n
                 and meta["n_folds"] == 5 and not meta.get("soft_labels"), "meta")
            add(counts, "program_load_started")
            build = rounds.load_program(binding["program_path"])
            add(counts, "program_load_completed")
            prepared = []
            for fold in range(5):
                costs.check()
                training, held = folds != fold, folds == fold
                tx = x[training].reset_index(drop=True)
                hx = x[held].reset_index(drop=True)
                ty = labels[training]
                need(0 < int(labels[held].sum()) < int(held.sum()),
                     "heldout contains both classes")
                positions = np.flatnonzero(held).astype("<i8")
                sink.arrays("fold_%d/positions.npz" % fold, {"positions": positions})
                sink.event("build_started", fold=fold)
                add(counts, "run_build_started")
                net, size, official_wall = rounds.run_build(build, tx, ty)
                add(counts, "run_build_completed")
                add(counts, "build_train_row_visits", len(ty))
                # Capture the complete current model before loading/comparing history.
                net = sink.model("fold_%d/written_model.npz" % fold, net, network)
                add(counts, "model_storage_readbacks")
                add(counts, "current_models_captured_before_history")
                reference = network.from_npz(refs[fold])
                add(counts, "reference_models_loaded")
                byte_relation, frozen_pre = observe_historical_fold(
                    np, network, control, fields, net, reference, sink, fold, counts)
                signature = control.shape_signature(matrix_layers(np, network, net))
                prepared.append({"fold": fold, "net": net, "shape": signature,
                                 "tx": tx, "ty": ty.astype(np.float64),
                                 "hx": hx, "held": held, "positions": positions,
                                 "frozen_current_pre": frozen_pre})
                state["folds"].append(
                    {"fold": fold, "train_rows": len(tx), "heldout_rows": len(hx),
                     "size": size, "official_build_wall_seconds": official_wall,
                     "historical_relation": byte_relation,
                     "shared_current_pre_fixed_before_any_arm": True})
                sink.event("build_completed", fold=fold)
                costs.check()
        written_oof = np.empty(n, dtype=np.float64)
        gradient_oof = {seed: np.empty(n, dtype=np.float64) for seed in control.SEEDS}
        def evaluate_complete_predictor(predictor, oof):
            checked_array(np, oof, (n,), "complete OOF")
            fa = []
            for fold in range(5):
                mask = folds == fold
                add(counts, "official_auc_started")
                value = rounds.auc(labels[mask], oof[mask])
                add(counts, "official_auc_completed")
                need(math.isfinite(value) and 0.0 <= value <= 1.0, "fold AUC")
                fa.append(float(value))
                costs.check()
            add(counts, "official_auc_started")
            pooled = rounds.auc(labels, oof)
            add(counts, "official_auc_completed")
            need(math.isfinite(pooled) and 0.0 <= pooled <= 1.0, "pooled AUC")
            mean = float(np.mean(fa))
            add(counts, "fold_means_completed")
            state["metrics"][predictor] = {
                "fold_auc": fa, "cv_auc": mean, "pooled_auc": float(pooled)}
            sink.arrays("evaluation/" + predictor + "_oof.npz", {"logits": oof})
            sink.json("evaluation/" + predictor + "_METRICS.json", state["metrics"][predictor])
            costs.check()

        with costs.phase("W"):
            for item in prepared:
                need(canonical_pre(item["net"]["pre"]) == item["frozen_current_pre"],
                     "W consumes the saved current pre")
                add(counts, "W_current_pre_identity_checks")
                add(counts, "official_written_forward_started")
                score = network.forward(item["net"], item["hx"])
                checked_array(np, score, (len(item["hx"]),), "written score")
                add(counts, "official_written_forward_completed")
                add(counts, "official_written_forward_rows", len(score))
                written_oof[item["held"]] = score
                sink.arrays("fold_%d/written_heldout.npz" % item["fold"],
                            {"logits": score})
                costs.check()
            state["arm_completion"]["W"]["predictions_complete"] = True
            evaluate_complete_predictor("written", written_oof)
            state["arm_completion"]["W"]["metrics_and_oof_preserved"] = True
        state["arm_completion"]["W"]["completed_within_cold_cap"] = True
        with costs.phase("G"):
            for item in prepared:
                fold = item["fold"]
                need(canonical_pre(item["net"]["pre"]) == item["frozen_current_pre"],
                     "G consumes the same saved current pre as W")
                add(counts, "G_current_pre_identity_checks")
                add(counts, "explicit_train_phi_started")
                z = network.preprocess(item["net"], item["tx"])
                add(counts, "explicit_train_phi_completed")
                normalized, std = control.fit_standardizer(np, z, counts)
                add(counts, "explicit_heldout_phi_started")
                hz = network.preprocess(item["net"], item["hx"])
                add(counts, "explicit_heldout_phi_completed")
                hnormalized = control.apply_standardizer(np, hz, std, counts)
                sink.arrays("fold_%d/standardizer.npz" % fold, std)
                for seed in control.SEEDS:
                    costs.check()
                    prefix = "fold_%d/seed_%d" % (fold, seed)
                    sink.event("fit_started", fold=fold, seed=seed,
                               requested_updates=control.STEPS)
                    initial = control.initialize(
                        np, item["shape"], ordinal, fold, seed, counts)
                    sink.layer_arrays(prefix + "/initial_internal.npz", initial)
                    log = []
                    def emit(record):
                        log.append(dict(record))
                        sink.event("training_log", fold=fold, seed=seed, **record)
                    trained = control.train_fixed(
                        np, normalized, item["ty"], initial, counts, costs.check, emit)
                    sink.layer_arrays(prefix + "/final_internal.npz", trained["layers"])
                    sink.layer_arrays(prefix + "/final_moments.npz", trained["moments"])
                    sink.layer_arrays(prefix + "/final_variances.npz", trained["variances"])
                    internal = control.forward(
                        np, hnormalized, trained["layers"], counts, "heldout_internal")
                    exported = control.export_to_original_phi(
                        np, trained["layers"], std, item["net"]["pre"], counts)
                    network.check(exported, set(x.columns))
                    need(canonical_pre(exported["pre"]) == canonical_pre(item["net"]["pre"]),
                         "export changed original pre")
                    need(control.shape_signature(matrix_layers(np, network, exported))
                         == item["shape"], "export changed architecture")
                    stored = sink.model(prefix + "/exported_model.npz", exported, network)
                    add(counts, "model_storage_readbacks")
                    add(counts, "official_gradient_forward_started")
                    actual = network.forward(stored, item["hx"])
                    checked_array(np, actual, (len(item["hx"]),), "gradient score")
                    add(counts, "official_gradient_forward_completed")
                    add(counts, "official_gradient_forward_rows", len(actual))
                    gradient_oof[seed][item["held"]] = actual
                    difference = actual - internal
                    checked_array(np, difference, actual.shape, "export logit difference")
                    sink.arrays(prefix + "/heldout_logits.npz",
                                {"internal": internal, "official": actual,
                                 "official_minus_internal": difference})
                    fit_record = {"fold": fold, "seed": seed,
                                  "completed_updates": trained["completed_updates"],
                                  "final_train_loss": trained["final_train_loss"],
                                  "history": log, "selected_by_metric": False,
                                  "export_logits_byte_equal":
                                      actual.tobytes() == internal.tobytes(),
                                  "max_abs_export_logit_difference":
                                      float(np.max(np.abs(difference)))}
                    sink.json(prefix + "/FIT_RESULT.json", fit_record)
                    state["fits"].append(fit_record)
                    sink.event("fit_completed", fold=fold, seed=seed)
                    costs.check()
        state["arm_completion"]["G"]["predictions_complete"] = True
        with costs.phase("G"):
            for seed in control.SEEDS:
                evaluate_complete_predictor("seed_%d" % seed, gradient_oof[seed])
            state["arm_completion"]["G"]["metrics_and_oof_preserved"] = True
        with costs.phase("G"):
            cv = [state["metrics"]["seed_%d" % s]["cv_auc"] for s in control.SEEDS]
            pooled = [state["metrics"]["seed_%d" % s]["pooled_auc"]
                      for s in control.SEEDS]
            state["seed_summary"] = {
                "cv_auc_mean_of_three": float(np.mean(cv)),
                "cv_auc_range": [min(cv), max(cv)],
                "pooled_auc_mean_of_three": float(np.mean(pooled)),
                "pooled_auc_range": [min(pooled), max(pooled)],
                "not_auc_of_averaged_predictions": True, "best_seed_selected": False}
            add(counts, "seed_metric_summary_completed")
        state["arm_completion"]["G"]["completed_within_cold_cap"] = True
        expected = {
            "task_load_completed": 1, "program_load_completed": 1,
            "run_build_completed": 5, "reference_models_loaded": 5,
            "model_storage_readbacks": 20,
            "current_models_captured_before_history": 5,
            "historical_fold_observations_completed": 5,
            "W_current_pre_identity_checks": 5,
            "G_current_pre_identity_checks": 5,
            "initializations_completed": 15, "fits_completed": 15,
            "optimizer_updates_completed": 15000, "backward_completed": 15000,
            "adam_step_kernel_completed": 15000,
            "train_gradient_forward_completed": 15000,
            "train_final_forward_completed": 15,
            "heldout_internal_forward_completed": 15,
            "official_written_forward_completed": 5,
            "official_gradient_forward_completed": 15,
            "official_auc_completed": 24, "fold_means_completed": 4,
            "standardizer_fits_completed": 5,
            "standardizer_applications_completed": 5,
            "explicit_train_phi_completed": 5,
            "explicit_heldout_phi_completed": 5,
            "exports_completed": 15, "seed_metric_summary_completed": 1,
        }
        for key, value in expected.items():
            need(counts.get(key, 0) == value, "incomplete count: " + key)
        need(counts["build_train_row_visits"] == 4 * n, "build row budget")
        need(counts["train_gradient_forward_rows"] == 3 * 1000 * 4 * n,
             "training row budget")
        need(counts["train_final_forward_rows"] == 3 * 4 * n,
             "final train row budget")
        need(counts["official_written_forward_rows"] == n, "W heldout budget")
        need(counts["official_gradient_forward_rows"] == 3 * n, "G heldout budget")
        costs.check()
        profile_gate()
        state["science_body_completed"] = True
        state["status"] = "FIXED_CREDIT_CURRENT_PRE_CONTROL_BODY_COMPLETED"
    except Exception as error:
        errors.append({"type": type(error).__name__, "message": str(error)})
        state["status"] = "UNQUALIFIED_PRESERVED_PREFIX"
    finally:
        state["costs"] = costs.snapshot()
        state["worker_observed_cpu_ns"] = time.process_time_ns() - t_cpu
        state["worker_observed_wall_ns"] = time.monotonic_ns() - t_wall
        state["scientific_success_not_claimed_without_entry_parent_archive"] = True
        state["scope"] = {
            "same_public_development_fixtures": True, "new_holdout": False,
            "current_pre_is_shared_per_fold": True,
            "historical_pre_equality_is_reported_not_claimed": True,
            "historical_failed_request_is_not_reclassified": True,
            "fresh6_access": False, "hyperparameter_search": False,
            "early_stop": False, "best_iterate_selection": False,
            "paper_trainer_exact_reproduction": False,
            "end_to_end_agent_cost_match": False,
            "same_stage_CPU_ceiling": True,
            "stage_CPU_ceiling_is_cooperative_not_separate_RLIMIT": True,
        }
    return state
