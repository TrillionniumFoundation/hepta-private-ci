"""Only context_ndu, one update and six original proposals; heldout quality stays separate."""
import gc
import hashlib
import traceback
from training_models import pair, parameters, value_identity, canonical
from training_meter import Meter
from training_evaluate import evaluate
from training_updates import update
from training_update_utils import ARMS, retain_current
from training_law import common_value, content_summary
from training_run_helpers import check_reusable_values, movements


def run_arm(arm, pinned_types, loaded, trace, budget, evidence, initial_cache):
    if arm != "context_ndu":
        raise ValueError("isolated short-run context_ndu arm required")
    architecture, beta = ARMS[arm]
    before = dict(budget.actual)
    record = dict(arm=arm, architecture=architecture, beta=beta, status="STARTED",
                  completed=False, accepted_updates=0, updates=[], initial={}, final={})
    predictors, meter = None, None
    try:
        evidence.guard()
        predictors, metadata = pair(loaded, architecture, pinned_types)
        identities = value_identity(predictors)
        if architecture in initial_cache and identities != initial_cache[architecture]:
            raise ValueError("paired objective arms must start with identical parameters/head")
        initial_cache.setdefault(architecture, identities)
        record.update(original_metadata=metadata, initial_parameter_identities=identities,
                      initial_checkpoint_identity_recorded=True,
                      paired_objective_comparison_executed=False)
        initial = {name: p.detach().clone() for name, p in parameters(predictors).items()}
        meter = Meter(predictors, budget, evidence)
        generation = hashlib.sha256(canonical(identities)).hexdigest()
        saved = retain_current(evidence, arm, predictors, 0, generation)
        record["initial_checkpoint"] = saved
        evidence.emit("arm.begin", dict(arm=arm, architecture=architecture, beta=beta,
            checkpoint=saved, activity_before=before))
        for split in ("validation", "test"):
            record["initial"][split] = evaluate(predictors, loaded["datasets"][split],
                split, beta, meter, trace, evidence, arm, "initial")
        last, last_value = None, None
        for step in range(1):
            one, last, last_value = update(arm, step, predictors, loaded["datasets"]["train"],
                meter, budget, trace, evidence, record["accepted_updates"])
            record["updates"].append(one)
            if step == 0:
                record["initial_train_common"] = one["initial_common"]
                record["initial_train_own"] = one["old_value"]
            if one["accepted"]:
                record["accepted_updates"] += 1
            else:
                record["stopping_reason"] = one["status"]
                break
        if last is None:
            raise RuntimeError("no completed initial training law")
        check_reusable_values(predictors, loaded["datasets"]["train"], last)
        own_u = last["y"].new_tensor(last_value["value"])
        _, common = common_value(last["y"], beta, own_u, last_value,
                                 trace, evidence, arm + ".final_train")
        record["final_train"] = dict(own_objective=last_value, common_ndu_objective=common,
            content=content_summary(last["y"], last["losses"]),
            reused_last_actual_same_value_generation=True, new_forward_for_this_summary=False)
        for split in ("validation", "test"):
            record["final"][split] = evaluate(predictors, loaded["datasets"][split],
                split, beta, meter, trace, evidence, arm, "final",
                input_receipts=record["initial"][split]["private_inputs"])
        record["parameter_movements"] = movements(predictors, initial)
        record["final_parameter_identities"] = value_identity(predictors)
        record["common_ndu_change"] = {split:
            record["final"][split]["common_ndu_objective"]["value"] -
            record["initial"][split]["common_ndu_objective"]["value"]
            for split in ("validation", "test")}
        record.update(completed=True, status="COMPLETED",
            actual_parameter_update_observed=record["accepted_updates"] > 0,
            quality_requires_reported_heldout_comparison=True)
    except BaseException as error:
        record.update(status="FAILED", error_type=type(error).__name__,
            error=str(error)[:1024], traceback=traceback.format_exc()[-8192:],
            unknown_failed_work_not_assumed_zero=True)
        if isinstance(error, (KeyboardInterrupt, SystemExit)):
            raise
    finally:
        if meter is not None:
            meter.close()
        record["actual_work"] = {name: budget.actual[name] - before[name] for name in before}
        try:
            evidence.document("ARM." + arm + ".json", record)
        except BaseException as error:
            evidence.record_retention_failure("ARM." + arm, error)
            record.update(completed=False, status="FAILED_EVIDENCE_RETENTION")
        del predictors, meter
        gc.collect()
    return record
