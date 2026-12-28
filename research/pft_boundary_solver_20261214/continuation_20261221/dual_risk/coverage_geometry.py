"""Read-only coverage geometry and exact rank lower bounds for stored F32.

A nonzero minor modulo the fixed prime implies a nonzero rational/real minor.
A deficient modular rank is never reported as an upper bound on real rank.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import time
import numpy as np

PRIME = 65521
assert all(PRIME % divisor for divisor in range(2, math.isqrt(PRIME)+1))


def _f32_matrix(value):
    matrix = np.asarray(value)
    if matrix.ndim != 2 or matrix.dtype.kind != "f" or matrix.dtype.itemsize != 4:
        raise ValueError("stored F32 matrix required; implicit narrowing is not allowed")
    if not np.all(np.isfinite(matrix)):
        raise ValueError("finite F32 values required")
    return matrix


def _integer_residues(matrix):
    pairs = [float(value).as_integer_ratio() for value in matrix.ravel(order="C")]
    exponent = max((den.bit_length()-1 for _, den in pairs), default=0)
    residues = np.array([(num % PRIME)*pow(2, exponent-(den.bit_length()-1), PRIME) % PRIME
                         for num, den in pairs], dtype=np.int64).reshape(matrix.shape)
    return residues, exponent


def _minor_determinant(matrix):
    """Independent scalar modular determinant, retaining row-swap signs."""
    rows = [[int(value) for value in row] for row in matrix]
    dimension, determinant = len(rows), 1
    for column in range(dimension):
        pivot = next((row for row in range(column, dimension) if rows[row][column]), None)
        if pivot is None:
            return 0
        if pivot != column:
            rows[column], rows[pivot] = rows[pivot], rows[column]
            determinant = -determinant
        diagonal = rows[column][column]
        determinant = determinant*diagonal % PRIME
        inverse = pow(diagonal, -1, PRIME)
        for row in range(column+1, dimension):
            factor = rows[row][column]*inverse % PRIME
            for j in range(column, dimension):
                rows[row][j] = (rows[row][j]-factor*rows[column][j]) % PRIME
    return determinant % PRIME


def rank_lower_bound_f32(value, row_labels=None):
    matrix = _f32_matrix(value)
    residues, exponent = _integer_residues(matrix)
    work = residues.copy()
    m, n = matrix.shape
    labels = np.arange(m)
    pivot_rows, pivot_columns = [], []
    rank = 0
    for column in range(n):
        if rank == m:
            break
        choices = np.flatnonzero(work[rank:, column])
        if not len(choices):
            continue
        pivot = rank+int(choices[0])
        work[[rank, pivot]] = work[[pivot, rank]]
        labels[[rank, pivot]] = labels[[pivot, rank]]
        pivot_rows.append(int(labels[rank]))
        pivot_columns.append(column)
        inverse = pow(int(work[rank, column]), -1, PRIME)
        work[rank] = work[rank]*inverse % PRIME
        factors = work[rank+1:, column].copy()
        # Every product is at most 65520**2 < 2**32; no summation occurs.
        work[rank+1:] = (work[rank+1:]-factors[:, None]*work[rank][None, :]) % PRIME
        rank += 1
    minor = residues[np.ix_(pivot_rows, pivot_columns)]
    determinant = _minor_determinant(minor)
    if determinant == 0:
        raise AssertionError("selected minor failed independent modular determinant")
    saturated = rank == min(matrix.shape)
    result = dict(prime=PRIME, shape=list(matrix.shape), common_denominator_exponent=exponent,
        scaled_matrix="2**exponent times the exact stored F32 rational matrix",
        modular_rank=rank, real_rank_lower_bound=rank,
        exact_real_rank_if_saturated=rank if saturated else None,
        modular_deficiency_is_not_real_rank_upper_bound=True,
        pivot_rows=pivot_rows, pivot_columns=pivot_columns,
        minor_determinant_mod_prime=int(determinant),
        nonzero_minor_size=rank, maximum_int64_product=(PRIME-1)**2,
        canonical_le_f32_sha256=hashlib.sha256(matrix.astype("<f4").tobytes(order="C")).hexdigest())
    if row_labels is not None:
        if len(row_labels) != m:
            raise ValueError("row label count differs")
        result["pivot_row_labels"] = [str(row_labels[row]) for row in pivot_rows]
    return result


def zero_risk_target_spectrum(protection, source_risk_rows, target_rows):
    """F64 diagnostic of the energy-normalized target-risk operator, not a rank proof."""
    p, r, s = (np.asarray(value, dtype=float) for value in (protection, source_risk_rows, target_rows))
    joined = np.vstack((p, r))
    _, singular, right = np.linalg.svd(joined, full_matrices=True)
    cutoff = 64*np.finfo(float).eps*max(joined.shape)*singular[0]
    rank = int(np.count_nonzero(singular > cutoff))
    null = right[rank:].T
    image = s @ null / math.sqrt(len(s))
    ss = np.linalg.svd(image, compute_uv=False)
    return dict(scope="ordinary F64 spectrum; target rows are not fresh evaluation rows",
                numerical_rank=rank, zero_risk_width=null.shape[1],
                singular_values=ss.tolist(), lambda_max=float(ss[0]**2) if len(ss) else 0.,
                null_residual=float(np.linalg.norm(joined @ null)),
                orthogonality_residual=float(np.linalg.norm(null.T@null-np.eye(null.shape[1]))))


def run(inputs, output):
    started = time.monotonic()
    inputs, output = Path(inputs).resolve(), Path(output).resolve()
    if output.exists():
        raise RuntimeError("fresh result path required")
    raw_hash = hashlib.sha256(inputs.read_bytes()).hexdigest()
    with np.load(inputs, allow_pickle=False) as archive:
        p = archive["protection_hidden"].copy()
        calibration, transfer = archive["calibration_hidden"].copy(), archive["transfer_hidden"].copy()
        h = archive["teacher_hidden"].copy()
    r = np.vstack((calibration, transfer))
    labels = (["protection:"+str(i) for i in range(len(p))]
              +["calibration:"+str(i) for i in range(len(calibration))]
              +["exposed_transfer:"+str(i) for i in range(len(transfer))])
    source = rank_lower_bound_f32(np.vstack((p, r)), labels)
    combined = rank_lower_bound_f32(np.vstack((p, r, h)), labels+["target:"+str(i) for i in range(len(h))])
    result = dict(schema="hepta.pft.coverage-geometry.exact-f32-rank.v1",
        input_sha256=raw_hash, source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        protection_and_exposed_risk=source, plus_target_hidden=combined,
        target_spectrum=zero_risk_target_spectrum(p, r, h),
        fresh64_read=False, new_candidates=0, new_model_calls=0,
        input_unchanged=hashlib.sha256(inputs.read_bytes()).hexdigest()==raw_hash,
        wall_seconds=time.monotonic()-started)
    output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    record = run(args.inputs, args.output)
    print(json.dumps({"rank_PR":record["protection_and_exposed_risk"]["exact_real_rank_if_saturated"],
                      "rank_PRH":record["plus_target_hidden"]["exact_real_rank_if_saturated"],
                      "target_lambda_max":record["target_spectrum"]["lambda_max"],
                      "wall_seconds":record["wall_seconds"]}, indent=2))
