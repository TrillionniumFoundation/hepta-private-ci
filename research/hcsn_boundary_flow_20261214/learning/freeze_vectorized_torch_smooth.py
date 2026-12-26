"""Create-only synthetic core qualification; never integrates or trains."""
import base64
import hashlib
import json
import math
from pathlib import Path
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    protocol_path = HERE/"vectorized_torch_qualification_protocol_v1.json"
    manifest_path = HERE/"vectorized_torch_qualification_manifest_v1.json"
    payload_path = HERE/"vectorized_torch_qualification_payload_v1.py"
    if any(path.exists() for path in (protocol_path, manifest_path, payload_path)):
        raise FileExistsError("new frozen qualification identities required")
    files = ["reference/liquidity_field.py", "reference/liquidity_field_table_v1.json",
             "confinement.py", "causal_network.py", "smooth_receiver.py",
             "learning/vectorized_torch_smooth.py", "learning/qualify_vectorized_torch_smooth.py",
             "learning/speech_models.py", "learning/freeze_vectorized_torch_smooth.py"]
    weights2 = [[.12, -.06], [.04, .08]]
    protocol = {
        "schema": "hcsn-vectorized-torch-smooth-qualification-protocol-v1",
        "frozen_before_any_torch_qualification_execution": True,
        "model_parameters_fixed": {"eta": .7, "amplitude": .0004, "kappa": 2.},
        "cooperative_seconds": 800,
        "value_absolute_tolerance": 5e-12,
        "gradient_absolute_tolerance": 2e-8, "gradient_relative_tolerance": 2e-6,
        "finite_difference_step": 2e-6, "inverse_gradient_absolute_tolerance": 2e-10,
        "cases": [
            {"name": "two_sample_core", "modes": ["financial", "linearized"], "steps": 4,
             "margin_state": [[[.04, .11, .08, .06], [.08, .14, .16, .12]],
                              [[.025, .10, -.12, -.04], [.065, .13, .24, .2]]],
             "weights": weights2, "drive": [[.012, -.019], [-.009, .017]]},
            {"name": "exterior_financial", "modes": ["financial"], "steps": 4,
             "margin_state": [[[-.35, .7, -.8, -.7], [.25, 1.2, .5, .4]]],
             "weights": weights2, "drive": [[.018, -.027]]},
            {"name": "eight_cell_full_matrix", "modes": ["financial", "linearized"], "steps": 2,
             "margin_state": [[[.035+.005*j, .105+.004*j, -.18+.06*j, -.1+.04*j] for j in range(8)]],
             "weights": [[.16*math.sin((i+1)*(j+2))/8 for j in range(8)] for i in range(8)],
             "drive": [[.025*math.sin(j+1) for j in range(8)]]}],
        "benchmark": {"seed": 2026121491, "batch": 32, "cells": 8, "frames": 6,
                      "substeps": 16, "dt": 1/128, "warmups": 1, "repeats": 2},
        "parameter_counts": {"hcsn": 850, "linearized_hcsn": 850, "lif": 858, "sdpa": 954},
        "dummy_model_seed": 2026121492,
        "gradient_policy": "Every physical initial scalar, physical W entry and drive scalar is checked against complete NumPy primal central differences; boundary endpoint initial Jacobian uses frozen NumPy actual A; ordinary Torch inverse is a separate first-derivative comparator. No ideal inverse replacement.",
        "timing_policy": "Each core benchmark includes fresh differentiable inputs, all96 SSPRK steps, physical observations, scalar loss, first backward, complete guard collection and finite gradients. One warmup and two retained measured repetitions per mode. Process peak RSS is cumulative, not an isolated activation allocator peak.",
        "scope": "Synthetic first-order operator qualification and no-label cost/parameter-layout check; no optimizer, no real dataset access, no classification result, no superiority claim, no double backward contract.",
        "source_sha256": {name: sha(ROOT/name) for name in files}}
    with protocol_path.open("x") as stream:
        stream.write(json.dumps(protocol, indent=2, allow_nan=False)+"\n")
    files.append("learning/vectorized_torch_qualification_protocol_v1.json")
    manifest = {"schema": "hcsn-vectorized-torch-qualification-manifest-v1",
                "protocol_sha256": sha(protocol_path), "files_sha256": {name: sha(ROOT/name) for name in files}}
    archive = {"manifest": manifest, "files": {name: {"sha256": sha(ROOT/name),
                "base64": base64.b64encode((ROOT/name).read_bytes()).decode()} for name in files}}
    encoded = base64.b64encode(zlib.compress(json.dumps(archive, sort_keys=True).encode(), 9)).decode()
    script = '''"""Self-contained official CPU synthetic qualification, no labels or updates."""
import base64, hashlib, json, os, runpy, sys, time, zlib, zipfile
from pathlib import Path
started = time.perf_counter()
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
DATA = "PACKED_ARCHIVE"
archive = json.loads(zlib.decompress(base64.b64decode(DATA)))
root = Path.cwd()/"hcsn_torch_smooth_qualification_v1"
root.mkdir(exist_ok=False)
inputs = root/"inputs"
for name, item in archive["files"].items():
    relative = Path(name)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("relative frozen inputs required")
    raw = base64.b64decode(item["base64"])
    if hashlib.sha256(raw).hexdigest() != item["sha256"]:
        raise ValueError("frozen embedded source changed")
    path = inputs/relative
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
with (root/"payload_manifest.json").open("x") as stream:
    stream.write(json.dumps(archive["manifest"], indent=2, sort_keys=True)+"\\n")
sys.path.insert(0, str(inputs/"learning"))
sys.path.insert(0, str(inputs))
sys.argv = [str(inputs/"learning/qualify_vectorized_torch_smooth.py"),
            "--protocol", str(inputs/"learning/vectorized_torch_qualification_protocol_v1.json"),
            "--output-dir", str(root/"results")]
code = 0
try:
    runpy.run_path(sys.argv[0], run_name="__main__")
except SystemExit as error:
    code = int(error.code or 0)
finally:
    retained = [root/"payload_manifest.json"]+sorted((root/"results").glob("*.json"))+sorted((root/"results").glob("*.jsonl"))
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
if code:
    raise SystemExit(code)
'''.replace("PACKED_ARCHIVE", encoded)
    compile(script, str(payload_path), "exec")
    with payload_path.open("x") as stream:
        stream.write(script)
    with manifest_path.open("x") as stream:
        stream.write(json.dumps(manifest, indent=2, sort_keys=True)+"\n")
    print(json.dumps({"protocol_sha256": sha(protocol_path), "manifest_sha256": sha(manifest_path),
                      "payload_sha256": sha(payload_path), "payload_bytes": payload_path.stat().st_size,
                      "torch_executed": False, "optimizer_updates": 0, "real_data_opened": False}))


if __name__ == "__main__":
    main()
