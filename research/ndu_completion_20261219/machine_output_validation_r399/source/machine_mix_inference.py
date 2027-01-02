"""One frozen-weight test inference. No optimizer, training, or weight search."""
from fractions import Fraction as F
import struct
import time
from machine_mix_common import Artifacts, require, failure, rational
from machine_mix_bindings import bind_documents, saved_observations, make_test_data
from machine_mix_replay import import_original, run_replays, SUCCESS_WORK
from machine_mix_exact import audit_group, risk_interval, signed_h_gain
from saved_tensor_codec import torch_runtime
from saved_reconstruction_words import scalar

KINDS = ("image", "speech")


def mix_group(kind, old, new, target, lengths, weight, original, torch, evidence, row):
    row.update(status="STARTED", weight_exact=weight, stages=[], started_ns=time.monotonic_ns())
    try:
        weight_machine = float(weight)
        w = torch.tensor(weight_machine, dtype=torch.float64, device="cpu")
        row.update(weight_float_hex=weight_machine.hex(), weight_word=struct.pack("<d", weight_machine),
                   weight_machine=F.from_float(weight_machine))
        tensors, words = {}, {}
        with torch.no_grad():
            for name in ("delta", "scaled", "mixed"):
                evidence.guard()
                stage = dict(name=name, entered=True, returned=False,
                             started_ns=time.monotonic_ns(), capture={})
                row["stages"].append(stage)
                if name == "delta":
                    value = new - old
                elif name == "scaled":
                    value = w * tensors["delta"]
                else:
                    value = old + tensors["scaled"]
                stage.update(returned=True, returned_ns=time.monotonic_ns())
                tensors[name] = value
                words[name] = evidence.capture(torch, value, "mix." + kind + "." + name + ".bin", stage["capture"])
                stage.update(logical_element_operations=value.numel(),
                             output_bytes=len(words[name]), ended_ns=time.monotonic_ns())
            row["terminal"] = dict(entered=True, returned=False, started_ns=time.monotonic_ns())
            y, loss = original.terminal(kind, tensors["mixed"], target, lengths)
            row["terminal"].update(returned=True, returned_ns=time.monotonic_ns())
            words["mixed_y"], words["mixed_mse"] = original.tensor_bytes(y), original.tensor_bytes(loss)
            row["terminal"].update(y_bytes=words["mixed_y"], mse_bytes=words["mixed_mse"],
                                   mean_mse_float_hex=float(loss.mean()).hex())
        words["weight_word"] = row["weight_word"]
        row.update(status="COMPLETE", ended_ns=time.monotonic_ns(),
                   separate_eager_sub_mul_add=True, clamp_or_fused_mix_used=False, new_model_calls=0)
        return words, y, loss
    except BaseException as error:
        row.update(status="FAILED", first_error=failure(error))
        raise


def run_machine_mix(raw, repo, output, report, deadline):
    require(type(report) is dict and not report, "fresh machine inference report")
    report.update(schema="hepta.saved-weight.machine-output-replay.v1", status="STARTED",
                  current_stage="DOCUMENT_BINDING", bindings={}, runtime={}, imports={},
                  saved_loads={}, normalization={}, replays={}, mixture={}, exact={},
                  risk_points={}, comparisons={}, artifacts={}, first_error=None,
                  secondary_errors=[], ordinary_ref_writes=0, provider_calls=0,
                  backward_calls=0, optimizer_calls=0, training_updates=0,
                  H_evaluations=0, selector_invocations=0, new_weight_searches=0,
                  test_reselection=False, began_ns=time.monotonic_ns(),
                  population_improvement_claimed=False, priced_net_ndu_admitted=False)
    evidence = None
    primary = None
    torch = None
    try:
        evidence = Artifacts(output, report["artifacts"], deadline)
        docs, weights, beta, h_a, h_b, extraction = bind_documents(raw, report["bindings"])
        report["current_stage"] = "RUNTIME"
        torch = torch_runtime(journal=report["runtime"])
        require(report["runtime"]["existing_runtime"] == {"torch": False, "numpy": False},
                "fresh first runtime admission")
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        require(torch.get_num_threads() == torch.get_num_interop_threads() == 1
                and torch.get_default_dtype() == torch.float32
                and not torch.is_inference_mode_enabled(), "original CPU thread/dtype semantics")
        report["thread_settings"] = dict(threads=1, interop=1, default_dtype=str(torch.get_default_dtype()),
                                         torch_build=torch.__config__.show())
        report["current_stage"] = "ORIGINAL_IMPORTS"
        modules, model_modules, types = import_original(repo, report["imports"])
        original = modules["training_models"]
        report["current_stage"] = "PRIOR_ACTUAL_SIX_SAVED_WORD_IDENTITIES"
        saved = saved_observations(extraction, docs, report["saved_loads"])
        report["current_stage"] = "ORIGINAL_RAW_NORMALIZATION"
        data = make_test_data(raw, saved, docs, original, torch, report["normalization"])
        report["current_stage"] = "REAL_32_B8_PREDICTIONS"
        replay, original = run_replays(raw, saved, data, docs, modules, model_modules, types,
                                       torch, evidence, report["replays"])
        require(report["replays"]["model_forward_entered"] ==
                report["replays"]["model_forward_returned"] == 32, "complete original model body count")
        curve_wire = docs["TEST_CURVES.json"]["vectors"]
        curves = {name: [rational(x) for x in values] for name, values in curve_wire.items()}
        risk_values = {name: {} for name in KINDS}
        report["current_stage"] = "FROZEN_MACHINE_MIXTURE"
        for k, kind in enumerate(KINDS):
            evidence.guard()
            row = {}
            report["mixture"][kind] = row
            mixed, y, loss = mix_group(kind, replay["initial"][kind]["reconstruction"],
                replay["final"][kind]["reconstruction"], data[kind]["target"], data[kind]["lengths"],
                weights[k], original, torch, evidence, row)
            words = dict(mixed, old=replay["initial"][kind]["raw"], new=replay["final"][kind]["raw"],
                         target=original.tensor_bytes(data[kind]["target"]),
                         mask=original.tensor_bytes(data[kind]["mask"]),
                         lengths=None if kind == "image" else original.tensor_bytes(data[kind]["lengths"]))
            exact_row = {}
            report["exact"][kind] = exact_row
            subset = {name: values[k * 64:(k + 1) * 64] for name, values in curves.items()}
            exact = audit_group(kind, words, weights[k], subset, exact_row, evidence.guard)
            risk_values[kind]["old"] = [scalar(replay["initial"][kind]["y_raw"], i) for i in range(64)]
            risk_values[kind]["new"] = [scalar(replay["final"][kind]["y_raw"], i) for i in range(64)]
            risk_values[kind]["machine_mix"] = exact["machine_terminal"]
            risk_values[kind]["ideal_mix"] = exact["ideal_frozen_weight"]
            row["mean_mse"] = {
                "old": sum((scalar(replay["initial"][kind]["loss_raw"], i) for i in range(64)), F(0)) / 64,
                "new": sum((scalar(replay["final"][kind]["loss_raw"], i) for i in range(64)), F(0)) / 64,
                "machine_mix": exact["mean_machine_mse"]}
            row["new_minus_old_mse"] = row["mean_mse"]["new"] - row["mean_mse"]["old"]
            row["machine_mix_minus_old_mse"] = row["mean_mse"]["machine_mix"] - row["mean_mse"]["old"]
            row["mse_improvement_is_not_a_success_requirement"] = True
        risk_values["task_mixture"] = {
            name: risk_values["image"][name] + risk_values["speech"][name]
            for name in ("old", "new", "machine_mix", "ideal_mix")}
        report["current_stage"] = "TWELVE_FIXED_RISK_POINTS"
        for group, vectors in risk_values.items():
            points = {}
            report["risk_points"][group] = points
            returned = {}
            for name, values in vectors.items():
                point = {}
                points[name] = point
                returned[name] = risk_interval(values, beta, point, evidence.guard)
            comparison = {}
            report["comparisons"][group] = comparison
            for name in ("old", "new", "ideal_mix"):
                lo = returned["machine_mix"]["lower"] - returned[name]["upper"]
                hi = returned["machine_mix"]["upper"] - returned[name]["lower"]
                comparison["machine_mix_minus_" + name] = dict(
                    lower=lo, upper=hi, signed_H_units=signed_h_gain(lo, hi, h_a, h_b),
                    same_exact_real_H_not_FP_root=True)
            comparison["group_law"] = ("equal 128 atom task mixture, image then speech"
                                      if group == "task_mixture" else "conditional 64 atom modality law")
        report["risk_isqrt_entered"] = sum(p["isqrt_entered"] for g in report["risk_points"].values() for p in g.values())
        report["risk_isqrt_returned"] = sum(p["isqrt_returned"] for g in report["risk_points"].values() for p in g.values())
        require(report["risk_isqrt_entered"] == report["risk_isqrt_returned"] == 12,
                "fixed twelve risk-point evaluations")
        require(report["saved_loads"]["new_tensor_loads"] == 0
                and all(x["load"]["load_entered"] is True and x["load"]["load_returned"] is True
                        for x in report["replays"]["checkpoints"].values()),
                "two actual checkpoint loads and prior saved-word identities")
        require(report["replays"]["actual_work"] == SUCCESS_WORK, "fixed complete forward work")
        report.update(status="COMPLETE", current_stage=None, weights_frozen_before_test=True,
                      machine_output_validation_complete=True,
                      same_source_old_and_new_predictions_reproduced=True,
                      source_and_input_checks_are_in_outer_worker=True,
                      forward_cost_includes_both_branches=True, monetary_fee_tariff_supplied=False,
                      timers_are_nested_do_not_add_to_owner_wall=True)
    except BaseException as error:
        primary = error
        report.update(status="FAILED", first_error=failure(error))
    finally:
        if torch is not None:
            report["runtime_after"] = {}
            try:
                torch_runtime(journal=report["runtime_after"])
            except BaseException as error:
                if primary is None:
                    primary = error
                    report.update(status="FAILED", first_error=failure(error))
                else:
                    report["secondary_errors"].append(dict(scope="runtime_after", **failure(error)))
        if evidence is not None:
            try:
                evidence.close(primary)
            except BaseException as error:
                if primary is None:
                    primary = error
                    report.update(status="FAILED", first_error=failure(error))
                else:
                    report["secondary_errors"].append(dict(scope="artifact_close", **failure(error)))
        report["ended_ns"] = time.monotonic_ns()
    if primary is not None:
        raise primary
    return report["comparisons"]

