"""Freeze a real acoustic-feature experiment before any label training."""

import base64
import hashlib
import json
from pathlib import Path
import zlib

import numpy as np


ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    directory = ROOT/"learning"
    names = ["speech_protocol_v1.json", "speech_batch_schedule_v1.npy",
             "speech_payload_manifest_v1.json", "speech_payload_v1.py"]
    if any((directory/name).exists() for name in names):
        raise FileExistsError("speech freeze outputs already exist")
    source_names = ["learning/vectorized_torch_smooth.py", "learning/speech_models.py",
                    "learning/speech_boundary_models.py",
                    "learning/speech_experiment.py", "learning/make_speech_payload.py",
                    "reference/liquidity_field_table_v1.json"]
    for name in source_names:
        if name.endswith(".py"):
            compile((ROOT/name).read_text(), name, "exec")
    seeds = [1403, 1427, 1459]
    schedules = []
    for seed in seeds:
        generator = np.random.Generator(np.random.PCG64(seed+700000))
        schedules.append(np.stack([generator.choice(480, 32, replace=False)
                                   for _ in range(128)]).astype(np.uint16))
    schedule_path = directory/"speech_batch_schedule_v1.npy"
    with schedule_path.open("xb") as stream:
        np.save(stream, np.stack(schedules), allow_pickle=False)
    source_names.append("learning/speech_batch_schedule_v1.npy")
    data_dir = ROOT/"data/audiomnist_6x16_v1"
    protocol = {
        "schema": "hcsn-real-audiomnist-short-time-encoder-v1",
        "frozen_before_any_label_training": True,
        "source_sha256": {name: sha(ROOT/name) for name in source_names},
        "data_sha256": {name+".npz": sha(data_dir/(name+".npz"))
                        for name in ("new_cal", "new_dev", "new_test")},
        "data_source_manifest_sha256": sha(data_dir/"SOURCE.json"),
        "seeds": seeds,
        "models": ["hcsn", "linearized_hcsn", "lif", "sdpa"],
        "parameter_counts": {"hcsn": 858, "linearized_hcsn": 858, "lif": 858, "sdpa": 954},
        "run_order": [[1403, "hcsn"], [1403, "linearized_hcsn"], [1403, "lif"], [1403, "sdpa"],
                      [1427, "sdpa"], [1427, "lif"], [1427, "linearized_hcsn"], [1427, "hcsn"],
                      [1459, "linearized_hcsn"], [1459, "hcsn"], [1459, "sdpa"], [1459, "lif"]],
        "updates": 128, "batch_size": 32, "evaluation_batch_size": 128,
        "learning_rate": .01, "adam_betas": [.9, .999], "adam_epsilon": 1e-8,
        "gradient_norm_max": 5., "gradient_clip_denominator_epsilon": 1e-6,
        "weight_decay": 0., "substeps_per_frame": 16,
        "step_size": 1/128, "frames": 6, "model_time_horizon": .75,
        "test_accuracy_gate": .75,
        "financial_ablation_gate": {"minimum_seed_mean_accuracy_difference": .02,
                                     "paired_speaker_interval_lower_min": 0.},
        "normalization": "Per-feature mean and population standard deviation over new_cal's samples and six frames; standard deviation floor 1e-6. No heldout statistic or parent model is used.",
        "inputs": "Only x acoustic features enter the model. Speaker, record and filenames are excluded; labels only enter training cross-entropy or final evaluation.",
        "hcsn": {
            "cells": 16, "states_per_cell": 4,
            "fixed_financial_coefficients": 448,
            "fixed_parameters": {"eta": .7, "amplitude": .0004, "kappa": 2.},
            "initial_state": "x=.05,z=w=.1,h=1.62R(.05,.1), identical cells; fixed parameters make this a fixed physical state too.",
            "drive": ".05*tanh(Linear16to16(frame))",
            "physical_connection": ".5*tanh(raw_connection)/16, hence row absolute sum < .5",
            "readout": "Only the actual emitted normalized boundary b(z)/.001 from the wire's direct Chebyshev recurrence; subtract initial emitted boundary and divide by fixed .05. Concatenate six-frame mean and last message, 32 features; learned affine32to10. Classifier never receives a,h,z,w directly.",
            "trained": "All input matrix/bias, 256 raw recurrent connections and readout matrix/bias. Financial table and eta/e/kappa are fixed.",
            "gradient": "Ordinary Torch graph except a first-order custom VJP for the actual six-Newton program; its forward executes all stages and its backward uses the complete finite-iteration derivative. Not the ideal inverse derivative; no double-backward claim.",
            "events": "Downward sign changes of consecutive actual SSPRK substep endpoints, x_n>0>=x_(n+1). Record counts per sample/cell and active-unit fraction; not a rigorous continuous no-missed-root count or a reset rule."},
        "linearized_hcsn": "Same 16 cells, initialization, parameter shapes, receiver, boundary, transport, integration, batches and boundary-only readout. K=K0, R=R0+Rx0(x-.05)+Rz0(z-.1). At x=d this preserves the entire initial vector-field Jacobian; it does not preserve K's separate derivative or the global nonlinear field. All actual stage-domain and R-range guards must pass; do not transfer the original global invariance theorem or clip an invalid risk.",
        "pretraining_design_change": "The earlier frozen speech_models.py eight-cell/all-state encoder and 850-parameter synthetic qualification remain unchanged. Before any real-label training, the experiment was changed to a separate sixteen-cell/boundary-only encoder to test the user's downstream boundary communication mechanism directly. The three recurrent models now have identical trainable shapes and initialization sequence; the actual dynamical and readout variables still differ. No earlier real-data score exists for the discarded draft design.",
        "lif": "16 leaky integrate-and-fire units; 96 substeps, leak=exp(-(1/128)/.1), input softplus(Linear16to16), .5*tanh(rawW)/16 recurrent previous spikes, threshold1, subtractive detached reset. Forward spikes are exact 0/1; backward fast-sigmoid slope1/(1+abs(v-1))^2. Readout concatenates whole-window firing rates and final membrane, affine32to10.",
        "sdpa": "Six tokens, width8, learned positional embeddings, one pre-LayerNorm block, two 4-dimensional attention heads, noncausal SDPA, 8to16to8 GELU feedforward, no dropout; concatenate mean and final token, affine16to10.",
        "selection_policy": "Exactly the last of 128 Adam updates; no early stopping, development selection, restarts, best-checkpoint or architecture search. Both new_dev and new_test are first evaluated only after training. The final train evaluation also occurs after updates.",
        "quality_policy": "Completion, classification gate, and comparisons are separate. A test accuracy below .75 remains an observed failed quality gate, without tuning or replacing the result. The financial-kernel superiority gate requires both a >=.02 seed-mean difference and positive lower paired speaker interval against its linearized sibling.",
        "uncertainty": {"speaker_bootstrap_replicates": 4096, "seed": 418217,
                        "random_generator": "numpy.random.Generator(numpy.random.PCG64(seed))",
                        "percentile_method": "linear",
                        "policy": "First compute each seed-by-speaker accuracy; average those three accuracies for each speaker, without probability or prediction ensembling. Paired-resample the same 12 speaker indices for both models. Percentile 95% interval is conditional on these three seeds and this historical panel; do not treat 1440 utterances as independent speakers. The superiority gate requires a strictly positive lower interval endpoint."},
        "timing": "CPU FP64, one numerical thread, sequential distinct model/seed jobs. Method window begins before source/data identity checks and training normalization, and includes initialization, all guarded updates, final three-split evaluations, and retained update arrays. Payload import/extraction/packing is reported separately. Historical feature extraction and network acquisition are not measured here. Fixed-update cost is not an equal-achieved-quality training-time comparison.",
        "cooperative_seconds": 1680.,
        "execution": {"cpu_cores": 1, "numeric_threads": 1, "memory_bytes": 2147483648,
                      "outer_limit_seconds": 1800},
        "failure_policy": "Guard, nonfinite, time or runtime failures retain partial progress and traces; no silent state/risk clipping, no changed-data retry and no altered optimizer budget. Incomplete configurations prevent a complete three-seed comparative claim.",
        "scope": "Real ten-class recording recognition after a fixed untrained acoustic frontend. Historical speaker-disjoint panels, not a pristine external test. Short .75 model-time encoder horizon; success without crossings is continuous representation learning, not evidence of learned sustained firing. Similar parameter counts do not imply equal FLOPs or optimized baselines; no foundation-model, raw-waveform, energy, or global superiority claim."}
    protocol_bytes = (json.dumps(protocol, indent=2, allow_nan=False)+"\n").encode()
    files = {name: {"sha256": sha(ROOT/name),
                    "base64": base64.b64encode((ROOT/name).read_bytes()).decode()}
             for name in source_names}
    files["learning/speech_protocol_v1.json"] = {
        "sha256": hashlib.sha256(protocol_bytes).hexdigest(),
        "base64": base64.b64encode(protocol_bytes).decode()}
    manifest = {"schema": "hcsn-real-speech-payload-manifest-v1",
                "files_sha256": {name: item["sha256"] for name, item in files.items()},
                "protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(),
                "external_data_sha256": protocol["data_sha256"], "builder_sha256": sha(__file__)}
    encoded = base64.b64encode(zlib.compress(json.dumps(
        {"manifest": manifest, "files": files}, sort_keys=True, separators=(",", ":")).encode(), 9)).decode()
    script = '''"""Frozen real-speech encoder job, one named model and seed."""
import os
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[name] = "1"
import argparse
import base64
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import sys
import time
import traceback
import zlib
sys.dont_write_bytecode = True
started = time.perf_counter()
parser = argparse.ArgumentParser()
parser.add_argument("--data-dir", type=Path, required=True)
parser.add_argument("--model", choices=["hcsn", "linearized_hcsn", "lif", "sdpa"], required=True)
parser.add_argument("--seed", type=int, choices=[1403, 1427, 1459], required=True)
args = parser.parse_args()
DATA = """PAYLOAD_DATA"""
archive = json.loads(zlib.decompress(base64.b64decode(DATA)))
root = Path.cwd() / ("hcsn_speech_"+args.model+"_"+str(args.seed)+"_v1")
root.mkdir(exist_ok=False)
inputs = root/"inputs"
inputs.mkdir()
for name, entry in archive["files"].items():
    if Path(name).is_absolute() or ".." in Path(name).parts:
        raise ValueError("relative frozen paths required")
    raw = base64.b64decode(entry["base64"])
    if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
        raise ValueError("frozen speech input SHA mismatch")
    path = inputs/name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
(root/"payload_manifest.json").write_text(json.dumps(archive["manifest"], indent=2)+"\\n")
sys.path.insert(0, str(inputs/"learning"))
sys.argv = [str(inputs/"learning/speech_experiment.py"),
            "--protocol", str(inputs/"learning/speech_protocol_v1.json"),
            "--data-dir", str(args.data_dir), "--model", args.model, "--seed", str(args.seed),
            "--output-dir", str(root/"results")]
exit_code = 0
try:
    runpy.run_path(sys.argv[0], run_name="__main__")
except SystemExit as error:
    exit_code = int(error.code or 0)
except BaseException as error:
    exit_code = 1
    (root/"payload_error.json").write_text(json.dumps({"type": type(error).__name__,
        "message": str(error), "traceback": traceback.format_exc()}, indent=2)+"\\n")
finally:
    if (root/"results").exists():
        shutil.make_archive(str(root/"speech_results_v1"), "zip", root/"results")
    receipt = {"payload_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               "protocol_sha256": archive["manifest"]["protocol_sha256"],
               "model": args.model, "seed": args.seed, "exit_code": exit_code,
               "payload_seconds": time.perf_counter()-started,
               "files": [{"path": str(path.relative_to(root)), "bytes": path.stat().st_size,
                          "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                         for path in sorted(root.rglob("*")) if path.is_file()]}
    (root/"completed.json").write_text(json.dumps(receipt, indent=2)+"\\n")
    print(json.dumps({"root": str(root), "exit_code": exit_code,
                      "payload_seconds": receipt["payload_seconds"]}))
raise SystemExit(exit_code)
'''.replace("PAYLOAD_DATA", encoded)
    compile(script, "speech_payload_v1.py", "exec")
    (directory/"speech_protocol_v1.json").write_bytes(protocol_bytes)
    (directory/"speech_payload_manifest_v1.json").write_text(json.dumps(manifest, indent=2)+"\n")
    (directory/"speech_payload_v1.py").write_text(script)
    print(json.dumps({"protocol_sha256": manifest["protocol_sha256"],
                      "payload_sha256": sha(directory/"speech_payload_v1.py"),
                      "payload_bytes": len(script.encode()),
                      "data_bytes": sum((data_dir/name).stat().st_size
                                        for name in protocol["data_sha256"])}, indent=2))


if __name__ == "__main__":
    main()
