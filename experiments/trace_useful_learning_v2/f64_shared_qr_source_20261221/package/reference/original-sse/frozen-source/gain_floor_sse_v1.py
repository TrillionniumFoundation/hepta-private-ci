"""Frozen, standard-library-only exact active-face analysis. No native model calls."""
from __future__ import annotations

import argparse
import ast
from collections import Counter
from fractions import Fraction as F
import hashlib
import io
import json
import math
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import traceback
import zipfile

from frozen_contract_v1 import (
    HERE, OUTPUT, EXPERIMENT_ID, WALL_SECONDS, OUTPUT_LIMIT, CONTROL_RESERVE,
    CPU_SECONDS, ADDRESS_SPACE_BYTES,
    verified_read, verify_freeze, verify_runtime, output_size, output_manifest, sha,
)

N = 2560
P = 23
CELLS = (4, 5, 6, 7)
GAINS = (6, 7)
ALWAYS_FREE = tuple(j for j in range(P) if j not in GAINS)
SERIALIZATION_COUNTS = Counter()
FLOOR_FLOAT = 1e-8
FLOOR = F.from_float(FLOOR_FLOAT)
SERIALIZATION_COUNTS["fixed_floor_from_float"] = 1
NPZ_NAMES = {
    "X.npy", "input_words_u64.npy", "clipped_boundaries.npy", "clip_flags.npy",
    "Z.npy", "pair_order.npy", "y.npy", "alias_group_id.npy",
    "alias_key_sorted_row_order.npy",
}


class BudgetExceeded(BaseException):
    pass


class ProofFailure(RuntimeError):
    pass


class FaceRankFailure(Exception):
    def __init__(self, kind, pivot_index, pivot, lower, diagonal):
        super().__init__(kind + " at pivot " + str(pivot_index))
        self.kind = kind
        self.pivot_index = pivot_index
        self.pivot = pivot
        self.lower = lower
        self.diagonal = diagonal


def fraction_from_record(record):
    SERIALIZATION_COUNTS["saved_fraction_parses"] += 1
    return F(int(record["numerator"]), int(record["denominator"]))


def fraction_record(value):
    SERIALIZATION_COUNTS["fraction_records"] += 1
    SERIALIZATION_COUNTS["fraction_decimal_strings"] += 2
    SERIALIZATION_COUNTS["json_fraction_display_attempts"] += 1
    value = F(value)
    try:
        display = float(value)
        finite_display = math.isfinite(display)
    except OverflowError:
        display, finite_display = None, False
        SERIALIZATION_COUNTS["json_fraction_display_overflow"] += 1
    return {
        "numerator": str(value.numerator),
        "denominator": str(value.denominator),
        "binary64_display": display if finite_display else None,
        "display_overflow": not finite_display,
    }


def power_two(exponent):
    SERIALIZATION_COUNTS["power_two_constructions"] += 1
    return F(1 << exponent) if exponent >= 0 else F(1, 1 << (-exponent))


class Book:
    def __init__(self):
        self.counts = Counter()
        self.checks = []
        self.errors = []
        self.phase_times = []
        self.max_bits = {}
        self.start_wall = time.monotonic()
        self.start_cpu = time.process_time()
        self.phase = "start"

    def add(self, key, amount=1):
        self.counts[key] += amount

    def observe(self, value, stage):
        value = F(value)
        row = self.max_bits.setdefault(stage, {"numerator": 0, "denominator": 0})
        row["numerator"] = max(row["numerator"], abs(value.numerator).bit_length())
        row["denominator"] = max(row["denominator"], value.denominator.bit_length())
        return value

    def fadd(self, a, b, key):
        self.add(key)
        return self.observe(a + b, key.split(".")[0])

    def fsub(self, a, b, key):
        self.add(key)
        return self.observe(a - b, key.split(".")[0])

    def fmul(self, a, b, key):
        self.add(key)
        return self.observe(a * b, key.split(".")[0])

    def fdiv(self, a, b, key):
        self.add(key)
        return self.observe(a / b, key.split(".")[0])

    def check(self, name, condition, **details):
        self.checks.append({"name": name, "passed": bool(condition), **details})
        if not condition:
            raise ProofFailure(name)

    def progress(self, phase, **fields):
        self.phase = phase
        row = {
            "phase": phase, "wall_seconds": time.monotonic() - self.start_wall,
            "cpu_seconds": time.process_time() - self.start_cpu, **fields,
        }
        raw = (json.dumps(row, sort_keys=True, allow_nan=False) + "\n").encode()
        self.ensure_bytes(len(raw))
        with (OUTPUT / "PROGRESS.jsonl").open("ab") as file:
            file.write(raw)
        if time.monotonic() - self.start_wall > WALL_SECONDS:
            raise BudgetExceeded("core wall budget exceeded")

    def ensure_bytes(self, extra):
        if output_size() + extra > OUTPUT_LIMIT - CONTROL_RESERVE:
            raise BudgetExceeded("scientific output budget exceeded")

    def write_json(self, relative, value):
        raw = (json.dumps(value, ensure_ascii=False, sort_keys=True,
                          indent=2, allow_nan=False) + "\n").encode()
        self.write_bytes(relative, raw)

    def write_bytes(self, relative, raw):
        self.ensure_bytes(len(raw))
        path = OUTPUT / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as file:
            file.write(raw)

    def error(self, phase, error, **fields):
        self.errors.append({
            "phase": phase, "exception_type": type(error).__name__,
            "message": str(error), **fields,
        })


def npy_f64(raw, shape, name):
    if raw[:8] != b"\x93NUMPY\x01\x00":
        raise ValueError("unexpected frozen NPY format: " + name)
    size = struct.unpack("<H", raw[8:10])[0]
    if size > 4096 or len(raw) < 10 + size:
        raise ValueError("invalid NPY header size")
    header = ast.literal_eval(raw[10:10 + size].decode("latin1"))
    if (not isinstance(header, dict) or set(header) != {"descr", "shape", "fortran_order"}
            or header["descr"] != "<f8" or header["fortran_order"] is not False
            or header["shape"] != shape
            or any(type(v) is not int for v in header["shape"])):
        raise ValueError("frozen NPY shape/type/order differs: " + name)
    count = math.prod(shape)
    data = raw[10 + size:]
    if len(data) != count * 8:
        raise ValueError("NPY payload length differs: " + name)
    values = [x[0] for x in struct.iter_unpack("<d", data)]
    if not all(math.isfinite(x) for x in values):
        raise ValueError("nonfinite original array")
    return values, data


def load_cell_arrays(cell, cell_index, collocation, pins, book):
    raw = verified_read("inputs/cell_" + str(cell) + "/FEATURES.npz", pins)
    with zipfile.ZipFile(io.BytesIO(raw)) as package:
        entries = package.infolist()
        if (len(entries) != 9 or {e.filename for e in entries} != NPZ_NAMES
                or any(e.file_size > 4 * 1024 * 1024 for e in entries)
                or sum(e.file_size for e in entries) > 4 * 1024 * 1024):
            raise ValueError("unexpected frozen NPZ members or sizes")
        x, x_bytes = npy_f64(package.read("X.npy"), (N, 8), "X")
        z, _ = npy_f64(package.read("Z.npy"), (N, 15), "Z")
        y, y_bytes = npy_f64(package.read("y.npy"), (N,), "y")
    design = []
    for row in range(N):
        start = (row * 4 + cell_index) * 9 * 8
        book.check("original.X." + str(cell) + "." + str(row),
                   x_bytes[row * 64:(row + 1) * 64] == collocation[start:start + 64])
        book.check("original.y." + str(cell) + "." + str(row),
                   y_bytes[row * 8:(row + 1) * 8] == collocation[start + 64:start + 72])
        design.append(x[row * 8:(row + 1) * 8] + z[row * 15:(row + 1) * 15])
    book.add("input_scalar_values", N * (P + 1))
    return design, y


def dyadic_columns(design, y, book):
    fractions = []
    exponents = [0] * (P + 1)
    for row, target in zip(design, y):
        full = []
        for j, value in enumerate(row + [target]):
            numerator, denominator = value.as_integer_ratio()
            exponent = denominator.bit_length() - 1
            if denominator != 1 << exponent:
                raise ValueError("binary64 denominator is not dyadic")
            exponents[j] = max(exponents[j], exponent)
            full.append(F(numerator, denominator))
            book.add("dyadic_scalar_conversions")
        fractions.append(full)
    integers = []
    for full in fractions:
        row = []
        for j, value in enumerate(full):
            exponent = value.denominator.bit_length() - 1
            row.append(value.numerator << (exponents[j] - exponent))
            book.add("integer_scaled_scalar_writes")
        integers.append(row)
    max_input_bits = max(abs(v).bit_length() for row in integers for v in row)
    book.max_bits["integer_scaled_inputs"] = {
        "numerator": max(max_input_bits,
                         book.max_bits.get("integer_scaled_inputs", {}).get("numerator", 0)),
        "denominator": 1,
    }
    return fractions, integers, exponents


def integer_moments(rows, book):
    gram = [[0] * P for _ in range(P)]
    rhs = [0] * P
    for i in range(P):
        for j in range(i, P):
            value = 0
            for row in rows:
                value += row[i] * row[j]
                book.add("integer_gram_products")
                book.add("integer_gram_accumulations")
            gram[i][j] = gram[j][i] = value
        book.progress("gram_column_completed", column=i)
    for j in range(P):
        for row in rows:
            rhs[j] += row[j] * row[P]
            book.add("integer_rhs_products")
            book.add("integer_rhs_accumulations")
    square = 0
    for row in rows:
        square += row[P] * row[P]
        book.add("integer_target_squares")
        book.add("integer_target_square_accumulations")
    max_bits = max(abs(v).bit_length() for row in gram for v in row)
    max_bits = max(max_bits, max(abs(v).bit_length() for v in rhs), square.bit_length())
    book.max_bits["saved_integer_moments"] = {
        "numerator": max(max_bits,
                         book.max_bits.get("saved_integer_moments", {}).get("numerator", 0)),
        "denominator": 1,
    }
    return gram, rhs, square


def ldlt(matrix, book):
    n = len(matrix)
    lower = [[F(int(i == j)) for j in range(n)] for i in range(n)]
    diagonal = []
    book.add("ldlt_attempted")
    for j in range(n):
        pivot = F(matrix[j][j])
        for k in range(j):
            term = book.fmul(lower[j][k], lower[j][k], "ldlt.fraction_multiplications")
            term = book.fmul(term, diagonal[k], "ldlt.fraction_multiplications")
            pivot = book.fsub(pivot, term, "ldlt.fraction_subtractions")
            book.add("ldlt.diagonal_sum_terms")
        book.add("ldlt.pivot_checks")
        if pivot <= 0:
            kind = "exact_zero_pivot_rank_undecided" if pivot == 0 else "exact_negative_pivot"
            raise FaceRankFailure(kind, j, pivot, lower, diagonal)
        diagonal.append(pivot)
        book.observe(pivot, "ldlt")
        for i in range(j + 1, n):
            value = F(matrix[i][j])
            for k in range(j):
                term = book.fmul(lower[i][k], lower[j][k], "ldlt.fraction_multiplications")
                term = book.fmul(term, diagonal[k], "ldlt.fraction_multiplications")
                value = book.fsub(value, term, "ldlt.fraction_subtractions")
                book.add("ldlt.offdiagonal_triple_terms")
            lower[i][j] = book.fdiv(value, pivot, "ldlt.offdiagonal_divisions")
    book.add("ldlt_completed")
    return lower, diagonal


def solve_ldlt(lower, diagonal, rhs, book):
    n = len(rhs)
    forward = []
    for i in range(n):
        value = rhs[i]
        for k in range(i):
            value = book.fsub(
                value, book.fmul(lower[i][k], forward[k], "solve.triangular_products"),
                "solve.triangular_subtractions")
        forward.append(value)
    middle = [
        book.fdiv(forward[i], diagonal[i], "solve.diagonal_divisions")
        for i in range(n)
    ]
    backward = [F(0)] * n
    for i in range(n - 1, -1, -1):
        value = middle[i]
        for k in range(i + 1, n):
            value = book.fsub(
                value, book.fmul(lower[k][i], backward[k], "solve.triangular_products"),
                "solve.triangular_subtractions")
        backward[i] = value
    book.add("rhs_solutions")
    return backward


def moment_loss(gram, rhs, square, weights, dy, book, kind):
    rho = []
    for i in range(P):
        value = F(0)
        for j in range(P):
            product = book.fmul(F(gram[i][j]), weights[j], kind + ".matvec_products")
            value = book.fadd(value, product, kind + ".matvec_accumulations")
        rho.append(book.fsub(F(rhs[i]), value, kind + ".rho_subtractions"))
    qdot = F(0)
    wdot = F(0)
    for j in range(P):
        qdot = book.fadd(qdot, book.fmul(F(rhs[j]), weights[j], kind + ".dot_products"),
                        kind + ".dot_accumulations")
        wdot = book.fadd(wdot, book.fmul(weights[j], rho[j], kind + ".dot_products"),
                        kind + ".dot_accumulations")
    loss = book.fdiv(book.fsub(book.fsub(F(square), qdot, kind + ".loss_subtractions"),
                              wdot, kind + ".loss_subtractions"),
                     F(1 << (2 * dy)), kind + ".loss_divisions")
    return rho, loss, qdot


def factor_record(lower, diagonal, free, active, *, rhs, complete, pivot=None, pivot_index=None):
    columns = len(diagonal)
    return {
        "free_indices": free, "active_indices": active, "dimension": len(free),
        "complete": complete, "completed_positive_pivots": columns,
        "L_strict": [
            [fraction_record(lower[i][j]) for j in range(min(i, columns))]
            for i in range(len(lower))
        ],
        "D": [fraction_record(v) for v in diagonal],
        "reduced_rhs": [fraction_record(v) for v in rhs],
        "failed_pivot": fraction_record(pivot) if pivot is not None else None,
        "failed_pivot_index": pivot_index,
    }


def display_value(value, book):
    book.add("display_f64_conversions")
    try:
        out = float(value)
    except OverflowError:
        book.add("display_f64_overflow")
        return math.inf if value > 0 else -math.inf
    if not math.isfinite(out):
        book.add("display_f64_nonfinite")
    return out


def exact_float_upper(rows, coefficients, book, relative):
    cf = [F.from_float(v) for v in coefficients]
    book.add("actual_f64_to_fraction", P)
    predictions = bytearray()
    residuals = bytearray()
    stream = hashlib.sha256()
    sse = F(0)
    for row in rows:
        prediction = F(0)
        for j in range(P):
            product = book.fmul(row[j], cf[j], "direct.residual_products")
            prediction = book.fadd(prediction, product, "direct.prediction_accumulations")
        residual = book.fsub(row[P], prediction, "direct.residual_subtractions")
        square = book.fmul(residual, residual, "direct.residual_squares")
        sse = book.fadd(sse, square, "direct.sse_accumulations")
        stream.update((str(residual.numerator) + "/" + str(residual.denominator) + "\n").encode("ascii"))
        predictions += struct.pack("<d", display_value(prediction, book))
        residuals += struct.pack("<d", display_value(residual, book))
    book.write_bytes(relative + "/PREDICTION_DISPLAY.f64le", predictions)
    book.write_bytes(relative + "/RESIDUAL_DISPLAY.f64le", residuals)
    book.add("direct_float_candidate_evaluations")
    return cf, sse, stream.hexdigest()


def run_face(cell, mask, fractions, gram, rhs, square, exponents,
             old_lower, old_upper, alias_lower, book):
    start_wall, start_cpu = time.monotonic(), time.process_time()
    relative = "cell_" + str(cell) + "/mask_" + str(mask)
    active = [g for k, g in enumerate(GAINS) if mask & (1 << k)]
    free = [j for j in range(P) if j not in active]
    dy = exponents[P]
    scaled_floor = {
        g: book.fmul(FLOOR, power_two(dy - exponents[g]), "scaling.floor_products")
        for g in active
    }
    record = {
        "cell": cell, "mask": mask, "active": active, "free": free,
        "rational_solution_complete": False, "float_conversion_complete": False,
        "status": "started",
    }
    book.add("face_attempted")
    reduced = []
    for i in free:
        value = F(rhs[i])
        for j in active:
            value = book.fsub(
                value, book.fmul(F(gram[i][j]), scaled_floor[j], "active.rhs_products"),
                "active.rhs_subtractions")
        reduced.append(value)
    matrix = [[gram[i][j] for j in free] for i in free]
    book.progress("face_factor_start", cell=cell, mask=mask, dimension=len(free))
    try:
        lower, diagonal = ldlt(matrix, book)
    except FaceRankFailure as error:
        record.update(status=error.kind, failure=str(error))
        book.error("factor", error, cell=cell, mask=mask)
        book.write_json(relative + "/FACTORIZATION.json", factor_record(
            error.lower, error.diagonal, free, active, rhs=reduced, complete=False,
            pivot=error.pivot, pivot_index=error.pivot_index))
        record["wall_seconds"] = time.monotonic() - start_wall
        record["cpu_seconds"] = time.process_time() - start_cpu
        book.write_json(relative + "/FACE.json", record)
        return record
    book.write_json(relative + "/FACTORIZATION.json",
                    factor_record(lower, diagonal, free, active, rhs=reduced, complete=True))
    solved = solve_ldlt(lower, diagonal, reduced, book)
    weights = [F(0)] * P
    for j, value in scaled_floor.items():
        weights[j] = value
    for j, value in zip(free, solved):
        weights[j] = value
    coefficients = [
        book.fmul(weights[j], power_two(exponents[j] - dy), "scaling.coefficient_products")
        for j in range(P)
    ]
    rho, rational_sse, qdot = moment_loss(gram, rhs, square, weights, dy, book, "rational")
    book.check("face.normal_equations." + str(cell) + "." + str(mask),
               all(rho[j] == 0 for j in free))
    book.check("face.rational_nonnegative." + str(cell) + "." + str(mask), rational_sse >= 0)
    book.check("face.rational_alias_floor." + str(cell) + "." + str(mask), rational_sse >= alias_lower)
    gradients = [
        book.fdiv(rho[g], F(1 << (exponents[g] + dy)), "dual.gradient_divisions")
        for g in GAINS
    ]
    primal = all(coefficients[g] >= FLOOR for g in GAINS)
    dual = all(rho[j] == 0 for j in ALWAYS_FREE) and all(v <= 0 for v in gradients)
    complement = [
        book.fmul(book.fsub(coefficients[g], FLOOR, "dual.slack_subtractions"),
                  gradient, "dual.complement_products")
        for g, gradient in zip(GAINS, gradients)
    ]
    ydot = book.fdiv(book.fsub(F(square), qdot, "dual.ydot_subtractions"),
                    F(1 << (2 * dy)), "dual.ydot_divisions")
    floor_dot = F(0)
    for gradient in gradients:
        floor_dot = book.fadd(
            floor_dot, book.fmul(FLOOR, gradient, "dual.floor_dot_products"),
            "dual.floor_dot_accumulations")
    lower_value = book.fsub(
        book.fsub(book.fmul(F(2), ydot, "dual.constant_products"),
                  rational_sse, "dual.objective_subtractions"),
        book.fmul(F(2), floor_dot, "dual.constant_products"),
        "dual.objective_subtractions")
    kkt = primal and dual and all(v == 0 for v in complement)
    if primal and dual:
        book.check("face.primal_dual_order." + str(cell) + "." + str(mask),
                   rational_sse >= lower_value)
    if kkt:
        book.check("face.zero_exact_kkt_gap." + str(cell) + "." + str(mask),
                   rational_sse == lower_value)
    rational = {
        "coefficients": [fraction_record(v) for v in coefficients],
        "scaled_weights": [fraction_record(v) for v in weights],
        "rho": [fraction_record(v) for v in rho],
        "SSE": fraction_record(rational_sse),
        "gain_floor": fraction_record(FLOOR),
        "gain_values": [fraction_record(coefficients[g]) for g in GAINS],
        "primal_feasible": primal, "dual_feasible": dual, "kkt_exact": kkt,
        "gain_gradients": [fraction_record(v) for v in gradients],
        "complement_products": [fraction_record(v) for v in complement],
        "dual_expression": fraction_record(lower_value),
        "valid_lower_bound": fraction_record(lower_value) if dual else None,
        "primal_minus_dual_expression": fraction_record(rational_sse - lower_value),
        "u_exact_representation": "(Y - V * scaled_weights) / 2**target_exponent",
        "target_exponent": dy,
        "real_feasible_upper_below_old_lower": primal and rational_sse < old_lower,
    }
    book.write_json(relative + "/RATIONAL_SOLUTION.json", rational)
    book.progress("face_rational_complete", cell=cell, mask=mask,
                  primal_feasible=primal, dual_feasible=dual, kkt_exact=kkt)
    record.update(rational_solution_complete=True, rational=rational,
                  status="rational_complete")
    try:
        floating = []
        for j, value in enumerate(coefficients):
            book.add("coefficient_f64_conversion_attempts")
            converted = float(value)
            if not math.isfinite(converted):
                raise ArithmeticError("nonfinite coefficient conversion at " + str(j))
            if j in active:
                book.check("active.floor." + str(cell) + "." + str(mask) + "." + str(j),
                           value == FLOOR and struct.pack("<d", converted) == struct.pack("<d", FLOOR_FLOAT))
                converted = FLOOR_FLOAT
            floating.append(converted)
            book.add("coefficient_f64_conversions_completed")
        raw = b"".join(struct.pack("<d", value) for value in floating)
        book.write_bytes(relative + "/COEFFICIENTS.f64le", raw)
    except (OverflowError, ArithmeticError, ValueError) as error:
        book.error("coefficient_conversion", error, cell=cell, mask=mask)
        record.update(status="rational_complete_float_conversion_failed",
                      float_conversion_failure={"type": type(error).__name__, "message": str(error)})
        record["wall_seconds"] = time.monotonic() - start_wall
        record["cpu_seconds"] = time.process_time() - start_cpu
        book.write_json(relative + "/FACE.json", record)
        return record
    actual_cf, actual_sse, residual_sha = exact_float_upper(fractions, floating, book, relative)
    rounded_weights = [
        book.fmul(actual_cf[j], power_two(dy - exponents[j]), "scaling.float_weight_products")
        for j in range(P)
    ]
    rounded_rho, rounded_moment_sse, _ = moment_loss(
        gram, rhs, square, rounded_weights, dy, book, "rounded")
    book.check("face.direct_equals_exact_moments." + str(cell) + "." + str(mask),
               actual_sse == rounded_moment_sse)
    book.check("face.float_alias_floor." + str(cell) + "." + str(mask), actual_sse >= alias_lower)
    actual_primal = all(actual_cf[g] >= FLOOR for g in GAINS)
    if actual_primal and dual:
        book.check("face.actual_float_vs_dual." + str(cell) + "." + str(mask), actual_sse >= lower_value)
    floating_record = {
        "coefficients_hex": [v.hex() for v in floating],
        "coefficients_exact": [fraction_record(v) for v in actual_cf],
        "gain_values_exact": [fraction_record(actual_cf[g]) for g in GAINS],
        "gain_feasible_exact": actual_primal,
        "SSE_exact_direct": fraction_record(actual_sse),
        "SSE_exact_moments": fraction_record(rounded_moment_sse),
        "rho": [fraction_record(v) for v in rounded_rho],
        "residual_stream_sha256": residual_sha,
        "residual_stream_format": "ASCII numerator/denominator plus LF in original row order",
        "finite_binary64_upper_strictly_below_old_lower": actual_primal and actual_sse < old_lower,
        "rounding_sse_change": fraction_record(actual_sse - rational_sse),
        "scope": "fixed saved design; coefficient feasibility only, no native forward or installation",
    }
    book.write_json(relative + "/FLOAT_CANDIDATE.json", floating_record)
    record.update(float_conversion_complete=True, floating=floating_record,
                  status="complete", wall_seconds=time.monotonic() - start_wall,
                  cpu_seconds=time.process_time() - start_cpu)
    book.add("face_fully_completed")
    book.write_json(relative + "/FACE.json", record)
    book.progress("face_complete", cell=cell, mask=mask,
                  binary64_gain_feasible=actual_primal)
    return record


def run_cell(cell, index, collocation, old, old_p15, regression, pins, book):
    book.progress("cell_start", cell=cell)
    book.check("old.cell.identity." + str(cell), old["cell_id"] == cell and old["shape"] == [N, 8])
    book.check("original.gain.floor." + str(cell),
               regression["rows"] == N and regression["lambda_drive"] == 1
               and struct.pack("<d", float(regression["gain_minimum"])) == struct.pack("<d", FLOOR_FLOAT))
    old_lower = fraction_from_record(old["sse_lower"])
    old_upper = fraction_from_record(old["sse_upper"])
    alias_lower = fraction_from_record(old_p15["alias_sse_lower"])
    design, y = load_cell_arrays(cell, index, collocation, pins, book)
    fractions, integers, exponents = dyadic_columns(design, y, book)
    gram, rhs, square = integer_moments(integers, book)
    relative = "cell_" + str(cell)
    book.write_json(relative + "/INTEGER_MOMENTS.json", {
        "column_exponents": exponents[:P], "target_exponent": exponents[P],
        "K": [[str(v) for v in row] for row in gram],
        "q": [str(v) for v in rhs], "c": str(square),
        "meaning": "A_ij=V_ij/2**d_j; y_i=Y_i/2**d_y; K=V^T V; q=V^T Y; c=Y^T Y",
    })
    records = [
        run_face(cell, mask, fractions, gram, rhs, square, exponents,
                 old_lower, old_upper, alias_lower, book)
        for mask in range(4)
    ]
    solved = [r for r in records if r["rational_solution_complete"]]
    kkt = [r for r in solved if r["rational"]["kkt_exact"]]
    if len(solved) == 4:
        book.check("four_full_rank_faces_contain_kkt." + str(cell), bool(kkt))
    if kkt:
        values = [fraction_from_record(r["rational"]["SSE"]) for r in kkt]
        book.check("all_kkt_values_identical." + str(cell), all(v == values[0] for v in values))
    legal_float = [
        r for r in records if r["float_conversion_complete"]
        and r["floating"]["gain_feasible_exact"]
    ]
    valid_dual = [r for r in solved if r["rational"]["dual_feasible"]]
    for primal_record in legal_float:
        upper = fraction_from_record(primal_record["floating"]["SSE_exact_direct"])
        for dual_record in valid_dual:
            lower = fraction_from_record(dual_record["rational"]["valid_lower_bound"])
            book.check("cross_face_weak_duality." + str(cell) + "." +
                       str(primal_record["mask"]) + "." + str(dual_record["mask"]), upper >= lower)
    selected = min(
        legal_float,
        key=lambda r: (fraction_from_record(r["floating"]["SSE_exact_direct"]), r["mask"]),
        default=None,
    )
    best_dual = max(
        valid_dual,
        key=lambda r: (fraction_from_record(r["rational"]["valid_lower_bound"]), -r["mask"]),
        default=None,
    )
    lower = fraction_from_record(best_dual["rational"]["valid_lower_bound"]) if best_dual else F(0)
    summary = {
        "cell": cell, "face_count": len(records),
        "face_status": [{"mask": r["mask"], "status": r["status"]} for r in records],
        "old_unconstrained_lower": fraction_record(old_lower),
        "old_unconstrained_upper": fraction_record(old_upper),
        "original_alias_floor": fraction_record(alias_lower),
        "exact_real_minimum_identified": bool(kkt),
        "exact_real_minimum": kkt[0]["rational"]["SSE"] if kkt else None,
        "exact_real_minimum_below_old_lower":
            fraction_from_record(kkt[0]["rational"]["SSE"]) < old_lower if kkt else None,
        "exact_kkt_masks": [r["mask"] for r in kkt],
        "finite_binary64_feasible_candidate_exists": bool(legal_float),
        "selected_binary64_mask": selected["mask"] if selected else None,
        "selected_binary64_upper": selected["floating"]["SSE_exact_direct"] if selected else None,
        "finite_binary64_upper_strictly_below_old_lower":
            selected["floating"]["finite_binary64_upper_strictly_below_old_lower"] if selected else False,
        "best_dual_mask": best_dual["mask"] if best_dual else None,
        "best_exact_lower_bound": fraction_record(lower),
        "lower_bound_ge_old_lower": lower >= old_lower,
        "lower_bound_ge_old_upper": lower >= old_upper,
        "zero_witness_used_if_no_valid_dual": best_dual is None,
        "objective": "unregularized SSE; original lambda=1 ridge results unchanged",
        "new_feature_or_target_generation": False,
    }
    book.write_json(relative + "/CELL_REPORT.json", summary)
    book.progress("cell_complete", cell=cell,
                  exact_real_minimum_identified=bool(kkt),
                  feasible_binary64=bool(legal_float))
    return summary, records


EXPECTED_COMPLETE_COUNTS = {
    "input_scalar_values": 245760,
    "dyadic_scalar_conversions": 245760,
    "integer_scaled_scalar_writes": 245760,
    "integer_gram_products": 2826240,
    "integer_gram_accumulations": 2826240,
    "integer_rhs_products": 235520,
    "integer_rhs_accumulations": 235520,
    "integer_target_squares": 10240,
    "integer_target_square_accumulations": 10240,
    "ldlt_attempted": 16, "ldlt_completed": 16,
    "ldlt.diagonal_sum_terms": 3700,
    "ldlt.offdiagonal_triple_terms": 24724,
    "ldlt.fraction_multiplications": 56848,
    "ldlt.fraction_subtractions": 28424,
    "ldlt.offdiagonal_divisions": 3700,
    "ldlt.pivot_checks": 352,
    "solve.triangular_products": 7400,
    "solve.diagonal_divisions": 352,
    "active.rhs_products": 344,
    "rhs_solutions": 16,
    "coefficient_f64_conversion_attempts": 368,
    "coefficient_f64_conversions_completed": 368,
    "rational.matvec_products": 8464,
    "rounded.matvec_products": 8464,
    "rational.dot_products": 736,
    "rounded.dot_products": 736,
    "direct.residual_products": 942080,
    "direct.prediction_accumulations": 942080,
    "direct.residual_subtractions": 40960,
    "direct.residual_squares": 40960,
    "direct.sse_accumulations": 40960,
    "display_f64_conversions": 81920,
    "face_attempted": 16, "face_fully_completed": 16,
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--frozen-child", action="store_true", required=True)
    parser.add_argument("--expected-freeze", required=True)
    args = parser.parse_args()
    if not OUTPUT.is_dir() or not (OUTPUT / "START.json").is_file():
        raise SystemExit("one-shot launcher must create START first")
    started = json.loads((OUTPUT / "START.json").read_text("utf-8"))
    if (started["experiment_id"] != EXPERIMENT_ID
            or started["expected_freeze_sha256"] != args.expected_freeze):
        raise SystemExit("launcher binding differs")
    book = Book()
    status = "failed"
    summaries, all_records = [], []
    fatal = None
    try:
        book.check("child_cpu_limit",
                   resource.getrlimit(resource.RLIMIT_CPU) == (CPU_SECONDS, CPU_SECONDS))
        book.check("child_address_space_limit",
                   resource.getrlimit(resource.RLIMIT_AS) == (ADDRESS_SPACE_BYTES, ADDRESS_SPACE_BYTES))
        book.check("child_single_file_limit",
                   resource.getrlimit(resource.RLIMIT_FSIZE) == (OUTPUT_LIMIT, OUTPUT_LIMIT))
        pins = verify_freeze(args.expected_freeze, allow_execution=True)
        actual_runtime = verify_runtime()
        book.write_json("INPUTS_BEFORE.json", {
            "freeze_sha256": args.expected_freeze, "files": list(pins.values()),
            "runtime": actual_runtime,
        })
        collocation = verified_read("inputs/COLLOCATION_ROWS.f64le", pins)
        book.check("collocation_size", len(collocation) == 737280)
        old_results = json.loads(verified_read("inputs/OLD_CELL_RESULTS.json", pins))
        regressions = json.loads(verified_read("inputs/REGRESSION.json", pins))["cells"]
        old_p15 = json.loads(verified_read("reference/ORIGINAL_RUN2_REPORT.json", pins))["cells_in_protocol_order"]
        book.check("four_original_cell_records",
                   len(old_results) == len(regressions) == len(old_p15) == 4)
        for index, cell in enumerate(CELLS):
            book.check("original_p15_order." + str(cell), old_p15[index]["cell_id"] == cell)
            summary, records = run_cell(
                cell, index, collocation, old_results[index], old_p15[index],
                regressions[index], pins, book)
            summaries.append(summary)
            all_records.extend(records)
        after = verify_freeze(args.expected_freeze, allow_execution=True)
        runtime_after = verify_runtime()
        book.write_json("INPUTS_AFTER.json", {
            "freeze_sha256": args.expected_freeze, "files": list(after.values()),
            "runtime": runtime_after,
        })
        complete = book.counts["face_fully_completed"] == 16
        if complete:
            for key, expected in EXPECTED_COMPLETE_COUNTS.items():
                book.check("complete_count." + key, book.counts[key] == expected,
                           expected=expected, actual=book.counts[key])
        negative = any(r["status"] == "exact_negative_pivot" for r in all_records)
        status = "completed" if complete and not negative else "completed_with_face_failures"
        if negative:
            status = "failed_exact_negative_pivot"
    except BaseException as error:
        fatal = {"type": type(error).__name__, "message": str(error),
                 "phase": book.phase, "traceback": traceback.format_exc()}
        book.error(book.phase, error)
    report = {
        "experiment_id": EXPERIMENT_ID, "status": status,
        "fatal": fatal, "cells_in_protocol_order": summaries,
        "records_returned_by_completed_cells": len(all_records),
        "face_attempts_started": book.counts["face_attempted"],
        "faces_fully_completed_by_counter": book.counts["face_fully_completed"],
        "native_calls": 0, "new_feature_products": 0, "target_generation_calls": 0,
        "new_old8_or_ridge_refits": 0,
        "core_wall_seconds_before_control_write": time.monotonic() - book.start_wall,
        "core_cpu_seconds_before_control_write": time.process_time() - book.start_cpu,
        "max_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "scope": [
            "same saved 23-column design and original two gain bounds",
            "new SSE-only objective; original fixed-anchor lambda=1 results retained",
            "rational optimum and actual finite binary64 feasible upper kept separate",
            "no native free-forward, task CE, held-out qualification or installation",
        ],
    }
    # The launcher preserves all partial files even if budget/serialization prevents
    # one of these final records. Missing controls are an explicit failed result.
    try:
        book.write_json("COUNTS.json", {
            "counts": dict(sorted(book.counts.items())),
            "scalar_serialization_and_metadata_operations": dict(sorted(SERIALIZATION_COUNTS.items())),
            "expected_complete_counts": EXPECTED_COMPLETE_COUNTS,
            "complete_count_gate_applies": book.counts["face_fully_completed"] == 16,
            "max_observed_stored_fraction_bits": book.max_bits,
            "unmeasured_internals": "Fraction gcd and internal multiplication instruction counts are not inferred",
        })
        book.write_json("CHECKS.json", {
            "checks": book.checks, "logical_count": len(book.checks),
            "failed": sum(not c["passed"] for c in book.checks),
        })
        book.write_json("ERRORS.json", book.errors)
        book.write_json("REPORT.json", report)
        book.write_json("CORE_OUTPUT_MANIFEST.json", {
            "files": output_manifest(), "self_excluded": True,
            "note": "stdout/stderr may still grow; launcher creates final immutable manifest",
        })
    except BaseException as error:
        print(json.dumps({"control_write_failed": type(error).__name__,
                          "message": str(error), "previous_status": status}, allow_nan=False), flush=True)
        return 1
    print(json.dumps({
        "experiment_id": EXPERIMENT_ID, "status": status,
        "cells": [{"cell": c["cell"], "selected_mask": c["selected_binary64_mask"],
                   "finite_gain_feasible_U_below_old_L":
                       c["finite_binary64_upper_strictly_below_old_lower"],
                   "exact_real_minimum_identified": c["exact_real_minimum_identified"]}
                  for c in summaries],
        "core_wall_seconds_before_control_write": report["core_wall_seconds_before_control_write"],
        "core_cpu_seconds_before_control_write": report["core_cpu_seconds_before_control_write"],
    }, allow_nan=False), flush=True)
    return 0 if status in {"completed", "completed_with_face_failures"} and fatal is None else 1


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    raise SystemExit(main())
