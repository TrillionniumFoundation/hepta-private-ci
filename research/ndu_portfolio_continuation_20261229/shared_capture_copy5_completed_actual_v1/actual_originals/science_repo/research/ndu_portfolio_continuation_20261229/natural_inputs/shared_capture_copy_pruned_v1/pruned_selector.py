"""One paid native group plus exact analytic coverage of the original fifteen plans."""
import copy
from dataclasses import asdict
import time
from shared_capture_conditional_selector_v1.conditional_law import EmpiricalCellEstimator
from shared_capture_conditional_selector_v1.conditional_values import parse_group, select_values
from shared_capture_copy_catalog_v1.copy_catalog import catalog, catalog_identity
from shared_capture_copy_catalog_v1.copy_selector import objective_manifest as original_objective
from .pruned_contract import (VALUE_SCHEMA, PaidQuery, canonical, digest, require, sha)
from .pruned_contract import source_generation as active_source_generation
from .pruned_cover import build_cover
from .pruned_graph import encode_group
from .pruned_native import PrunedStochasticRunner

RETAINED_SOURCE_GENERATION = "6135511168817d5f630446a10be4e6fde63de65ca5442b741cbbe91fee7c4aca"

def execution_generation(model_family_generation, source_generation):
    sha(model_family_generation, "original decoder family")
    sha(source_generation, "new complete executable source")
    return digest({"schema": "hepta.shared-capture-pruned-execution-generation.v1",
        "original_decoder_family": model_family_generation,
        "new_source_generation": source_generation, "catalog_identity": catalog_identity(),
        "retained_source_generation": RETAINED_SOURCE_GENERATION,
        "weights_changed": False, "execution_profile": "one real group plus analytic coverage"})

def objective_manifest(model_family_generation, bank_canonical_digest, source_generation):
    result = original_objective(model_family_generation, bank_canonical_digest, source_generation)
    result.update(schema="hepta.shared-capture-pruned-plan-objective.v1",
        execution_generation=execution_generation(model_family_generation, source_generation),
        scope="same fifteen executable plans; five evaluated and ten analytically covered",
        pruning={"schema": "hepta.copy15-to-copy5-controller.v1",
            "full_capacity_only": True, "maximum_native_groups": 1,
            "retained_source_generation": RETAINED_SOURCE_GENERATION,
            "cover_schema": "hepta.copy-dominance-cover.v1",
            "value_schema": VALUE_SCHEMA, "original_tariff_unchanged": True,
            "host_proof_work_is_measured_separately": True,
            "unpriced_host_work_is_not_zero": True})
    return result

class PrunedConditionalSelector:
    def __init__(self, estimator, runner, source_generation):
        require(type(estimator) is EmpiricalCellEstimator and
                type(runner) is PrunedStochasticRunner, "original estimator and one-shot native invoker")
        sha(source_generation, "new selector source generation")
        require(source_generation == active_source_generation(), "the actual complete new source")
        self.estimator, self.runner = estimator, runner
        self.source_generation = source_generation
        self.objective = objective_manifest(estimator.model_family_generation,
                                            estimator.bank_sha256, source_generation)
        self.objective_digest = digest(self.objective)
        self.attempted = False
        self.trace = []

    def select(self, query, joint):
        from .pruned_storage import prepare_scope, assert_scope_current
        require(not self.attempted and type(query) is PaidQuery, "one paid query, including failures")
        self.attempted = True
        before = query.identity()
        start = time.perf_counter()
        self.trace.append({"phase": "ENTER", "query": before})
        require(query.objective_digest == self.objective_digest and
                query.model_family_generation == self.estimator.model_family_generation,
                "actual objective and model family")
        scope, proof = prepare_scope(query, joint)
        require(scope.record()["source_generation"] == RETAINED_SOURCE_GENERATION,
                "the exact previously qualified retained source")
        law = self.estimator.condition(query.capture_id, query.features)
        cover_start = time.perf_counter()
        cover = build_cover(query, law, scope, proof, self.source_generation)
        cover_seconds = time.perf_counter() - cover_start
        graph_start = time.perf_counter()
        group = encode_group(query, law, scope, proof, self.source_generation, cover)
        graph_seconds = time.perf_counter() - graph_start
        assert_scope_current(query, joint, scope)
        self.trace.append({"phase": "NATIVE_INPUT", "sha256": group.input_sha256,
            "plan_keys": list(group.plan_keys), "dominance_cover_sha256": cover.identity(),
            "cover_build_wall_seconds": cover_seconds,
            "graph_and_second_cover_validation_wall_seconds": graph_seconds})
        raw = self.runner.run(group.raw)
        result = parse_group(raw, group)
        self.runner.accept_validation(result)
        self.trace.append({"phase": "NATIVE_VALIDATED", "sha256": result.output_sha256,
                           "work": result.native_work})
        assert_scope_current(query, joint, scope)
        plans = catalog(query)
        evaluated = [p for p in plans if p["image_mode"] == "copy"]
        value = select_values(evaluated, [result])
        intervals = value.pop("catalog_generation_intervals_f64_bits")
        regret = value.pop("estimated_catalog_regret_upper_f64_bits")
        require(query.identity() == before and self.runner.attempts == 1 and
                self.runner.started == 1 and self.runner.completed == 1,
                "unchanged query and exactly one completed actual invocation")
        value.update(schema=VALUE_SCHEMA, query=asdict(query), query_sha256=before,
            law=law.report(), objective_digest=self.objective_digest,
            execution_generation=self.objective["execution_generation"],
            full_feasible_catalog_keys=[p["key"] for p in plans],
            evaluated_catalog_keys=[p["key"] for p in evaluated],
            evaluated_generation_intervals_f64_bits=intervals,
            estimated_full_catalog_regret_upper_f64_bits=regret,
            dominance_cover_record=cover.record(), dominance_cover_sha256=cover.identity(),
            storage_scope_sha256=scope.identity(),
            storage_proof_sha256=cover.record()["storage_proof_sha256"],
            catalog_pruned_for_dominance=True, maximum_native_groups=1,
            coverage_meaning="five real native intervals and ten exact analytic dominance relations",
            copy_mse_is_known_zero_on_observed_target=True,
            selection_stage_wall_seconds=time.perf_counter()-start,
            stage_wall_includes_native_subprocess_wait=True,
            proof_and_validation_host_work_priced_by_original_tariff=False,
            no_intermediate_external_observation=True, planned_future_native_calls=0,
            original_model_calls_by_selector=0, current_request_raw_future_pixels_read_by_selector=0,
            original_train_label_bank_is_read=True, query_capture_excluded_from_value_estimation=True)
        require(len(canonical(value)) <= 65536, "bounded original durable value field")
        saved = copy.deepcopy(value)
        self.trace.append({"phase": "COMPLETE", "value_sha256": digest(saved)})
        return {"value": saved, "storage_proof_json": proof}

def next_plan_step(value, slot, progress, remaining, used_operations):
    require(type(value) is dict and value.get("schema") == VALUE_SCHEMA and
            value.get("authority") == "DENY_ALL" and type(slot) is int and 0 <= slot < 8,
            "complete saved plan and bounded cursor")
    query, plan = value["query"], value["selected_plan"]
    expected = (0, 0) if slot == 0 else tuple(plan["steps"][slot-1]["progress_after"])
    spent = (0, 0, 0, 0) if slot == 0 else tuple(plan["steps"][slot-1]["cumulative_physical"])
    operations = 0 if slot == 0 else plan["steps"][slot-1]["cumulative_owner_operations"]
    require(tuple(progress) == expected and
            tuple(remaining) == tuple(a-b for a, b in zip(query["remaining"], spent)) and
            used_operations == query["used_operations_post_admit"] + operations,
            "actual progress, resource balance and owner operations")
    step = plan["steps"][slot]
    return {"authority": "DENY_ALL",
            "control_action": "dispatch" if step["actions"] else "wait",
            "actions": copy.deepcopy(step["actions"]),
            "expected_physical_cost": dict(zip(
                ("dense_macs", "neural_calls", "events", "output_bytes"), step["physical_cost"]))}
