"""Prepare official SCAN baseline inputs without training or forward evaluation.

Copies immutable public sources/checkpoint, reconstructs official splits, checks
all recorded content identities, and records archived-schema compatibility.
It does not rewrite official task metadata or fabricate a current instance index.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import sys
import time


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def differences(a, b, path=""):
    if type(a) is not type(b):
        return [{"path": path, "archived": a, "current": b}]
    if isinstance(a, dict):
        result = []
        for key in sorted(set(a) | set(b)):
            if key not in a or key not in b:
                result.append({"path": path + "/" + key, "archived": a.get(key), "current": b.get(key)})
            else:
                result.extend(differences(a[key], b[key], path + "/" + key))
        return result
    return [] if a == b else [{"path": path, "archived": a, "current": b}]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reproduction", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    wall, cpu = time.monotonic(), time.process_time()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    manifest = json.loads(args.manifest.read_bytes())
    assert manifest["commit"] == "297c24db4b63c09a78d3552ac5f90865eaf95c9a"
    source = out / "upstream"
    copied = []
    for item in manifest["files"]:
        path = Path(item["path"])
        assert not path.is_absolute() and ".." not in path.parts
        raw = (args.reproduction / "upstream" / path).read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        assert blob == item["sha"], str(path)
        target = source / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        copied.append({"path": str(path), "git_blob": blob, **pin(raw)})
    save(out / "SOURCE_IDENTITY.json", {"repository": manifest["repository"], "commit": manifest["commit"], "files": copied})
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[name] = "1"
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(source))
    import numpy as np
    from weightcode.baselines.instance_io import load_instance
    from weightcode.common.identity import params_sha256
    from weightcode.data import scan as S
    from weightcode.evalkit import scanskill as K
    from weightcode.patch import Limits
    download = args.reproduction / "downloads"
    original = download / "hf/weights/instances/ncc5c260f"
    archived = out / "archived_instance/ncc5c260f"
    shutil.copytree(original, archived, ignore=shutil.ignore_patterns("__pycache__"))
    raw_dir = out / "scan_raw"
    shutil.copytree(download / "scan", raw_dir)
    for relative, expected in S.RAW_SHA256.items():
        assert pin((raw_dir / relative).read_bytes())["sha256"] == expected
    instance = load_instance(archived)
    assert instance.params_sha256 == "9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc"
    assert params_sha256(instance.evidence) == instance.private["evidence_content_sha256"]
    built = S.build_condition_splits(raw_dir, "addprim_jump")
    S.check_disjoint(built)
    splits = out / "splits"
    splits.mkdir()
    identities = {}
    local_paths = {}
    for name, arrays in built.private.items():
        prefix = K.SPLIT_KEYS[name]
        content = params_sha256(arrays)
        assert content == instance.private[prefix + "_content_sha256"], name
        target = splits / (name + ".npz")
        np.savez(target, **arrays)
        actual = pin(target.read_bytes())
        identities[name] = {"rows": len(arrays["y"]), "content_sha256": content,
                            "recorded_content_matches": True, "file": actual,
                            "original_file_sha256": instance.private[prefix + "_sha256"],
                            "npz_container_exact": actual["sha256"] == instance.private[prefix + "_sha256"]}
        local_paths[prefix + "_path"] = str(target)
    sealed = params_sha256(built.sealed)
    assert sealed == "32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a"
    np.savez(splits / "historical_sealed.npz", **built.sealed)
    save(out / "LOCAL_SPLIT_PATHS.json", local_paths)
    current_task = K.build_scan_task("addprim_jump", Limits())
    schema_differences = differences(instance.task, current_task)
    shapes = {k: list(v.shape) for k, v in instance.params.items()}
    support = {"tok_emb.weight": {"row": S.TOKEN_ID["jump"], "coordinates": int(instance.params["tok_emb.weight"].shape[1])},
               "head.weight": {"row": 3, "coordinates": int(instance.params["head.weight"].shape[1])},
               "head.bias": {"row": 3, "coordinates": 1}}
    audit = {"completed": True, "source_commit": manifest["commit"], "source_files_verified": len(copied),
             "scan_raw_commit": S.SCAN_COMMIT, "parent_params_sha256": instance.params_sha256,
             "experience_content_sha256": params_sha256(instance.evidence), "n_evidence": 65,
             "split_role": instance.private["split_role"], "splits": identities, "split_record": built.record,
             "held_out_parts_disjoint_from_original_training": True,
             "historical_sealed_content_sha256": sealed,
             "original_instance_metadata_unchanged": True, "local_path_mapping_only": True,
             "archived_task_vs_current_builder": schema_differences,
             "current_instance_index_created": False,
             "official_cli_requires_current_schema_and_active_instance_index": True,
             "torch_installed_in_current_interpreter": importlib.util.find_spec("torch") is not None,
             "python": sys.version, "numpy": np.__version__, "parameter_count": sum(v.size for v in instance.params.values()),
             "published_edit_support": support, "published_support_total": sum(v["coordinates"] for v in support.values()),
             "all_tensor_shapes": shapes,
             "counts": {"training_steps": 0, "forward_calls": 0, "LLM_calls": 0, "new_test_readouts": 0},
             "scope": "Input preparation only; official fine-tuning baselines have not been run",
             "cpu_seconds": time.process_time() - cpu, "wall_seconds": time.monotonic() - wall}
    save(out / "ASSET_AUDIT.json", audit)
    print(json.dumps({k: v for k, v in audit.items() if k != "all_tensor_shapes"}, indent=2))


if __name__ == "__main__":
    main()
