"""Read saved NPY/JSON bytes only; no NumPy or product-module imports."""

import ast
import hashlib
import json
import math
from collections import Counter
from fractions import Fraction
from pathlib import Path
import struct
import time
import zipfile


HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent
ATTEMPT = RESULTS / "collected/recurrent-symmetry-release-attempt"
OUTPUT = ATTEMPT / "output"
started_wall, started_cpu = time.perf_counter(), time.process_time()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def f64_array(archive, name):
    raw = archive.read(name + ".npy")
    assert raw[:6] == b"\x93NUMPY"
    version = raw[6]
    width = 2 if version == 1 else 4
    length = struct.unpack("<H" if width == 2 else "<I", raw[8 : 8 + width])[0]
    offset = 8 + width + length
    header = ast.literal_eval(raw[8 + width : offset].decode("latin1"))
    assert header["descr"] == "<f8" and not header["fortran_order"]
    count = math.prod(header["shape"])
    assert len(raw) - offset == count * 8
    values = struct.unpack("<" + "d" * count, raw[offset:])
    assert all(math.isfinite(value) for value in values)
    return header["shape"], values


def exact_rank(rows):
    matrix = [[Fraction(value) for value in row] for row in rows]
    rank = 0
    for col in range(len(matrix[0])):
        pivot = next((row for row in range(rank, len(matrix)) if matrix[row][col]), None)
        if pivot is None:
            continue
        matrix[rank], matrix[pivot] = matrix[pivot], matrix[rank]
        divisor = matrix[rank][col]
        matrix[rank] = [value / divisor for value in matrix[rank]]
        for row in range(rank + 1, len(matrix)):
            multiplier = matrix[row][col]
            matrix[row] = [a - multiplier * b for a, b in zip(matrix[row], matrix[rank])]
        rank += 1
        if rank == len(matrix):
            break
    return rank


def exact_determinant(rows):
    matrix = [[Fraction(value) for value in row] for row in rows]
    determinant = Fraction(1)
    for col in range(len(matrix)):
        pivot = next((row for row in range(col, len(matrix)) if matrix[row][col]), None)
        if pivot is None:
            return Fraction(0)
        if pivot != col:
            matrix[col], matrix[pivot] = matrix[pivot], matrix[col]
            determinant = -determinant
        diagonal = matrix[col][col]
        determinant *= diagonal
        for row in range(col + 1, len(matrix)):
            multiplier = matrix[row][col] / diagonal
            matrix[row] = [a - multiplier * b for a, b in zip(matrix[row], matrix[col])]
    return determinant


result = json.loads((OUTPUT / "RESULT.json").read_text())
verification = json.loads((RESULTS / "readonly_verification_v1.json").read_text())
ledger = json.loads((OUTPUT / "training_ledger.json").read_text())
events = json.loads((OUTPUT / "source_call_events.json").read_text())
assert result["status"] == verification["status"] == "passed"
assert verification["check_count"] == len(verification["checks"]) == 5816
assert verification["failure_count"] == 0
assert all(check["passed"] for check in verification["checks"])
assert len(ledger) == 12 and sum(row["physical_step_delta"] for row in ledger) == 12
event_calls = Counter(event["function"].split(".")[-1] for event in events if event["event"] == "call")
assert dict(event_calls) == {name: values["calls"] for name, values in result["source_call_totals"].items()}
metrics_by_name = {arm["name"]: arm for arm in verification["arm_metrics"]}
reviews = []
with zipfile.ZipFile(OUTPUT / "arrays.npz") as archive:
    names = archive.namelist()
    assert len(names) == len(set(names)) == 2453
    for kind, bias_keys in (("gru", ["bn"]), ("diag_ssm", ["bx"]), ("cfc", ["bf1", "bf2"])):
        for arm in ("zero", "active", "null", "balanced"):
            name = kind + "__" + arm
            before = name + "__before__p__"
            after = name + "__after__p__"
            changed = []
            for member in names:
                if member.startswith(before):
                    other = member.replace(before, after, 1)
                    if archive.read(member) != archive.read(other):
                        changed.append(member[len(before) : -4])
            shape, state = f64_array(archive, name + "__fresh_zero_state")
            assert shape == (1, 8)
            gaps = [float(abs(Fraction(state[i]) - Fraction(state[i + 4]))) for i in range(4)]
            assert gaps == metrics_by_name[name]["fresh_state_gaps"]
            bias_gaps = {}
            for key in bias_keys:
                shape, values = f64_array(archive, after + key)
                assert shape == (8,)
                bias_gaps[key] = [float(abs(Fraction(values[i]) - Fraction(values[i + 4]))) for i in range(4)]
                assert bias_gaps[key] == metrics_by_name[name]["bias_gaps"][key]
            row = {"name": name, "changed_parameters": changed, "fresh_state_gaps": gaps, "bias_gaps": bias_gaps}
            if arm == "active":
                shape, wh = f64_array(archive, after + "Wh")
                assert shape == (10, 8)
                state_rows = [wh[8 * i : 8 * (i + 1)] for i in range(8)]
                identical_columns = all(row[i] == row[i + 4] for row in state_rows for i in range(4))
                assert identical_columns
                assert archive.read(before + "Wh.npy") == archive.read(after + "Wh.npy")
                rank = exact_rank(state_rows)
                assert rank == 4
                minor = exact_determinant([row[:4] for row in state_rows[:4]])
                assert minor != 0
                _, wy = f64_array(archive, after + "Wy")
                assert all(wy[3 * i] == wy[3 * i + 1] == 0 for i in range(8))
                control_budget = metrics_by_name[name]["worst_control_state_budget"]
                row.update({
                    "actual_dyadic_state_head_rank": rank,
                    "paired_head_columns_exactly_identical": identical_columns,
                    "head_state_matrix_unchanged_bytes": True,
                    "after_Wh_npy_sha256": hashlib.sha256(archive.read(after + "Wh.npy")).hexdigest(),
                    "rank_lower_witness": {
                        "rows_zero_based": [0, 1, 2, 3],
                        "columns_zero_based": [0, 1, 2, 3],
                        "determinant_numerator": str(minor.numerator),
                        "determinant_denominator": str(minor.denominator),
                        "determinant_approximation": float(minor),
                    },
                    "state_dependent_logit_columns": [2],
                    "minimum_fresh_state_gap_to_frozen_worst_control_budget": min(gaps) / control_budget,
                    "state_lower_bounds": metrics_by_name[name]["state_lower"],
                    "frozen_worst_control_state_budget": control_budget,
                })
            reviews.append(row)

report = {
    "schema": "hepta.recurrent-release-independent-scope-review.v1",
    "status": "passed",
    "scope": "Read archived bytes, compare reported metrics, count saved source events, and perform exact Fraction elimination. No source/model/optimizer execution.",
    "independent_scientific_confirmation_samples": 0,
    "new_source_calls": 0,
    "new_optimizer_steps": 0,
    "new_remote_jobs": 0,
    "source_ref": result["source_ref"],
    "inputs": {
        str(path.relative_to(RESULTS)): {"bytes": path.stat().st_size, "sha256": sha(path)}
        for path in (RESULTS / "recurrent-symmetry-release-results.tar.gz", OUTPUT / "RESULT.json", OUTPUT / "arrays.npz", OUTPUT / "training_ledger.json", OUTPUT / "source_call_events.json", RESULTS / "readonly_verification_v1.json")
    },
    "archived_calls": dict(event_calls),
    "archived_Adam_steps": 12,
    "archived_verifier_check_count": 5816,
    "archived_verifier_failure_count": 0,
    "worker_python": result["python"],
    "worker_numpy": result["numpy"],
    "repository_numpy_pin_satisfied": result["repository_numpy_pin_satisfied"],
    "arm_reviews": reviews,
    "active_readout_conclusion": "For every archived active case U_actual=[B B] exactly and Fraction rank(U_actual)=4. Fixed/exogenous-action head queries therefore factor through four state coordinates in the real reference; generic rank(U)+rank(D)<=5 is valid but loose for this specific active D.",
    "review_process_cpu_seconds": time.process_time() - started_cpu,
    "review_wall_seconds": time.perf_counter() - started_wall,
}
(HERE / "REVIEW.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
print(json.dumps({"status": report["status"], "active_exact_ranks": {row["name"]: row["actual_dyadic_state_head_rank"] for row in reviews if "actual_dyadic_state_head_rank" in row}, "new_source_calls": 0, "report": str(HERE / "REVIEW.json")}, ensure_ascii=False))
