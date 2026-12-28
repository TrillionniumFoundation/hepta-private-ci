"""Schema and weighted-pooling checks using explicitly synthetic counterexamples."""
import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import zipfile
import numpy as np
import aggregate_diagnostics as pooling
import collection_audit as audit

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def qualify(args):
    if digest(args.diagnostics_source) != audit.DIAGNOSTIC_SHA:
        raise ValueError("Frozen diagnostic source changed")
    spec = importlib.util.spec_from_file_location("frozen_diagnostics_reference", args.diagnostics_source)
    reference = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reference)
    ids = np.arange(10000, dtype=np.int64)
    labels = (ids // 73) % 10
    sigma = np.array((0.05, 0.2, 0.4), np.float32)[(ids // 137) % 3]
    mse = 0.05 + 0.3 * (ids % 17) / 16
    correct = ids % 7 != 0
    route = (ids % 5).astype(np.int8)
    macs = np.array((5992, 9292, 14220, 11020, 14220), np.int32)[route]
    quality = correct * (1 - mse)
    data = {"id": ids, "target": np.zeros((10000, 64), np.float32), "label": labels, "noise_sigma": sigma}
    name = "direct_all_heads"
    actual = {"id": ids, "names": np.array([name]),
              "token": np.where(correct, labels, (labels + 1) % 10)[None].astype(np.int8),
              "image": np.broadcast_to(np.sqrt(mse)[None, :, None], (1, 10000, 64)).copy(),
              "route": route[None], "macs": macs[None], "quality": quality[None],
              "utility": (quality - 5e-6 * macs)[None]}
    full = reference.collect([actual], data, 10000)["diagnostics"][name]
    chunks = []
    for first in range(0, 10000, 1000):
        one = {key: value if key == "names" else value[first:first + 1000] if key == "id" else value[:, first:first + 1000]
               for key, value in actual.items()}
        part = {key: value[first:first + 1000] for key, value in data.items()}
        chunks.append(reference.collect([one], part, 1000)["diagnostics"])
    pooled = pooling.pool(chunks, name)
    maximum_error = max(abs(pooled[group][key] - full[group][key]) for group in pooling.GROUPS for key in pooling.MEANS)
    checks = {"unequal_subgroup_weighting_matches_whole_frozen_reference": maximum_error < 2e-12,
              "all14_group_counts_and_routes_exact": all(pooled[group]["rows"] == full[group]["rows"]
                 and pooled[group]["route_counts"] == full[group]["route_counts"] for group in pooling.GROUPS)}
    corruptions = {}
    missing = copy.deepcopy(chunks)
    missing[0][name].pop("noise_0.05")
    corruptions["missing_group"] = missing
    shifted = copy.deepcopy(chunks)
    shifted[0][name]["all"]["mean_actual_net"] += 1e-5
    corruptions["changed_net"] = shifted
    wrong = copy.deepcopy(chunks)
    wrong[0][name]["all"]["route_counts"]["STOP"] += 1
    corruptions["wrong_route_count"] = wrong
    corruptions["incomplete_population"] = chunks[:-1]
    for label, records in corruptions.items():
        try:
            pooling.pool(records, name)
        except ValueError:
            checks["reject_" + label] = True
        else:
            checks["reject_" + label] = False
    with tempfile.TemporaryDirectory(dir=args.output.parent) as temporary:
        root = Path(temporary)
        for label, members in (("traversal", [("../escape", b"x")]),
                               ("duplicate", [("evidence/x", b"x"), ("evidence/x", b"y")])):
            path = root / (label + ".zip")
            with zipfile.ZipFile(path, "w") as archive:
                for member, value in members:
                    archive.writestr(member, value)
            try:
                audit.extract(path, root / label)
            except ValueError:
                checks["reject_zip_" + label] = True
            else:
                checks["reject_zip_" + label] = False
    index = json.loads(args.worker_index.read_text())
    pairs = [(record["seed"], first) for record in index.values() for first in record["task_pairs"]]
    expected = {(seed, first) for seed in audit.SEEDS for first in audit.STARTS}
    checks["registered9_tasks_cover_exact30_pairs60_shards"] = len(pairs) == 30 and set(pairs) == expected
    result = {"schema": "hepta.ndu.collection-tools-qualification.v1", "passed": all(checks.values()),
              "checks": checks, "maximum_whole_vs_weighted_mean_error": maximum_error,
              "benchmark_data_parsed": False, "synthetic_samples_are_not_generator_evidence": True,
              "scope": "Unequal synthetic subgroup populations, frozen direct whole-array diagnostic reference, and explicit malformed archive/metric counterexamples. No benchmark output or trained-model conclusion.",
              "source_sha256": {name: digest(Path(__file__).with_name(name)) for name in
                 ("collection_audit.py", "aggregate_diagnostics.py", "run_frozen_aggregates.py", "qualify_collection_tools.py")},
              "frozen_diagnostic_source_sha256": digest(args.diagnostics_source), "worker_index_sha256": digest(args.worker_index)}
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"passed": result["passed"], "maximum_error": maximum_error, "checks": checks}), flush=True)
    if not result["passed"]:
        raise SystemExit(2)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("diagnostics-source", "worker-index", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    qualify(parser.parse_args())
