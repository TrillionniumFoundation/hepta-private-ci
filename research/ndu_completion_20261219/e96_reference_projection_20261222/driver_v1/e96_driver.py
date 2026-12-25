"""Thin execution entry for fixed-source E96 diagnostic; no LP or candidate generation."""
import hashlib
from pathlib import Path
import sys
import time
import torch
from e96_arithmetic import Arithmetic, need
from e96_arrays import identical
from e96_fit import failure, fit
from e96_input_io import ReadSet, flatten, strict_json
from e96_io import Output
from e96_model_inputs import admitted_model, identity, training
from e96_projection import admit_old
from e96_work import SEEDS, Work
from pinned_inputs import model_identity

PLAN_SHA = "7b2d807c1312a44137ff5e7fc9828c7f555915d4d091ab71c1d9e366e865b7e7"
EXPECTED = dict(fraction_checks=1135929,dyadic_inputs=1489920,dyadic_operations=67875840,
    count_products=15360,anchor_roundings_attempted=15360,anchor_roundings_returned=15360)


def plan():
    path = Path(__file__).resolve().parent / "INPUT_PLAN.json"
    need(path.resolve(strict=True) == path and path.is_file(), "ordinary_fixed_plan_source")
    with path.open("rb") as stream:
        raw = stream.read(7923)
        need(not stream.read(1), "fixed_plan_source_EOF")
    need(len(raw) == 7922 and hashlib.sha256(raw).hexdigest() == PLAN_SHA, "fixed_E96_plan_source")
    return strict_json(raw)


def execute(bindings, output, checkpoint):
    started, wall, cpu = time.monotonic(), time.perf_counter_ns(), time.process_time_ns()
    def final_checkpoint():
        checkpoint()
        need(time.monotonic()-started < 1160, "E96_finalization_deadline")
    def science_checkpoint():
        final_checkpoint()
        need(time.monotonic()-started < 1100, "E96_science_deadline")
    first, complete, reader = None, False, None
    ar, work = Arithmetic(science_checkpoint), Work()
    state, data, models, originals, references, projections, cleanup = {}, {}, {}, {}, {}, {}, {}
    before_arrays, after_arrays, rng_before, rng_after = {}, {}, None, None
    linear_bindings = {}
    try:
        need(__debug__ and sys.byteorder == "little" and type(output) is Output,
             "fixed_debug_endian_output")
        need(not torch.is_inference_mode_enabled() and torch.get_num_threads() == 1
             and torch.get_num_interop_threads() == 1, "admitted_single_thread_reference_runtime")
        fixed = plan()
        need(bindings["schema"] == "hepta.image-bias-proposal.sources.v1"
             and identical(bindings["data"],fixed["training_data"])
             and identical(bindings["models"],fixed["models"]), "same_original_input_bindings")
        reader = ReadSet(flatten(fixed),science_checkpoint)
        rng_before = torch.get_rng_state().clone()
        output.json("E96_RESERVATION.json",dict(schema="hepta.e96.fixed-reservation.v1",
            seed_order=list(SEEDS), rows_per_seed=512, reference_graph_upper=1536,
            new_reverse_API_upper=4608, forward_MAC_upper=992919552, backward_MAC=None,
            arithmetic_caps=ar.report()["caps"], input_byte_cap=64 << 20, input_call_cap=66,
            science_seconds=1100, finalization_seconds=1160, new_output_bytes=192 << 20,
            new_LP_calls=0, formed_candidates=0, new_endpoint_trials=0))
        for role in ("cost_manifest","reference_manifest"):
            reader.json(role)
        data = training(reader)
        before_arrays = {k:identity(v) for k,v in data.items()}
        output.json("INPUT_ORDER.json",dict(ids=data["ids"].tolist(),indices=list(range(512)),
            training_pin=fixed["training_data"],unexposed_holdout=False,
            teachers_role="Same offline reference objectives; never supplied to live features"))
        for seed in SEEDS:
            science_checkpoint()
            key = str(seed)
            state.clear()
            state["active_seed"] = seed
            weak = reader.json(key+"/weak")
            cost = reader.json(key+"/cost/COST_"+key+".json")
            proposal = reader.json(key+"/reference/PROPOSAL.json")
            old = admit_old(seed,weak,cost,proposal,ar)
            model, original, weight_source = admitted_model(reader,seed,cost)
            models[key], originals[key] = model, original
            linear_bindings[key] = ("linear" in vars(model),vars(model).get("linear"))
            state["active_reference_arrays"], state["last_record"] = None, None
            output.json(key+"/E96_RESERVATION.json",dict(seed=seed,rows=512,
                reference_graph_upper=512,new_reverse_API_upper=1536,forward_MAC_upper=330973184,
                fixed_weight_binding=weight_source,saved_input_pins=fixed["per_seed"][key]))
            value = fit(seed,model,original,weight_source,data,old,cost,reader,ar,work,output,
                        science_checkpoint,final_checkpoint,state)
            references[key] = state["reference_summary"]
            projections[key] = {k:value[k] for k in ("complete","old_64_exact","old_MAC_slice_exact",
                "old_value","new_projection_L1","saved_dual_annihilates_new_block",
                "all_old_optimal_duals_tested","positive_reference_gain_proved")}
        work.finish()
        need(ar.counts == EXPECTED and len(reader.before) == 33 and len(reader.npz_events) == 13
             and all(v["complete"] for v in reader.npz_events), "complete_exact_registered_diagnostic")
        science_checkpoint()
        complete = True
    except BaseException as error:
        first = failure(error)
    finally:
        for key, model in models.items():
            item = dict(model_words_unchanged=False,flags_clean=False,observer_restored=False)
            cleanup[key] = item
            try:
                observed = model_identity(model)
                need(observed == originals[key], "final_all_model_words")
                item["model_words_unchanged"] = True
                need(not any(p.requires_grad or p.grad is not None for p in model.parameters()),
                     "final_all_grad_flags")
                item["flags_clean"] = True
                owned, previous = linear_bindings[key]
                item["observer_restored"] = (("linear" in vars(model) and vars(model)["linear"] is previous)
                                             if owned else "linear" not in vars(model))
                need(item["observer_restored"], "final_model_observer")
            except BaseException as error:
                item["failure"] = failure(error)
                if first is None:
                    first = item["failure"]
        try:
            final_checkpoint()
            if reader is not None:
                reader.recheck(final_checkpoint)
            after_arrays = {k:identity(v) for k,v in data.items()}
            need(before_arrays == after_arrays, "all_loaded_training_arrays_unchanged")
            if rng_before is not None:
                rng_after = torch.get_rng_state()
                need(torch.equal(rng_before,rng_after), "no_CPU_RNG_state_change")
            if complete:
                need(len(cleanup) == len(references) == len(projections) == 3
                     and reader.calls == 66 and reader.bytes == 52592354
                     and all(v["complete"] for v in references.values())
                     and all(v["model_words_unchanged"] and v["flags_clean"] and v["observer_restored"]
                             for v in cleanup.values()), "all_E96_final_conditions")
            final_checkpoint()
        except BaseException as error:
            state["finalization_failure"] = failure(error)
            if first is None:
                first = state["finalization_failure"]
        output.close()
    result = dict(schema="hepta.e96.reference-projection-experiment.v1",
        passed=complete and first is None and not output.errors, failure=first,
        reference_summaries=references, projection_summaries=projections,
        failed_reference_summary=None if complete else state.get("reference_summary"),
        last_attempt=None if complete else state.get("last_record"),
        finalization_failure=state.get("finalization_failure"), model_cleanup=cleanup,
        arrays_before=before_arrays,arrays_after=after_arrays,
        RNG_before_sha256=None if rng_before is None else hashlib.sha256(rng_before.numpy().tobytes()).hexdigest(),
        RNG_after_sha256=None if rng_after is None else hashlib.sha256(rng_after.numpy().tobytes()).hexdigest(),
        inputs=None if reader is None else reader.report(), actual_work=work.report(),
        arithmetic=ar.report(), exact_complete_arithmetic_counts=EXPECTED,
        driver_extra_Fraction_operations=0,
        driver_work_scope="Byte/array comparisons, hashes, JSON, ZIP/gzip, and ordinary integer counters; not hidden in Fraction totals.",
        io_before_final_result=output.report(), wall_before_result_ns=time.perf_counter_ns()-wall,
        cpu_before_result_ns=time.process_time_ns()-cpu, new_LP_calls=0, formed_candidates=0,
        endpoint_gates_evaluated=False, qplus_gradient_claimed=False, positive_global_NDU_gain_proved=False,
        positive_reference_gain_proved=False, unexposed_holdout_evaluated=False, production_adopted=False)
    try:
        final_checkpoint()
    except BaseException as error:
        result["passed"] = False
        result["return_deadline_failure"] = failure(error)
    return result
