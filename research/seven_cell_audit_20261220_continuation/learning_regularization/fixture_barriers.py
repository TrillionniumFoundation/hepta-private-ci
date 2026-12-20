"""Functional phase-consumption checks on explicitly synthetic receipt files."""

import sys
import types

from reg_barriers import check_inputs, phase_receipt, publish_final, require_final
from reg_io import read, sha, write
from reg_origins import validate_imports


def run(output, root):
    directory = output / "receipt_contract_fixture"
    directory.mkdir()
    records = []

    def rejected(name, action):
        try:
            action()
        except (ValueError, KeyError, FileNotFoundError) as error:
            records.append({"name": name, "rejected": True, "error": repr(error)})
            write(directory / (name + ".json"), records[-1])
        else:
            raise AssertionError("incomplete or changed receipt accepted: " + name)

    fake = directory / "synthetic_phase"
    pin = "0" * 64
    write(fake / "PROTOCOL.json", {"fixture_only": True, "formal_samples": 0})
    phase = fake / "PHASE_RUNS" / "seal-fit"
    intent_pin = write(
        phase / "INTENT.json",
        {
            "phase": "seal-fit",
            "source_pin": pin,
            "fit_pin": None,
            "calibration_pin": None,
        },
    )
    prepared = {
        "prepared_path": "PROPOSED_FIT_SEAL.json",
        "prepared_pin": write(
            fake / "PROPOSED_FIT_SEAL.json", {"status": "prepared", "source_pin": pin}
        ),
    }
    artifact = publish_final(fake, "seal-fit", "seal-fit", intent_pin, prepared)

    def action():
        return require_final(fake, "FIT_SEAL.json", artifact["sha256"], "seal-fit", pin)

    rejected("final_file_without_original_phase_result", action)
    receipt = {
        "status": "completed",
        "phase": "seal-fit",
        "source_pin": pin,
        "protocol_sha256": sha(fake / "PROTOCOL.json"),
        "intent_pin": intent_pin,
        "postchecks": {"source": "passed", "origins": "passed", "upstream": "passed"},
        "artifact": artifact,
        "value": prepared,
    }
    write(phase / "RESULT.json", receipt)
    action()
    records.append({"name": "original_phase_and_provisional_bound", "accepted": True})
    write(phase / "FAILURE.json", {"fixture_only": True, "status": "failed"})
    rejected("failed_phase_with_surviving_formal_file", action)
    rejected(
        "failed_original_receipt",
        lambda: phase_receipt(fake, "seal-fit", "seal-fit", pin),
    )

    upstream = directory / "upstream"
    original_pin = write(upstream / "INPUT.json", {"value": 1, "fixture_only": True})
    snapshot = {
        "files": {
            "INPUT.json": {
                "bytes": (upstream / "INPUT.json").stat().st_size,
                "sha256": original_pin,
            }
        },
        "trees": {},
        "fit_phase_names": None,
    }
    check_inputs(upstream, snapshot)
    (upstream / "INPUT.json").write_text('{"value": 2, "fixture_only": true}\n')
    rejected("changed_upstream_bytes", lambda: check_inputs(upstream, snapshot))

    manifest = read(root / "SOURCE_MANIFEST.json")
    module_name = "hepta_pred1.foreign_origin_fixture"
    if module_name in sys.modules:
        raise ValueError("unexpected preexisting fixture module")
    foreign = types.ModuleType(module_name)
    foreign.__file__ = str(directory / "FOREIGN.py")
    sys.modules[module_name] = foreign
    try:
        rejected(
            "unknown_external_project_module", lambda: validate_imports(root, manifest)
        )
    finally:
        del sys.modules[module_name]
    validate_imports(root, manifest)
    result = {
        "fixture_only": True,
        "scientific_samples": 0,
        "new_native_calls": 0,
        "records": records,
        "scope": "Receipt and import-origin functions; synthetic records never enter formal phase registry.",
    }
    result["result_pin"] = write(directory / "RESULT.json", result)
    return result
