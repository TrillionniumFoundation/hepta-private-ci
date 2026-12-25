"""Immutable identities and shared IO for the active-budget mechanism diagnostic."""
import argparse
import hashlib
import json
import platform
from pathlib import Path

import numpy as np

from budget_control import ARMS, SEEDS, POLICIES, BUDGETS, FEES, PARENT, FEATURE_UNIT, PRIMARY_FEE
from frozen_generator import FrozenGenerator

HERE = Path(__file__).resolve().parent
SOURCES = ("PROTOCOL.md", "THEORY_ZH.md", "budget_control.py", "budget_single_path.py",
           "common.py", "qualify_budget.py", "run_laws.py", "score_laws.py", "run_paths.py",
           "analyze.py", "path_checks.py")
PARENTS = ("PROTOCOL.md", "frozen_generator.py", "linear_actor.py", "run_train.py",
           "run_evaluation.py", "qualification.py", "single_path.py",
           "SINGLE_PATH_PROTOCOL.md", "single_path_qualification.json.gz")
TARGET_ASSETS = {"bundle/data/train.npz", "bundle/data/validation_targets.npz"}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text())


def write_json(path, value):
    with Path(path).open("x") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def read_npz(path):
    with np.load(path, allow_pickle=False) as source:
        return {key: source[key].copy() for key in source.files}


def write_npz(path, **arrays):
    with Path(path).open("xb") as handle:
        np.savez_compressed(handle, **{key: arrays[key] for key in sorted(arrays)})


def assets(args):
    bundle, raw, pre = (Path(args.bundle), Path(args.raw_training), Path(args.pre_training))
    values = {"bundle/" + name: bundle / name for name in (
        "data/train.npz", "data/validation_inputs.npz", "data/validation_targets.npz",
        "data/manifest.json", "run/training/manifest.json", "src/model.py", "src/train.py")}
    for seed in SEEDS:
        name = f"run/training/seed_{seed}/joint.npz"
        values["bundle/" + name] = bundle / name
    for family, directory in (("raw", raw), ("pre", pre)):
        for name in ("manifest.json", "train_ids.npz"):
            values[family + "/" + name] = directory / name
        values[family + "/validation_selection.json"] = directory.parent / "validation/selection.json"
        for seed in SEEDS:
            for arm in ARMS:
                name = f"{seed}_{arm}.npz"
                values[family + "/" + name] = directory / name
    return values


def current_identity(args, *, include_targets=True):
    return dict(sources={name: sha(HERE / name) for name in SOURCES},
                parents={name: sha(PARENT / name) for name in PARENTS},
                assets={name: sha(path) for name, path in assets(args).items()
                        if include_targets or name not in TARGET_ASSETS})


def verify_freeze(args, *, include_targets=False):
    fixed = read_json(HERE / "SOURCE_FREEZE.json")
    if (fixed.get("schema") != "hepta.active-budget.source-freeze.v1"
            or fixed.get("budgets") != list(BUDGETS) or fixed.get("fees") != list(FEES)
            or fixed.get("policies") != list(POLICIES)
            or fixed.get("seeds") != list(SEEDS) or fixed.get("feature_unit") != FEATURE_UNIT
            or fixed.get("primary_fee") != PRIMARY_FEE or fixed.get("training_updates") != 0
            or fixed.get("external_or_test_inputs_allowed") is not False):
        raise ValueError("Source/model/protocol identity differs from published freeze")
    expected_names = dict(sources=set(SOURCES), parents=set(PARENTS), assets=set(assets(args)))
    for group, names in expected_names.items():
        if set(fixed["identity"][group]) != names:
            raise ValueError("Incomplete source/model identity closure")
    for group, values in current_identity(args, include_targets=include_targets).items():
        if any(fixed["identity"][group][name] != digest for name, digest in values.items()):
            raise ValueError("Source/model/protocol identity differs from published freeze")
    return sha(HERE / "SOURCE_FREEZE.json")


def manifest(directory, stage, freeze, **extra):
    directory = Path(directory)
    write_json(directory / "manifest.json", dict(
        schema="hepta.active-budget.artifacts.v1", stage=stage, source_freeze_sha256=freeze,
        files={p.name: sha(p) for p in sorted(directory.iterdir()) if p.is_file()},
        numpy_version=np.__version__, python_version=platform.python_version(),
        platform=platform.platform(), **extra))


def verify_manifest(directory, stage, freeze, *, only=None):
    directory = Path(directory)
    data = read_json(directory / "manifest.json")
    if (data["schema"] != "hepta.active-budget.artifacts.v1" or data["stage"] != stage
            or data["source_freeze_sha256"] != freeze):
        raise ValueError("Artifact manifest stage/source mismatch")
    if only is not None and not set(only).issubset(data["files"]):
        raise ValueError("Requested artifact missing from manifest")
    for name, digest in data["files"].items():
        if Path(name).name != name:
            raise ValueError("Unsafe artifact name")
        if (only is None or name in only) and sha(directory / name) != digest:
            raise ValueError("Artifact identity mismatch: " + name)
    if {p.name for p in directory.iterdir() if p.is_file()} != set(data["files"]) | {"manifest.json"}:
        raise ValueError("Unexpected artifact file")
    return data


def models(args, seed):
    files = assets(args)
    fixed = read_json(HERE / "SOURCE_FREEZE.json")["identity"]
    checkpoint = files[f"bundle/run/training/seed_{seed}/joint.npz"]
    generator = FrozenGenerator(checkpoint)
    parameters = {}
    for family in ("raw", "pre"):
        trained = read_json(files[family + "/manifest.json"])
        if trained["seeds"][str(seed)]["checkpoint_sha256"] != sha(checkpoint):
            raise ValueError("Actor/generator checkpoint binding")
        if trained["train_sha256"] != fixed["assets"]["bundle/data/train.npz"]:
            raise ValueError("Actor training split binding")
        selected = read_json(files[family + "/validation_selection.json"])
        if selected["training_manifest_sha256"] != sha(files[family + "/manifest.json"]):
            raise ValueError("Original validation selection binding")
        if selected["choices"][str(seed)]["original"] != "original_greedy":
            raise ValueError("The retained original actor mode must be greedy")
        for original in (trained, selected):
            if any(fixed["parents"].get(name) != digest for name, digest in original["source_sha256"].items()):
                raise ValueError("Retained actor/source identity binding")
        for arm in ARMS:
            if selected["choices"][str(seed)][arm] != arm + "_greedy":
                raise ValueError("This diagnostic freezes previously selected greedy modes")
            filename = f"{seed}_{arm}.npz"
            if trained["files"][filename] != sha(files[f"{family}/{filename}"]):
                raise ValueError("Retained actor/training manifest binding")
            saved = read_npz(files[f"{family}/{filename}"])
            pair = saved["weight"], saved["bias"]
            if pair[0].shape != (96, 3) or pair[1].shape != (3,) or any(not np.isfinite(x).all() for x in pair):
                raise ValueError("Invalid retained actor")
            parameters[family + "_" + arm] = pair
    return generator, parameters


def verify_qualification(path, freeze, prepared):
    path = Path(path)
    if path.name != "report.json":
        raise ValueError("Expected the complete qualification directory/report.json")
    verify_manifest(path.parent, "qualification", freeze)
    report = read_json(path)
    if (report.get("passed") is not True or report["source_freeze_sha256"] != freeze
            or report["records_sha256"] != sha(path.parent / "records.json.gz")
            or report["prepared_manifest_sha256"] != sha(Path(prepared) / "manifest.json")):
        raise ValueError("Missing, incomplete or mismatched fixed qualification")
    return report


def arguments(description, commands):
    parser = argparse.ArgumentParser(description=description)
    if commands:
        parser.add_argument("command", choices=commands)
    for name in ("bundle", "raw-training", "pre-training", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    for name in ("prepared", "export", "scores", "analysis", "paths", "qualification"):
        parser.add_argument("--" + name, type=Path)
    return parser.parse_args()


if __name__ == "__main__":
    args = arguments(__doc__, ("freeze",))
    if args.output.resolve() != (HERE / "SOURCE_FREEZE.json").resolve():
        raise ValueError("Freeze is written beside the exact source files")
    write_json(args.output, dict(schema="hepta.active-budget.source-freeze.v1",
        identity=current_identity(args), budgets=list(BUDGETS), fees=list(FEES), policies=list(POLICIES),
        seeds=list(SEEDS), feature_unit=FEATURE_UNIT, primary_fee=PRIMARY_FEE,
        training_updates=0, external_or_test_inputs_allowed=False))
