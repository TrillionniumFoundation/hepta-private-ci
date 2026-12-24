"""Source only: exact gradient of an explicitly anchored smooth cost reference."""
from fractions import Fraction as F
import math

Q, ROWS, DIM = 1 << 52, 512, 64
SCALE_FLOOR = F.from_float(1e-3)


def need(ok, name):
    if not ok:
        raise ValueError(name)


def word(value):
    need(type(value) is str and len(value) <= 32, "binary64_hex")
    parsed = float.fromhex(value)
    need(math.isfinite(parsed) and parsed.hex() == value, "finite_canonical_binary64")
    return F.from_float(parsed)


def number(value):
    need(type(value) is dict and set(value) == {"numerator_hex", "denominator_hex"},
         "fraction_record")
    parts = []
    for name in ("numerator_hex", "denominator_hex"):
        item = value[name]
        need(type(item) is str and len(item) <= 4096, "bounded_fraction_hex")
        integer = int(item, 16)
        need(hex(integer) == item, "canonical_fraction_hex")
        parts.append(integer)
    need(parts[1] > 0, "positive_denominator")
    answer = F(*parts)
    need(answer.numerator == parts[0] and answer.denominator == parts[1],
         "reduced_fraction")
    return answer


def record(value):
    need(type(value) is F, "exact_fraction")
    return dict(numerator_hex=hex(value.numerator), denominator_hex=hex(value.denominator))


def vector(value, length=DIM):
    need(type(value) in (list, tuple) and len(value) == length, "vector_length")
    need(all(type(v) is F for v in value), "fraction_vector")
    return tuple(value)


def counts(value, width):
    need(type(value) in (list, tuple) and len(value) == width
         and all(type(v) is int and 0 <= v <= Q for v in value)
         and sum(value) == Q, "complete_count_table")
    return tuple(value)


def coefficients(alpha_image_hex, scale_image_hex):
    need(type(alpha_image_hex) is list and len(alpha_image_hex) == DIM
         and type(scale_image_hex) is list and len(scale_image_hex) == DIM,
         "image_coordinate_source_layout")
    result = []
    for alpha, scale_hex in zip(alpha_image_hex, scale_image_hex):
        need(type(alpha) is list and len(alpha) == 3, "three_actor_columns")
        values, scale = tuple(map(word, alpha)), word(scale_hex)
        need(scale >= SCALE_FLOOR, "retained_coordinate_floor")
        result.append((values[1] - values[0]) / scale)
    return tuple(result)


def anchored_gradient(rows, alpha_image_hex, scale_image_hex, anchor_emit, observe):
    """No model/exp/log/AD. The adapter must first bind all saved input bytes."""
    need(callable(anchor_emit) and callable(observe), "observed_full_anchor_evidence")
    a = coefficients(alpha_image_hex, scale_image_hex)
    total, ids, completed = [F(0)] * DIM, set(), 0
    positive_prefixes, saturated_probabilities, saturated_pixels = 0, 0, 0
    changed_anchors, max_anchor_error = 0, F(0)
    wanted = {"input_index", "identifier", "p0_counts", "actor0_counts",
              "actor2_probability_hex", "image_i_hex"}
    for row in rows:
        need(completed < ROWS and type(row) is dict and set(row) == wanted,
             "complete_gradient_row")
        need(type(row["input_index"]) is int and row["input_index"] == completed
             and type(row["identifier"]) is int and row["identifier"] not in ids,
             "fixed_unique_input_order")
        p0 = counts(row["p0_counts"], 10)
        for key in ("actor0_counts", "actor2_probability_hex", "image_i_hex"):
            need(type(row[key]) is list and len(row[key]) == 10, "ten_prefixes")
        for index in range(10):
            first = counts(row["actor0_counts"][index], 3)
            raw = row["actor2_probability_hex"][index]
            image = row["image_i_hex"][index]
            need(type(raw) is list and len(raw) == 3
                 and type(image) is list and len(image) == DIM, "saved_prefix_layout")
            p = tuple(map(word, raw))
            need(all(0 <= v <= 1 for v in p) and p[2] == 0
                 and abs(sum(p) - 1) <= F(1, 5_000_000_000_000),
                 "saved_two_action_probability")
            normalized = p[1] / sum(p)
            observe("probability_anchor_roundings_attempted", 1)
            anchor_float = float(normalized)
            probability = F.from_float(anchor_float)
            observe("probability_anchor_roundings_returned", 1)
            anchor_error = abs(probability - normalized)
            need(anchor_error <= F(1, 1 << 53), "bounded_correct_rounding")
            changed_anchors += int(anchor_error != 0)
            max_anchor_error = max(max_anchor_error, anchor_error)
            anchor_emit(dict(input_index=completed, identifier=row["identifier"], prefix=index,
                saved_probability_hex=list(raw), normalized_pi=record(normalized),
                anchor_hex=anchor_float.hex(), signed_anchor_error=record(probability-normalized)))
            observe("anchor_records_returned", 1)
            weight = F(p0[index] * first[2], Q * Q)
            common = weight * probability * (1 - probability)
            positive_prefixes += int(weight > 0)
            saturated_probabilities += int(probability in (0, 1))
            for j, saved in enumerate(image):
                pixel = word(saved)
                need(0 <= pixel <= 1, "saved_pixel_range")
                saturated_pixels += int(pixel in (0, 1))
                observe("gradient_coordinate_terms_attempted", 1)
                total[j] += common * pixel * (1 - pixel)
                observe("gradient_coordinate_terms_returned", 1)
        ids.add(row["identifier"])
        completed += 1
    need(completed == ROWS and len(ids) == ROWS, "all_training_rows")
    result = tuple(F(3200, ROWS) * coefficient * value for coefficient, value in zip(a, total))
    return result, dict(rows=completed, edge_contexts=ROWS * 10,
        coordinate_terms=ROWS * 10 * DIM, positive_prefixes=positive_prefixes,
        saturated_probabilities=saturated_probabilities, saturated_pixels=saturated_pixels,
        probability_anchor_roundings=ROWS * 10, changed_probability_anchors=changed_anchors,
        max_probability_anchor_error=record(max_anchor_error), model_calls=0, reverse_api_calls=0, exp_calls=0, log_calls=0,
        scope="Exact derivative of the declared anchored smooth reference; not q+ or machine AD.")


def row_cost_delta(old_p0, new_p0, old_actor0, new_actor0, old_actor2, new_actor2):
    p0, other = counts(old_p0, 10), counts(new_p0, 10)
    need(p0 == other, "same_actual_initial_table")
    for group in (old_actor0, new_actor0, old_actor2, new_actor2):
        need(type(group) in (list, tuple) and len(group) == 10, "ten_actual_prefixes")
    integer, differences = 0, []
    for i in range(10):
        first, first_new = counts(old_actor0[i], 3), counts(new_actor0[i], 3)
        before, after = counts(old_actor2[i], 3), counts(new_actor2[i], 3)
        need(first == first_new and before[2] == after[2] == 0,
             "same_root_table_and_used_I_zero")
        delta = after[1] - before[1]
        integer += p0[i] * first[2] * delta
        differences.append(delta)
    return F(3200 * integer, Q ** 3), tuple(differences)


def quantization_delta_bound(mean_I_prefix_mass):
    need(type(mean_I_prefix_mass) is F and 0 <= mean_I_prefix_mass <= 1,
         "prefix_mass_probability")
    return F(9600, Q) * mean_I_prefix_mass
