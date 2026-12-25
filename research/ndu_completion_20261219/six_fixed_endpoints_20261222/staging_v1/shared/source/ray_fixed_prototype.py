"""Three fixed ray k0 points on original training512; fresh paired forwards, no new direction or owner."""
from pathlib import Path
import json
import time
import numpy as np
import torch
from backtrack_math import need
from endpoint_pass import failure
from ray_inputs import Inputs
from ray_fresh_support import Work, SELECTED, input_identity
from ray_pair_runtime import run_ray_pair
from interval_math import COUNTS
from pinned_inputs import model_identity
from prototype import identity, phase
from weight_inputs import admitted_model, inputs_snapshot


def admission_report(admission):
    if admission is None:
        return dict(loaded=False, complete=False, IO=None)
    reads = getattr(admission, "reads", None)
    if not hasattr(admission, "events"):
        return dict(loaded=False, complete=False, IO=None if reads is None else reads.report())
    return admission.report()


def execute(bindings, output, checkpoint, environment):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    work, reads, windows, trials = Work(checkpoint), [], [], []
    models, originals, edits, linear_bindings = {}, {}, {}, {}
    source_arrays, before_arrays, after_arrays, cleanup = {}, {}, {}, {}
    admission, before, after, first, complete = None, None, None, None, False
    pair_bindings, interval_before = {}, dict(COUNTS)
    root = Path(__file__).resolve().parent.parent
    try:
        with phase(windows, "fixed_ray_source_and_model_admission"):
            checkpoint()
            before = inputs_snapshot(bindings)
            config = json.loads((root/"RAY_INPUTS.json").read_bytes())
            admission = Inputs.__new__(Inputs)
            Inputs.__init__(admission, root, checkpoint)
            values, tables, pair_bindings = admission.load(config)
            need(admission.legacy == bindings, "same_fixed_original_model_source_binding")
            public = torch.from_numpy(np.frombuffer(values["x.npy"], dtype="<f8").reshape(512,128).copy())
            targets = np.frombuffer(values["target.npy"], dtype="<f8").reshape(512,64).copy()
            labels = np.frombuffer(values["labels.npy"], dtype="<i8").copy()
            ids = np.frombuffer(values["ids.npy"], dtype="<i8").copy()
            source_arrays.update(public=public, targets=targets, labels=labels, ids=ids)
            before_arrays = {name: identity(value) for name, value in source_arrays.items()}
            observed = input_identity(public, targets, labels, ids)
            need(all(b["input_identity"] == observed for b in pair_bindings.values()),
                 "exact_widened_training_bytes_before_any_model")
            output.json("INPUT_ORDER.json", dict(ids=ids.tolist(), indices=list(range(512)),
                training_data=admission.legacy["data"], coefficient_profile=config["coefficient_profile"],
                source_rows=512, evaluated_rows=512, exact_F32_to_F64=True, unexposed_holdout=False,
                teachers_role="offline scoring only; never supplied to live features"))
            for seed, k in SELECTED:
                checkpoint()
                model, original, metadata = admitted_model(bindings, seed, reads)
                models[seed], originals[seed] = model, original
                linear_bindings[seed] = ("linear" in vars(model), vars(model).get("linear"))
                need(metadata["step"] == 600 and original == pair_bindings[str(seed)]["baseline_model_identity"],
                     "original_complete_STEP600_and_all21_roles")
            need(len(reads) == 9 and len({r["path"] for r in reads}) == 9
                and all(r["opened"] is r["returned"] is True for r in reads),
                "nine_actual_original_model_NPZ_reads")
            output.json("RAY_BINDINGS.json", pair_bindings)
        with phase(windows, "fixed_ray_paired_evaluation"):
            for seed, k in SELECTED:
                checkpoint()
                trial, error = run_ray_pair(tables[seed], models[seed], originals[seed],
                    public, targets, labels, ids, output, work, checkpoint, edits, pair_bindings[str(seed)])
                trials.append(trial)
                if error is not None:
                    raise error
                need(trial["complete"], "each_fixed_pair_closes_before_next")
            work.check(3)
            checkpoint()
        complete = True
    except BaseException as error:
        first = failure(error)
    finally:
        for seed, model in models.items():
            item = dict(restored=False, observer_restored=False, gradients_clean=False,
                        cleanup_role_copy_attempted=False)
            cleanup[str(seed)] = item
            try:
                if model_identity(model) != originals[seed] and seed in edits:
                    item["cleanup_role_copy_attempted"] = True
                    with torch.inference_mode():
                        edits[seed]("baseline")
                need(model_identity(model) == originals[seed], "final_original_model_bytes")
                item["restored"] = True
                need(not any(p.requires_grad or p.grad is not None for p in model.parameters()),
                     "no_new_gradient_state")
                item["gradients_clean"] = True
                owned, prior = linear_bindings[seed]
                item["observer_restored"] = (("linear" in vars(model) and vars(model)["linear"] is prior)
                                             if owned else "linear" not in vars(model))
                need(item["observer_restored"], "final_original_linear_binding")
            except BaseException as error:
                item["failure"] = failure(error)
                if first is None:
                    first = item["failure"]
        try:
            after = inputs_snapshot(bindings)
            after_arrays = {name: identity(value) for name, value in source_arrays.items()}
            need(before is not None and before == after and before_arrays == after_arrays,
                 "all_original_sources_and_training_arrays_unchanged")
            if admission is not None and getattr(admission, "loaded", False):
                admission.finish()
            if complete:
                need(len(cleanup) == 3 and all(all(v[k] is True for k in
                    ("restored", "observer_restored", "gradients_clean")) for v in cleanup.values()),
                    "all_three_original_models_restored")
            checkpoint()
        except BaseException as error:
            if first is None:
                first = failure(error)
        try:
            output.json("RAY_INPUT_ADMISSION.json", admission_report(admission))
        except BaseException as error:
            if first is None:
                first = failure(error)
        try:
            output.close()
        except BaseException as error:
            if first is None:
                first = failure(error)
    passed = complete and first is None and not output.errors
    decisions = {str(t["seed"]): t["robust_decision"] for t in trials if t["complete"]}
    return dict(schema="ndu.fixed-training-ray.actual-result.v1", passed=passed, failure=first,
        trials=trials, fixed_pairs=[list(v) for v in SELECTED], ray_comparisons=decisions,
        remaining_fixed_pairs=[list(v) for v in SELECTED[len(trials):]],
        actual_work=work.report(), phase_windows=windows, source_npz_reads=reads,
        ray_bindings=pair_bindings, ray_input_admission=admission_report(admission),
        model_cleanup=cleanup, input_before=before, input_after=after,
        array_before=before_arrays, array_after=after_arrays,
        all_witnesses_compared=sum(t["witnesses_compared"] for t in trials),
        interval_work={k:v-interval_before.get(k,0) for k,v in COUNTS.items()},
        io_before_final_result=output.report(), elapsed_before_result_ns=time.perf_counter_ns()-wall,
        cpu_before_result_ns=time.process_time_ns()-cpu, reverse_macs=None,
        new_reverse_API_calls=0, upstream_reverse_API_calls=9216,
        upstream_reverse_stages=dict(original_64_reference=4608, E96_reference=4608),
        optimizer_steps=0, explicit_sampler_draws=0, new_parameter_selection=False,
        new_direction_calls=0, coefficient_profile=None if admission is None else getattr(admission,"profile",None),
        training_Armijo="original_same_context_full96_actual_word_prediction",
        real_holdout_qualified=False, production_adopted=False,
        physical_baseline_cache_enabled=False, fixed_robust_epsilon=[1,512], eta=5,
        evaluated_source_rows=512, full_source_rows=512, old_results_modified=False)
