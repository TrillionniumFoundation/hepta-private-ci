"""Independent byte/population/AST admission review; never imports Torch."""

import ast
import copy
from dataclasses import asdict
import hashlib
import importlib
import json
from pathlib import Path
import sys
import tarfile
import time

ROOT = Path(__file__).resolve().parents[2]
STUDY = ROOT / "experiments/action_conditional_cv_v1"
SOURCE = STUDY / "source_v1"
MODULE = SOURCE / "experiments/multimodal_output_portfolio/joint_hepta_20261029"
SOURCE_PIN = "acb4de6e2c250b7a2d616e31ab19586a6b31eabade72b556183d596729fb77f7"
PARENT_PIN = "d78d883473beba7f40c20aaf62cef3aadf545094df0f68c4d4344a3a9cac4f09"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def canonical(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def exact_forks():
    forks = read(STUDY / "EXPLICIT_LOGMASS_OWNER_FORKS.json")
    names = {key[:-3]: value["parent_file"][:-3] for key, value in forks.items()}
    names.update({"ActionCvHeptaCoreV1": "SampledHeptaCore", "ActionCvStateV1": "SampledStateV3",
                  "ActionCvJointGeneratorV1": "SampledJointGeneratorV3", "sampled_hepta_torch_logmass_v4": "sampled_hepta_torch_v3"})
    profiles = {
        "hepta.output-portfolio.action-cv-logmass-core.v1": "hepta.output-portfolio.sampled-interval-end-core.v3",
        "hepta.joint-generation.action-cv-logmass-state.v1": "hepta.joint-generation.sampled-control-state.v3",
        "hepta.action-cv-logmass.fixed-restoration-observer.v1": "hepta.sampled.fixed-restoration-observer.v3",
        "hepta.action-cv-logmass.closed-model-execution-snapshot.v1": "hepta.sampled.closed-model-execution-snapshot.v3",
        "hepta.joint-generation.action-cv-logmass-execution.v1": "hepta.joint-generation.sampled-execution.v3",
        "hepta.joint-output.action-cv-logmass-actual-trajectory.v1": "hepta.joint-output.sampled-actual-trajectory.v3",
        "hepta.joint-output.action-cv-logmass-audit-close.v1": "hepta.joint-output.sampled-audit-close.v3",
        "hepta.action-cv-logmass.reference-service-moment-learning.v1": "hepta.sampled.logical-zero.ideal-service-moment-learning.v3",
        "hepta.action-cv-logmass.reference-media-control-variate.v1": "hepta.sampled.delivered-service.raw-emission-control-variate.v4",
    }

    class Normalize(ast.NodeTransformer):
        def __init__(self):
            self.kernel_pin_additions = 0

        def visit_Name(self, node):
            node.id = names.get(node.id, node.id)
            return node

        def visit_ClassDef(self, node):
            node.name = names.get(node.name, node.name)
            return self.generic_visit(node)

        def visit_ImportFrom(self, node):
            node.module = names.get(node.module, node.module)
            return self.generic_visit(node)

        def visit_alias(self, node):
            node.name = names.get(node.name, node.name)
            return node

        def visit_Tuple(self, node):
            additions = [n for n in node.elts if isinstance(n, ast.Constant) and n.value == "sampled_hepta_torch_logmass_v4.py"]
            if additions:
                assert len(additions) == 1
                assert any(isinstance(n, ast.Constant) and n.value == "sampled_hepta_torch_v3.py" for n in node.elts)
                node.elts.remove(additions[0])
                self.kernel_pin_additions += 1
            return self.generic_visit(node)

        def visit_Constant(self, node):
            if isinstance(node.value, str):
                if node.value in profiles:
                    node.value = profiles[node.value]
                elif node.value.endswith(".py") and node.value[:-3] in names:
                    node.value = names[node.value[:-3]] + ".py"
            return node

    result = {}
    for filename, descriptor in forks.items():
        parent = MODULE / descriptor["parent_file"]
        candidate = MODULE / filename
        historical = STUDY / "provenance/pre_format_v1" / filename
        assert sha(parent) == descriptor["parent_sha256"] and sha(historical) == descriptor["candidate_sha256"]
        assert ast.dump(ast.parse(historical.read_bytes()), include_attributes=False) == ast.dump(ast.parse(candidate.read_bytes()), include_attributes=False)
        left, right = ast.parse(parent.read_bytes()), ast.parse(candidate.read_bytes())
        normalizer = Normalize()
        right = normalizer.visit(right)
        expected_additions = int(filename in {"sampled_action_cv_execution_v1.py", "sampled_action_cv_runtime_v1.py"})
        assert normalizer.kernel_pin_additions == expected_additions
        if filename == "sampled_action_cv_runtime_v1.py":
            functions = {n.name: n for n in left.body if isinstance(n, ast.FunctionDef)}
            make = functions["make_sampled_profile"]
            assert make.args.args[-2].arg == "resource_observation" and make.args.defaults[0].value == "measured"
            make.args.defaults[0] = ast.Constant("logical_zero")
            execute = functions["execute_sampled"]
            k = [a.arg for a in execute.args.kwonlyargs].index("resource_observation")
            assert execute.args.kw_defaults[k].value == "measured"
            execute.args.kw_defaults[k] = ast.Constant("logical_zero")
            previous = ast.parse("if resource_observation not in {'measured', 'logical_zero'}:\n    raise ValueError('Declare measured or logical_zero resource observations')").body[0]
            replacement = ast.parse("if resource_observation != 'logical_zero':\n    raise ValueError('This new training/control profile requires logical_zero policy clocks')").body[0]
            matches = [i for i, n in enumerate(make.body) if ast.dump(n, include_attributes=False) == ast.dump(previous, include_attributes=False)]
            assert len(matches) == 1
            make.body[matches[0]] = replacement
        assert ast.dump(left, include_attributes=False) == ast.dump(right, include_attributes=False), filename
        result[filename] = {"parent_sha256": sha(parent), "candidate_sha256": sha(candidate), "historical_preformat_sha256": sha(historical), "formatting_AST_exact": True, "normalized_AST_exact": True,
                            "new_kernel_in_source_inventory": expected_additions, "logical_zero_only_restriction": filename == "sampled_action_cv_runtime_v1.py"}
    assert len(result) == 7
    return result


def main():
    started = time.perf_counter()
    assert sys.dont_write_bytecode and "torch" not in sys.modules
    manifest_path = SOURCE / "ACTION_CV_SOURCE_MANIFEST.json"
    assert sha(manifest_path) == SOURCE_PIN
    manifest = read(manifest_path)
    assert len(manifest["files"]) == 135
    for name, pin in manifest["files"].items():
        rel = Path(name)
        assert not rel.is_absolute() and ".." not in rel.parts and not (SOURCE / rel).is_symlink()
        assert sha(SOURCE / rel) == pin
    assert {str(p.relative_to(SOURCE)) for p in SOURCE.rglob("*") if p.is_file()} == set(manifest["files"]) | {manifest_path.name}
    assert sha(SOURCE / "SOURCE_MANIFEST.json") == PARENT_PIN
    parent = read(SOURCE / "SOURCE_MANIFEST.json")
    assert len(parent["files"]) + 1 == 111
    for name, pin in parent["files"].items():
        assert sha(SOURCE / name) == pin
    inheritance = read(STUDY / "KERNEL_HELPER_INHERITANCE_V1.json")
    numeric_root = ROOT / "experiments/hepta_logmass_v1/source_v1"
    assert sha(numeric_root / "LOGMASS_SOURCE_MANIFEST.json") == inheritance["logmass_source_sha256"]
    for name, pin in inheritance["shared_files"].items():
        assert sha(SOURCE / name) == sha(numeric_root / name) == pin
    assert len(inheritance["shared_files"]) == 23
    assert sha(MODULE / "sampled_hepta_torch_logmass_v4.py") == inheritance["new_kernel_sha256"]
    fork_checks = exact_forks()
    seal = read(STUDY / "SEALED_SOURCE_V1.json")
    archive_path = ROOT / seal["archive"]
    assert archive_path.stat().st_size == seal["archive_bytes"] == 244964
    assert sha(archive_path) == seal["archive_sha256"] == "8ca4ed52f4e67bd0899f8d0d64a1e8cebc78de9795819c362ae50f14f5636652"
    bundle = read(STUDY / "SOURCE_BUNDLE_MANIFEST_V1.json")
    assert sha(STUDY / "SOURCE_BUNDLE_MANIFEST_V1.json") == seal["bundle_manifest_sha256"]
    archived = {}
    with tarfile.open(archive_path, "r:xz") as tar:
        for member in tar:
            path = Path(member.name)
            assert member.isfile() and not path.is_absolute() and ".." not in path.parts and member.name not in archived
            raw = tar.extractfile(member).read()
            assert len(raw) == member.size
            archived[member.name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            if member.name.startswith("source/"):
                assert raw == (SOURCE / member.name.removeprefix("source/")).read_bytes()
    assert set(archived) == set(bundle["files"]) | {"SOURCE_BUNDLE_MANIFEST.json"}
    assert len(archived) == 143 and all(archived[k] == v for k, v in bundle["files"].items())
    assert archived["SOURCE_BUNDLE_MANIFEST.json"]["sha256"] == seal["bundle_manifest_sha256"]
    sys.path.insert(0, str(SOURCE))
    plan = importlib.import_module("experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_action_cv_plan_v1")
    assert Path(plan.__file__).resolve().is_relative_to(SOURCE)
    assert canonical(plan.protocol()) == seal["protocol_sha256"] == canonical(read(STUDY / "PROTOCOL.json"))
    assert sha(STUDY / "PROTOCOL.json") == seal["protocol_file_sha256"]
    registry = read(STUDY / "inputs/MODEL_REGISTRY_44.json")
    assert sha(STUDY / "inputs/MODEL_REGISTRY_44.json") == plan.HISTORICAL_REGISTRY
    required = [r for r in registry["models"] if r["kind"] in {"initial", "media_cv_trained"}]
    assert read(STUDY / "MODELS12_INPUT.json")["models"] == required and len(required) == 12
    qualify = plan.qualification_cases(plan.qualification_models(registry))
    assert len(qualify) == 24
    total = 0
    all_ids = set()
    for ancestor, _ in plan.ANCESTORS:
        for seed in plan.REPLICATES:
            for update in range(32):
                paired = [plan.update_cases(ancestor, arm, seed, update) for arm in plan.ARMS]
                old = plan.media_update_cases(ancestor, "joint_media_cv_anchor", seed, update)
                for pos in range(5):
                    a, b, c = map(asdict, (paired[0][pos], paired[1][pos], old[pos]))
                    assert {k: v for k, v in a.items() if k != "arm"} == {k: v for k, v in b.items() if k != "arm"}
                    for field in ("ancestor", "replicate", "update", "position", "source_id", "budget", "seed", "namespace"):
                        assert a[field] == b[field] == c[field]
                    assert a["matched_media_cv_case_id"] == b["matched_media_cv_case_id"] == old[pos].case_id
                for cases in paired:
                    for case in cases:
                        assert case.case_id not in all_ids
                        all_ids.add(case.case_id)
                    total += len(cases)
    assert total == 2560 and len(plan.all_runs()) == 16 and len(plan.model_population()) == 20
    training_qualification = [case for args in plan.all_runs(qualification=True) for u in range(2) for case in plan.update_cases(*args, u, qualification=True)]
    assert len(training_qualification) == 40
    selection = plan.evaluation_cases("SELECTION")
    library = plan.static_library()
    choices = {m["model_id"]: {str(b): next(i for i, r in enumerate(library) if r["required_credits"] <= b) for b in plan.BUDGETS} for m in plan.model_population()}
    evaluation = plan.evaluation_cases("TEST", choices=choices)
    assert len(selection) == 15680 and len(evaluation) == 25600
    assert len({c.case_id for c in selection} | {c.case_id for c in evaluation}) == 41280
    assert len({plan.namespace(r) for r in ("TRAIN", "QUALIFICATION", "SELECTION", "TEST")}) == 4
    numeric_path = STUDY / "inputs/LOGMASS_QUALIFIED.json"
    numeric, numeric_pin = read(numeric_path), sha(numeric_path)
    assert numeric_pin == plan.PRIOR_LOGMASS_QUALIFICATION
    binding = plan.numeric_qualification_binding(numeric, numeric_pin, actual_environment=numeric["environment"])
    assert binding["receipt_sha256"] == numeric_pin
    mutations = [
        ("missing_call", lambda x: x["calls"].pop()),
        ("changed_case", lambda x: x["calls"][0].update(case_id="wrong")),
        ("false_count", lambda x: x.update(kernel_api_attempts=88)),
        ("bool_count", lambda x: x.update(autograd_calls=True)),
        ("missing_autograd", lambda x: x["calls"][0].update(autograd_calls=0)),
        ("false_parity", lambda x: x["ordinary_parity"][0].update(all_tensor_and_gradient_bytes_equal=False)),
        ("changed_source", lambda x: x.update(source_manifest_sha256="0" * 64)),
    ]
    for label, change in mutations:
        candidate = copy.deepcopy(numeric)
        change(candidate)
        try:
            plan.numeric_qualification_binding(candidate, numeric_pin, actual_environment=numeric["environment"])
        except ValueError:
            pass
        else:
            raise AssertionError(label)
    changed_environment = dict(numeric["environment"], python="synthetic-unqualified-profile")
    try:
        plan.numeric_qualification_binding(numeric, numeric_pin, actual_environment=changed_environment)
    except ValueError:
        pass
    else:
        raise AssertionError("old result inherited into another runtime")
    assert "torch" not in sys.modules
    assert all(sha(SOURCE / name) == pin for name, pin in manifest["files"].items())
    result = {"schema": "hepta.action-cv-sealed-source.root-review.v1", "status": "source_and_pure_contract_review_passed_actual_qualification_pending",
              "source_manifest_sha256": SOURCE_PIN, "source_files_verified": 136, "parent_files_byte_exact": 111,
              "numeric_helpers_same_bytes": 23, "explicit_seven_forks_AST_checks": fork_checks,
              "archive_sha256": sha(archive_path), "archive_bytes": archive_path.stat().st_size, "archive_members_all_read": 143,
              "protocol_sha256": seal["protocol_sha256"], "historical_required_packets": 12, "historical_packet_actual_bytes_checked_here": False,
              "TRAIN_cases_checked": total, "TRAIN_arms_match_each_other_and_original_data_streams": True,
              "qualification_cases": len(qualify) + len(training_qualification), "SELECTION_cases_checked": len(selection),
              "TEST_cases_checked_with_declared_affordable_fixture_choices": len(evaluation), "fixture_choices_are_not_fitted_SELECTION": True,
              "numeric_gate_real_old_receipt_same_environment_passed": True, "numeric_gate_negative_checks": [m[0] for m in mutations] + ["different_runtime"],
              "manually_reviewed": ["live_state_and_frozen_critic_loss", "full_action_gradient_probe", "complete_64request_qualification", "joint_update_and_post_batch_critic", "complete_double_Adam_checkpoint", "exact16run_registry", "all_case_evaluation_and_raw_collector", "new_runtime_numeric_binding"],
              "new_neural_qualification_requests": 0, "new_kernel_calls": 0, "new_optimizer_steps": 0, "Torch_imports": 0,
              "source_admitted_for_exact_actual_qualification_only": True, "raw_numeric_and_neural_retention_still_required_before_formal": True,
              "normal_cloud_input_capacity_and_transport_still_separate": True, "global_gradient_variance_or_control_benefit_claimed": False,
              "elapsed_seconds": time.perf_counter() - started, "reviewer_sha256": sha(__file__)}
    output = ROOT / "audit/ACTION_CV_SOURCE_ROOT_REVIEW_V1.json"
    with output.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({"path": str(output), "sha256": sha(output), "source_files": 136, "archive_members": 143,
                      "TRAIN": total, "SELECTION": len(selection), "TEST": len(evaluation), "seconds": result["elapsed_seconds"]}))


if __name__ == "__main__":
    main()
