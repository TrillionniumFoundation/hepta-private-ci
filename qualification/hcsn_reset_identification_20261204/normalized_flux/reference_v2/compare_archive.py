"""Postprocessing only: frozen reference comparison and raw-byte archive parts."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent
PRODUCER = Path("/home/qian-qi/HeptaRuntimeTasks/hcsn-normalized-flux-cpu-20261204-v1")
EXPECTED = {
    BASE/"results.json": "d110452d6fbc67f69d42a808d8b8890561a57a0db9465fdde53b32f02fab7ac8",
    BASE/"final_arrays.npz": "560d6248d8665310e358cb00af1564cbcd6f336e45c201fab9ba6e4d3ad10ddb",
    PRODUCER/"arrays.npz": "36192439c6d11a3162274350f906371d472e80d579c66b59bca46a01422b7fb0",
    PRODUCER/"build_results.json": "15c46c3cfbacdd8a491c92c9c28d806e7bc6051ad83f1653e036736ac9fa469b",
}


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def git_blob_sha(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


for path, expected in EXPECTED.items():
    if sha256(path.read_bytes()) != expected:
        raise ArithmeticError("Frozen input changed: "+str(path))
reference = json.loads((BASE/"results.json").read_text())
assert reference["complete"] and reference["all_reference_rows_accepted"]
with np.load(PRODUCER/"arrays.npz", allow_pickle=False) as stored:
    names = stored.files
    inp = stored["physical_input"]
    excitation = stored["excitation"]
    value = stored["fine_grid_value"]
    derivative = stored["fine_grid_derivative"]
    assert inp.shape == excitation.shape == (12,)
    assert value.shape == derivative.shape == (12, 3)
    assert all(a.dtype == np.float64 for a in (inp, excitation, value, derivative))
ref_i = np.array([row["I"] for row in reference["rows"]])
ref_u = np.array([row["u"] for row in reference["rows"]])
ref_value = np.array([row["output"] for row in reference["rows"]])
ref_derivative = np.array([row["derivative_excitatory_u"] for row in reference["rows"]])
value_error = value-ref_value
derivative_error = derivative-ref_derivative
comparison = {
    "computed_at_utc": datetime.now(timezone.utc).isoformat(),
    "reference_source_sha256": sha256((BASE/"reference_v2.py").read_bytes()),
    "reference_seal_sha256": sha256((BASE/"SEAL.json").read_bytes()),
    "input_sha256": {str(p): digest for p, digest in EXPECTED.items()},
    "producer_npz_keys": names,
    "reference_all_rows_accepted": True,
    "physical_inputs_bit_identical": bool(np.array_equal(inp, ref_i)),
    "physical_input_max_abs_difference": float(np.max(np.abs(inp-ref_i))),
    "excitation_max_abs_difference": float(np.max(np.abs(excitation-ref_u))),
    "shape": [12, 3], "dtype": "float64", "threshold": 1e-5,
    "maximum_absolute_value_error": float(np.max(np.abs(value_error))),
    "maximum_absolute_derivative_u_error": float(np.max(np.abs(derivative_error))),
    "value_errors": value_error.tolist(),
    "derivative_u_errors": derivative_error.tolist(),
    "value_gate": bool(np.max(np.abs(value_error)) <= 1e-5),
    "derivative_u_gate": bool(np.max(np.abs(derivative_error)) <= 1e-5),
    "physical_residual_old_1e_8_pass_count": sum(
        row["physical_residual_also_meets_old_1e_8"] for row in reference["rows"]),
    "original_local_reference_remains_failed": True,
    "not_a_continuum_error_certificate": True,
}
comparison["primary_comparison_pass"] = bool(
    comparison["physical_inputs_bit_identical"] and
    comparison["value_gate"] and comparison["derivative_u_gate"])
write_json(BASE/"COMPARISON.json", comparison)

raw = (BASE/"final_arrays.npz").read_bytes()
parts_dir = BASE/"final_arrays.npz.parts"
parts_dir.mkdir(exist_ok=False)
parts = []
for index, offset in enumerate(range(0, len(raw), 400000)):
    block = raw[offset:offset+400000]
    name = str(index).zfill(3)+".part"
    with (parts_dir/name).open("xb") as stream:
        stream.write(block)
    parts.append({"path": "final_arrays.npz.parts/"+name, "bytes": len(block),
                  "sha256": sha256(block), "git_blob_sha": git_blob_sha(block)})
part_manifest = {
    "source": "final_arrays.npz", "source_sha256": sha256(raw),
    "source_bytes": len(raw), "part_bytes": 400000,
    "parts": parts,
    "reconstruction": "Concatenate part raw bytes in listed order; verify size and SHA256.",
}
write_json(BASE/"ARRAY_PARTS.json", part_manifest)
print(json.dumps({k: comparison[k] for k in (
    "physical_inputs_bit_identical", "physical_input_max_abs_difference",
    "excitation_max_abs_difference", "maximum_absolute_value_error",
    "maximum_absolute_derivative_u_error", "primary_comparison_pass",
    "physical_residual_old_1e_8_pass_count")}), flush=True)
print(json.dumps({"comparison_sha256": sha256((BASE/"COMPARISON.json").read_bytes()),
                  "parts_manifest_sha256": sha256((BASE/"ARRAY_PARTS.json").read_bytes()),
                  "number_of_parts": len(parts)}), flush=True)
