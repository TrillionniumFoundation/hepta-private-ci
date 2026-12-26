import os
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"
import hashlib
import io
import json
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
import zipfile
from fractions import Fraction
import numpy as np


def snapshot(records):
    temporary = Path("ACTION_FIT.zip.tmp")
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in records.items():
            archive.writestr(name, content)
    os.replace(temporary, "ACTION_FIT.zip")


def interrupted(signum, frame):
    raise TimeoutError("predeclared CPU or wall bound")


def main():
    started = time.process_time()
    records = {"PROTOCOL.json": json.dumps(CONTRACT, sort_keys=True).encode()}
    result = {"schema": "hepta.wsp.action-fit.e16e.v1", "completed": False, "arms": {},
              "python_version": sys.version, "numpy_version": np.__version__, "production_adoption": False}
    snapshot(records)
    resource.setrlimit(resource.RLIMIT_CPU, (540, 560))
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.alarm(570)
    try:
        source = Path(__file__).read_bytes()
        result["source_sha256"] = hashlib.sha256(source).hexdigest()
        content = Path("../inputs/CONSTRAINTS.private.npz").read_bytes()
        if hashlib.sha256(content).hexdigest() != CONTRACT["input_sha256"]:
            raise ValueError("input mismatch")
        radius_exact = Fraction(CONTRACT["radius"])
        radius = float(radius_exact) * (1 - 2.0 ** -40)
        with np.load(io.BytesIO(content), allow_pickle=False) as inputs:
            for scope in CONTRACT["candidate_scopes"]:
                source_scope = "teacher_support" if scope.endswith("no_extra_features") else scope
                matrix = inputs[source_scope + "_matrix"].copy()
                target, weights = inputs[source_scope + "_rhs"], inputs[source_scope + "_weights"]
                if scope.endswith("no_extra_features"):
                    for block in range(3):
                        matrix[:, block * 53 + 49:block * 53 + 53] = 0
                for method, solver in (("direct", direct), ("adam", adam)):
                    label = scope + "_" + method
                    records["INTENT.json"] = json.dumps({"label": label, "maximum_adam_steps": 4096 if method == "adam" else 0}).encode()
                    snapshot(records)
                    arm_start = time.process_time()
                    parameters, detail = solver(matrix, target, weights, radius)
                    detail["CPU_seconds"] = time.process_time() - arm_start
                    detail["norm"] = float(np.linalg.norm(parameters))
                    detail["exact_radius_pass"] = sum((Fraction(float(value)) ** 2 for value in parameters), Fraction()) <= radius_exact ** 2
                    if not detail["exact_radius_pass"] or not np.isfinite(parameters).all():
                        raise ArithmeticError("invalid output parameters")
                    raw_parameters = parameters.astype("<f8").tobytes()
                    detail["sha256"] = hashlib.sha256(raw_parameters).hexdigest()
                    records[label + ".f64le"] = raw_parameters
                    result["arms"][label] = detail
                    records["PARTIAL_RESULT.json"] = json.dumps(result, sort_keys=True, allow_nan=False).encode()
                    snapshot(records)
        result["completed"] = True
    except BaseException as error:
        result["error"] = repr(error)
        result["traceback"] = traceback.format_exc()
    finally:
        signal.alarm(0)
        result["CPU_seconds"] = time.process_time() - started
        result["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        records["RESULT.json"] = json.dumps(result, sort_keys=True, allow_nan=False).encode()
        snapshot(records)
        Path("SUMMARY.json").write_bytes(records["RESULT.json"])
    print(json.dumps(result, sort_keys=True, allow_nan=False), flush=True)
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    sys.exit(main())
