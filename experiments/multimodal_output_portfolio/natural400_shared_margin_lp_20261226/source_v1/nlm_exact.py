"""Bounded exact certificates for retained F64 words, not a second LP."""
from fractions import Fraction as Q
import sys
from nlm_problem import CLASSES, features, constraint_order, canonical_word

BITS = 4096
MAX_OPERATIONS = 100000
U = Q(1, 2**53)
GAMMA17 = 17*U/(1-17*U)
# Absolute gradual-underflow allowance for 32 multiply/add operations.
UNDERFLOW = Q(33, 2**1075)/(1-17*U)

class ExactWork:
    def __init__(self, check, retain, role):
        if not callable(check) or not callable(retain):
            raise TypeError("Bounded work and immediate completed-prefix retention")
        self.check, self.retain, self.role = check, retain, role
        self.counts = {}; self.total = 0; self.completed = []
    def tick(self, name):
        self.total += 1; self.counts[name] = self.counts.get(name, 0) + 1
        if self.total > MAX_OPERATIONS:
            raise RuntimeError("Exact consumer operation cap")
    def admit(self, x):
        if type(x) is not Q or x.denominator <= 0 or max(
                abs(x.numerator).bit_length(), x.denominator.bit_length()) > BITS:
            raise ValueError("Exact consumer canonical Fraction bit limit")
        return x
    def op(self, name, a, b=None):
        self.tick(name); self.admit(a)
        if b is not None: self.admit(b)
        if name == "add": x = a+b
        elif name == "sub": x = a-b
        elif name == "mul": x = a*b
        elif name == "div": x = a/b
        elif name == "abs": x = abs(a)
        else: raise ValueError("Named exact operation")
        return self.admit(x)
    def summation(self, xs):
        value = Q(0)
        for x in xs: value = self.op("add", value, x)
        return value
    def word(self, s):
        self.tick("F64_word_decode")
        return self.admit(Q.from_float(canonical_word(s)))
    def save(self, row):
        self.retain({"role": self.role, "return": row, "actual_counts": self.record()})
        self.completed.append(row)
    def record(self):
        return {"operations": dict(sorted(self.counts.items())), "total": self.total,
                "cap": MAX_OPERATIONS, "fraction_bits": BITS,
                "complete_prefix_rows": len(self.completed),
                "named_operations_not_all_interpreter_work": True}
    def final(self):
        self.retain({"role": self.role, "complete_prefix": tuple(self.completed),
                     "actual_counts": self.record(), "final_prefix": True})

def _finish(work):
    primary = sys.exc_info()[1]
    try: work.final()
    except BaseException as error:
        if primary is None: raise
        try: print("Exact certificate prefix retention also failed: "+repr(error),
                   file=sys.stderr, flush=True)
        except BaseException: pass

def owner_words(owner):
    owner.validate()
    w, b = owner.head_owner.weights[0], owner.head_owner.biases[0]
    return tuple(tuple(float(x).hex() for x in (*w[257+c], b[257+c])) for c in CLASSES)

def certificate(feature_words, weight_words, labels, *, check, retain, role):
    """752 exact logits and 744 exact margins; no NumPy/BLAS forward."""
    features(feature_words); constraint_order(labels)
    if (type(weight_words) is not tuple or len(weight_words) != 94
            or any(type(row) is not tuple or len(row) != 17 for row in weight_words)):
        raise ValueError("Complete original ninety-four affine vectors")
    work = ExactWork(check, retain, role)
    try:
        work.check()
        X = tuple(tuple(work.word(s) for s in row)+(Q(1),) for row in feature_words)
        W = tuple(tuple(work.word(s) for s in row) for row in weight_words)
        if any(abs(x) > 4 for row in W for x in row):
            raise ValueError("Exact original head box")
        l1 = tuple(work.summation(work.op("abs", x) for x in row[:16]) for row in W)
        all_rows = []; all_margins = []; all_lowers = []; all_radii = []
        for i, x in enumerate(X):
            work.check()
            logits = []; errors = []; abs_sums = []
            for w in W:
                products = tuple(work.op("mul", a, b) for a, b in zip(x, w))
                value = work.summation(products)
                magnitude = work.summation(work.op("abs", z) for z in products)
                error = work.op("add", work.op("mul", GAMMA17, magnitude), UNDERFLOW)
                logits.append(value); errors.append(error); abs_sums.append(magnitude)
            ti = labels[i]-33; comparisons = []
            for ci, code in enumerate(CLASSES):
                if ci == ti: continue
                m = work.op("sub", logits[ti], logits[ci])
                pair_error = work.op("add", errors[ti], errors[ci])
                low = work.op("sub", m, pair_error)
                diffnorm = work.summation(work.op("abs", work.op("sub", a, b))
                                         for a, b in zip(W[ti][:16], W[ci][:16]))
                denom = work.op("add", diffnorm,
                    work.op("mul", GAMMA17, work.op("add", l1[ti], l1[ci])))
                if denom < 0: raise AssertionError("Nonnegative sensitivity")
                radius = None if denom == 0 else work.op("div", low, denom)
                comparisons.append({"competitor": code, "exact_margin": m,
                    "RN_error_bound": pair_error, "certified_margin_lower": low,
                    "feature_l1_difference": diffnorm, "radius_denominator": denom,
                    "open_radius_bound": radius, "zero_denominator_pair": denom == 0})
                all_margins.append(m); all_lowers.append(low)
                if radius is not None: all_radii.append(radius)
            row = {"row": i, "label": labels[i], "exact_logits94": tuple(logits),
                   "absolute_product_sums94": tuple(abs_sums),
                   "RN_error_bounds94": tuple(errors), "comparisons93": tuple(comparisons)}
            work.save(row); all_rows.append(row)
        minimum = min(all_margins); lower = min(all_lowers)
        positive = lower > 0
        open_radius = min((Q(1), *all_radii)) if positive else Q(0)
        closed_radius = work.op("div", open_radius, Q(2)) if positive else Q(0)
        result = {"role": role, "feature_words": feature_words, "weight_words": weight_words,
            "labels": labels, "rows": tuple(all_rows), "exact_logits": 752,
            "exact_margins": 744, "minimum_exact_margin": minimum,
            "certified_margin_lower": lower, "all_pairs_positive": positive,
            "open_radius": open_radius, "closed_half_radius": closed_radius,
            "gamma17": GAMMA17, "underflow_absolute_per_logit": UNDERFLOW,
            "radius_domain": "Independent sixteen representable F64 feature perturbations; weights and bias fixed; radius <= 1. Exact-real classifier interpretation is separate.",
            "floating_model": "RN binary64 standard dot or FMA, gradual underflow, no approximate/reduced-precision GEMM; no overflow in the admitted feature/box domain.",
            "actual_BLAS_semantics_proven_by_this_consumer": False,
            "physical_400_reachability_or_F32_claim": False, "counts": work.record()}
        work.save({"certificate_complete": result})
        return result
    finally: _finish(work)

def dual_upper(feature_words, labels, marginal_words, *, check, retain):
    """Every simplex lambda is valid; solver stationarity is neither used nor claimed."""
    features(feature_words); order = constraint_order(labels)
    if type(marginal_words) is not tuple or len(marginal_words) != 48:
        raise ValueError("Complete forty-eight raw solver inequality marginal words")
    work = ExactWork(check, retain, "dual_upper")
    try:
        work.check()
        raw = tuple(work.word(s) for s in marginal_words)
        suggested = tuple(max(Q(0), -x) for x in raw)
        total = work.summation(suggested)
        work.save({"raw_marginal_words": marginal_words, "raw_exact": raw,
                   "suggested_nonnegative": suggested, "suggested_sum": total})
        if total == 0:
            result = {"available": False, "reason": "zero_total_nonnegative_dual_suggestion",
                      "no_stationarity_claim": True, "counts": work.record()}
            work.save(result); return result
        weights = tuple(work.op("div", x, total) for x in suggested)
        if any(x < 0 for x in weights) or work.summation(weights) != 1:
            raise AssertionError("An exact simplex vector is required")
        X = tuple(tuple(work.word(s) for s in row)+(Q(1),) for row in feature_words)
        combined = [Q(0)]*119
        for j, (i, target, other) in enumerate(order):
            work.check()
            for k in range(17):
                z = work.op("mul", weights[j], X[i][k])
                combined[17*target+k] = work.op("add", combined[17*target+k], z)
                combined[17*other+k] = work.op("sub", combined[17*other+k], z)
            work.save({"constraint": j, "row": i, "target_group": target,
                       "competitor_group": other, "lambda": weights[j],
                       "combined119_prefix": tuple(combined)})
        upper = work.op("mul", Q(4),
                        work.summation(work.op("abs", z) for z in combined))
        result = {"available": True, "raw_marginal_words": marginal_words,
            "lambda_exact": weights, "combined119_exact": tuple(combined),
            "upper_bound": upper, "all48_constraints_in_original_coordinates": True,
            "bound": "gamma_star <= 4 * L1(sum_j lambda_j a_j)",
            "solver_optimality_or_stationarity_required": False, "counts": work.record()}
        work.save(result); return result
    finally: _finish(work)
