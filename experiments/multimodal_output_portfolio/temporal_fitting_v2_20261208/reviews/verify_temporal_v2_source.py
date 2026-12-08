"""Independent source, transport and data-stream review; never runs a model."""

import ast
import copy
import hashlib
import importlib
import json
from pathlib import Path
import sys
import tarfile


WORK = Path(__file__).resolve().parents[2]
BASE = WORK / "experiments/temporal_fitting_v2"
ROOT = BASE / "source_v2"
PKG = "experiments/multimodal_output_portfolio/joint_hepta_20261029/"
PREFIX = "experiments.multimodal_output_portfolio.joint_hepta_20261029."
SOURCE_MANIFEST = "TEMPORAL_V2_SOURCE_MANIFEST.json"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def node(raw):
    return ast.parse(raw)


def dump(value):
    return ast.dump(value, include_attributes=False)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


class BackToV1(ast.NodeTransformer):
    """Only explicit temporal module imports and two exact schema strings."""

    def visit_ImportFrom(self, value):
        value = copy.deepcopy(value)
        if value.module and (value.module.startswith("temporal_fitting_") or value.module.startswith("test_temporal_fitting_")):
            value.module = value.module.removesuffix("_v2") + ("_v1" if value.module.endswith("_v2") else "")
        return self.generic_visit(value)

    def visit_Constant(self, value):
        replacements = {
            "hepta.temporal-complete-generator-update.v2": "hepta.temporal-complete-generator-update.v1",
            "hepta.temporal-proper-kernel-complete-analysis.v2": "hepta.temporal-proper-kernel-complete-analysis.v1",
        }
        if isinstance(value.value, str) and value.value in replacements:
            value = copy.deepcopy(value)
            value.value = replacements[value.value]
        return value


class NormalizeKernelMain(ast.NodeTransformer):
    """Remove only the reviewed provenance fields and final inventory seal."""

    def visit_Call(self, value):
        value = self.generic_visit(copy.deepcopy(value))
        if isinstance(value.func, ast.Attribute) and isinstance(value.func.value, ast.Name) and value.func.value.id == "result" and value.func.attr == "update":
            keywords = []
            for keyword in value.keywords:
                if keyword.arg in ("parent_numerical_source_members_unchanged", "explicit_temporal_v2_wiring_forks"):
                    continue
                if keyword.arg == "inherited_original_source_members_unchanged":
                    assert isinstance(keyword.value, ast.Constant) and keyword.value.value == 60
                    keyword.value = ast.Constant(value=62)
                keywords.append(keyword)
            value.keywords = keywords
        return value

    def visit_Assign(self, value):
        if len(value.targets) == 1 and dump(value.targets[0]) == dump(ast.parse("result['all_files_sha256'] = None").body[0].targets[0]):
            assert dump(value.value) == dump(ast.parse("seal_inventory(root, 'RESULTS.json')", mode="eval").body)
            return None
        return self.generic_visit(value)


def main():
    assert sys.dont_write_bytecode, "Run with python -B"
    receipt = read(BASE / "SEALED_SOURCE_V2.json")
    manifest_raw = (ROOT / SOURCE_MANIFEST).read_bytes()
    manifest = json.loads(manifest_raw)
    assert sha(manifest_raw) == receipt["source_manifest_sha256"]
    actual = {}
    for path in ROOT.rglob("*"):
        assert not path.is_symlink()
        if path.is_file():
            actual[path.relative_to(ROOT).as_posix()] = path.read_bytes()
    assert len(actual) == 81 and set(actual) == set(manifest["files"]) | {SOURCE_MANIFEST}
    assert all(sha(actual[name]) == pin for name, pin in manifest["files"].items())
    parent_raw = actual["LOGMASS_SOURCE_MANIFEST.json"]
    assert sha(parent_raw) == "2b2be7278596974e8090f06f597634310d0b5b230c1476bb687127aca56a5b0a"
    parent = json.loads(parent_raw)
    parents = {**parent["files"], "LOGMASS_SOURCE_MANIFEST.json": sha(parent_raw)}
    forks = {PKG + name for name in ("sampled_hepta_core_v3.py", "sampled_execution_contract_v3.py")}
    assert len(parents) == 66
    assert all(sha(actual[name]) == pin for name, pin in parents.items() if name not in forks)
    for name in forks:
        assert sha(actual["provenance/parent_2b2be/" + Path(name).name]) == parents[name]
    core = node(actual["provenance/parent_2b2be/sampled_hepta_core_v3.py"])
    replacements = 0
    for item in ast.walk(core):
        if isinstance(item, ast.ImportFrom) and item.module == "sampled_hepta_torch_v3":
            item.module = "sampled_hepta_torch_logmass_v4"
            replacements += 1
        if isinstance(item, ast.Constant) and item.value == "hepta.output-portfolio.sampled-interval-end-core.v3":
            item.value = "hepta.output-portfolio.sampled-interval-end-core.log-complement.v4"
            replacements += 1
    assert replacements == 2 and dump(core) == dump(node(actual[PKG + "sampled_hepta_core_v3.py"]))
    execution = node(actual["provenance/parent_2b2be/sampled_execution_contract_v3.py"])
    replacements = 0
    for item in ast.walk(execution):
        if isinstance(item, ast.Call) and isinstance(item.func, ast.Name) and item.func.id == "_source_pins" and isinstance(item.args[0], ast.Tuple) and any(isinstance(arg, ast.Constant) and arg.value == "sampled_hepta_torch_v3.py" for arg in item.args[0].elts):
            names = item.args[0].elts
            index = next(i for i, name in enumerate(names) if name.value == "sampled_hepta_torch_v3.py")
            names.insert(index + 1, ast.Constant(value="sampled_hepta_torch_logmass_v4.py"))
            replacements += 1
    assert replacements == 1 and dump(execution) == dump(node(actual[PKG + "sampled_execution_contract_v3.py"]))
    unchanged_algorithms = [
        "temporal_fitting_worker", "temporal_fitting_evaluate", "temporal_fitting_collect",
        "test_temporal_fitting", "test_temporal_fitting_analysis", "test_temporal_fitting_registry",
    ]
    for stem in unchanged_algorithms:
        old = node(actual[PKG + stem + "_v1.py"])
        new = BackToV1().visit(node(actual[PKG + stem + "_v2.py"]))
        assert dump(old) == dump(new), stem
    old_qual = {n.name: n for n in node(actual[PKG + "qualify_logmass_kernel_v1.py"]).body if isinstance(n, ast.FunctionDef)}
    new_qual = {n.name: n for n in node(actual[PKG + "qualify_logmass_kernel_temporal_v2.py"]).body if isinstance(n, ast.FunctionDef)}
    assert set(old_qual) == set(new_qual)
    for name in old_qual:
        if name == "verify_source":
            continue
        current = NormalizeKernelMain().visit(new_qual[name]) if name == "main" else new_qual[name]
        assert dump(old_qual[name]) == dump(current), name
    formatted = read(BASE / "FORMATTING_INPUT_MANIFEST.json")
    with tarfile.open(BASE / "formatting_input_14.tar.xz", "r:xz") as archive:
        for name, pin in formatted["files"].items():
            original = archive.extractfile(name).read()
            assert sha(original) == pin and dump(node(original)) == dump(node(actual[name]))
    bundle_raw = (BASE / "temporal_fitting_source_v2.tar.xz").read_bytes()
    assert len(bundle_raw) == receipt["bundle_bytes"] and sha(bundle_raw) == receipt["bundle_sha256"]
    with tarfile.open(BASE / "temporal_fitting_source_v2.tar.xz", "r:xz") as archive:
        members = archive.getmembers()
        assert len(members) == 88 and all(m.isfile() for m in members)
        assert len({m.name for m in members}) == len(members)
        for m in members:
            assert not Path(m.name).is_absolute() and ".." not in Path(m.name).parts
        packed = {m.name: archive.extractfile(m).read() for m in members}
    bm = json.loads(packed["BUNDLE_MANIFEST.json"])
    assert sha(packed["BUNDLE_MANIFEST.json"]) == receipt["bundle_manifest_sha256"]
    assert set(bm["files"]) | {"BUNDLE_MANIFEST.json"} == set(packed)
    for name, meta in bm["files"].items():
        assert len(packed[name]) == meta["bytes"] and sha(packed[name]) == meta["sha256"]
    assert all(packed["source/" + name] == raw for name, raw in actual.items())
    sys.path.insert(0, str(ROOT))
    old_plan = importlib.import_module(PREFIX + "temporal_fitting_plan_v1")
    new_plan = importlib.import_module(PREFIX + "temporal_fitting_plan_v2")
    assert "torch" not in sys.modules
    old_runs, new_runs = old_plan.all_runs(), new_plan.all_runs()
    assert len(old_runs) == len(new_runs) == 24
    counts = {"TRAIN_cases": 0, "TEST_unique_cases": 0, "qualification_cases": 0}
    def compare(a, b, kind):
        assert b["study_schema"] == new_plan.SCHEMA
        assert a == {key: value for key, value in b.items() if key != "study_schema"}
        assert sha(canonical(a)) != sha(canonical(b))
        counts[kind] += 1
    for old_run, new_run in zip(old_runs, new_runs, strict=True):
        assert new_run["run_id"] == "temporal-v2--" + old_run["run_id"]
        assert {k: v for k, v in old_run.items() if k != "run_id"} == {k: v for k, v in new_run.items() if k != "run_id"}
        for update in range(old_run["updates"]):
            args = (update, old_run["condition"], old_run["replicate"])
            for a, b in zip(old_plan.training_cases(*args), new_plan.training_cases(*args), strict=True):
                compare(a, b, "TRAIN_cases")
    for source in range(16):
        for mask in range(1, 16):
            for horizon in (1, 3):
                compare(old_plan.evaluation_case(source, mask, horizon), new_plan.evaluation_case(source, mask, horizon), "TEST_unique_cases")
    for condition in ("H1-U24", "H3-U24"):
        for update in (0, 1):
            args = (update, condition, new_plan.QUALIFICATION_REPLICATE)
            for a, b in zip(old_plan.training_cases(*args, qualification=True), new_plan.training_cases(*args, qualification=True), strict=True):
                compare(a, b, "qualification_cases")
    for mask in range(1, 16):
        for horizon in (1, 3):
            compare(old_plan.evaluation_case(0, mask, horizon, qualification=True), new_plan.evaluation_case(0, mask, horizon, qualification=True), "qualification_cases")
    assert counts == {"TRAIN_cases": 14400, "TEST_unique_cases": 480, "qualification_cases": 90}
    protocol = new_plan.protocol()
    assert canonical(protocol) == canonical(json.loads(packed["TEMPORAL_V2_PROTOCOL.json"]))
    assert sha(canonical(protocol)) == receipt["protocol_sha256"]
    assert sha(packed["TEMPORAL_V2_PROTOCOL.json"]) == receipt["protocol_file_sha256"]
    assert new_plan.population_check() == old_plan.population_check()
    out = {
        "schema": "hepta.temporal-v2.source-independent-root-review.v1",
        "status": "passed_source_transport_and_data_stream_review_only",
        "source_manifest_sha256": receipt["source_manifest_sha256"],
        "source_members": 81, "byte_exact_parent_members": 64,
        "explicit_wiring_AST_changes": {"core": 2, "execution_snapshot_new_source_pin": 1},
        "old_fork_bytes_preserved": True,
        "version_only_AST_modules": unchanged_algorithms,
        "numerical_qualification_computations_and_population_AST_unchanged": True,
        "new_qualification_source_admission_inventory_and_aggregate_gates_manually_reviewed": True,
        "fourteen_formatted_files_AST_unchanged": True,
        "bundle_members": 88, "bundle_sha256": receipt["bundle_sha256"],
        "protocol_sha256": receipt["protocol_sha256"],
        "protocol_file_sha256": receipt["protocol_file_sha256"],
        "same_mathematical_population_and_random_inputs_with_new_case_ids": counts,
        "old_successes_not_imported": True, "required_same_source_runtime_qualification_blocks": 6,
        "Torch_imports": 0, "model_computations": 0, "scientific_updates": 0,
        "actual_numerical_and_model_qualification_pending": True,
        "reviewer_sha256": sha(Path(__file__).read_bytes()),
        "reviewer_preflight_correction": "Initial root checker assumed every _source_pins call was the kernel tuple. Two local preflight assertions exposed the unchanged dynamic observer validation and separate observer tuple. Limited the exact AST transform to the sole literal tuple containing the old kernel; no candidate or scientific execution changed.",
    }
    target = WORK / "audit/TEMPORAL_V2_SOURCE_ROOT_REVIEW_V1.json"
    with target.open("x") as stream:
        json.dump(out, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({"result": str(target), "sha256": sha(target.read_bytes()), **counts}))


if __name__ == "__main__":
    main()
