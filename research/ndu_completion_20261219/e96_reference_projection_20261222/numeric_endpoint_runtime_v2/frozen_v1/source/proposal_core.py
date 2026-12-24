"""One shared-bias direction from full-root floating reverse derivatives; exact saved-vector geometry."""
from fractions import Fraction as F
import math

ROWS, DIM, ETA, RADIUS = 512, 64, F(5), F(1, 16)
NAMES = ("moment", "quality", "pixel_error")


def need(ok, name):
    if not ok:
        raise ValueError(name)


def fraction_record(value):
    return dict(numerator_hex=hex(value.numerator), denominator_hex=hex(value.denominator))


def floats(values, name):
    need(type(values) in (tuple, list) and len(values) == DIM
         and all(type(v) is float and math.isfinite(v) for v in values), name)
    return tuple(F.from_float(v) for v in values)


def dot(a, b):
    need(len(a) == len(b) == DIM, "full_shared_coordinate_vector")
    return sum((x * y for x, y in zip(a, b)), F(0))


def closest_triangle(vectors):
    need(len(vectors) == 3 and all(len(v) == DIM for v in vectors), "three_full_gradient_vectors")
    gram = [[dot(a, b) for b in vectors] for a in vectors]
    candidates = []

    def add(name, weights):
        need(len(weights) == 3 and sum(weights, F(0)) == 1 and min(weights) >= 0, "simplex_candidate")
        score = sum((weights[i] * gram[i][j] * weights[j] for i in range(3) for j in range(3)), F(0))
        need(score >= 0, "nonnegative_exact_squared_norm")
        candidates.append((score, tuple(weights), name))

    for i in range(3):
        add("vertex_" + str(i), tuple(F(int(i == j)) for j in range(3)))
    for i, j in ((0, 1), (0, 2), (1, 2)):
        denominator = gram[i][i] + gram[j][j] - 2 * gram[i][j]
        need(denominator >= 0, "edge_squared_length")
        t = F(0) if denominator == 0 else max(F(0), min(F(1), (gram[i][i] - gram[i][j]) / denominator))
        weights = [F(0)] * 3
        weights[i], weights[j] = 1 - t, t
        add("edge_" + str(i) + str(j), weights)
    a, c = gram[1][1] + gram[0][0] - 2 * gram[0][1], gram[2][2] + gram[0][0] - 2 * gram[0][2]
    b = gram[1][2] - gram[0][1] - gram[0][2] + gram[0][0]
    d, e, determinant = gram[0][1] - gram[0][0], gram[0][2] - gram[0][0], a * c - b * b
    need(determinant >= 0, "affine_gram_determinant")
    interior = dict(considered=determinant > 0, feasible=False)
    if determinant > 0:
        u, v = (-d * c + b * e) / determinant, (-e * a + b * d) / determinant
        interior["weights"] = [fraction_record(x) for x in (1 - u - v, u, v)]
        if min(1 - u - v, u, v) >= 0:
            add("interior", (1 - u - v, u, v))
            interior["feasible"] = True
    squared, weights, chosen = min(candidates)
    direction = tuple(sum((weights[i] * vectors[i][k] for i in range(3)), F(0)) for k in range(DIM))
    products = tuple(dot(g, direction) for g in vectors)
    need(dot(direction, direction) == squared and all(v >= squared for v in products),
         "exact_convex_hull_projection_inequalities")
    report = dict(chosen=chosen, weights=[fraction_record(x) for x in weights],
        squared_norm=fraction_record(squared), directional_products=[fraction_record(x) for x in products],
        candidates=[dict(name=n, squared_norm=fraction_record(v), weights=[fraction_record(x) for x in w])
                    for v, w, n in candidates], interior=interior,
        zero_direction=squared == 0, statement="Geometry of saved floating gradients only; no true-gradient error bound.")
    return direction, report


class RootAggregate:
    def __init__(self, seed, original_bias):
        need(seed in (7103, 8207, 9301), "fixed_seed")
        self.seed, self.original, self.rows, self.finished = seed, floats(original_bias, "original_bias"), 0, False
        self.value = {name: F(0) for name in NAMES}
        self.derivative = {name: [F(0) for _ in range(DIM)] for name in NAMES}

    def add_row(self, index, values, gradients):
        need(not self.finished and type(index) is int and index == self.rows and index < ROWS
             and set(values) == set(gradients) == set(NAMES), "complete_fixed_reference_row")
        need(all(type(v) is float and math.isfinite(v) for v in values.values())
             and values["moment"] > 0 and values["quality"] >= 0 and values["pixel_error"] >= 0,
             "finite_actual_reference_moments")
        converted = {name: floats(gradients[name], "reference_gradient:" + name) for name in NAMES}
        for name in NAMES:
            self.value[name] += F.from_float(values[name])
            for k in range(DIM):
                self.derivative[name][k] += converted[name][k]
        self.rows += 1

    def finish(self):
        need(not self.finished and self.rows == ROWS and self.value["moment"] > 0, "one_complete_reference_pass")
        self.finished = True
        vectors = (
            tuple(-v / (ETA * self.value["moment"]) for v in self.derivative["moment"]),
            tuple(v / ROWS for v in self.derivative["quality"]),
            tuple(-v / ROWS for v in self.derivative["pixel_error"]))
        h, geometry = closest_triangle(vectors)
        norm_inf = max(abs(v) for v in h)
        scale = F(1) if norm_inf == 0 else min(F(1), RADIUS / norm_inf)
        proposed, actual, coordinates, nextafter = [], [], [], 0
        for k, (old, direction) in enumerate(zip(self.original, h)):
            exact_step = scale * direction
            new = float(old + exact_step)
            need(math.isfinite(new), "finite_stored_proposal")
            step = F.from_float(new) - old
            if abs(step) > RADIUS:
                new = math.nextafter(new, float(old))
                nextafter += 1
                step = F.from_float(new) - old
            need(abs(step) <= RADIUS, "actual_stored_shared_radius")
            proposed.append(new)
            actual.append(step)
            coordinates.append(dict(coordinate=k, old_hex=float(old).hex(), new_hex=new.hex(),
                                    exact_step=fraction_record(exact_step), stored_step=fraction_record(step)))
        products = tuple(dot(g, actual) for g in vectors)
        return tuple(proposed), dict(schema="hepta.root-law-bias.proposal.v1", seed=self.seed, rows=ROWS,
            original_bias_hex=[float(v).hex() for v in self.original], proposed_bias_hex=[v.hex() for v in proposed],
            risk_parameter=5, radius=fraction_record(RADIUS), nominal_step_scale="1",
            actual_scale=fraction_record(scale), geometry=geometry, coordinates=coordinates,
            stored_directional_products=[fraction_record(v) for v in products],
            stored_reference_common_strict_ascent=all(v > 0 for v in products),
            gradients={n: [fraction_record(v) for v in g] for n, g in zip(("root_net_CE", "mean_quality", "minus_mean_pixel_error"), vectors)},
            mean_reference_moments={n: fraction_record(v / ROWS) for n, v in self.value.items()},
            moment_derivative_sums={n: [fraction_record(v) for v in g] for n, g in self.derivative.items()},
            changed_coordinates=sum(s != 0 for s in actual), nextafter_calls=nextafter,
            optimizer_steps=0, reference_passes=1, line_searches=0, candidate_count=1,
            scope="Exact aggregation and geometry of returned floating reverse derivatives. Integer q+ endpoint gates alone decide acceptance.")
