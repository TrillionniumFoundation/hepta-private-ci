"""Exact shared-Schur reuse of the frozen 23-column, two-gain SSE.
No native model, new feature, target, old solver, or unconstrained/ridge refit.
"""
from __future__ import annotations
import ast
from collections import Counter
from contextlib import contextmanager
from fractions import Fraction as F
import hashlib
import io
import json
import math
from pathlib import Path
import resource
import struct
import time
import traceback
import zipfile

N, P = 2560, 23
CELLS = (4, 5, 6, 7)
GAINS = (6, 7)
NON_GAIN = tuple(j for j in range(P) if j not in GAINS)
FLOOR_FLOAT = 1e-8
FLOOR = F.from_float(FLOOR_FLOAT)
LEGACY_SHA = "264de5900c8b2299cba3b66c9bf769e6223a9d932a470df15c6222c6017b7a48"
LEGACY_FUNCTIONS = (
    "FaceRankFailure", "fraction_from_record", "fraction_record", "power_two",
    "npy_f64", "load_cell_arrays", "dyadic_columns", "integer_moments",
    "ldlt", "solve_ldlt", "moment_loss",
)
NPZ_NAMES = {
    "X.npy", "input_words_u64.npy", "clipped_boundaries.npy", "clip_flags.npy",
    "Z.npy", "pair_order.npy", "y.npy", "alias_group_id.npy",
    "alias_key_sorted_row_order.npy",
}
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
    "ldlt_attempted": 4, "ldlt_completed": 4,
    "ldlt.diagonal_sum_terms": 840,
    "ldlt.offdiagonal_triple_terms": 5320,
    "ldlt.fraction_multiplications": 12320,
    "ldlt.fraction_subtractions": 6160,
    "ldlt.offdiagonal_divisions": 840,
    "ldlt.pivot_checks": 84,
    "rhs_solutions": 12,
    "solve.triangular_products": 5040,
    "solve.diagonal_divisions": 252,
    "schur.form_products": 504,
    "schur.constant_products": 84,
    "schur.determinant_products": 8,
    "small_face.products": 24,
    "small_face.subtractions": 16,
    "small_face.divisions": 16,
    "reconstruct.products": 672,
    "scaling.floor_products": 8,
    "scaling.coefficient_products": 368,
    "scaling.float_weight_products": 368,
    "coefficient_f64_conversion_attempts": 368,
    "coefficient_f64_conversions_completed": 368,
    "rational.matvec_products": 8464,
    "rounded.matvec_products": 8464,
    "rational.dot_products": 736,
    "rounded.dot_products": 736,
    "face_attempted": 16,
    "face_fully_completed": 16,
    "coefficient_bytes_compared": 2944,
    "direct_row_sse_evaluations": 0,
    "native_calls": 0,
}

class ProofFailure(RuntimeError):
    pass

class SmallFaceFailure(Exception):
    def __init__(self, kind, denominator_name, denominator):
        super().__init__(kind + ": " + denominator_name)
        self.kind = kind
        self.denominator_name = denominator_name
        self.denominator = denominator

class Book:
    def __init__(self, context):
        self.context = context
        self.counts = Counter()
        self.checks = []
        self.errors = []
        self.max_bits = {}
        self.phase_times = []
        self.phase = "start"
        self.start_wall = time.monotonic()
        self.start_cpu = time.process_time()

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

    def error(self, phase, error, **fields):
        self.errors.append({"phase": phase, "type": type(error).__name__,
                            "message": str(error), **fields})

    def progress(self, phase, **fields):
        self.phase = phase
        self.context.guard()
        record = {"phase": phase, "wall_seconds": time.monotonic()-self.start_wall,
                  "cpu_seconds": time.process_time()-self.start_cpu, **fields}
        self.context.append_progress(record)

    def write_json(self, relative, value):
        self.context.write_json(relative, value)

    def write_bytes(self, relative, data):
        self.context.write_bytes(relative, data)

    @contextmanager
    def stage(self, name, **fields):
        self.progress(name, **fields)
        wall, cpu = time.monotonic(), time.process_time()
        before = self.counts.copy()
        try:
            yield
        finally:
            delta = {k: v-before[k] for k, v in self.counts.items() if v != before[k]}
            self.phase_times.append({"stage": name, **fields,
                "wall_seconds": time.monotonic()-wall,
                "cpu_seconds": time.process_time()-cpu,
                "count_deltas": delta})

def load_legacy_helpers(read_reference):
    """Compile only whitelisted definitions, never old module-level/main code."""
    raw = read_reference("frozen-source/gain_floor_sse_v1.py")
    if hashlib.sha256(raw).hexdigest() != LEGACY_SHA:
        raise ProofFailure("legacy pure-function source identity differs")
    tree = ast.parse(raw, filename="pinned_legacy_gain_floor_sse_v1.py")
    definitions = {
        node.name: node for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.ClassDef))
    }
    if not set(LEGACY_FUNCTIONS) <= definitions.keys():
        raise ProofFailure("legacy function roster differs")
    module = ast.Module(body=[definitions[name] for name in LEGACY_FUNCTIONS], type_ignores=[])
    counters = Counter({"fixed_floor_from_float": 1})
    namespace = {
        "__builtins__": __builtins__, "__name__": "pinned_schur_legacy_helpers",
        "F": F, "math": math, "struct": struct, "ast": ast, "io": io,
        "zipfile": zipfile, "N": N, "P": P, "NPZ_NAMES": NPZ_NAMES,
        "SERIALIZATION_COUNTS": counters,
        "verified_read": lambda rel, unused: read_reference("frozen-source/" + rel),
    }
    exec(compile(module, "pinned_legacy_gain_floor_sse_v1.py", "exec"), namespace)
    return {name: namespace[name] for name in LEGACY_FUNCTIONS}, counters

def fr_matrix(matrix, fr):
    return [[fr(value) for value in row] for row in matrix]

def checked_record_equal(book, name, new, old):
    book.check(name + ".field_roster", set(new) == set(old))
    for key in sorted(new):
        book.check(name + "." + key, new[key] == old[key])

def make_shared(gram, rhs, exponents, helper, book):
    fr = helper["fraction_record"]
    h = [[gram[i][j] for j in NON_GAIN] for i in NON_GAIN]
    jmat = [[gram[i][g] for g in GAINS] for i in NON_GAIN]
    qf = [F(rhs[i]) for i in NON_GAIN]
    lower, diagonal = helper["ldlt"](h, book)
    vectors = [helper["solve_ldlt"](lower, diagonal, qf, book)]
    for k in range(2):
        vectors.append(helper["solve_ldlt"](
            lower, diagonal, [F(row[k]) for row in jmat], book))
    v = vectors[0]
    r = [[vectors[1][i], vectors[2][i]] for i in range(len(NON_GAIN))]
    s = [[F(gram[gi][gj]) for gj in GAINS] for gi in GAINS]
    t = [F(rhs[gi]) for gi in GAINS]
    for a in range(2):
        for b in range(2):
            for i in range(len(NON_GAIN)):
                s[a][b] = book.fsub(s[a][b],
                    book.fmul(F(jmat[i][a]), r[i][b], "schur.form_products"),
                    "schur.form_subtractions")
        for i in range(len(NON_GAIN)):
            t[a] = book.fsub(t[a],
                book.fmul(F(jmat[i][a]), v[i], "schur.form_products"),
                "schur.form_subtractions")
    book.check("schur.exact_symmetry", s[0][1] == s[1][0])
    qfv = F(0)
    for qi, vi in zip(qf, v):
        qfv = book.fadd(qfv, book.fmul(qi, vi, "schur.constant_products"),
                       "schur.constant_accumulations")
    determinant = book.fsub(
        book.fmul(s[0][0], s[1][1], "schur.determinant_products"),
        book.fmul(s[0][1], s[1][0], "schur.determinant_products"),
        "schur.determinant_subtractions")
    floors = [
        book.fmul(FLOOR, helper["power_two"](exponents[P]-exponents[g]),
                  "scaling.floor_products") for g in GAINS
    ]
    return {"v": v, "R": r, "S": s, "t": t, "qfv": qfv,
            "det": determinant, "floors": floors, "lower": lower,
            "diagonal": diagonal, "qf": qf, "jmat": jmat}

def shared_record(shared, helper):
    fr = helper["fraction_record"]
    lower, diagonal = shared["lower"], shared["diagonal"]
    return {
        "non_gain_indices": list(NON_GAIN), "gain_indices": list(GAINS),
        "H_dimension": 21, "large_factorizations": 1, "long_rhs_count": 3,
        "L_strict": [[fr(lower[i][k]) for k in range(i)] for i in range(21)],
        "D": [fr(x) for x in diagonal],
        "rhs_columns_in_order": [[fr(x) for x in shared["qf"]]] +
            [[fr(row[k]) for row in shared["jmat"]] for k in range(2)],
        "v": [fr(x) for x in shared["v"]], "R": fr_matrix(shared["R"], fr),
        "S": fr_matrix(shared["S"], fr), "t": [fr(x) for x in shared["t"]],
        "qF_dot_v": fr(shared["qfv"]), "determinant_S": fr(shared["det"]),
        "scaled_gain_floors": [fr(x) for x in shared["floors"]],
        "H_positive_exact_pivots": True,
        "S_positive_definite": shared["S"][0][0] > 0 and shared["det"] > 0,
        "scope": "single shared exact H; no full K factor or matrix inverse",
    }

def require_positive(value, name, book):
    book.add("small_face.positive_denominator_checks")
    if value <= 0:
        kind = "exact_zero_denominator_rank_undecided" if value == 0 else "exact_negative_denominator"
        raise SmallFaceFailure(kind, name, value)

def solve_face(mask, shared, exponents, helper, book):
    a, b, d = shared["S"][0][0], shared["S"][0][1], shared["S"][1][1]
    u, v = shared["t"]
    l0, l1 = shared["floors"]
    if mask == 0:
        require_positive(a, "S00", book)
        require_positive(shared["det"], "det_S", book)
        g = [
            book.fdiv(book.fsub(
                book.fmul(d, u, "small_face.products"),
                book.fmul(b, v, "small_face.products"), "small_face.subtractions"),
                shared["det"], "small_face.divisions"),
            book.fdiv(book.fsub(
                book.fmul(a, v, "small_face.products"),
                book.fmul(b, u, "small_face.products"), "small_face.subtractions"),
                shared["det"], "small_face.divisions"),
        ]
    elif mask == 1:
        require_positive(d, "S11", book)
        g = [l0, book.fdiv(book.fsub(v, book.fmul(b, l0, "small_face.products"),
                                    "small_face.subtractions"), d, "small_face.divisions")]
    elif mask == 2:
        require_positive(a, "S00", book)
        g = [book.fdiv(book.fsub(u, book.fmul(b, l1, "small_face.products"),
                                "small_face.subtractions"), a, "small_face.divisions"), l1]
    elif mask == 3:
        g = [l0, l1]
    else:
        raise ProofFailure("unexpected mask")
    weights = [F(0)] * P
    for j, value in zip(GAINS, g):
        weights[j] = value
    for i, j in enumerate(NON_GAIN):
        value = shared["v"][i]
        for k in range(2):
            value = book.fsub(value,
                book.fmul(shared["R"][i][k], g[k], "reconstruct.products"),
                "reconstruct.subtractions")
        weights[j] = value
    coefficients = [
        book.fmul(weights[j], helper["power_two"](exponents[j]-exponents[P]),
                  "scaling.coefficient_products") for j in range(P)
    ]
    return g, weights, coefficients

def validate_face(cell, mask, shared, g, weights, coefficients, gram, rhs,
                  square, exponents, old_lower, alias_lower, helper, book, read_reference):
    fr = helper["fraction_record"]
    parse_fr = helper["fraction_from_record"]
    relative = "cell_" + str(cell) + "/mask_" + str(mask)
    reference = "execution-v1/" + relative
    active = [j for k, j in enumerate(GAINS) if mask & (1 << k)]
    free = [j for j in range(P) if j not in active]
    dy = exponents[P]
    rho, sse, qdot = helper["moment_loss"](gram, rhs, square, weights, dy, book, "rational")
    book.check(relative + ".full_free_normal_equations", all(rho[j] == 0 for j in free))
    book.check(relative + ".nonnegative_and_alias", sse >= 0 and sse >= alias_lower)
    for k, j in enumerate(GAINS):
        expected_rho = shared["t"][k]
        for l in range(2):
            expected_rho = book.fsub(expected_rho,
                book.fmul(shared["S"][k][l], g[l], "validation.schur_rho_products"),
                "validation.schur_rho_subtractions")
        book.check(relative + ".schur_rho." + str(j), rho[j] == expected_rho)
    reduced = book.fsub(F(square), shared["qfv"], "validation.reduced_subtractions")
    for k in range(2):
        reduced = book.fsub(reduced,
            book.fmul(F(2), book.fmul(shared["t"][k], g[k],
                       "validation.reduced_products"), "validation.reduced_products"),
            "validation.reduced_subtractions")
        for l in range(2):
            term = book.fmul(g[k], shared["S"][k][l], "validation.reduced_products")
            term = book.fmul(term, g[l], "validation.reduced_products")
            reduced = book.fadd(reduced, term, "validation.reduced_accumulations")
    reduced = book.fdiv(reduced, F(1 << (2*dy)), "validation.reduced_divisions")
    book.check(relative + ".reduced_equals_full_objective", reduced == sse)
    gradients = [book.fdiv(rho[j], F(1 << (exponents[j]+dy)),
                          "dual.gradient_divisions") for j in GAINS]
    primal = all(coefficients[j] >= FLOOR for j in GAINS)
    dual = all(rho[j] == 0 for j in NON_GAIN) and all(value <= 0 for value in gradients)
    complement = [
        book.fmul(book.fsub(coefficients[j], FLOOR, "dual.slack_subtractions"),
                  gradient, "dual.complement_products")
        for j, gradient in zip(GAINS, gradients)
    ]
    ydot = book.fdiv(book.fsub(F(square), qdot, "dual.ydot_subtractions"),
                    F(1 << (2*dy)), "dual.ydot_divisions")
    floor_dot = F(0)
    for gradient in gradients:
        floor_dot = book.fadd(floor_dot,
            book.fmul(FLOOR, gradient, "dual.floor_dot_products"),
            "dual.floor_dot_accumulations")
    lower_value = book.fsub(book.fsub(
        book.fmul(F(2), ydot, "dual.constant_products"), sse, "dual.objective_subtractions"),
        book.fmul(F(2), floor_dot, "dual.constant_products"), "dual.objective_subtractions")
    kkt = primal and dual and all(value == 0 for value in complement)
    if primal and dual:
        book.check(relative + ".weak_duality", sse >= lower_value)
    if kkt:
        book.check(relative + ".zero_kkt_gap", sse == lower_value)
    rational = {
        "coefficients": [fr(x) for x in coefficients], "scaled_weights": [fr(x) for x in weights],
        "rho": [fr(x) for x in rho], "SSE": fr(sse), "gain_floor": fr(FLOOR),
        "gain_values": [fr(coefficients[j]) for j in GAINS],
        "primal_feasible": primal, "dual_feasible": dual, "kkt_exact": kkt,
        "gain_gradients": [fr(x) for x in gradients],
        "complement_products": [fr(x) for x in complement],
        "dual_expression": fr(lower_value), "valid_lower_bound": fr(lower_value) if dual else None,
        "primal_minus_dual_expression": fr(sse-lower_value),
        "u_exact_representation": "(Y - V * scaled_weights) / 2**target_exponent",
        "target_exponent": dy, "real_feasible_upper_below_old_lower": primal and sse < old_lower,
    }
    book.write_json(relative + "/RATIONAL_SOLUTION.json", rational)
    previous = json.loads(read_reference(reference + "/RATIONAL_SOLUTION.json"))
    checked_record_equal(book, relative + ".rational_original", rational, previous)
    record = {"cell": cell, "mask": mask, "active": active, "free": free,
              "rational_solution_complete": True, "rational_original_equal": True,
              "float_conversion_complete": False, "status": "rational_complete",
              "rational": rational}
    floating = []
    try:
        for j, value in enumerate(coefficients):
            book.add("coefficient_f64_conversion_attempts")
            converted = float(value)
            if not math.isfinite(converted):
                raise ArithmeticError("nonfinite coefficient conversion at " + str(j))
            if j in active:
                book.check(relative + ".active_floor." + str(j),
                    value == FLOOR and struct.pack("<d", converted) == struct.pack("<d", FLOOR_FLOAT))
                converted = FLOOR_FLOAT
            floating.append(converted)
            book.add("coefficient_f64_conversions_completed")
    except (OverflowError, ArithmeticError, ValueError) as error:
        book.error("coefficient_conversion", error, cell=cell, mask=mask)
        record.update(status="rational_complete_float_conversion_failed",
                      failure={"type": type(error).__name__, "message": str(error)})
        book.write_json(relative + "/FACE.json", record)
        return record
    raw = b"".join(struct.pack("<d", value) for value in floating)
    book.write_bytes(relative + "/COEFFICIENTS.f64le", raw)
    original_raw = read_reference(reference + "/COEFFICIENTS.f64le")
    book.check(relative + ".all_coefficient_bytes_equal", len(raw) == 184 and raw == original_raw)
    book.add("coefficient_bytes_compared", len(raw))
    actual = [F.from_float(value) for value in floating]
    book.add("actual_f64_to_fraction", P)
    rounded_weights = [
        book.fmul(actual[j], helper["power_two"](dy-exponents[j]),
                  "scaling.float_weight_products") for j in range(P)
    ]
    rounded_rho, rounded_sse, unused = helper["moment_loss"](
        gram, rhs, square, rounded_weights, dy, book, "rounded")
    original_float = json.loads(read_reference(reference + "/FLOAT_CANDIDATE.json"))
    book.check(relative + ".new_moments_equal_saved_direct",
               rounded_sse == parse_fr(original_float["SSE_exact_direct"]))
    book.check(relative + ".new_moments_equal_saved_moments",
               rounded_sse == parse_fr(original_float["SSE_exact_moments"]))
    book.check(relative + ".float_alias_floor", rounded_sse >= alias_lower)
    actual_primal = all(actual[j] >= FLOOR for j in GAINS)
    if actual_primal and dual:
        book.check(relative + ".float_weak_duality", rounded_sse >= lower_value)
    floating_record = {
        "coefficients_hex": [value.hex() for value in floating],
        "coefficients_exact": [fr(value) for value in actual],
        "gain_values_exact": [fr(actual[j]) for j in GAINS],
        "gain_feasible_exact": actual_primal,
        "SSE_exact_direct": fr(rounded_sse), "SSE_exact_moments": fr(rounded_sse),
        "rho": [fr(value) for value in rounded_rho],
        "residual_stream_sha256": original_float["residual_stream_sha256"],
        "residual_stream_format": "ASCII numerator/denominator plus LF in original row order",
        "finite_binary64_upper_strictly_below_old_lower": actual_primal and rounded_sse < old_lower,
        "rounding_sse_change": fr(rounded_sse-sse),
        "scope": "fixed saved design; coefficient feasibility only, no native forward or installation",
    }
    checked_record_equal(book, relative + ".float_original", floating_record, original_float)
    book.write_json(relative + "/FLOAT_CANDIDATE.json", floating_record)
    book.write_json(relative + "/DIRECT_SSE_REUSE_PROVENANCE.json", {
        "direct_row_sse_recomputed": False, "new_direct_residual_products": 0,
        "same_original_design_and_target": True, "same_actual_184_coefficient_bytes": True,
        "new_full_exact_moment_sse_equals_saved_direct_and_moment_sse": True,
        "reference_record": reference + "/FLOAT_CANDIDATE.json",
        "reference_record_sha256": hashlib.sha256(
            read_reference(reference + "/FLOAT_CANDIDATE.json")).hexdigest(),
        "residual_stream_sha256_inherited_after_identity_checks": original_float["residual_stream_sha256"],
        "rule": "identical inputs and actual coefficients imply identical exact row residuals; original direct proof reused",
    })
    record.update(status="complete", float_conversion_complete=True,
                  coefficient_bytes_original_equal=True, floating_original_equal=True,
                  floating=floating_record)
    book.add("face_fully_completed")
    book.write_json(relative + "/FACE.json", record)
    return record

def run_cell(cell, index, collocation, helper, book, read_reference):
    fr, parse_fr = helper["fraction_record"], helper["fraction_from_record"]
    relative = "cell_" + str(cell)
    with book.stage("input_decode_and_identity", cell=cell):
        old_summary = json.loads(read_reference("execution-v1/" + relative + "/CELL_REPORT.json"))
        book.check(relative + ".original_cell_id", old_summary["cell"] == cell)
        old_lower = parse_fr(old_summary["old_unconstrained_lower"])
        alias_lower = parse_fr(old_summary["original_alias_floor"])
        design, targets = helper["load_cell_arrays"](cell, index, collocation, {}, book)
    with book.stage("dyadic_conversion_and_integer_gram", cell=cell):
        unused_fractions, integers, exponents = helper["dyadic_columns"](design, targets, book)
        del unused_fractions, design, targets
        gram, rhs, square = helper["integer_moments"](integers, book)
        del integers
    with book.stage("input_moment_identity_and_serialization", cell=cell):
        moments = {
            "column_exponents": exponents[:P], "target_exponent": exponents[P],
            "K": [[str(x) for x in row] for row in gram],
            "q": [str(x) for x in rhs], "c": str(square),
            "meaning": "A_ij=V_ij/2**d_j; y_i=Y_i/2**d_y; K=V^T V; q=V^T Y; c=Y^T Y",
        }
        book.write_json(relative + "/INTEGER_MOMENTS.json", moments)
        old_moments = json.loads(read_reference("execution-v1/" + relative + "/INTEGER_MOMENTS.json"))
        checked_record_equal(book, relative + ".integer_moments_original", moments, old_moments)
    try:
        with book.stage("shared_factor_three_rhs_schur", cell=cell):
            shared = make_shared(gram, rhs, exponents, helper, book)
    except helper["FaceRankFailure"] as error:
        book.error("shared_factor", error, cell=cell)
        book.write_json(relative + "/SHARED_FAILURE.json", {
            "kind": error.kind, "pivot_index": error.pivot_index, "pivot": fr(error.pivot),
            "completed_D": [fr(x) for x in error.diagonal],
            "partial_L": fr_matrix(error.lower, fr),
            "no_fallback_full_factor": True,
        })
        records = []
        for mask in range(4):
            book.add("face_attempted")
            row = {"cell": cell, "mask": mask, "status": "blocked_by_shared_" + error.kind,
                   "rational_solution_complete": False, "float_conversion_complete": False,
                   "no_substitute_vector": True}
            book.write_json(relative + "/mask_" + str(mask) + "/FACE.json", row)
            records.append(row)
        summary = {"cell": cell, "status": "shared_factor_failed", "failure": error.kind,
                   "selected_binary64_mask": None, "all_four_faces_original_equal": False}
        book.write_json(relative + "/CELL_REPORT.json", summary)
        return summary, records
    with book.stage("shared_factor_serialization", cell=cell):
        book.write_json(relative + "/SHARED_FACTOR.json", shared_record(shared, helper))
    records = []
    for mask in range(4):
        book.add("face_attempted")
        start_wall, start_cpu = time.monotonic(), time.process_time()
        try:
            with book.stage("small_face_and_reconstruction", cell=cell, mask=mask):
                gain, weights, coefficients = solve_face(mask, shared, exponents, helper, book)
        except SmallFaceFailure as error:
            book.error("small_face", error, cell=cell, mask=mask)
            row = {"cell": cell, "mask": mask, "status": error.kind,
                   "rational_solution_complete": False, "float_conversion_complete": False,
                   "denominator_name": error.denominator_name, "denominator": fr(error.denominator),
                   "no_substitute_vector": True}
            book.write_json(relative + "/mask_" + str(mask) + "/FACE.json", row)
            records.append(row)
            continue
        with book.stage("full_face_validation_and_serialization", cell=cell, mask=mask):
            row = validate_face(cell, mask, shared, gain, weights, coefficients,
                gram, rhs, square, exponents, old_lower, alias_lower, helper, book, read_reference)
        book.write_json(relative + "/mask_" + str(mask) + "/TIMING.json", {
            "wall_seconds": time.monotonic()-start_wall,
            "cpu_seconds": time.process_time()-start_cpu,
            "includes": "small solve, reconstruction, full comparison and output",
        })
        records.append(row)
    with book.stage("selection_and_cross_face_validation", cell=cell):
        solved = [r for r in records if r["rational_solution_complete"]]
        kkt = [r for r in solved if r["rational"]["kkt_exact"]]
        complete = all(r.get("status") == "complete" for r in records)
        if len(solved) == 4:
            book.check(relative + ".four_faces_contain_kkt", bool(kkt))
        if kkt:
            values = [parse_fr(r["rational"]["SSE"]) for r in kkt]
            book.check(relative + ".all_kkt_values_identical", all(x == values[0] for x in values))
        legal = [r for r in records if r["float_conversion_complete"]
                 and r["floating"]["gain_feasible_exact"]]
        valid_dual = [r for r in solved if r["rational"]["dual_feasible"]]
        for primal in legal:
            upper = parse_fr(primal["floating"]["SSE_exact_moments"])
            for dual in valid_dual:
                lower = parse_fr(dual["rational"]["valid_lower_bound"])
                book.check(relative + ".cross_face." + str(primal["mask"]) + "." +
                           str(dual["mask"]), upper >= lower)
        selected = min(legal, key=lambda r: (
            parse_fr(r["floating"]["SSE_exact_moments"]), r["mask"]), default=None)
        best_dual = max(valid_dual, key=lambda r: (
            parse_fr(r["rational"]["valid_lower_bound"]), -r["mask"]), default=None)
        summary = {
            "cell": cell, "status": "complete" if complete else "incomplete",
            "face_status": [{"mask": r["mask"], "status": r["status"]} for r in records],
            "all_four_faces_original_equal": complete,
            "selected_binary64_mask": selected["mask"] if selected else None,
            "selected_binary64_upper": selected["floating"]["SSE_exact_moments"] if selected else None,
            "selected_binary64_coefficients_sha256": hashlib.sha256(
                b"".join(struct.pack("<d", float.fromhex(v)) for v in
                         selected["floating"]["coefficients_hex"])).hexdigest() if selected else None,
            "exact_real_minimum_identified": bool(kkt),
            "exact_kkt_masks": [r["mask"] for r in kkt],
            "exact_real_minimum": kkt[0]["rational"]["SSE"] if kkt else None,
            "best_dual_mask": best_dual["mask"] if best_dual else None,
            "best_exact_lower_bound": best_dual["rational"]["valid_lower_bound"] if best_dual else None,
            "finite_binary64_upper_strictly_below_old_lower":
                selected["floating"]["finite_binary64_upper_strictly_below_old_lower"] if selected else False,
            "old_unconstrained_lower": fr(old_lower), "original_alias_floor": fr(alias_lower),
            "scope": "same exact SSE objective; no new target, native forward, or BP comparison",
        }
        if complete:
            for key in ("selected_binary64_mask", "selected_binary64_upper", "exact_kkt_masks",
                        "exact_real_minimum", "best_dual_mask", "best_exact_lower_bound",
                        "finite_binary64_upper_strictly_below_old_lower"):
                book.check(relative + ".selection_original." + key,
                           summary[key] == old_summary[key])
            book.check(relative + ".predeclared_selected_mask",
                       summary["selected_binary64_mask"] == (3, 3, 2, 3)[index])
        book.write_json(relative + "/CELL_REPORT.json", summary)
    return summary, records

def run(context, helper=None, serialization_counts=None):
    book = Book(context)
    summaries, records, fatal = [], [], None
    count_gate_entered = False
    count_gate_completed = False
    try:
        if helper is None:
            helper, serialization_counts = load_legacy_helpers(context.read_reference)
        with book.stage("fixed_input_controls"):
            collocation = context.read_reference("frozen-source/inputs/COLLOCATION_ROWS.f64le")
            book.check("collocation.original_size", len(collocation) == 737280)
            regression = json.loads(context.read_reference(
                "frozen-source/inputs/REGRESSION.json"))["cells"]
            book.check("regression.original_four", len(regression) == 4)
            for cell, row in zip(CELLS, regression):
                book.check("regression.floor_and_original_objective." + str(cell),
                    row["rows"] == N and row["lambda_drive"] == 1 and
                    struct.pack("<d", float(row["gain_minimum"])) == struct.pack("<d", FLOOR_FLOAT))
        for index, cell in enumerate(CELLS):
            summary, rows = run_cell(cell, index, collocation, helper, book, context.read_reference)
            summaries.append(summary)
            records.extend(rows)
        complete = book.counts["face_fully_completed"] == 16
        if complete:
            count_gate_entered = True
            for key, value in EXPECTED_COMPLETE_COUNTS.items():
                book.check("complete_count." + key, book.counts[key] == value,
                           expected=value, actual=book.counts[key])
            count_gate_completed = True
        status = "completed_exact_equivalence" if complete else "failed_incomplete_equivalence"
        if any("negative" in r["status"] for r in records):
            status = "failed_exact_negative_pivot_or_denominator"
    except BaseException as error:
        fatal = {"type": type(error).__name__, "message": str(error),
                 "phase": book.phase, "traceback": traceback.format_exc()}
        book.error(book.phase, error)
        status = "failed"
    report = {
        "experiment_id": context.experiment_id, "status": status, "fatal": fatal,
        "cells_in_protocol_order": summaries, "face_records_returned": len(records),
        "face_attempts_started": book.counts["face_attempted"],
        "faces_fully_completed": book.counts["face_fully_completed"],
        "native_calls": 0, "new_feature_products": 0, "new_target_calls": 0,
        "old_large_face_refits": 0, "new_direct_row_sse_evaluations": 0,
        "core_cpu_seconds_before_control_write": time.process_time()-book.start_cpu,
        "core_wall_seconds_before_control_write": time.monotonic()-book.start_wall,
        "max_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "scope": [
            "same pinned saved 23-column design, original gain floors, exact SSE",
            "4 shared 21-dimensional factors and 12 long RHS when complete",
            "all 16 old rational and actual f64 candidates compared, not only selected 4",
            "old row-residual proof reused only after input/coefficient identity and new full moment equality",
            "one timing does not establish stable speedup or superiority to BP",
            "identical selected candidate bytes require no repeat native forward",
        ],
    }
    book.write_json("COUNTS.json", {
        "actual": dict(sorted(book.counts.items())),
        "expected_if_complete": EXPECTED_COMPLETE_COUNTS,
        "complete_count_gate_entered": count_gate_entered,
        "complete_count_gate_completed": count_gate_completed,
        "complete_count_gate_applied": count_gate_completed,
        "serialization_metadata": dict(sorted((serialization_counts or {}).items())),
        "max_stored_fraction_bits": book.max_bits,
        "unmeasured": "Fraction gcd, internal integer multiplications, machine instructions",
    })
    book.write_json("CHECKS.json", {"logical_count": len(book.checks),
        "failed": sum(not c["passed"] for c in book.checks), "checks": book.checks})
    book.write_json("PHASE_TIMES.json", {"rows": book.phase_times,
        "interpretation": "input/Gram, solve, exact validation/serialization separated; no historical ratio claim"})
    book.write_json("ERRORS.json", book.errors)
    book.write_json("REPORT.json", report)
    return report
