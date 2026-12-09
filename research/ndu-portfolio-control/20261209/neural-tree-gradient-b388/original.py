"""Read-only original evidence admission and all-packet live/detached parity."""

from pathlib import Path, PurePosixPath

import torch

from admission import read, require, sha, write
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest


def admit(root, protocol):
    require(sha(root / "RESULTS.json") == protocol["original_prefix_result_sha256"]
            and sha(root / "ALL_FILES.json") == protocol["original_prefix_inventory_sha256"],
            "Original complete neural prefix qualification differs")
    result = read(root / "RESULTS.json")
    require(result["status"] == "complete_registered_conditional_qualification"
            and result["all_complete_outputs"] == 387 and result["actual_core_transitions"] == 513
            and result["optimizer_updates"] == result["backward_calls"] == 0,
            "The complete old value qualification is required")
    declared = read(root / "ALL_FILES.json")["files"]
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    require(not any(p.is_symlink() for p in root.rglob("*")) and actual == set(declared) | {"ALL_FILES.json"},
            "Original value qualification has extra, missing or aliased members")
    for name, meta in declared.items():
        rel = PurePosixPath(name)
        require(str(rel) == name and not rel.is_absolute() and ".." not in rel.parts, "Unsafe original member")
        require((root / name).stat().st_size == meta["bytes"] and sha(root / name) == meta["sha256"],
                "Original neural evidence changed: " + name)
    return {"result_sha256": sha(root / "RESULTS.json"), "inventory_sha256": sha(root / "ALL_FILES.json"),
            "verified_files": len(actual), "verified_bytes": sum(meta["bytes"] for meta in declared.values()),
            "new_neural_executions_by_admission": 0}


def compare_tree(old, current, destination):
    old, current = Path(old), Path(current)
    rows = []
    counts = {"tensor_packets": 0, "media_files": 0, "complete_leaf_deliveries": 0, "core_edges": 0}
    for path in sorted(old.rglob("*")):
        if not path.is_file():
            continue
        name = path.relative_to(old).as_posix()
        candidate = current / name
        if path.suffix == ".pt":
            require(candidate.is_file(), "Missing live complete-state packet: " + name)
            left, right = (torch.load(p, map_location="cpu", weights_only=True) for p in (path, candidate))
            one, two = tensor_digest(left), tensor_digest(right)
            require(one == two, "Live/detached tensor value parity differs: " + name)
            rows.append({"path": name, "tensor_tree_sha256": one})
            counts["tensor_packets"] += 1
        elif "/media/" in name:
            require(candidate.is_file() and sha(path) == sha(candidate), "Live/detached actual media differs: " + name)
            rows.append({"path": name, "sha256": sha(path)})
            counts["media_files"] += 1
        elif path.name == "DELIVERY.json":
            left, right = read(path), read(candidate)
            require(left == right, "Complete live delivery receipt changed: " + name)
            counts["complete_leaf_deliveries"] += 1
        elif path.name == "EDGE.json":
            left, right = read(path), read(candidate)
            for key in ("seed", "address", "before_state_sha256", "after_state_sha256", "sampled_receipt"):
                require(left[key] == right[key], "Complete live core-edge receipt changed: " + name + ":" + key)
            counts["core_edges"] += 1
    require(counts["tensor_packets"] == 1 + 2 * 168 + 3 * 128
            and counts["media_files"] == 512 and counts["complete_leaf_deliveries"] == 128
            and counts["core_edges"] == 168, "Incomplete whole-tree parity population")
    result = {"status": "passed", "all_retained_tensor_and_media_values_identical": True,
              "same_source_profile_and_innovations": True, "comparison_counts": counts,
              "comparisons": rows, "original_neural_paths_reexecuted_by_reader": 0,
              "new_live_tree_paths_are_counted_by_producer": 128}
    write(destination, result)
    return result
