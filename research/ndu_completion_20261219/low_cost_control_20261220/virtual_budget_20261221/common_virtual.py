"""Closed source/model/baseline identities and role-scoped virtual-budget artifacts."""
import argparse
import platform
from pathlib import Path

import numpy as np

from virtual_control import ACTIVE, BUDGETS, DYNAMIC, FEES, FEATURE_BUDGET, PATH_POLICIES, PARENT, SEEDS
import common as prior
from common import models, read_json, read_npz, sha, write_json, write_npz

HERE = Path(__file__).resolve().parent
SOURCES = ("PROTOCOL.md", "THEORY_ZH.md", "virtual_control.py", "virtual_single_path.py",
           "virtual_checks.py", "common_virtual.py", "qualify_virtual.py", "laws_virtual.py",
           "paths_virtual.py", "analyze_virtual.py")
ACTIVE_FREEZE = "7966f6ef71e5835d242f3ac17dee343d5a06af5b3bb3079642641326c6a0f74b"
STAGE_HASHES = {
    "prepared": "ee14259d1433081dde389bde4c10446bd742e53a6066bc96f94d50a85a86973b",
    "qualification": "3c6ed7e8038278b1cd7a684b55c178a047cf6ad12a4ae08ed911d8f9f46e4f9d",
    "law_export": "eea7123ae27092f2cce65cf2880130311a7d1c98cf7cb68974faa27bc44e98ca",
    "law_scores": "8e6964207be2b4453d3ddcc67cc4b4f5a4b19e69199de0428b8889bf678831ed",
    "path_export": "b4e94e89a3abda13137da7243d2e4927e909ba7f8846354ef26d9cfe024f76b3",
    "path_scores": "3956ce2231f5df0411ca66e5c688ed7d25245bd166ab4e1fe997ec32971d5fc5",
    "analysis": "f5b3fa91fbc00470f73a9a3d9cbe6de5920f31642266986aa128b643a95c8b74",
}
TARGETS = {"assets/bundle/data/train.npz", "assets/bundle/data/validation_targets.npz",
           "baseline/prepared/train_targets.npz", "baseline/prepared/validation_targets.npz"}


def baseline(args, stage):
    directory = args.baseline / stage
    if sha(directory / "manifest.json") != STAGE_HASHES[stage]:
        raise ValueError("Previously published active-budget stage changed: " + stage)
    data = read_json(directory / "manifest.json")
    if data["source_freeze_sha256"] != ACTIVE_FREEZE:
        raise ValueError("Old stage/freeze binding")
    if {p.name for p in directory.iterdir() if p.is_file()} != set(data["files"]) | {"manifest.json"}:
        raise ValueError("Old stage artifact membership changed")
    return data


def dependency_paths(args):
    paths = {"sources/" + name: HERE / name for name in SOURCES}
    paths.update({"active_sources/" + name: ACTIVE / name for name in (*prior.SOURCES, "SOURCE_FREEZE.json")})
    paths.update({"parents/" + name: PARENT / name for name in prior.PARENTS})
    paths.update({"assets/" + name: path for name, path in prior.assets(args).items()})
    for stage in STAGE_HASHES:
        meta = baseline(args, stage)
        for name in (*meta["files"], "manifest.json"):
            if Path(name).name != name:
                raise ValueError("Unsafe prior artifact name")
            paths["baseline/" + stage + "/" + name] = args.baseline / stage / name
    return paths


def identities(args, *, include_targets):
    if sha(ACTIVE / "SOURCE_FREEZE.json") != ACTIVE_FREEZE:
        raise ValueError("Wrong original frozen scientific source")
    prior.verify_freeze(args, include_targets=include_targets)
    observed = {name: sha(path) for name, path in dependency_paths(args).items()
                if include_targets or name not in TARGETS}
    for stage in STAGE_HASHES:
        for name, expected in baseline(args, stage)["files"].items():
            key = "baseline/" + stage + "/" + name
            if key in observed and observed[key] != expected:
                raise ValueError("Old artifact differs from its published manifest: " + key)
    return observed


def verify_freeze(args, *, include_targets=False):
    fixed = read_json(HERE / "SOURCE_FREEZE.json")
    if (fixed.get("schema") != "hepta.virtual-budget.source-freeze.v1"
            or fixed.get("budgets") != list(BUDGETS) or fixed.get("fees") != list(FEES)
            or fixed.get("seeds") != list(SEEDS) or fixed.get("dynamic_policies") != list(DYNAMIC)
            or fixed.get("path_policies") != list(PATH_POLICIES) or fixed.get("feature_budget") != FEATURE_BUDGET
            or fixed.get("physical_budget_controls_mask") is not True or fixed.get("training_updates") != 0
            or fixed.get("external_or_test_inputs_allowed") is not False
            or set(fixed["identity"]) != set(dependency_paths(args))):
        raise ValueError("Incomplete or different virtual-budget contract")
    observed = identities(args, include_targets=include_targets)
    if any(fixed["identity"][name] != digest for name, digest in observed.items()):
        raise ValueError("Frozen source/model/baseline identity mismatch")
    return sha(HERE / "SOURCE_FREEZE.json")


def manifest(directory, stage, freeze, **extra):
    write_json(directory / "manifest.json", dict(schema="hepta.virtual-budget.artifacts.v1",
        stage=stage, source_freeze_sha256=freeze, active_source_freeze_sha256=ACTIVE_FREEZE,
        files={p.name: sha(p) for p in sorted(directory.iterdir()) if p.is_file()},
        python_version=platform.python_version(), numpy_version=np.__version__, platform=platform.platform(),
        training_updates=0, external_or_test_inputs_read=False, **extra))


def verify_manifest(directory, stage, freeze):
    data = read_json(directory / "manifest.json")
    if (data["schema"] != "hepta.virtual-budget.artifacts.v1" or data["stage"] != stage
            or data["source_freeze_sha256"] != freeze or data["active_source_freeze_sha256"] != ACTIVE_FREEZE):
        raise ValueError("Virtual artifact stage/source binding")
    if {p.name for p in directory.iterdir() if p.is_file()} != set(data["files"]) | {"manifest.json"}:
        raise ValueError("Virtual artifact membership mismatch")
    for name, digest in data["files"].items():
        if Path(name).name != name or sha(directory / name) != digest:
            raise ValueError("Virtual artifact hash mismatch")
    return data


def verify_qualification(args, freeze):
    if args.qualification is None or args.qualification.name != "report.json":
        raise ValueError("Full qualification directory/report.json is required")
    verify_manifest(args.qualification.parent, "qualification", freeze)
    report = read_json(args.qualification)
    if (report["passed"] is not True or report["source_freeze_sha256"] != freeze
            or report["records_sha256"] != sha(args.qualification.parent / "records.json.gz")
            or report["prepared_manifest_sha256"] != STAGE_HASHES["prepared"]):
        raise ValueError("Incomplete or mismatched virtual-budget qualification")
    return report


def arguments(description, commands=()):
    parser = argparse.ArgumentParser(description=description)
    if commands:
        parser.add_argument("command", choices=commands)
    for name in ("bundle", "raw-training", "pre-training", "baseline", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("qualification", "export", "scores", "paths"):
        parser.add_argument("--" + name, type=Path)
    return parser.parse_args()


if __name__ == "__main__":
    args = arguments(__doc__, ("freeze",))
    if args.output.resolve() != (HERE / "SOURCE_FREEZE.json").resolve():
        raise ValueError("Freeze must be beside its scientific sources")
    write_json(args.output, dict(schema="hepta.virtual-budget.source-freeze.v1",
        identity=identities(args, include_targets=True), budgets=list(BUDGETS), fees=list(FEES), seeds=list(SEEDS),
        dynamic_policies=list(DYNAMIC), path_policies=list(PATH_POLICIES), feature_budget=FEATURE_BUDGET,
        physical_budget_controls_mask=True, training_updates=0, external_or_test_inputs_allowed=False))
