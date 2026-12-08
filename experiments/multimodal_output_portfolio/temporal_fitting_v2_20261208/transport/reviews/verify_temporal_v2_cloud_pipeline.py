"""Root static/transport check of the finite pipeline; never allocates compute."""

import ast
import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import zlib

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "runtime/temporal_fitting_v2"
EXPECTED_TRANSPORT = "34db241823bad42dce08e68d33a88d61a8ed9952beeae52126771c29a8e70455"
EXPECTED_DRIVER = "83548cf833e47bcd45023f6769e1398994c777427ada8179d2a9853a3e35bde7"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    assert sys.dont_write_bytecode
    raw_transport = (HERE / "cloud_transport_v1.py").read_bytes()
    raw_driver = (HERE / "serial_driver_v1.py").read_bytes()
    assert sha(raw_transport) == EXPECTED_TRANSPORT and sha(raw_driver) == EXPECTED_DRIVER
    spec = importlib.util.spec_from_file_location("root_review_temporal_driver", HERE / "serial_driver_v1.py")
    driver = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(driver)
    transport = driver.transport
    assert "torch" not in sys.modules
    protocol_path = ROOT / "experiments/temporal_fitting_v2/TEMPORAL_V2_PROTOCOL.json"
    bundle_path = ROOT / "experiments/temporal_fitting_v2/temporal_fitting_source_v2.tar.xz"
    protocol = json.loads(protocol_path.read_bytes())
    steps = transport.steps(protocol)
    assert len(steps) == 273 and [s["index"] for s in steps] == list(range(273))
    assert [s["role"] for s in steps[:7]] == ["kernel", "tests", "ancestor", "ancestor", "ancestor", "ancestor", "qualification-collect"]
    training = steps[7:47]
    assert len(training) == 40 and all(s["role"] == "train" for s in training)
    assert sum(s["stop"] - s["start"] for s in training) == 960
    assert {s["run_index"] for s in training} == set(range(24))
    for ri, run in enumerate(protocol["runs"]):
        population = [s for s in training if s["run_index"] == ri]
        assert [s["start"] for s in population] == list(range(0, run["updates"], 24))
        assert [s["stop"] for s in population] == list(range(24, run["updates"] + 1, 24))
        for j, step in enumerate(population):
            assert step["run"] == run and step["predecessor_index"] == (None if not j else population[j - 1]["index"])
    assert steps[47]["role"] == "registry" and steps[272]["role"] == "collect"
    evaluation = steps[48:272]
    assert [(r["model_id"], r["horizon"], r["source_block"]) for r in evaluation] == [(m["model_id"], h, b) for m in protocol["models"] for h in protocol["evaluation"]["horizons"] for b in range(len(protocol["evaluation"]["source_blocks"]))]
    assert len(evaluation) == 224 and len({(r["model_id"], r["horizon"], r["source_block"]) for r in evaluation}) == 224
    assert len(transport.ARTIFACTS) == 32 and transport.ARTIFACTS[:2] == ["NDU_RESULT.json", "SCIENCE_RECEIPT_INDEX.json"]
    assert transport.PART_COUNT == 30 and transport.PART_BYTES == 8388608
    stage = Path("/tmp/hepta-ndu-456586-root-publication/cloud_pipeline_root_preflight_v1")
    prepared = driver.prepare(bundle_path, protocol_path, stage)
    plan = json.loads((stage / "FROZEN_PIPELINE.json").read_bytes())
    entry = (stage / "entry-step-000.py").read_bytes()
    assert len(entry) == prepared["entry_bytes"] == 257644 and len(entry) < 262144
    assert plan["driver_sha256"] == EXPECTED_DRIVER and plan["transport_sha256"] == EXPECTED_TRANSPORT
    tree = ast.parse(entry)
    constants = {}
    for statement in tree.body:
        if isinstance(statement, ast.Assign) and len(statement.targets) == 1 and isinstance(statement.targets[0], ast.Name):
            name = statement.targets[0].id
            if name in ("PAYLOAD_B85", "LIBRARY_B85"):
                constants[name] = ast.literal_eval(statement.value)
            elif name == "CONFIG":
                assert isinstance(statement.value, ast.Call) and ast.unparse(statement.value.func) == "json.loads"
                constants[name] = json.loads(ast.literal_eval(statement.value.args[0]))
    assert base64.b85decode(constants["PAYLOAD_B85"]) == bundle_path.read_bytes()
    assert zlib.decompress(base64.b85decode(constants["LIBRARY_B85"])) == raw_transport
    assert constants["CONFIG"] == driver.base_config(plan, 0)
    fixture = json.loads((HERE / "TRANSPORT_STATIC_REVIEW_V2.json").read_bytes())
    assert fixture["transport_sha256"] == EXPECTED_TRANSPORT and fixture["driver_sha256"] == EXPECTED_DRIVER
    assert fixture["pipeline_steps"] == fixture["exact_role_commands_constructed"] == 273
    assert fixture["formal_TEST_cohorts"] == 224 and fixture["formal_training_chunks"] == 40
    assert fixture["duplicate_claim_exit"] == 75 and fixture["duplicate_all32_artifacts_unchanged"] is True
    assert fixture["Popen_calls"] == fixture["Torch_imports"] == fixture["scientific_requests"] == fixture["optimizer_steps"] == 0
    # CLI flags are checked against the actual sealed parser, not a hand-written surrogate schema.
    science = ROOT / "experiments/temporal_fitting_v2/source_v2/experiments/multimodal_output_portfolio/joint_hepta_20261029/temporal_fitting_run_v2.py"
    parser = ast.parse(science.read_bytes())
    flags = {node.args[0].value for node in ast.walk(parser) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "add_argument" and node.args and isinstance(node.args[0], ast.Constant)}
    required = {"--mode", "--source-manifest", "--source-sha256", "--inputs", "--protocol", "--output", "--qualification", "--qualification-sha256", "--collection", "--collection-sha256", "--registry", "--registry-sha256", "--model-index", "--horizon", "--source-block", "--ancestor-root", "--predecessor", "--predecessor-sha256", "--resume-checkpoint"}
    assert required <= flags
    result = {
        "schema": "hepta.temporal-v2.full-cloud-pipeline-root-review.v1",
        "status": "reviewed_for_one_normal_owned_runtime_execution_subject_to_automatic_gates",
        "source_sha256": transport.SOURCE, "protocol_sha256": transport.PROTOCOL,
        "transport_sha256": EXPECTED_TRANSPORT, "driver_sha256": EXPECTED_DRIVER,
        "pipeline_steps": 273, "same_source_qualification_blocks": 6, "training_chunks": 40,
        "training_runs": 24, "training_updates": 960, "registered_models": 28,
        "TEST_cohorts": 224, "TEST_conditional_tasks": 13440, "TEST_particle_bundles": 53760,
        "TEST_media_files": 215040, "source_code_cap": 262144, "initial_entry_bytes": len(entry),
        "entry_full_payload_and_decoded_transport_bytes_independently_verified": True,
        "plan_checks_before_first_execute": ["exact_managed_account_identity", "source_sha", "600_second_task_limit", "CPU", "all_32_artifacts", "no_automatic_account_rotation", "pristine_effects_receipts", "ready_candidate"],
        "continuation_gates": ["immutable_task_and_controller_claim", "exact_18_field_runtime", "complete_previous_archive_readback", "pinned_same_VM_predecessor_checkpoint", "six_block_qualification", "all_24_endpoints_before_TEST", "every_224_cohort_before_analysis"],
        "normal_transport": "intermediate_account_run_fetch; final_compute_collect_release_only_after_all_273_verified",
        "read_only_transport_attempts_maximum": 3, "scientific_attempts": 1,
        "capacity_gate": "2*24*maximum_of_8_qualification_update_wall_seconds+30<=480; refusal_before_any_formal_claim",
        "large_receipt_transport": "compact_explicit_receipt_index; full_original_receipt_in_complete_tar_with_independent_size_SHA_parse",
        "pure_failure_fixture_is_not_neural_qualification": True,
        "pure_failure_fixture_limits": "writer fixture explicitly mocked local disk free space and injected probe failure; its 0Torch/0Popen counts do not describe actual registry or analysis jobs",
        "root_check_Torch_imports": 0, "root_check_cloud_or_neural_calls": 0,
        "root_check_did_not_repeat_writer_failure_fixture": True,
        "actual_qualification_training_TEST_results_pending": True,
        "reviewer_sha256": sha(Path(__file__).read_bytes()),
    }
    output = ROOT / "audit/TEMPORAL_V2_CLOUD_PIPELINE_ROOT_REVIEW_V1.json"
    with output.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({"result": str(output), "sha256": sha(output.read_bytes()), "steps": len(steps), "initial_entry_bytes": len(entry), "source": transport.SOURCE}))


if __name__ == "__main__":
    main()
