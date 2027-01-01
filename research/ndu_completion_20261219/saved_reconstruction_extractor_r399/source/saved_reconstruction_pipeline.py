"""One validation selection, durable frozen weight, then test-only evaluation."""
from fractions import Fraction as F
from pathlib import Path
import time
from output_mixture_optimizer import maximize_output_mixture
from saved_output_point import evaluate_at
from saved_tensor_io import identity, pin, parse_json, read_pinned, write_json, secondary
from saved_tensor_codec import load_words, torch_runtime
from saved_reconstruction_binding import KINDS, load_bindings, join_pair, private_names, public_names
from saved_reconstruction_words import extract_pair

BETA = F(3602879701896397, 1 << 55)
OPTIMIZER_PIN = dict(bytes=11033,
    sha256="4e780b9476a11f02c300b5aaa64cb29e95899c6934ddfa865f1f4b783073ace8")
MODULES = ("saved_tensor_io.py", "saved_reconstruction_words.py", "saved_tensor_codec.py",
           "saved_reconstruction_binding.py", "output_mixture_optimizer.py",
           "saved_output_point.py", "saved_reconstruction_pipeline.py")


def split_vectors(split, manifest, documents, journal, torch, check):
    journal.update(status="STARTED", split=split, pairs={}, completed_modalities=0)
    try:
        returns = []
        for kind in KINDS:
            check()
            pair = dict(loads={}, join={}, arithmetic={})
            journal["pairs"][kind] = pair
            objects = {}
            for role, prefix in (("input", "HELDOUT_INPUT"), ("initial", "INITIAL"), ("final", "FINAL")):
                name = f"{prefix}.context_ndu.{kind}.{split}.pt"
                row = dict(read={}, codec={})
                pair["loads"][role] = row
                item = manifest["files"][name]
                raw = read_pinned(item["path"], item["pin"], row["read"])
                objects[role] = load_words(raw, role, kind, name, row["codec"], torch)
                row["returned"] = True
                del raw
            join_pair(kind, split, objects["input"], objects["initial"], objects["final"], documents, pair["join"])
            result = extract_pair(kind, objects["input"], objects["initial"], objects["final"], pair["arithmetic"], check)
            pair["returned"] = True
            returns.append(result)
            journal["completed_modalities"] += 1
            del objects
        result = {key: tuple(x for part in returns for x in part[key])
                  for key in ("old_real", "new_real", "diversity", "old_machine", "new_machine")}
        for key in ("old_terminal_residual_bound", "new_terminal_residual_bound"):
            result[key] = max(part[key] for part in returns)
        journal.update(status="COMPLETE", result=result)
        return result
    except BaseException as error:
        journal.update(status="FAILED", first_error=dict(type=type(error).__name__, message=str(error)))
        raise


def weight_from_record(record):
    value = record["weight"]
    if type(value) is not dict or set(value) != {"numerator_hex", "denominator_hex"}:
        raise ValueError("exact persisted weight wire")
    parts = []
    for key in ("numerator_hex", "denominator_hex"):
        word = value[key]
        if type(word) is not str or not 1 <= len(word) <= 20:
            raise ValueError("bounded persisted weight integer")
        number = int(word, 16)
        if hex(number) != word:
            raise ValueError("canonical persisted weight integer")
        parts.append(number)
    if parts[1] <= 0:
        raise ValueError("positive persisted weight denominator")
    out = F(*parts)
    if (out.numerator, out.denominator) != tuple(parts) or not 0 <= out <= 1:
        raise ValueError("reduced persisted unit weight")
    return out


def source_checks(manifest, phase, journal):
    if type(manifest) is not dict:
        raise ValueError("exact extraction manifest dictionary")
    expected = manifest.get("sources")
    if type(expected) is not dict or set(expected) != set(MODULES):
        raise ValueError("complete seven-module source binding")
    if expected["output_mixture_optimizer.py"] != OPTIMIZER_PIN:
        raise ValueError("unchanged optimizer V3")
    base = Path(__file__).parent
    for name in MODULES:
        pin(expected[name])
        row = {}
        journal[name] = row
        read_pinned(base / name, expected[name], row, private=False)


def run_saved_outputs(manifest, output_root, report, wall_seconds=900):
    if type(report) is not dict or report:
        raise ValueError("fresh extraction report")
    if type(wall_seconds) is not int or not 1 <= wall_seconds <= 1800:
        raise ValueError("finite extraction deadline")
    started, deadline = time.monotonic(), time.monotonic() + wall_seconds
    report.update(schema="hepta.saved-reconstruction.extract.v1", status="STARTED", first_error=None,
        secondary_errors=[], source_before={}, source_after={}, bindings={}, after_inputs={}, splits={},
        validation_optimizer={}, validation_optimizer_entered=0, validation_optimizer_returned=0,
        test_point_evaluations={}, test_point_entered=0, test_point_returned=0,
        selection_write={}, selection_read={}, torch_import_entered=False, torch_import_returned=False,
        tensor_deserialization_expected=12, model_forward_calls=0, model_restore_calls=0,
        original_training_replays=0, H_calls=0, provider_calls=0, ordinary_ref_writes=0,
        pristine_confirmation=False, actual_mixed_machine_output_admitted=False,
        physical_costs_admitted=False, population_improvement_claimed=False)

    def check():
        if time.monotonic() > deadline:
            raise TimeoutError("bounded saved-output extraction deadline")

    result, primary = None, None
    try:
        source_checks(manifest, "before", report["source_before"])
        root = Path(output_root)
        if not root.is_absolute():
            raise ValueError("absolute new output root")
        root.mkdir(mode=0o700, parents=False, exist_ok=False)
        report["output_root"] = str(root)
        documents = load_bindings(manifest, report["bindings"])
        check()
        report["torch_import_entered"] = True
        report["runtime_recheck"] = {}
        torch = torch_runtime(journal=report["runtime_recheck"])
        report.update(torch_import_returned=True, torch_version=str(torch.__version__))
        validation_journal = {}
        report["splits"]["validation"] = validation_journal
        validation = split_vectors("validation", manifest, documents, validation_journal, torch, check)
        check()
        report["validation_optimizer_entered"] += 1
        selected = maximize_output_mixture(validation["old_real"], validation["new_real"],
            validation["diversity"], BETA, report["validation_optimizer"], iterations=32, precision=64)
        report["validation_optimizer_returned"] += 1
        report["selected_result"] = selected
        selection = dict(schema="hepta.saved-reconstruction.frozen-weight.v1", run_identity=manifest["run_identity"],
            producer_identity=manifest["producer_identity"], selection_split="validation", weight=selected["weight"],
            beta=BETA, delta=F(1), source_pins=manifest["sources"],
            validation_input_pins={name: item["pin"] for name, item in manifest["files"].items() if ".validation." in name},
            optimizer_result=selected, test_reselection_allowed=False)
        selection_path = root / "SELECTED_WEIGHT.json"
        selection_pin = write_json(selection_path, selection, report["selection_write"], cap=4 * 1024 * 1024)
        report["selection_pin"] = selection_pin
        persisted = parse_json(read_pinned(selection_path, selection_pin, report["selection_read"]))
        weight = weight_from_record(persisted)
        if weight != selected["weight"] or persisted["test_reselection_allowed"] is not False:
            raise ValueError("same successfully persisted selection")
        # Test words are decoded only after the selection file and its directory are durable.
        check()
        test_journal = {}
        report["splits"]["test"] = test_journal
        test = split_vectors("test", manifest, documents, test_journal, torch, check)
        values = {}
        report["test_values"] = values
        for name, point in (("old", F(0)), ("new", F(1)), ("mixture", weight)):
            check()
            journal = {}
            report["test_point_evaluations"][name] = journal
            report["test_point_entered"] += 1
            values[name] = evaluate_at(test["old_real"], test["new_real"], test["diversity"], BETA, point, journal)
            report["test_point_returned"] += 1
        residual_bounds = {split: {key: data[key] for key in
                          ("old_terminal_residual_bound", "new_terminal_residual_bound")}
                           for split, data in (("validation", validation), ("test", test))}
        comparisons = {}
        report["comparisons"] = comparisons
        for split, data, intervals in (("validation", validation, selected["values"]), ("test", test, values)):
            comparisons[split] = dict(
                exact_real_gain_lower=intervals["mixture"]["lower"] - max(intervals["old"]["upper"], intervals["new"]["upper"]),
                exact_mix_vs_saved_machine_endpoint_lower=intervals["mixture"]["lower"] - max(
                    intervals["old"]["upper"] + data["old_terminal_residual_bound"],
                    intervals["new"]["upper"] + data["new_terminal_residual_bound"]))
        result = dict(weight=weight, beta=BETA, delta=F(1), residual_bounds=residual_bounds,
                      comparisons=comparisons, test_weight_reoptimized=False, fees_included=False,
                      value_unit="exact real variance-F on lifted saved words; not original float H objective")
        report["prepared_result"] = result
        check()
    except BaseException as error:
        primary = error
        report["first_error"] = dict(type=type(error).__name__, message=str(error)[:2048])
    finally:
        try:
            source_checks(manifest, "after", report["source_after"])
        except BaseException as error:
            secondary(report, "source_after", error)
            if primary is None:
                primary = error
                report["first_error"] = dict(type=type(error).__name__, message=str(error)[:2048])
        files = manifest.get("files", {}) if type(manifest) is dict else {}
        for name in private_names() + public_names():
            if name not in files:
                continue
            row = {}
            report["after_inputs"][name] = row
            try:
                read_pinned(files[name]["path"], files[name]["pin"], row)
            except BaseException as error:
                secondary(report, "input_after:" + name, error)
                if primary is None:
                    primary = error
                    report["first_error"] = dict(type=type(error).__name__, message=str(error)[:2048])
        report["elapsed_seconds"] = time.monotonic() - started
        if primary is None and time.monotonic() > deadline:
            primary = TimeoutError("final saved-output deadline")
            report["first_error"] = dict(type=type(primary).__name__, message=str(primary))
        report["status"] = "COMPLETE" if primary is None and result is not None else "FAILED"
    if primary is not None:
        raise primary
    return result
