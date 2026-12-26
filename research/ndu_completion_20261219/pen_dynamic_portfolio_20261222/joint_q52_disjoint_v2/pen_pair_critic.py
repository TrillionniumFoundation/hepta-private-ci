"""One fixed ridge critic and offline scoring. NumPy only; no PEN forward or I/O."""
import hashlib
import math
import struct
from fractions import Fraction
import numpy as np

MODEL_SHA = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
MENU = ((8, 4), (6, 6), (4, 8))
MAGIC, ARTIFACT_BYTES = b"PNPCR001", 7776
EPS = Fraction(1, 512)


def need(ok, name):
    if not ok:
        raise ValueError(name)


def array(a, shape, dtype):
    need(type(a) is np.ndarray and a.shape == shape and a.dtype == np.dtype(dtype),
         "exact_array_shape_dtype")
    need(a.flags.c_contiguous, "contiguous_source_payload")
    return a


def labels_and_classes(classes, labels, n):
    array(classes, (n, 3, 2), "u1")
    array(labels, (n, 2), "u1")
    need(bool((classes <= 9).all()) and bool((labels <= 9).all()), "true_digit_class_range")
    return (classes == labels[:, None, :]).sum(axis=2, dtype=np.uint8)


def fit_once(feature_words, classes, labels, data_sha, checkpoint, work):
    """Exactly 512 fit pairs, lambda=1, no validation argument, no search or checkpoint choice."""
    need(callable(checkpoint) and type(work) is dict and not work, "fresh_fit_account")
    work.update(exp_calls=0, solve_attempts=0, solve_returns=0, completed=False)
    need(type(data_sha) is str and len(data_sha) == 64
         and all(c in "0123456789abcdef" for c in data_sha) and int(data_sha, 16) != 0,
         "fixed_complete_data_receipt_digest")
    array(feature_words, (512, 192), "<u4")
    correct = labels_and_classes(classes, labels, 512)
    x = feature_words.view("<f4").astype("<f8")
    need(bool(np.isfinite(x).all()), "finite_real_common_four_state")
    checkpoint()
    values = [1.0]
    for exponent in (-2.5, -5.0):
        work["exp_calls"] += 1
        values.append(math.exp(exponent))
    target = np.asarray(values, dtype="<f8")[correct]
    mean = x.mean(axis=0)
    scale = np.maximum(x.std(axis=0, ddof=0), 1e-6)
    z = (x - mean) / scale
    design = np.concatenate((z, np.ones((512, 1), dtype="<f8")), axis=1)
    gram = design.T @ design
    gram[np.arange(192), np.arange(192)] += 1.0
    rhs = design.T @ target
    need(bool(np.isfinite(gram).all()) and bool(np.isfinite(rhs).all()), "finite_normal_equations")
    checkpoint()
    work["solve_attempts"] += 1
    coefficients = np.linalg.solve(gram, rhs)
    work["solve_returns"] += 1
    need(coefficients.shape == (193, 3) and bool(np.isfinite(coefficients).all()),
         "finite_single_ridge_solution")
    weights = np.ascontiguousarray(coefficients.T, dtype="<f8")
    residue = float(np.max(np.abs(gram @ coefficients - rhs)))
    need(math.isfinite(residue), "finite_reported_normal_equation_residue")
    payload = (mean.astype("<f8").tobytes() + scale.astype("<f8").tobytes()
               + weights.tobytes())
    raw = MAGIC + bytes.fromhex(MODEL_SHA) + bytes.fromhex(data_sha) + payload
    need(len(raw) == ARTIFACT_BYTES, "exact_critic_wire_format")
    report = dict(schema="hepta.pen-pair.one-ridge.v1", model_sha256=MODEL_SHA,
        data_receipt_sha256=data_sha, artifact_sha256=hashlib.sha256(raw).hexdigest(),
        artifact_bytes=len(raw), fit_pairs=512, feature_width=192, actions=MENU,
        ridge_lambda=1, intercept_penalized=False, targets="exp(-5*(c0+c1)/2)",
        target_words=[struct.pack("<d", v).hex() for v in values],
        normal_equation_residual_max=residue,
        physical_time=None, physical_energy=None, generator_updates=0,
        neural_backward_calls=0, critic_solves=1, validation_used_to_fit=False)
    checkpoint()
    work["completed"] = True
    return raw, report


def predict_words(raw, words):
    """Sequential binary64 reference for Rust's exact feature order; no BLAS inference."""
    need(type(raw) is bytes and len(raw) == ARTIFACT_BYTES and raw[:8] == MAGIC
         and raw[8:40].hex() == MODEL_SHA, "critic_reference_wire")
    need(type(words) in (list, tuple) and len(words) == 192
         and all(type(v) is int and 0 <= v < 2**32 for v in words), "192_raw_f32_words")
    values = struct.unpack("<963d", raw[72:])
    mean, scale = values[:192], values[192:384]
    need(all(math.isfinite(v) for v in values) and all(v >= 1e-6 for v in scale),
         "finite_reference_coefficients")
    z = []
    for i, word in enumerate(words):
        x = float(struct.unpack("<f", struct.pack("<I", word))[0])
        need(math.isfinite(x), "finite_feature")
        value = (x - mean[i]) / scale[i]
        need(math.isfinite(value), "finite_standardized_state")
        z.append(value)
    scores = []
    for a in range(3):
        w = values[384 + a*193:384 + (a+1)*193]
        value = w[192]
        for j in range(192):
            term = w[j] * z[j]
            value += term
        need(math.isfinite(value), "finite_estimated_moment")
        scores.append(value)
    best = min(range(3), key=lambda a: (scores[a], a))
    return best, [struct.pack("<d", v).hex() for v in scores]


def select_fixed_baseline(classes, labels, target_words):
    """One calibration choice, before any test forward. No critic refit or menu expansion."""
    correct = labels_and_classes(classes, labels, 128)
    need(type(target_words) is list and len(target_words) == 3
         and all(type(s) is str and len(s) == 16
                 and all(c in "0123456789abcdef" for c in s) for s in target_words),
         "frozen_training_target_words")
    q = [Fraction.from_float(struct.unpack("<d", bytes.fromhex(s))[0])
         for s in target_words]
    need(q[0] == 1 and 0 < q[2] < q[1] < 1, "ordered_frozen_targets")
    values = [sum((q[int(k)] for k in correct[:, a]), Fraction(0)) for a in range(3)]
    selected = min(range(3), key=lambda a: (values[a], a))
    return selected, [[v.numerator, v.denominator] for v in values]


def exact_counts(test_classes, labels):
    """Only terminal predictions after paid emits; polynomial coefficients, no new exp."""
    array(test_classes, (256, 4, 2), "u1")
    array(labels, (256, 2), "u1")
    need(bool((test_classes <= 9).all()) and bool((labels <= 9).all()), "test_class_range")
    right = test_classes == labels[:, None, :]
    counts = right.sum(axis=2, dtype=np.uint8)
    return dict(per_pair_correct=counts.tolist(), per_output_error=(1-right.astype("u1")).tolist(),
                total_histograms=[[int((counts[:, a] == k).sum()) for k in range(3)]
                                  for a in range(4)])


def same_mu_intervals(lower, upper, baseline, candidate):
    """Certified exponent bounds enter externally; shared identical arguments merge first."""
    need(type(lower) is list and type(upper) is list and len(lower) == len(upper) == 3
         and all(type(v) is Fraction for v in lower+upper), "three_exact_interval_atoms")
    need(lower[0] == upper[0] == 1
         and all(0 < lower[k] <= upper[k] <= 1 for k in range(3)), "positive_moment_bounds")
    need(type(baseline) is list and type(candidate) is list
         and len(baseline) == len(candidate) == 256, "fixed_test_pairs")
    need(all(type(k) is int and 0 <= k <= 2 for k in baseline+candidate), "correct_count_atoms")
    total = [sum(int(c == k)-int(b == k) for b, c in zip(baseline, candidate))
             for k in range(3)]
    rows = []
    for j in range(256):
        coefficients = [(1-EPS)*Fraction(total[k], 256)
                        + EPS*(int(candidate[j] == k)-int(baseline[j] == k))
                        for k in range(3)]
        lo = sum((c*(lower[k] if c >= 0 else upper[k])
                  for k, c in enumerate(coefficients)), Fraction(0))
        hi = sum((c*(upper[k] if c >= 0 else lower[k])
                  for k, c in enumerate(coefficients)), Fraction(0))
        rows.append((lo, hi))
    return rows


def evaluate_test(test_classes, labels, fixed_baseline, lower, upper):
    """Quality gate only. Physical prices and operation receipts remain separate mandatory fields."""
    need(type(fixed_baseline) is int and 0 <= fixed_baseline < 3, "calibration_frozen_baseline")
    counts = exact_counts(test_classes, labels)
    b = [row[fixed_baseline] for row in counts["per_pair_correct"]]
    c = [row[3] for row in counts["per_pair_correct"]]
    vertices = same_mu_intervals(lower, upper, b, c)
    errors = []
    for output in range(2):
        d = [Fraction(row[3][output] - row[fixed_baseline][output])
             for row in counts["per_output_error"]]
        average = sum(d, Fraction(0)) / 256
        errors.append(average + EPS * (max(d) - average))
    def moment_bounds(a):
        histogram = counts["total_histograms"][a]
        return [sum((Fraction(histogram[k], 256) * side[k] for k in range(3)), Fraction(0))
                for side in (lower, upper)]
    base_m, new_m = moment_bounds(fixed_baseline), moment_bounds(3)
    ratio = (new_m[0] / base_m[1], new_m[1] / base_m[0])
    # -ln(rho) lies between 1-rho and 1/rho-1. No new log or exp.
    ce_gain = ((1-ratio[1])/5, (1/ratio[0]-1)/5)
    return dict(schema="hepta.pen-pair.saved-quality-gate.v1", fixed_baseline=fixed_baseline,
        learned_policy=3, contexts=256, epsilon=EPS, moment_vertices=vertices,
        worst_moment_delta_upper=max(hi for _, hi in vertices),
        per_output_error_support=errors, baseline_root_moment=base_m, learned_root_moment=new_m,
        root_ratio=ratio, root_CE_gain_zero_log_bounds=ce_gain,
        quality_passed=all(hi < 0 for _, hi in vertices) and all(v <= 0 for v in errors),
        operation_receipt_passed=None, complete_physical_cost_passed=None,
        independent_generalization_passed=None)
