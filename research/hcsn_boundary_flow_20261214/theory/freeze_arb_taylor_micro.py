"""Create-only four-branch residual protocol; no Arb import or integration."""

import base64
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import zlib


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    paths = [HERE/("arb_taylor_micro_"+name+"_v1"+extension) for name, extension in
             (("protocol", ".json"), ("manifest", ".json"), ("payload", ".py"))]
    if any(path.exists() for path in paths):
        raise FileExistsError("fresh immutable micro outputs required")
    if sha(ROOT/"reference/liquidity_field_table_v1.json") != "917aa1e199f80caffe3a8039bcae8d7791b56b7eaead58e237951b1e9923fcd8":
        raise ValueError("old frozen table changed")
    old_name = "theory/causal_spiking_v1/autonomous_far_large.json"
    old = json.loads((ROOT/old_name).read_text())
    if old["theta"] != [.1, .7, .0004, 2.] or old["constant_bias"] != -.005000000000000001:
        raise ValueError("same fixed far family required")
    events = [row for row in old["summary"]["events"]["spike_down"] if row["qualified_transverse"]]
    origin = events[-2]["time"]
    samples = old["summary"]["trajectory_sample"]
    choices = [(1., "negative_core", 972), (8., "negative_confinement", 975),
               (24., "positive_confinement", 983), (40., "positive_core", 991)]
    cases = []
    for offset, branch, expected_index in choices:
        index = min(range(len(samples["times"])),
                    key=lambda i: (abs(samples["times"][i]-(origin+offset)), i))
        if index != expected_index:
            raise ValueError("fixed old sample selection changed")
        state = samples["states"][index]
        transformed = [F(state[0]), F(state[1]), F(state[2]), F(state[2])-F(state[3])/2]
        cases.append({"name": branch, "branch": branch, "predeclared_offset": offset,
                      "old_sample_index": index, "old_sample_time": samples["times"][index],
                      "old_physical_state_binary64": state,
                      "exact_transformed_initial_state_rational": [str(v) for v in transformed]})
    sources = ["reference/liquidity_field_table_v1.json", "learning/independent_review.py",
               "theory/arb_taylor_micro.py", "theory/freeze_arb_taylor_micro.py", old_name,
               "theory/causal_seam_bounds.py", "theory/causal_seam_bounds_v1.json",
               "theory/causal_return_bounds_protocol_v1.json", "theory/causal_return_bounds_v1.json"]
    for name in sources:
        if name.endswith(".py"):
            compile((ROOT/name).read_text(), name, "exec")
    protocol = {
        "schema": "hcsn-arb-fixed-four-branch-micro-protocol-v1",
        "frozen_before_any_arb_micro_execution": True,
        "source_sha256": {name: sha(ROOT/name) for name in sources},
        "python_flint_version": "0.9.0", "precision_bits": 384, "coefficient_grid_bits": 384,
        "degree": 64, "step_rational": "1/128",
        "pure_branch_defect_target_rational": str(F(1, 2**216)),
        "parameters": {"gain": .1, "eta": .7, "amplitude": .0004, "kappa": 2.,
                       "constant_drive": -.005000000000000001},
        "parameter_interpretation": "Every JSON float is first converted to its exact binary64 rational value, including all448 table entries. Original already-rounded Python confinement widths are preserved. No decimal reinterpretation of model parameters.",
        "coordinates": ["x", "h", "z", "q=z-w/2"],
        "coordinate_weights_rational": ["1", "7/100", "2", "1"],
        "old_trajectory_path": old_name,
        "sample_selection": "Previous-to-last old qualified downward crossing, plus fixed offsets1/8/24/40; nearest saved sample, ties by smaller index. No new integration or output-based replacement.",
        "old_sample_origin_time": origin,
        "cases": cases,
        "coefficient_policy": "Construct normalized-time candidate coefficients recursively, choose each midpoint on exact2^-384 grid, then independently validate the residual of that exact polynomial. Store all integer coefficients and exact endpoint sums. A future connected path must reuse the exact prior endpoint, without discarded rounding jumps.",
        "defect_method": "Real Taylor-Lagrange theorem: sum absolute low-order coefficients of Q'/h-F(Q) at0 plus the interval p-th coefficient of -F(Q(u+v)) for everyu in[0,1]. Q^(k)(u)/k! enclosed by binomial-Horner; every analytic denominator has strictly positive whole-interval constant term. No finite sampling substitutes for remainder bounds.",
        "binary64_rhs_reference_absolute_tolerance": 1e-11,
        "guards": "Full Q([0,1]) must lie strictly inside its declared one-of-four analytic branches and inside the previously proved auxiliary state box. Every reciprocal denominator ball must be strictly positive. Bound failure is a scientific failed gate, not a reason to change points, order, step or precision.",
        "timing_policy": "Each case reports coefficient generation, complete defect enclosure, total wall/CPU time and series-field call count. Four-case costs only inform a conditional future7808-base-step estimate; they do not prove all full-orbit steps meet this bound or cost.",
        "cooperative_seconds": 540, "outer_limit_seconds": 600,
        "resource": {"cpu_cores": 1, "numeric_threads": 1, "memory_bytes": 2147483648},
        "dependency_policy": "Only isolated python-flint0.9.0 with recorded wheel/import identity; do not mutate the speech Torch environment. Original fixed-wheel download timeout is preserved separately. Missing dependency is not a mathematical failure.",
        "failure_policy": "Retain each case, exception, full partial progress and failure. No automatic precision/order/step changes or new sample selection. Budget exhaustion keeps available cases and marks incomplete.",
        "scope": "Four short exact-polynomial paths from predetermined old samples. This tests a rigorous whole-interval residual kernel and its cost. No whole-cycle propagation, seam localization, return root, center refinement, variational equation, periodic-orbit existence, local attraction, neural training or benchmark superiority is claimed.",
    }
    protocol_name = "theory/arb_taylor_micro_protocol_v1.json"
    protocol_bytes = (json.dumps(protocol, indent=2, allow_nan=False)+"\n").encode()
    files = {name: (ROOT/name).read_bytes() for name in sources}
    files[protocol_name] = protocol_bytes
    manifest = {"schema": "hcsn-arb-four-branch-micro-manifest-v1",
                "protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(),
                "files_sha256": {name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()}}
    archive = {"manifest": manifest, "files": {name: {"sha256": hashlib.sha256(raw).hexdigest(),
               "base64": base64.b64encode(raw).decode()} for name, raw in files.items()}}
    encoded = base64.b64encode(zlib.compress(json.dumps(archive, sort_keys=True).encode(), 9)).decode()
    payload = '''"""Frozen Arb micro payload; execute only in its separately scheduled window."""
import base64, hashlib, json, os, runpy, sys, time, traceback, zlib, zipfile
from pathlib import Path
started = time.perf_counter()
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
DATA = "PACKED_ARCHIVE"
archive = json.loads(zlib.decompress(base64.b64decode(DATA)))
root = Path.cwd()/"hcsn_arb_taylor_micro_v1"
root.mkdir(exist_ok=False)
inputs = root/"inputs"
for name, item in archive["files"].items():
    relative = Path(name)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("relative frozen input required")
    raw = base64.b64decode(item["base64"])
    if hashlib.sha256(raw).hexdigest() != item["sha256"]:
        raise ValueError("frozen micro payload member changed")
    path = inputs/relative
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
with (root/"payload_manifest.json").open("x") as stream:
    stream.write(json.dumps(archive["manifest"], indent=2, sort_keys=True)+"\\n")
sys.path.insert(0, str(inputs))
sys.path.insert(0, str(inputs/"theory"))
sys.argv = [str(inputs/"theory/arb_taylor_micro.py"),
            "--protocol", str(inputs/"theory/arb_taylor_micro_protocol_v1.json"),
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
    with zipfile.ZipFile(root/"micro_results_v1.zip", "x", compression=zipfile.ZIP_DEFLATED) as packed:
        for path in retained:
            packed.write(path, path.relative_to(root).as_posix())
    retained.append(root/"micro_results_v1.zip")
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
    compile(payload, str(paths[2]), "exec")
    contents = [protocol_bytes, (json.dumps(manifest, indent=2, sort_keys=True)+"\n").encode(), payload.encode()]
    for path, raw in zip(paths, contents):
        with path.open("xb") as stream:
            stream.write(raw)
    print(json.dumps({"protocol_sha256": sha(paths[0]), "manifest_sha256": sha(paths[1]),
                      "payload_sha256": sha(paths[2]), "payload_bytes": paths[2].stat().st_size,
                      "arb_imported_or_math_test_executed": False}, indent=2))


if __name__ == "__main__":
    main()
