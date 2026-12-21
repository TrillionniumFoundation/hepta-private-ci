"""Identity freeze and deterministic weight-only format preparation. No inference."""
import argparse
import hashlib
import json
from pathlib import Path
import platform

from quantization import ARMS, build_profile

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
SOURCES = ("PROTOCOL.md", "THEORY_ZH.md", "quantization.py", "guarded_actor.py", "prepare_profiles.py")
PARENTS = ("active_budget_20261220/SOURCE_FREEZE.json", "active_budget_20261220/budget_control.py",
           "virtual_budget_20261221/virtual_control.py", "frozen_generator.py", "linear_actor.py",
           "single_path.py", "preconditioned/coordinates.py", "preconditioned/train_preconditioned.py")
REFERENCE_SHA256 = "7966f6ef71e5835d242f3ac17dee343d5a06af5b3bb3079642641326c6a0f74b"
VIRTUAL_SHA256 = "71a19b7553659ee871a8713b0a5dd40938a2879eb764bfc4568ec11a413c4438"
SEEDS = (1103, 2207, 3301)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")


def identity(raw, pre):
    reference = PARENT / PARENTS[0]
    if sha(reference) != REFERENCE_SHA256:
        raise ValueError("The published retained-weight reference changed")
    retained = json.loads(reference.read_text())["identity"]
    parents = {name: sha(PARENT / name) for name in PARENTS}
    for name in ("frozen_generator.py", "linear_actor.py", "single_path.py"):
        if parents[name] != retained["parents"][name]:
            raise ValueError("Published deployment source changed: " + name)
    if parents[PARENTS[1]] != retained["sources"]["budget_control.py"] or parents[PARENTS[2]] != VIRTUAL_SHA256:
        raise ValueError("Published coordinate source changed")
    assets = {}
    for family, folder in (("raw", raw), ("pre", pre)):
        key = family + "/manifest.json"
        assets[key] = sha(folder / "manifest.json")
        if assets[key] != retained["assets"][key]:
            raise ValueError("Retained training manifest changed: " + family)
        manifest = json.loads((folder / "manifest.json").read_text())
        if family == "pre":
            for name in ("coordinates.py", "train_preconditioned.py"):
                if parents["preconditioned/" + name] != manifest["preconditioned_source_sha256"][name]:
                    raise ValueError("Preconditioned deployment-fold source changed")
        for seed in SEEDS:
            for arm in ARMS:
                name = f"{seed}_{arm}.npz"
                assets[family + "/" + name] = sha(folder / name)
                if assets[family + "/" + name] != retained["assets"][family + "/" + name] or manifest["files"][name] != assets[family + "/" + name]:
                    raise ValueError("Actor bytes disagree with retained training provenance")
    return dict(sources={name: sha(HERE / name) for name in SOURCES}, parents=parents, assets=assets)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("freeze", "prepare"))
    parser.add_argument("--raw", required=True, type=Path)
    parser.add_argument("--pre", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--freeze", type=Path)
    args = parser.parse_args()
    before = identity(args.raw, args.pre)
    if args.action == "freeze":
        write_json(args.output, dict(schema="hepta.quantized-actor.source-freeze.v1", identity=before,
                   model_inference_executed=False, targets_read=False, weights_decoded=False))
        if identity(args.raw, args.pre) != before:
            raise ValueError("Identity changed while freezing")
        print(json.dumps(dict(action="freeze", source_freeze_sha256=sha(args.output), identities=33)))
        return
    if args.freeze is None:
        raise ValueError("Published source freeze is required before preparation")
    freeze_bytes = args.freeze.read_bytes()
    freeze_sha256 = hashlib.sha256(freeze_bytes).hexdigest()
    frozen = json.loads(freeze_bytes)
    if frozen["schema"] != "hepta.quantized-actor.source-freeze.v1" or frozen["identity"] != before:
        raise ValueError("Source or retained-weight freeze mismatch")
    import numpy as np
    if platform.python_version() != "3.12.16" or np.__version__ != "2.3.5":
        raise RuntimeError("Qualification protocol requires Python 3.12.16 / NumPy 2.3.5")
    args.output.mkdir(parents=True, exist_ok=False)
    result = dict(schema="hepta.quantized-actor.profiles.v1", source_freeze_sha256=freeze_sha256,
                  identity_before=before, profiles={}, inference_executed=False,
                  targets_read=False, validation_inputs_read=False, weight_arrays_decoded=0,
                  python_version=platform.python_version(), numpy_version=np.__version__)
    write_json(args.output / "STARTED.json", result)
    try:
        for family, folder in (("raw", args.raw), ("pre", args.pre)):
            for seed in SEEDS:
                for arm in ARMS:
                    name, actor_id = f"{seed}_{arm}.npz", f"{family}_{seed}_{arm}"
                    with np.load(folder / name, allow_pickle=False) as arrays:
                        weight = np.asarray(arrays["weight"], dtype=np.float64).tolist()
                        bias = np.asarray(arrays["bias"], dtype=np.float64).tolist()
                    result["weight_arrays_decoded"] += 2
                    profile = build_profile(weight, bias, arm, actor_id, before["assets"][family + "/" + name])
                    path = args.output / (actor_id + ".json")
                    write_json(path, profile)
                    result["profiles"][path.name] = dict(sha256=sha(path), bytes=path.stat().st_size)
        result["identity_after"] = identity(args.raw, args.pre)
        result["source_freeze_sha256_after"] = sha(args.freeze)
        if result["identity_after"] != before or result["source_freeze_sha256_after"] != freeze_sha256:
            raise ValueError("Source or asset changed during preparation")
        result["passed"] = True
        write_json(args.output / "MANIFEST.json", result)
    except Exception as exc:
        result.update(passed=False, error=repr(exc))
        try:
            result["identity_after"] = identity(args.raw, args.pre)
            result["source_freeze_sha256_after"] = sha(args.freeze)
        except Exception as identity_error:
            result["identity_after_error"] = repr(identity_error)
        write_json(args.output / "FAILED.json", result)
        raise
    print(json.dumps(dict(action="prepare", profiles=len(result["profiles"]), passed=True,
                         manifest_sha256=sha(args.output / "MANIFEST.json"))))


if __name__ == "__main__":
    main()
