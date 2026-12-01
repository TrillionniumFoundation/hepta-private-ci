"""Select two diagnostic cases from already authenticated revealed observations."""
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import sys
import time


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def get(path, expected):
    raw = path.read_bytes()
    if pin(raw) != expected:
        raise ValueError("complete saved member identity: " + path.name)
    return json.loads(raw)


def main():
    start_cpu, start_wall = time.process_time(), time.monotonic()
    root, destination = map(Path, sys.argv[1:])
    destination.mkdir(mode=0o700, exist_ok=False)
    expected = {"bytes": 47755, "sha256": "e5e6e14f14b27c7988c2ac41ce6da82866cfbe40de283ae5ca0dc61e719d7607"}
    seal = get(root / "sealed/COLLECTOR_SEAL.json", expected)
    if seal["status"] != "COMPLETE" or seal["original_batches_authenticated"] != 103:
        raise ValueError("original continuous prefix")
    if [x["index"] for x in seal["lineage"]] != list(range(103)):
        raise ValueError("complete ordered lineage")
    selected, ties = {}, {"IID": 0, "OOD": 0}
    inspected = 0
    for lineage in seal["lineage"]:
        batch = lineage["index"]
        folder = root / "collected" / f"{batch:03}"
        collection = get(folder / "COLLECTED.json", lineage["collection"])
        observations = get(folder / "OBSERVATIONS.private.json", lineage["observations"])
        domain = "IID" if batch < 64 else "OOD"
        if (collection["index"] != batch or collection["domain"] != domain
                or collection["status"] != "COMPLETE" or len(observations) != 64
                or collection["head_sha256"] != seal["head_sha256"]
                or collection["archive"] != lineage["original_archive"]):
            raise ValueError("same original batch and heads")
        for index, row in enumerate(observations):
            if row["index"] != index:
                raise ValueError("same within-batch order")
            raw = bytes.fromhex(row["differences_f64_le_hex"]["EDIT"])
            if len(raw) != 8:
                raise ValueError("one original paired difference word")
            difference = struct.unpack("<d", raw)[0]
            if not math.isfinite(difference):
                raise ValueError("finite paired difference")
            inspected += 1
            key = (difference, batch, index)
            old = selected.get(domain)
            if old is None or difference < old["difference_display"]:
                ties[domain] = 1
            elif difference == old["difference_display"]:
                ties[domain] += 1
            if old is None or key < (old["difference_display"], old["batch"], old["within_batch_index"]):
                selected[domain] = {"domain": domain, "batch": batch,
                    "within_batch_index": index, "global_original_index": batch * 64 + index,
                    "difference_display": difference, "observation": row,
                    "original_archive": lineage["original_archive"],
                    "original_library_version": collection["original_library_version"],
                    "observation_file": lineage["observations"],
                    "collection_file": lineage["collection"]}
    if inspected != 6592 or set(selected) != {"IID", "OOD"}:
        raise ValueError("complete original prefix selection")
    result = {"schema": "hepta-prefix-two-worst-diagnostic-selection-v1", "status": "COMPLETE",
        "selection": "Per-domain minimum saved EDIT-KEEP word, ties by original order",
        "post_outcome_diagnostic": True, "new_inference_or_quality_gate": False,
        "collector_seal": expected, "heads": seal["head_sha256"],
        "method": pin((Path(__file__).parent / "METHOD.md").read_bytes()),
        "source": pin(Path(__file__).read_bytes()),
        "observations_inspected": inspected, "minimum_tie_counts": ties, "cases": selected,
        "new_model_head_graph_DP_solver_gradient_candidate_calls": 0,
        "self_cpu_before_final_write": time.process_time() - start_cpu,
        "wall_before_final_write": time.monotonic() - start_wall}
    raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with (destination / "SELECTION.private.json").open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    print(json.dumps({"status": "COMPLETE", "result": pin(raw),
        "cases": [{k: v[k] for k in ("domain", "batch", "within_batch_index", "global_original_index", "difference_display")} for v in selected.values()],
        "original_model_or_DP_calls": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
