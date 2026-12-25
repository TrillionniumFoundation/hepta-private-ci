"""One bounded shared output-bias proposal; no model, sampler or checkpoint import."""
from fractions import Fraction as F
import math

ROWS, TOKENS, PIXELS = 512, 10, 64
RADIUS, RIDGE = F(1, 16), F(1)
CLIP = 2.0 ** -10


def need(condition, code):
    if not bool(condition):
        raise ValueError(code)


def vector(value, name):
    need(type(value) in (tuple, list) and len(value) == PIXELS
         and all(type(v) is float and math.isfinite(v) for v in value), name)
    return tuple(value)


def exact(value):
    return {"numerator_hex": hex(value.numerator), "denominator_hex": hex(value.denominator)}


class BiasFit:
    """The surrogate is sum w*(z+d-ell)^2 + RIDGE*sum A*d^2."""
    def __init__(self, original_bias):
        self.original = vector(original_bias, "original_bias_f64")
        self.a, self.b = [F(0) for _ in range(PIXELS)], [F(0) for _ in range(PIXELS)]
        self.active, self.token, self.completed, self.finished = None, 0, 0, False
        self.work = dict(rows_started=0, rows_completed=0, contexts_attempted=0,
                         contexts_completed=0, residual_terms=0, log_calls=0,
                         log1p_calls=0, clipped_targets=0, bias_float_roundings=0,
                         nextafter_calls=0, coordinates_completed=0)

    def start_row(self, index, target):
        need(not self.finished and self.active is None and type(index) is int
             and index == self.completed and 0 <= index < ROWS, "fit_row_order")
        self.work["rows_started"] += 1
        values = vector(target, "training_target_f64")
        need(all(0.0 <= v <= 1.0 for v in values), "training_target_range")
        weights, logits = [], []
        for value in values:
            weights.append(1 + 3 * F.from_float(value))
            clipped = min(1.0 - CLIP, max(CLIP, value))
            self.work["clipped_targets"] += int(clipped != value)
            first = math.log(clipped)
            self.work["log_calls"] += 1
            second = math.log1p(-clipped)
            self.work["log1p_calls"] += 1
            result = first - second
            need(math.isfinite(result), "finite_target_logit")
            logits.append(F.from_float(result))
        self.active = (index, tuple(weights), tuple(logits))
        self.token = 0
        return dict(input_index=index, target_f64_hex=[v.hex() for v in values],
                    transformed_target_f64_hex=[float(v).hex() for v in logits])

    def add_context(self, token, logits):
        self.work["contexts_attempted"] += 1
        need(not self.finished and self.active is not None and type(token) is int
             and token == self.token and 0 <= token < TOKENS, "fit_token_order")
        values = vector(logits, "returned_image_logits_f64")
        _, weights, targets = self.active
        for j, value in enumerate(values):
            self.a[j] += weights[j]
            self.b[j] += weights[j] * (F.from_float(value) - targets[j])
            self.work["residual_terms"] += 1
        self.token += 1
        self.work["contexts_completed"] += 1

    def end_row(self):
        need(not self.finished and self.active is not None and self.token == TOKENS,
             "all_training_contexts")
        self.completed += 1
        self.work["rows_completed"] += 1
        self.active = None

    def finish(self):
        need(not self.finished and self.active is None and self.completed == ROWS,
             "complete_training_domain")
        self.finished = True
        records, proposed, total_change = [], [], F(0)
        for j, (old, a, b) in enumerate(zip(self.original, self.a, self.b)):
            need(a > 0, "strict_surrogate_curvature")
            unconstrained = -b / ((1 + RIDGE) * a)
            step = max(-RADIUS, min(RADIUS, unconstrained))
            new = float(F.from_float(old) + step)
            self.work["bias_float_roundings"] += 1
            need(math.isfinite(new), "finite_candidate_bias")
            actual = F.from_float(new) - F.from_float(old)
            if abs(actual) > RADIUS:
                new = math.nextafter(new, old)
                self.work["nextafter_calls"] += 1
                actual = F.from_float(new) - F.from_float(old)
            need(abs(actual) <= RADIUS, "actual_shared_bias_radius")
            change = 2 * b * actual + (1 + RIDGE) * a * actual * actual
            need(change <= 0, "rounded_surrogate_not_increased")
            total_change += change
            proposed.append(new)
            records.append(dict(coordinate=j, old_hex=old.hex(), new_hex=new.hex(),
                weight_sum=exact(a), signed_residual_sum=exact(b),
                unconstrained_step=exact(unconstrained), clipped_step=exact(step),
                actual_step=exact(actual), surrogate_change=exact(change)))
            self.work["coordinates_completed"] += 1
        expected = dict(rows_started=ROWS, rows_completed=ROWS,
            contexts_attempted=ROWS * TOKENS, contexts_completed=ROWS * TOKENS,
            residual_terms=ROWS * TOKENS * PIXELS, log_calls=ROWS * PIXELS,
            log1p_calls=ROWS * PIXELS, bias_float_roundings=PIXELS,
            coordinates_completed=PIXELS)
        need(all(self.work[k] == v for k, v in expected.items())
             and self.work["nextafter_calls"] <= PIXELS, "complete_fit_work")
        return tuple(proposed), dict(schema="hepta.image-bias.single-fit.v1",
            rows=ROWS, tokens_per_row=TOKENS, original_bias_hex=[x.hex() for x in self.original],
            proposed_bias_hex=[x.hex() for x in proposed], radius=exact(RADIUS),
            ridge=exact(RIDGE), target_clip_hex=CLIP.hex(), coordinates=records,
            total_surrogate_change=exact(total_change),
            changed_coordinates=sum(a.hex() != b.hex() for a, b in zip(self.original, proposed)),
            work=dict(self.work), observed=True,
            scope="A fixed logit-space surrogate; no actual pixel/quality/NDU improvement is implied.")
