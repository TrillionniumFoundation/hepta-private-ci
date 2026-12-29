"""One fresh static8 then one full dynamic8, both before new train targets."""
import sys
import natural400_bank as bank_module
from nobj_support import Meter, Patch
from npe_evaluate import preflight, observations, generate, score, compare
from npe_counts import PHASE, report

PROFILE = "natural400.accepted-text.same-owner.static8-dynamic8.v1"

def run(*, owner, restored_C, selected_loader, bank_root, adapter, meter):
    if type(meter) is not Meter or meter.target_read_enabled:
        raise TypeError("Fresh original target-disabled Meter")
    if any(k.startswith(PHASE + ":") for k in meter.calls):
        raise ValueError("Exactly one paired evaluation, no retry")
    baseline = restored_C["baseline"]; kernel = restored_C["kernel"]
    binding = selected_loader.binding
    bank = post = result = None; primary = tb = None; cleanup = []
    callback_start = len(meter.c0_records); bank_start = len(meter.bank_events)
    meter.phase = PHASE; meter.case = "fixed_owner_and_train_observations"
    with Patch(meter, adapter) as patch:
        try:
            checked = meter.call("pair_preflight", preflight, owner, kernel, baseline, binding)
            meter.keep("complete_pair_owner_preflight", checked)
            if not checked["passed"]: raise ValueError("Same accepted owner or original C baseline differs")
            holder = {}
            def construct():
                value = bank_module.Bank(bank_root, retain=meter.bank_retainer())
                holder["bank"] = value
                return {"manifest": value.manifest, "root": str(value.root), "target_reads": value.target_reads}
            meter.call("bank_construct", construct)
            bank = holder["bank"]; patch.bind_bank(bank)
            batch = bank.observations("train")
            obs = meter.call("pair_observations", observations, batch, restored_C["restored_observations"], baseline)
            meter.keep("complete_original_train_observation_binding", obs)
            if not obs["passed"]: raise ValueError("Exact original train8 observation words differ")
            meter.case = "actual_selected_static8"
            static = generate(meter, "same_owner_static", owner, batch, kernel, static=True)
            meter.case = "actual_selected_complete_dynamic8"
            dynamic = generate(meter, "same_owner_dynamic", owner, batch, kernel, static=False)
            early = tuple(v for v in meter.bank_events[bank_start:] if v.get("kind") == "reward-target")
            target_order = {"target_reads": bank.target_reads, "target_events": early,
                "static_tree_capture": static["tree_capture"], "static_emission_capture": static["emission_capture"],
                "dynamic_tree_capture": dynamic["tree_capture"], "dynamic_emission_capture": dynamic["emission_capture"],
                "all_new_generations_before_target_read": bank.target_reads == 0 and not early}
            meter.keep("both_actual_generations_before_targets", target_order)
            if not target_order["all_new_generations_before_target_read"]:
                raise ValueError("Train targets preceded either complete actual generation")
            reference = selected_loader.after_generated(static, dynamic, batch)
            meter.case = "post_generation_train_targets_and_hard_scores"
            meter.target_read_enabled = True
            try:
                targets = bank.reward_targets(batch, generation_tree=dynamic["tree"], emissions=dynamic["emissions"])
            finally:
                meter.target_read_enabled = False
            meter.keep("complete_train_targets_after_both_generations", targets)
            static = score(meter, "same_owner_static", static, targets, adapter)
            dynamic = score(meter, "same_owner_dynamic", dynamic, targets, adapter)
            comparison = meter.call("pair_comparison", compare, static, dynamic, reference,
                                    restored_C, owner, binding)
            meter.keep("complete_same_owner_comparison_before_assert", comparison)
            if not comparison["passed"]: raise ValueError("Actual paired provenance or fixed replay check differs")
            result = {"schema": PROFILE, "owner": owner, "original_C_owner_identity": baseline.owner_identity,
                "historical_baseline_identity": baseline.identity(),
                "historical_B_word": baseline.external_ce_f64le,
                "static": static, "dynamic": dynamic, "comparison": comparison,
                "target_order": target_order, "selected_input_gate": selected_loader.gate,
                "new_parameter_updates": 0, "new_reverse_calls": 0,
                "no_deployment_choice": True}
        except BaseException as error:
            primary, tb = error, sys.exc_info()[2]
        finally:
            meter.target_read_enabled = False
            if bank is not None:
                try:
                    post = bank.postcheck()
                    meter.keep("complete_train_bank_postcheck", post)
                except BaseException as error:
                    cleanup.append({"stage": "bank_postcheck", "error": repr(error)})
                    if primary is None: primary, tb = error, sys.exc_info()[2]
            if primary is not None:
                try:
                    meter.store.event("paired_evaluation_failed", {"type": type(primary).__name__,
                        "message": str(primary), "cleanup": cleanup, "owner": owner.identity,
                        "new_parameter_updates": 0, "partial_values_not_complete_evaluation": True})
                except BaseException as error:
                    cleanup.append({"stage": "failure_prefix", "error": repr(error)})
        if primary is not None:
            for error in cleanup:
                try: print("paired evaluation cleanup: " + repr(error), file=sys.stderr, flush=True)
                except BaseException: pass
            raise primary.with_traceback(tb)
        counts = report(meter, post, callback_start)
        meter.keep("complete_pair_actual_counts_before_assert", counts)
        if not counts["passed"]: raise ValueError("Actual paired call matrix differs")
        result["counts"] = counts; result["bank_postcheck"] = post
        meter.keep("complete_pair_evaluation_return", result)
        return result
