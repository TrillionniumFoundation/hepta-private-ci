"""Fixed original-variable max-margin LP. No solve or target access here."""
import math
import numpy as np

POSITION = 1
LABELS = (97, 105, 105, 101, 116, 97, 110, 112)
USED = (97, 101, 105, 110, 112, 116)
GROUPS = (*USED, None)
CLASSES = tuple(range(33, 127))
METHOD = "highs-ds"
OPTIONS = {"presolve": True, "time_limit": 20.0, "maxiter": 10000,
           "primal_feasibility_tolerance": 1e-9,
           "dual_feasibility_tolerance": 1e-9,
           "threads": 1, "parallel": False, "disp": False}
N_WEIGHTS, N_VARIABLES, N_CONSTRAINTS = 119, 120, 48

def canonical_word(s):
    if type(s) is not str or not 0 < len(s) <= 32:
        raise ValueError("Canonical binary64 word required")
    x = float.fromhex(s)
    if not math.isfinite(x) or x.hex() != s:
        raise ValueError("Finite canonical binary64 word required")
    return x

def features(words):
    if type(words) is not tuple or len(words) != 8:
        raise ValueError("Exactly eight fixed feature rows")
    result = []
    for row in words:
        if type(row) is not tuple or len(row) != 16:
            raise ValueError("Exactly sixteen readout coordinates")
        values = tuple(canonical_word(x) for x in row)
        if any(abs(x) > 2 for x in values):
            raise ValueError("Explicit finite readout proposal domain")
        result.append((*values, 1.0))
    return tuple(result)

def constraint_order(labels):
    if type(labels) is not tuple or labels != LABELS:
        raise ValueError("Original eight labels, without new label optimization")
    result = []
    for row, target in enumerate(labels):
        tg = USED.index(target)
        for other in range(7):
            if other != tg:
                result.append((row, tg, other))
    if len(result) != N_CONSTRAINTS:
        raise AssertionError("Fixed forty-eight original inequalities")
    return tuple(result)

def build(words, labels):
    phi = features(words); order = constraint_order(labels)
    A = np.zeros((48, 120), dtype=np.float64)
    for j, (row, target, other) in enumerate(order):
        A[j, 17*target:17*(target+1)] = -np.asarray(phi[row], dtype=np.float64)
        A[j, 17*other:17*(other+1)] = np.asarray(phi[row], dtype=np.float64)
        A[j, 119] = 1.0
    c = np.zeros(120, dtype=np.float64); c[119] = -1.0
    b = np.zeros(48, dtype=np.float64)
    bounds = tuple([(-4.0, 4.0)] * 119 + [(0.0, None)])
    return {"feature_words": words, "labels": labels, "phi_f64": np.asarray(phi),
            "constraint_order": order, "groups": GROUPS,
            "c": c, "A_ub": A, "b_ub": b, "bounds": bounds,
            "method": METHOD, "options": dict(OPTIONS),
            "original_variable_coordinates": True, "manual_row_scaling": False,
            "variables": 120, "weight_variables": 119, "inequalities": 48,
            "unused_class_count": 88, "unexpanded_weight_words": 119,
            "candidate_expanded_words": 1598, "no_equalities_or_integer_variables": True}

def expanded_words(vector, words, labels):
    features(words); constraint_order(labels)
    if (type(vector) is not np.ndarray or vector.dtype != np.dtype("<f8")
            or vector.shape != (120,)):
        return {"usable": False, "reason": "solver_primal_dtype_or_shape",
                "raw_primal": vector, "no_clipping": True}
    if not np.all(np.isfinite(vector)) or np.any(np.abs(vector[:119]) > 4):
        return {"usable": False, "reason": "solver_primal_nonfinite_or_outside_exact_box",
                "raw_primal": vector, "no_clipping": True}
    rows = []
    for code in CLASSES:
        group = USED.index(code) if code in USED else 6
        values = vector[17*group:17*(group+1)]
        rows.append({"ascii": code, "flattened_output_row": 257+code,
                     "weight16_words": tuple(float(x).hex() for x in values[:16]),
                     "bias_word": float(values[16]).hex()})
    return {"usable": True, "status": "F64_WORD_PROPOSAL", "position": 1,
            "source_feature_words": words, "labels": labels, "parameter_words": 1598,
            "desired_real_winners": True, "edited_rows": tuple(rows),
            "solver_gamma_word": float(vector[119]).hex(),
            "solver_gamma_is_not_a_certificate": True,
            "unused_vectors_duplicated_without_new_arithmetic": 88,
            "no_clipping_or_postsolve_repair": True}
