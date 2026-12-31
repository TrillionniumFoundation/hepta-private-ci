"""Check only real-budget input contracts; no LP, core, or task evaluation."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import time
import uuid
import warnings

import numpy as np


def load_guard(path, tag):
    spec = importlib.util.spec_from_file_location(tag, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def inputs(dimension):
    field = np.zeros((2, dimension), dtype="<f4")
    field[:, 0] = (-.5, .5)
    design = np.zeros((3, dimension), dtype=np.float64)
    design[:, 0] = (.5, .75, 1.)
    return (field, field.copy(), design, np.ones(3, dtype=np.int64),
            np.full(3, .1), np.ones(dimension))


def main(original_directory, output_file):
    started = time.perf_counter()
    here, original = Path(__file__).resolve().parent, Path(original_directory)
    complex_cases = [
        ("python_complex_nonzero_imag", complex(4, 1)),
        ("python_complex_zero_imag", complex(4, 0)),
        ("numpy_complex64_nonzero_imag", np.complex64(4 + 1j)),
        ("numpy_complex64_zero_imag", np.complex64(4)),
        ("numpy_complex128_nonzero_imag", np.complex128(4 + 1j)),
        ("numpy_complex128_zero_imag", np.complex128(4)),
        ("numpy_complex_scalar_array", np.array(4 + 1j)),
        ("numpy_complex_vector_array", np.array([4 + 1j])),
    ]
    other_invalid = [("bool", True), ("numpy_bool", np.bool_(True)),
                     ("zero", 0.), ("negative", -1.), ("nan", float("nan")),
                     ("positive_infinity", float("inf")), ("negative_infinity", -float("inf"))]
    valid = [("python_int", 4), ("python_float", 4.),
             ("numpy_float32", np.float32(4)), ("numpy_float64", np.float64(4))]
    result = dict(schema="hepta.hcsn.budget-input-contract.v1",
        execution_id=str(uuid.uuid4()), utc=datetime.now(timezone.utc).isoformat(),
        provider=os.environ.get("HCSN_EXECUTION_PROVIDER", "unspecified CPU"),
        python=platform.python_version(), numpy=np.__version__, lp_calls=0,
        core_forward_calls=0, new_seeds=0, task_evaluations=0,
        science_source_commit="285f79710d6ed52b0ee62b9026c35ff61e470a9a",
        science_archive_commit="d356a5e2f821c57d9fafcd925b7c9d5dc9f99244", checks={})
    for filename, dimension in (("guard.py", 24), ("belief_guard.py", 25)):
        patched = load_guard(here / filename, "patched_" + filename[:-3])
        legacy = load_guard(original / filename, "legacy_" + filename[:-3])
        args = inputs(dimension)
        invalid = []
        for label, value in complex_cases + other_invalid:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                try:
                    patched.certify(*args, value)
                except ValueError:
                    rejected = True
                else:
                    rejected = False
            assert rejected and not caught, label
            invalid.append(dict(case=label, rejected_with_value_error=True, warnings=0))
        unchanged = []
        for label, value in valid:
            before, after = legacy.certify(*args, value), patched.certify(*args, value)
            assert before == after and after["accepted"]
            unchanged.append(dict(case=label, unchanged=True, accepted=True))
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            baseline = legacy.certify(*args, np.complex128(4 + 1j))
        assert baseline["accepted"] and float(baseline["stored_metric_budget"]) == 4.
        result["checks"][filename] = dict(dimension=dimension,
            original_sha256=hashlib.sha256((original / filename).read_bytes()).hexdigest(),
            patched_sha256=hashlib.sha256((here / filename).read_bytes()).hexdigest(),
            legacy_numpy_complex_budget_was_accepted=baseline["accepted"],
            legacy_warnings=[type(w.message).__name__ for w in caught],
            rejected_inputs=invalid, valid_inputs=unchanged)
    result["verifier_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    result["all_checks_pass"] = True
    result["elapsed_seconds"] = time.perf_counter() - started
    with Path(output_file).open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps(result, separators=(",", ":"), allow_nan=False), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--original-directory", required=True)
    parser.add_argument("--output-file", required=True)
    arguments = parser.parse_args()
    main(arguments.original_directory, arguments.output_file)
