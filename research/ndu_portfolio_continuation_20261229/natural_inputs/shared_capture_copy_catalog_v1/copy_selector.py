"""New fifteen-plan selection; old model-bank and native evidence remain original."""
import copy
from dataclasses import asdict
import time

from .copy_graph import encode_group
from shared_capture_conditional_selector_v1.conditional_law import EmpiricalCellEstimator
from shared_capture_conditional_selector_v1.conditional_values import parse_group, select_values
from .copy_catalog import PRICE_SPEC, PROFILE_SPEC, PaidQuery, catalog, catalog_identity
from shared_capture_conditional_selector_v1.return_contract import FEATURE_SPEC, SCORE_SPEC, canonical, digest, sha
from .copy_native import BINARY_PIN, CopyStochasticRunner


def execution_generation(model_family_generation, source_generation):
    for value in (model_family_generation, source_generation):
        sha(value, "unchanged decoder family and new executable source")
    return digest(dict(schema="hepta.shared-capture-copy-execution-generation.v1",
        original_decoder_family=model_family_generation, new_source_generation=source_generation,
        catalog_identity=catalog_identity(), weights_changed=False,
        evidence_mapping="old learned decoder outputs; new copy and admission wrappers"))


def objective_manifest(model_family_generation, bank_canonical_digest, source_generation):
    return {
        "schema": "hepta.shared-capture-copy-plan-objective.v1",
        "model_family_generation": model_family_generation,
        "bank_canonical_digest": bank_canonical_digest,
        "selector_source_generation": source_generation,
        "feature_schema": FEATURE_SPEC, "score_rule": SCORE_SPEC,
        "prices": PRICE_SPEC, "dynamics": PROFILE_SPEC,
        "native": BINARY_PIN, "hard_owner_operations": 32,
        "filtration": "past feature cell and real progress/budget; no content-conditioned reselection",
        "scope": "fifteen executable plans; copy is an admitted branch of this same owner",
        "catalog_identity": catalog_identity(),
        "execution_generation": execution_generation(model_family_generation, source_generation),
    }


class CopyConditionalSelector:
    def __init__(self, estimator, runner, source_generation):
        if type(estimator) is not EmpiricalCellEstimator or type(runner) is not CopyStochasticRunner:
            raise ValueError("frozen empirical estimator and actual pinned native invoker")
        sha(source_generation, "selector scientific source generation")
        self.estimator, self.runner = estimator, runner
        self.objective = objective_manifest(estimator.model_family_generation,
                                            estimator.bank_sha256, source_generation)
        self.objective_digest = digest(self.objective)
        self.attempted = False
        self.trace = []

    def select(self, query):
        if self.attempted or type(query) is not PaidQuery:
            raise ValueError("one paid query only; failures cannot be retried")
        self.attempted = True
        before = query.identity()
        start = time.perf_counter()
        self.trace.append({"phase": "ENTER", "query": before})
        if (query.objective_digest != self.objective_digest
                or query.model_family_generation != self.estimator.model_family_generation):
            raise ValueError("actual objective/model differs from empirical-value contract")
        law = self.estimator.condition(query.capture_id, query.features)
        plans = catalog(query)
        values = []
        for offset in range(0, len(plans), 5):
            group = encode_group(query, law, plans[offset:offset+5])
            self.trace.append({"phase": "NATIVE_INPUT", "sha256": group.input_sha256,
                               "plan_keys": list(group.plan_keys)})
            raw = self.runner.run(group.raw)
            result = parse_group(raw, group)
            self.runner.accept_validation(result)
            values.append(result)
            self.trace.append({"phase": "NATIVE_VALIDATED", "sha256": result.output_sha256,
                               "work": result.native_work})
        value = select_values(plans, values)
        if query.identity() != before:
            raise ValueError("paid query changed during estimation/selection")
        value.update(schema="hepta.copy-catalog-value.v1", query=asdict(query), query_sha256=before, law=law.report(),
                     objective_digest=self.objective_digest,
                     feasible_catalog_keys=[p["key"] for p in plans],
                     execution_generation=self.objective["execution_generation"],
                     catalog_pruned_for_dominance=False, maximum_native_groups=3,
                     copy_mse_is_known_zero_on_observed_target=True,
                     selection_stage_wall_seconds=time.perf_counter()-start,
                     stage_wall_includes_native_subprocess_wait=True,
                     no_intermediate_external_observation=True,
                     planned_future_native_calls=0,
                     original_model_calls_by_selector=0,
                     current_request_raw_future_pixels_read_by_selector=0,
                     original_train_label_bank_is_read=True,
                     query_capture_excluded_from_value_estimation=True)
        if len(canonical(value)) > 65536:
            raise ValueError("bounded durable value JSON")
        self.trace.append({"phase": "COMPLETE", "value_sha256": digest(value)})
        return copy.deepcopy(value)


def next_plan_step(value, slot, progress, remaining, used_operations):
    """Pure plan state feedback, not a fresh NDU solve or permission to execute."""
    if (type(value) is not dict or value.get("schema") != "hepta.copy-catalog-value.v1"
            or value.get("authority") != "DENY_ALL" or type(slot) is not int or not 0 <= slot < 8):
        raise ValueError("complete saved plan and bounded slot")
    query, plan = value["query"], value["selected_plan"]
    expected_before = (0, 0) if slot == 0 else tuple(plan["steps"][slot-1]["progress_after"])
    spent = (0, 0, 0, 0) if slot == 0 else tuple(plan["steps"][slot-1]["cumulative_physical"])
    operations = 0 if slot == 0 else plan["steps"][slot-1]["cumulative_owner_operations"]
    if (tuple(progress) != expected_before
            or tuple(remaining) != tuple(a-b for a, b in zip(query["remaining"], spent))
            or used_operations != query["used_operations_post_admit"] + operations):
        raise ValueError("actual progress/budget/operations differ from the paid plan")
    step = plan["steps"][slot]
    return {"authority": "DENY_ALL", "control_action": "dispatch" if step["actions"] else "wait",
            "actions": copy.deepcopy(step["actions"]),
            "expected_physical_cost": dict(zip(
                ("dense_macs", "neural_calls", "events", "output_bytes"), step["physical_cost"]))}
