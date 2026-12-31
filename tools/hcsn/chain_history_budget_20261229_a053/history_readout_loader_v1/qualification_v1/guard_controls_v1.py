"""Fixed pre-numerical consumer controls; no loader or numerical readout."""
from pathlib import Path
import hashlib
import importlib.util
import json
import os
import sys
import traceback

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "actual-v1/controls"
CANDIDATE = ROOT / "candidate/tools/hcsn/chain_history_budget_20261229_a053/history_readout_loader_v1/consume_saved_history.py"
CHECKS = 0


def need(condition, message):
    global CHECKS
    CHECKS += 1
    if not bool(condition):
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def retain(path, raw):
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def report(name, value):
    retain(OUT / name, (json.dumps(value, indent=2, allow_nan=False) + "\n").encode())


def main():
    plan_raw = (ROOT / "RUN_PLAN_V1.json").read_bytes()
    plan = json.loads(plan_raw)
    for item in plan["inputs"]:
        path = ROOT / item["path"]
        need(path.is_file() and not path.is_symlink()
             and pin(path.read_bytes()) == item["pin"], "frozen pre-control identity")
    need(plan["software_controls"] == 8 and plan["numerical_consumer_calls"] == 1,
         "fixed qualification counts")
    source = CANDIDATE.read_bytes()
    source_pin = next(item["pin"] for item in plan["inputs"]
                      if item["path"] == str(CANDIDATE.relative_to(ROOT)))
    need(pin(source) == source_pin, "complete original consumer source")
    spec = importlib.util.spec_from_file_location("_a053_consumer_controls_v1", CANDIDATE)
    module = importlib.util.module_from_spec(spec)
    exec(compile(source, str(CANDIDATE), "exec"), module.__dict__)
    need(CANDIDATE.read_bytes() == source, "consumer source unchanged during source import")
    fixtures = OUT / "fixtures"
    fixtures.mkdir()
    controls = []
    originals = {
        "task_archive": ROOT / "inputs/TASK_EDIT_RESULTS.zip",
        "field_archive": ROOT / "inputs/V32_FIELDS.npz",
        "selection": ROOT / "inputs/V34_SELECTION.json",
        "reference_plain": ROOT / "inputs/V36_ROWS.json",
        "reference_gzip": ROOT / "inputs/V36_ROWS.published.json.gz",
    }

    for name in ("reference_plain", "reference_gzip"):
        raw = module.read_original(originals[name], (module.PIN[name],))
        reference = module.decode_reference(raw)
        need(reference["row_count"] == len(reference["rows"]) == 1536,
             "supported reference decoding")
        controls.append({"name": name + "_accepted", "accepted": True,
                         "source_pin": pin(raw), "rows": 1536,
                         "loader_load_calls": 0, "numerical_readout_calls": 0})
    counters = {"read_original": 0, "decode_reference": 0,
                "stored_features": 0, "load_fixed_module": 0}
    original_read = module.read_original
    def counted_read(*args, **kwargs):
        counters["read_original"] += 1
        return original_read(*args, **kwargs)
    def blocked(name):
        def reject(*args, **kwargs):
            counters[name] += 1
            raise AssertionError("control crossed pre-numerical boundary: " + name)
        return reject
    saved = {name: getattr(module, name) for name in counters}
    module.read_original = counted_read
    for name in ("decode_reference", "stored_features", "load_fixed_module"):
        setattr(module, name, blocked(name))
    original_argv = sys.argv
    specifications = (
        ("task_archive_wrong_identity", "task_archive", "--task-archive", 1),
        ("field_archive_wrong_identity", "field_archive", "--field-archive", 2),
        ("selection_wrong_identity", "selection", "--selection", 3),
        ("reference_plain_wrong_identity", "reference_plain", "--reference-rows", 4),
        ("reference_gzip_wrong_identity", "reference_gzip", "--reference-rows", 4),
        ("existing_output_not_overwritten", None, None, 0),
    )
    try:
        for name, role, flag, expected_reads in specifications:
            for counter in counters:
                counters[counter] = 0
            output = fixtures / (name + ".output")
            argv = [str(CANDIDATE), "--task-archive", str(originals["task_archive"]),
                    "--field-archive", str(originals["field_archive"]),
                    "--selection", str(originals["selection"]),
                    "--reference-rows", str(originals["reference_gzip"]),
                    "--output", str(output)]
            fixture_pin = None
            sentinel = b"a053 existing output: must stay byte-identical\n"
            if role is not None:
                raw = originals[role].read_bytes()
                wrong = bytes((raw[0] ^ 1,)) + raw[1:]
                need(len(wrong) == len(raw) and pin(wrong) != pin(raw),
                     "same-length wrong-identity fixture")
                path = fixtures / (name + ".input")
                retain(path, wrong)
                fixture_pin = pin(wrong)
                argv[argv.index(flag) + 1] = str(path)
                expected_error = "unsupported original input identity"
            else:
                retain(output, sentinel)
                expected_error = "output must be new; no implicit retry or overwrite"

            sys.argv = argv
            try:
                module.main()
            except module.ConsumptionError as error:
                need(str(error) == expected_error, "exact expected entry rejection")
                observed_error = str(error)
            else:
                raise ValueError("control failed to reject: " + name)
            need(counters == {"read_original": expected_reads, "decode_reference": 0,
                              "stored_features": 0, "load_fixed_module": 0},
                 "rejection precedes decoders, loader and numerical calls")
            if role is None:
                need(output.read_bytes() == sentinel, "existing output remains unchanged")
            else:
                need(not output.exists() and not output.is_symlink(), "no rejected output")
                need(path.read_bytes() == wrong, "fixture is unchanged")
            controls.append({"name": name, "accepted": False, "expected_error": expected_error,
                             "observed_error": observed_error, "counters": dict(counters),
                             "fixture_pin": fixture_pin, "output_untouched": True,
                             "numerical_readout_calls": 0})
    finally:
        sys.argv = original_argv
        for name, function in saved.items():
            setattr(module, name, function)
    need(len(controls) == 8, "fixed eight controls")
    need((ROOT / "RUN_PLAN_V1.json").read_bytes() == plan_raw, "original plan unchanged")
    for item in plan["inputs"]:
        path = ROOT / item["path"]
        need(path.is_file() and not path.is_symlink()
             and pin(path.read_bytes()) == item["pin"], "frozen post-control identity")
    result = {
        "schema": "a053.readonly-consumer.pre-numerical-controls.v1",
        "qualification_pass": True, "software_controls": 8,
        "accepted_reference_controls": 2, "entry_rejections": 6,
        "loader_load_calls": 0, "numerical_readout_calls": 0,
        "controls": controls, "originals_unchanged": True,
        "predicate_count": CHECKS, "predicate_count_is_not_experiment_count": True,
        "source_binding_is_execution_attestation": False,
        "new_trajectories": 0, "new_seeds": 0, "Owner_calls": 0,
        "automatic_adoption": False, "automatic_retry": False,
    }
    report("RESULTS.json", result)
    print(json.dumps({"qualification_pass": True, "software_controls": 8,
                      "numerical_readout_calls": 0}), flush=True)


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        report("FAILURE.json", {"type": type(error).__name__, "error": str(error),
                               "traceback": traceback.format_exc(), "automatic_retry": False})
        raise
