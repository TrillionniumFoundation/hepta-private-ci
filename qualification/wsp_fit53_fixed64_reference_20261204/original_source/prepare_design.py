"""Bind existing models and source, and seal the prospective design without drawing."""
import ast
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parents[1]
RECOVERY = WORKSPACE / "neuron_audit/fit53_generator_recovery_20261204"


def pin(path):
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def rawwords(value):
    if isinstance(value, list):
        return b"".join(rawwords(x) for x in value)
    return struct.pack("<d", value)


def write_new(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with (ROOT / name).open("xb") as stream:
        stream.write(raw)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    modelset_path = WORKSPACE / "wsp_q147_compiler_20261204/fixed_variants/MODEL_SET.json"
    assert pin(modelset_path)["sha256"] == "8e890e88c64a2051f0b9960a34952386d677bd58eb5ba1cca188df44f77996b6"
    modelset = json.loads(modelset_path.read_bytes())
    assert modelset["new_fits"] == 0 and modelset["candidate_selection_since_anchor"] is False
    models = list(modelset["models"])
    for label, path, expected in [
        ("derived_q_gradient_b", WORKSPACE / "neuron_audit/fit53_b49_gradient_20261204/CANDIDATE_MODEL.json", "a092c848989fd605232617044e648365a6e4dcf9cda29a09682c834fa71d7707"),
        ("gradient_q_compiled_b", WORKSPACE / "neuron_audit/fit53_q147_gradient_20261204/CANDIDATE_MODEL.json", "a1a40894a3f6ebc4f8e311967f476ed26bdc046ef01c56df0e32000498775b1f"),
    ]:
        p = pin(path)
        assert p["sha256"] == expected
        models.append({"label": label, **p})
    assert len(models) == 8 and len({m["label"] for m in models}) == 8
    artifacts = {"model_set": pin(modelset_path)}
    reference = None
    for model in models:
        path = Path(model["path"])
        p = pin(path)
        assert p["sha256"] == model["sha256"] and p["bytes"] == model["bytes"]
        artifacts["model_" + model["label"]] = p
        value = json.loads(path.read_bytes())
        if reference is None:
            reference = value
        assert rawwords(value["network"]["w1"]) == rawwords(reference["network"]["w1"])
        assert rawwords(value["network"]["b1"]) == rawwords(reference["network"]["b1"])
        assert {k: v for k, v in value.items() if k != "network"} == {k: v for k, v in reference.items() if k != "network"}
    sources = {
        "environment_reference": RECOVERY / "truth_reference/ENVIRONMENT_REFERENCE.json",
        "environment_binding": RECOVERY / "truth_reference/PACKET_BINDING.json",
        "truth_tables": RECOVERY / "truth_reference/truth_transitions.npz",
        "original_protocol": RECOVERY / "original_training_source/joint_protocol.json",
        "original_sampler": RECOVERY / "original_training_source/joint_data.py",
        "original_law": RECOVERY / "original_training_source/joint_law.py",
        "original_task": RECOVERY / "original_training_source/joint_task.py",
        "decoder_source": RECOVERY / "original_training_source/decoder_task.py",
        "known_schedule_hashes": RECOVERY / "historical_schedule_inputs/KNOWN_SCHEDULE13_UNION.json",
        "historical_schedule_audit": RECOVERY / "HISTORICAL_SCHEDULE_AUDIT.json",
        "baseline_lineage_audit": RECOVERY / "BASELINE_LINEAGE_AUDIT.json",
    }
    for name, path in sources.items():
        artifacts[name] = pin(path)
    assert artifacts["environment_reference"]["sha256"] == "776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7"
    assert artifacts["known_schedule_hashes"]["sha256"] == "69afe89f4e2106ef4418d7dfbb8ecadcdcdf412fb99e514947e753d4965b1ecc"
    code_names = ("prepare_design.py", "sample_once.py", "fixed_statistics.py",
                  "execution_validation.py", "new_schedule_readback.py", "evaluate_once.py", "prepare_execution.py")
    for name in code_names:
        ast.parse((ROOT / name).read_bytes(), filename=name)
    from fixed_statistics import proof_constants
    constants = proof_constants()
    binding = {"schema": "hepta-fit53-fixed-new-schedule-input-binding-v1",
               "artifacts": artifacts, "model_order": [m["label"] for m in models],
               "model_sha256": {m["label"]: m["sha256"] for m in models},
               "model_encoder_and_all_non_network_fields_identical": True,
               "new_model_combinations_constructed": 0, "new_fits": 0,
               "reference_reader_qualified_by_this_design": False,
               "candidate_quality_not_read_by_preparation": True}
    write_new("INPUT_BINDING.json", binding)
    write_new("MATHEMATICAL_CONSTANTS.json", constants)
    names = ["PLAN.md", "INDEPENDENT_REVIEW.md", *code_names, "INPUT_BINDING.json", "MATHEMATICAL_CONSTANTS.json"]
    seal = {"schema": "hepta-fit53-new-schedule-prospective-design-seal-v1",
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "status": "design_sealed_awaiting_qualified_reader_execution_freeze",
            "files": {name: {k: v for k, v in pin(ROOT / name).items() if k != "path"} for name in names},
            "entropy_calls": 0, "new_schedules_drawn": 0, "policy_or_DP_calls": 0,
            "candidate_fits": 0, "authorized_draw_count_after_execution_freeze": 1}
    result = write_new("DESIGN_SEAL.json", seal)
    print(json.dumps({"design_seal": result, "models": len(models), "bound_artifacts": len(artifacts),
                      "entropy_calls": 0, "policy_or_DP_calls": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
