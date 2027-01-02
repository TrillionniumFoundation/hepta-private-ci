"""The original Predictor/ContextStream/Meter path, with returned-output capture."""
from pathlib import Path
import importlib
import struct
import sys
import time
from machine_checkpoint import load_checkpoint, restore
from machine_mix_common import require, failure

KINDS = ("image", "speech")
NATURAL = "research/ndu_portfolio_continuation_20261229/natural_inputs"
SUCCESS_WORK = dict(prediction_attempts=32, prediction_completed=32,
                    dense_macs=170590208, block_events=23552, output_bytes=4997120,
                    model_backward_attempts=0, model_backward_completed=0)


def import_original(repo, report):
    report.update(status="STARTED", imports=[])
    root = Path(repo).resolve()
    natural = root / NATURAL
    paths = (natural / "global_ndu_training_round_v1", natural / "content_ndu_gradient_v1")
    require(all(name not in sys.modules for name in
                ("training_models", "training_meter", "context_stream", "model_data",
                 "prepare_train_batch4", "image_models", "speech_models", "text_models",
                 "natural_text_frozen_hcsn")), "fresh original scientific module namespace")
    for path in paths:
        sys.path.insert(0, str(path))
    modules = {}
    for name in ("training_models", "training_meter", "model_data"):
        row = dict(name=name, entered=True, returned=False)
        report["imports"].append(row)
        module = importlib.import_module(name)
        row.update(returned=True, path=str(Path(module.__file__).resolve()))
        expected = paths[1] if name == "model_data" else paths[0]
        require(Path(module.__file__).resolve() == expected / (name + ".py"),
                "original imported module path")
        modules[name] = module
    model_modules, types = modules["model_data"].module_types(root)
    report["module_type_loader_returned"] = True
    for name in ("context_stream", "prepare_train_batch4", "image_models",
                 "speech_models", "text_models", "natural_text_frozen_hcsn.config",
                 "natural_text_frozen_hcsn.model"):
        module = sys.modules[name]
        report["imports"].append(dict(name=name, path=str(Path(module.__file__).resolve()),
                                      imported_by_original_chain=True))
    report["status"] = "COMPLETE"
    return modules, model_modules, types


def construct_pair(docs, original, model_modules, types, torch, report):
    report.update(status="STARTED", modalities={}, returned_models=0)
    predictors = {}
    before_rng = torch.get_rng_state().clone()
    for kind in KINDS:
        row = dict(started_ns=time.monotonic_ns(), entered=True, returned=False)
        report["modalities"][kind] = row
        with torch.random.fork_rng(devices=[]):
            model = model_modules[kind].make_model("hcsn_state", types).double().eval()
            predictor = original.Predictor(kind, "context", model)
        row["returned"] = True
        report["returned_models"] += 1
        row["model_configuration"] = model.configuration
        require(model.configuration == docs[kind + ".config.json"]["model"],
                "same original model architecture")
        row["parameter_manifest"] = model_modules[kind].parameter_manifest(model)
        row["derived_runtime_scalars"] = [
            dict(layer=i, residual_scale_hex=block.residual_scale.hex(),
                 little_endian_binary64=struct.pack("<d", block.residual_scale).hex(),
                 current_replay_observation_only=True, old_missing_word_not_backfilled=True)
            for i, block in enumerate(model.stem.blocks)]
        predictors[kind] = predictor
        row["ended_ns"] = time.monotonic_ns()
    require(torch.equal(before_rng, torch.get_rng_state()), "constructor preserves caller RNG")
    require(len(original.parameters(predictors)) == 48 and not original.buffers(predictors),
            "same complete 48 parameter architecture")
    report.update(status="COMPLETE", configuration=original.configuration(predictors),
                  restored_checkpoint_weights_not_constructor_random_values=True)
    return predictors


class CapturedPredictor:
    """Invoke the original method exactly once, retain its return before Meter checks."""
    def __init__(self, core, torch, evidence):
        self.core, self.torch, self.evidence = core, torch, evidence
        self.model, self.head = core.model, core.head
        self.architecture = core.architecture
        self.active = None
        self.raw = None

    def forward(self, x, lengths, generation):
        row = self.active
        require(type(row) is dict and row["body_entered"] is False, "one active model body")
        row.update(body_entered=True, body_started_ns=time.monotonic_ns())
        value = self.core.forward(x, lengths, generation)
        row.update(body_returned=True, body_returned_ns=time.monotonic_ns(), output_capture={})
        self.raw = self.evidence.capture(self.torch, value, row["artifact_name"], row["output_capture"])
        return value


def flat_data(data):
    return {kind + "." + name: tensor for kind in KINDS
            for name, tensor in data[kind].items() if name != "rows" and tensor is not None}


def replay_phase(phase, predictors, data, saved, original, meter_module,
                 budget, torch, evidence, report):
    report.update(status="STARTED", branches={}, close_errors=[])
    proxies = {kind: CapturedPredictor(predictors[kind], torch, evidence) for kind in KINDS}
    meter = meter_module.Meter(proxies, budget, evidence)
    primary = None
    result = {}
    try:
        for kind in KINDS:
            branch = dict(kind=kind, phase=phase, started_ns=time.monotonic_ns(),
                          calls=[], work_before=dict(budget.actual))
            report["branches"][kind] = branch
            source, target, lengths = (data[kind][x] for x in ("source", "target", "lengths"))
            fence_started = time.monotonic_ns()
            fence = original.Fence(predictors, flat_data(data), "machine-mix-replay." + phase + "." + kind)
            branch["fence"] = dict(started_ns=fence_started, constructed_ns=time.monotonic_ns(),
                                   replay_generation=fence.generation,
                                   original_saved_generation=saved[kind][phase]["generation"])
            outputs, ys, losses, actual_words = [], [], [], []
            with torch.no_grad():
                for start in range(0, 64, 8):
                    evidence.guard()
                    require(budget.actual["prediction_attempts"] < 32, "fixed 32 prediction cap")
                    row = dict(start=start, batch=8, method_entered=False, method_returned=False,
                               body_entered=False, body_returned=False,
                               artifact_name=phase + "." + kind + "." + str(start // 8) + ".bin",
                               started_ns=time.monotonic_ns())
                    branch["calls"].append(row)
                    fence.check()
                    proxies[kind].active = row
                    proxies[kind].raw = None
                    row["method_entered"] = True
                    output = meter.predict(kind, source[start:start + 8],
                        None if lengths is None else lengths[start:start + 8], fence.generation,
                        "machine-mix-replay." + phase + "." + kind + "." + str(start))
                    row.update(method_returned=True, method_returned_ns=time.monotonic_ns())
                    raw = proxies[kind].raw
                    actual_words.append(raw)
                    row["prediction_retained_before_whole_comparison"] = True
                    row["terminal"] = dict(entered=True, returned=False, started_ns=time.monotonic_ns())
                    y, loss = original.terminal(kind, output, target[start:start + 8],
                                               None if lengths is None else lengths[start:start + 8])
                    row["terminal"].update(returned=True, returned_ns=time.monotonic_ns())
                    yraw, lraw = original.tensor_bytes(y), original.tensor_bytes(loss)
                    row["terminal"].update(y_bytes=yraw, mse_bytes=lraw)
                    row["terminal"]["retained_before_whole_comparison"] = True
                    outputs.append(output)
                    ys.append(y)
                    losses.append(loss)
                    fence.check()
                    row["ended_ns"] = time.monotonic_ns()
                    require(all(budget.actual[k] <= v for k, v in SUCCESS_WORK.items()),
                            "fixed inference work upper bounds")
            branch["closing_fence_started_ns"] = time.monotonic_ns()
            fence.check(content=True)
            branch["closing_fence_ended_ns"] = time.monotonic_ns()
            result[kind] = dict(reconstruction=torch.cat(outputs), y=torch.cat(ys),
                                loss=torch.cat(losses), raw=b"".join(actual_words))
            whole = dict(rows=list(range(64)), comparison_order=[
                "reconstruction", "continuation", "per_example_mse"], completed=[], current=None)
            branch["whole_saved_word_comparison"] = whole
            for field, value in (("reconstruction", result[kind]["reconstruction"]),
                                 ("continuation", result[kind]["y"]),
                                 ("per_example_mse", result[kind]["loss"])):
                actual = original.tensor_identity(value)
                expected = saved[kind][phase]["identities"][field]
                witness = dict(field=field, actual=actual, expected=expected)
                whole["current"] = witness
                require(actual == expected, "fresh whole original words equal prior actual codec identity")
                whole["completed"].append(witness)
                whole["current"] = None
            result[kind]["y_raw"] = original.tensor_bytes(result[kind]["y"])
            result[kind]["loss_raw"] = original.tensor_bytes(result[kind]["loss"])
            whole.update(status="COMPLETE", row_order_bound_to_original=True,
                         byte_identity_is_whole_tensor_not_unobserved_batch_hash=True)
            branch.update(status="COMPLETE", ended_ns=time.monotonic_ns(),
                          work_after=dict(budget.actual),
                          work_delta={k: budget.actual[k] - branch["work_before"][k] for k in budget.actual},
                          concatenated_output_copy_bytes=len(result[kind]["raw"]),
                          branch_wall_is_not_pure_model_time=True)
        report["status"] = "COMPLETE"
        return result
    except BaseException as error:
        primary = error
        report.update(status="FAILED", first_error=failure(error))
        raise
    finally:
        report["actual_work_at_exit"] = dict(budget.actual)
        for branch in report.get("branches", {}).values():
            if "work_after" not in branch:
                branch.update(status="FAILED_OR_INTERRUPTED", ended_ns=time.monotonic_ns(),
                              work_after=dict(budget.actual),
                              work_delta={k: budget.actual[k] - branch["work_before"][k]
                                          for k in budget.actual})
        try:
            meter.close()
            report["meter_handles_closed"] = True
        except BaseException as error:
            report["close_errors"].append(failure(error))
            if primary is None:
                raise


def run_replays(raw, saved, data, docs, modules, model_modules, types,
                torch, evidence, report):
    report.update(status="STARTED", construction={}, checkpoints={}, phases={},
                  model_forward_entered=0, model_forward_returned=0)
    original = modules["training_models"]
    predictors = construct_pair(docs, original, model_modules, types, torch, report["construction"])
    budget = modules["training_meter"].Budget()
    result = {}
    primary = None
    arm = docs["TRAINING_RESULT.json"]["arms"][0]
    try:
        for phase, filename in (("initial", "GRADIENT_POINT.context_ndu.pt"),
                                ("final", "CURRENT.context_ndu.pt")):
            evidence.guard()
            child = dict(load={}, restore={})
            report["checkpoints"][phase] = child
            expected = arm[phase + "_parameter_identities"]
            models = load_checkpoint(raw[filename], phase, expected, child["load"], torch)
            expected_generation = arm["updates"][0]["generation" if phase == "initial" else "final_generation"]
            require(child["load"]["generation"] == expected_generation, "same checkpoint generation receipt")
            restore(models, predictors, expected, child["restore"], original, torch)
            del models
            phase_row = {}
            report["phases"][phase] = phase_row
            result[phase] = replay_phase(phase, predictors, data, saved, original,
                modules["training_meter"], budget, torch, evidence, phase_row)
        require(budget.actual == SUCCESS_WORK, "complete actual 32-B8 work identity")
        report.update(status="COMPLETE", actual_work=dict(budget.actual))
        return result, original
    except BaseException as error:
        primary = error
        report.update(status="FAILED", first_error=failure(error))
        raise
    finally:
        calls = [x for phase in report["phases"].values()
                 for branch in phase.get("branches", {}).values() for x in branch.get("calls", [])]
        report["model_forward_entered"] = sum(x["body_entered"] for x in calls)
        report["model_forward_returned"] = sum(x["body_returned"] for x in calls)
        report["prediction_method_entered"] = sum(x["method_entered"] for x in calls)
        report["prediction_method_returned"] = sum(x["method_returned"] for x in calls)
        report["actual_work"] = dict(budget.actual)
        try:
            report["closing_parameter_identities"] = original.value_identity(predictors)
            if primary is None:
                require(report["closing_parameter_identities"] == arm["final_parameter_identities"],
                        "closing fixed final checkpoint")
        except BaseException as error:
            report.setdefault("secondary_errors", []).append(dict(scope="closing_parameters", **failure(error)))
            if primary is None:
                raise

