"""Fresh process adapter around the immutable scale measurement worker."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

from batch_domain import BatchPairedTargets


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(data, speaker, protected, variant, output):
    module = Path(__file__).resolve().parent
    sys.path.insert(0, str(module.parent))
    spec = importlib.util.spec_from_file_location("frozen_scale_worker", module.parent/"worker.py")
    legacy = importlib.util.module_from_spec(spec); spec.loader.exec_module(legacy)
    protocol = json.loads((module/"PROTOCOL.json").read_text())
    old_protocol = json.loads((module.parent/"PROTOCOL.json").read_text())
    assert protocol["solver_budget"] == old_protocol["solver_budget"]
    assert protocol["ridge"] == old_protocol["ridge"] and protocol["pcg_maxiter"] == old_protocol["pcg_maxiter"]
    assert digest(module.parent/"MANIFEST.json") == protocol["frozen_mf_manifest_sha256"]
    assert digest(Path(data)/"RECEIPT.json") == protocol["data_receipt_sha256"]
    if variant == "batch": legacy.PairedTargets = BatchPairedTargets
    if Path(output).exists(): raise FileExistsError("fresh worker output required")
    result = legacy.run(data, speaker, 20, protected, "physical12", "matrix_free", output)
    result.update(variant=variant, method="matrix_free_"+variant,
                  continuation_sources={name:digest(module/name) for name in
                                        ("worker_batch.py", "batch_domain.py", "PROTOCOL.json")},
                  frozen_worker_reused=True, outer_algorithm_changed=False,
                  target_geometry="original paired wedge and simplex")
    Path(output).write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--data", required=True)
    parser.add_argument("--speaker", type=int, required=True)
    parser.add_argument("--protected", type=int, choices=(0, 1), required=True)
    parser.add_argument("--variant", choices=("row", "batch"), required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(); result = run(args.data, args.speaker, bool(args.protected), args.variant, args.out)
    print(json.dumps(dict(speaker=args.speaker, protected=args.protected, variant=args.variant,
                         status=result["audit"]["status"], cost=result["cost"], memory=result["memory"])))
