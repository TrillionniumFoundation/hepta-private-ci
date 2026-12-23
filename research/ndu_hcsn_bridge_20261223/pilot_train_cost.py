"""Measure fixed train-only calls without optimization or outcome selection."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import time
import zipfile

import numpy as np
import scipy

from bridge import PhaseBridge, select_weights
from source_loader import load_reference


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True)
    parser.add_argument("--reference-root", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    here, output = Path(__file__).resolve().parent, Path(args.output)
    if output.exists():
        raise FileExistsError("Preserve the previous timing receipt")
    digest = lambda raw: hashlib.sha256(raw).hexdigest()
    raw = Path(args.archive).read_bytes()
    protocol = json.loads((here/"QUALIFICATION_PROTOCOL.json").read_text())
    if digest(raw) != protocol["archive_sha256"]:
        raise ValueError("Input archive differs")
    archive = zipfile.ZipFile(io.BytesIO(raw))
    arrays, identities = {}, {}
    for kind, member in (("data", "old_bundle/data/train.npz"),
                         ("model", "old_bundle/run/training/seed_1103/joint.npz")):
        value = archive.read(member)
        identities[member] = dict(bytes=len(value), sha256=digest(value))
        with np.load(io.BytesIO(value), allow_pickle=False) as loaded:
            arrays[kind] = {key: loaded[key].copy() for key in loaded.files}
    data = arrays["data"]
    x, target, label = data["x"][:16], data["target"][:16], data["label"][:16]
    bridge = PhaseBridge(load_reference(args.reference_root))
    weights, body = select_weights(arrays["model"]), bridge.initial_body(1103)
    bridge.loss_and_grad(weights, body, x[:2], target[:2], label[:2])
    measurements = {"forward": [], "forward_and_backward": []}
    reference = bridge.forward(weights, body, x)
    for repetition in range(3):
        for mode in ("forward", "forward_and_backward"):
            cpu, wall = time.process_time(), time.perf_counter()
            if mode == "forward":
                value = bridge.forward(weights, body, x)
            else:
                value = bridge.loss_and_grad(weights, body, x, target, label)
            elapsed, cpu_elapsed = time.perf_counter()-wall, time.process_time()-cpu
            measurements[mode].append(dict(repetition=repetition, rows=16,
                wall_seconds=elapsed, cpu_seconds=cpu_elapsed))
            if mode == "forward":
                if not (np.array_equal(value.probabilities, reference.probabilities)
                        and np.array_equal(value.image, reference.image)):
                    raise ArithmeticError("Unchanged deterministic forward differs")
    medians = {mode: float(np.median([row["wall_seconds"] for row in records]))/16
               for mode, records in measurements.items()}
    result = dict(schema="hepta.ndu.hcsn-bridge.train-cost-pilot.v1",
        source_sha256={name: digest((here/name).read_bytes()) for name in
            ("bridge.py", "source_loader.py", "pilot_train_cost.py", "SOURCE_MANIFEST.json")},
        archive_sha256=digest(raw), read_members=identities, rows=16,
        row_ids=data["id"][:16].tolist(), generator_seed=1103, fixed_k=4,
        repetitions=3, warmup_rows=2, no_parameter_update=True,
        no_validation_test_or_outcome_selection=True,
        python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
        platform=platform.system(), machine=platform.machine(),
        thread_environment={name: os.environ.get(name) for name in
                            ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")},
        measurements=measurements, median_seconds_per_row=medians,
        work_per_16_row_forward=dict(reference.work),
        fixed_candidate_budget_estimate={
            "scope": "Host-specific estimate, not measured Colab runtime or a cap guarantee.",
            "hcsn_arms_times_seeds": 6, "epochs": 4, "train_rows": 1078,
            "training_forward_backward_seconds": 6*4*1078*medians["forward_and_backward"],
            "five_full_validation_passes_seconds": 6*5*359*medians["forward"],
            "one_full_train_and_test_evaluation_seconds": 6*(1078+360)*medians["forward"]},
        exclusions=["No optimizer cost, checkpoint/serialization, data loading, or cold imports in timers.",
                    "Plain-arm runtime and parameter-update runtime must be measured separately.",
                    "Dense MAC counts exclude scalar channel arithmetic and full system cost."])
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(dict(report_sha256=digest(output.read_bytes()), medians=medians,
                          estimates=result["fixed_candidate_budget_estimate"])))


if __name__ == "__main__":
    main()
