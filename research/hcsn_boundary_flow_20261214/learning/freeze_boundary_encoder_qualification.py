"""Create-only N16 boundary qualification; no integration or Torch execution."""
import base64
import hashlib
import json
from pathlib import Path
import zlib

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    outputs = [HERE/("boundary_encoder_qualification_"+name+"_v1"+extension)
               for name, extension in (("protocol", ".json"), ("manifest", ".json"), ("payload", ".py"))]
    if any(path.exists() for path in outputs):
        raise FileExistsError("new immutable boundary qualification outputs required")
    unchanged = {
        "learning/vectorized_torch_smooth.py": "3af8424c335a5629573aef066ce437db1f7d2003ff0d65a85adbbb2ada323831",
        "learning/speech_models.py": "7c311f7ae45975c7cf01927a377a277de24a2c8fea43fba99ebce28d86dcd390",
        "smooth_receiver.py": "86d9ec6035fac70c15b773a1a5b4718af96306f6bc63d1c040bbce05e08f4152"}
    for name, expected in unchanged.items():
        if sha(ROOT/name) != expected:
            raise ValueError("earlier frozen mathematical source changed: "+name)
    source_names = ["reference/liquidity_field.py", "reference/liquidity_field_table_v1.json",
                    "confinement.py", "causal_network.py", "smooth_receiver.py",
                    "learning/vectorized_torch_smooth.py", "learning/speech_models.py",
                    "learning/speech_boundary_models.py", "learning/qualify_boundary_encoder.py",
                    "learning/freeze_boundary_encoder_qualification.py"]
    for name in source_names:
        if name.endswith(".py"):
            compile((ROOT/name).read_text(), name, "exec")
    feature_generator = np.random.Generator(np.random.PCG64(2026121495))
    direction_generator = np.random.Generator(np.random.PCG64(2026121496))
    directions = []
    for _ in range(2):
        parameter, features = direction_generator.normal(size=858), direction_generator.normal(size=2*6*16)
        directions.append({"parameters": (parameter/np.linalg.norm(parameter)).tolist(),
                           "inputs": (features/np.linalg.norm(features)).tolist()})
    protocol = {
        "schema": "hcsn-boundary-only-N16-qualification-protocol-v1",
        "frozen_before_any_execution_of_this_qualification": True,
        "cooperative_seconds": 800, "outer_seconds": 900,
        "resource": {"cpu_cores": 1, "numeric_threads": 1, "memory_bytes": 2147483648},
        "model_identity": "New sixteen-cell858-parameter actual-boundary-only downstream encoder. The earlier eight-cell850-parameter all-state model remains a separate frozen synthetic object.",
        "model_parameters_fixed": {"eta": .7, "amplitude": .0004, "kappa": 2.},
        "initial_state": "x=.05,z=w=.1,h=1.62R(.05,.1); fixed financial parameters make the physical initial state fixed.",
        "boundary_readout": "Actual direct-e*t/half emitted normalized boundary b/.001; subtract its initial value, divide by .05, concatenate six-frame mean and last. No x,a,h,w readout bypass.",
        "identity_seed": 2026121493,
        "message_z": [-2., -1.9, -1.5, -1., -.5, -.12, 0., .05, .1, .2, .3, .4, .5, .55, .59, .6],
        "message_value_tolerance": 5e-12, "message_derivative_tolerance": 2e-10,
        "derivative_model_seed": 2026121494,
        "feature_generator": "PCG64 seed2026121495; exact generated values are frozen below",
        "features": (.6*feature_generator.normal(size=(2, 6, 16))).tolist(),
        "direction_generator": "PCG64 seed2026121496, two separately normalized whole858-parameter and192-input directions; exact values frozen below",
        "directions": directions,
        "finite_difference_step": 2e-6, "gradient_absolute_tolerance": 2e-8,
        "gradient_relative_tolerance": 2e-6,
        "derivative_policy": "Both modes: full96-step BP once for all858 parameters and192 original inputs, then two fixed unit directions separately in parameters and inputs. Complete positive/negative primal reruns, with all-stage guards, do not invoke custom backward. Perturbed weights are restored; these are derivative probes, not optimizer updates.",
        "loss": ".5*mean(logits**2); synthetic scalar with no class targets",
        "benchmark": {"model_seed": 2026121497, "input_seed": 2026121498,
                      "batch": 32, "cells": 16, "frames": 6, "substeps": 16,
                      "dt": 1/128, "warmups": 1, "repeats": 2},
        "benchmark_policy": "Each complete encoder run includes zero_grad, differentiable original inputs, actual96 SSPRK steps, boundary-only readout, all parameter/input backward, all-stage guards and finite-gradient checks. Initialization is outside the measured run. Peak RSS is cumulative for this process. No optimizer or equal-quality speed claim.",
        "qualification_scope": "Actual boundary value/endpoint derivative against frozen independent NumPy formulas; exact same-seed parameter identity across HCSN/linearized/LIF; two directional rather than every-coordinate numerical gradient checks; full N16 guarded cost. No real data is opened and no training or architecture selection is performed.",
        "source_sha256": {name: sha(ROOT/name) for name in source_names}}
    protocol_bytes = (json.dumps(protocol, indent=2, allow_nan=False)+"\n").encode()
    protocol_name = "learning/boundary_encoder_qualification_protocol_v1.json"
    contents = {name: (ROOT/name).read_bytes() for name in source_names}
    contents[protocol_name] = protocol_bytes
    manifest = {"schema": "hcsn-boundary-only-qualification-manifest-v1",
                "protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(),
                "files_sha256": {name: hashlib.sha256(raw).hexdigest() for name, raw in contents.items()}}
    archive = {"manifest": manifest, "files": {name: {"sha256": hashlib.sha256(raw).hexdigest(),
               "base64": base64.b64encode(raw).decode()} for name, raw in contents.items()}}
    encoded = base64.b64encode(zlib.compress(json.dumps(archive, sort_keys=True).encode(), 9)).decode()
    script = '''"""Frozen official N16 boundary encoder qualification, no labels or training."""
import base64, hashlib, json, os, runpy, sys, time, traceback, zlib, zipfile
from pathlib import Path
started = time.perf_counter()
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
DATA = "PACKED_ARCHIVE"
archive = json.loads(zlib.decompress(base64.b64decode(DATA)))
root = Path.cwd()/"hcsn_torch_boundary_qualification_v1"
root.mkdir(exist_ok=False)
inputs = root/"inputs"
for name, item in archive["files"].items():
    relative = Path(name)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("relative frozen sources required")
    raw = base64.b64decode(item["base64"])
    if hashlib.sha256(raw).hexdigest() != item["sha256"]:
        raise ValueError("frozen boundary qualification source changed")
    path = inputs/relative
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
with (root/"payload_manifest.json").open("x") as stream:
    stream.write(json.dumps(archive["manifest"], indent=2, sort_keys=True)+"\\n")
sys.path.insert(0, str(inputs/"learning"))
sys.path.insert(0, str(inputs))
sys.argv = [str(inputs/"learning/qualify_boundary_encoder.py"),
            "--protocol", str(inputs/"learning/boundary_encoder_qualification_protocol_v1.json"),
            "--output-dir", str(root/"results")]
code = 0
try:
    runpy.run_path(sys.argv[0], run_name="__main__")
except SystemExit as error:
    code = int(error.code or 0)
except BaseException as error:
    code = 1
    (root/"payload_error.json").write_text(json.dumps({"type": type(error).__name__,
        "message": str(error), "traceback": traceback.format_exc()}, indent=2)+"\\n")
finally:
    retained = [root/"payload_manifest.json"]+sorted((root/"results").glob("*.json"))+sorted((root/"results").glob("*.jsonl"))
    if (root/"payload_error.json").exists():
        retained.append(root/"payload_error.json")
    with zipfile.ZipFile(root/"qualification_results_v1.zip", "x", compression=zipfile.ZIP_DEFLATED) as packed:
        for path in retained:
            packed.write(path, path.relative_to(root).as_posix())
    retained.append(root/"qualification_results_v1.zip")
    completed = {"payload_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "protocol_sha256": archive["manifest"]["protocol_sha256"],
        "payload_seconds": time.perf_counter()-started, "runner_exit_code": code,
        "outputs": {path.relative_to(root).as_posix(): {"bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()} for path in retained}}
    with (root/"payload_completed.json").open("x") as stream:
        stream.write(json.dumps(completed, indent=2)+"\\n")
    print(json.dumps({"completed": True, **completed}), flush=True)
raise SystemExit(code)
'''.replace("PACKED_ARCHIVE", encoded)
    compile(script, str(outputs[2]), "exec")
    values = [protocol_bytes, (json.dumps(manifest, indent=2, sort_keys=True)+"\n").encode(), script.encode()]
    for path, raw in zip(outputs, values):
        with path.open("xb") as stream:
            stream.write(raw)
    print(json.dumps({"protocol_sha256": sha(outputs[0]), "manifest_sha256": sha(outputs[1]),
                      "payload_sha256": sha(outputs[2]), "payload_bytes": outputs[2].stat().st_size,
                      "torch_or_rollout_executed": False, "optimizer_updates": 0, "real_data_opened": False}))


if __name__ == "__main__":
    main()
