"""Original RN-even/inward words with independent full-row and new PSD checks."""
from fractions import Fraction as F
from types import MappingProxyType
from vertex_lp_work import ONE, need, record
from vertex_lp_fields import D, N
from vertex_lp_check import same
from robust_word_slot import inputs as old_inputs, build_words, metrics
from ray_math import ALPHA_BITS, point, vector_grid, exact_pixel_dot, quadratic

SCHEMA = "hepta.e96.nominal-PSD-ray.word.v1"


def run(matrix, original, original_checked, ray, T, k, account, role, observation, saved=None):
    need(type(observation) is dict and not observation, "fresh_nominal_ray_word_observation")
    work = account.new(role)
    try:
        old_point, old, scale, radius = old_inputs(matrix, original, original_checked, k, work)
        need(type(ray) is dict and ray.get("schema") == "hepta.e96.nominal-PSD-ray.v1"
             and type(ray.get("seed")) is int and ray["seed"] == matrix["seed"]
             and ray.get("complete") is True and ray.get("status") == "positive_nominal_ray"
             and ray.get("positive_direction_verified") is True
             and ray.get("constraints_rechecked") == 2048 and ray.get("exact_pixel_pairs") == 512
             and ray.get("alpha_grid_bits") == ALPHA_BITS
             and ray.get("delta") is ray.get("machine_difference_bound")
                 is ray.get("actual_endpoint_feasibility") is None,
             "completed_nominal_ray_before_any_word")
        fixed = point(original_checked, matrix, work)
        need(old_point == fixed and same(ray["original_z0"], [record(v) for v in fixed])
             and same(ray["source_interior_proposal"], original_checked["source_interior_proposal"]),
             "unchanged_original_alpha_zero_direction")
        alpha, cap = work.read(ray["alpha"]), work.read(ray["alpha_cap"])
        need(0 < alpha <= cap <= ONE and alpha.denominator & (alpha.denominator-1) == 0
             and alpha.denominator <= 1 << ALPHA_BITS, "same_positive_fixed_ray_grid")
        need(type(ray.get("point")) is list and len(ray["point"]) == D,
             "complete_scaled_direction")
        direction = tuple(work.read(v) for v in ray["point"])
        need(direction == tuple(work.mul(alpha, v) for v in fixed)
             and any(direction) and max(abs(v) for v in direction) <= ONE
             and all(v.denominator & (v.denominator-1) == 0
                     and v.denominator.bit_length() <= 1095 for v in direction),
             "exact_scaled_point_in_original_word_profile")
        previous = None
        if saved is not None:
            need(type(saved) is dict and saved.get("schema") == SCHEMA,
                 "same_saved_new_ray_word_schema")
            previous = saved["reference_slot"]
        rounded, proposed, inward = build_words(old, direction, radius, work, previous)
        reference = metrics(matrix, direction, old, k, scale, radius,
                            rounded, proposed, inward, work)
        steps = tuple(work.read(v) for v in reference["actual_steps"])
        need(all(abs(v) <= radius for v in steps), "same_actual_slot_specific_radius")
        need(type(T) is MappingProxyType and T["grid_bits"] == 160
             and T["seed"] == matrix["seed"] and
             same(list(T["identifiers"]), list(matrix["identifiers"]))
             and len(T["diagonal"]) == N, "same_T_for_actual_word_check")
        exponent, vector, squares = vector_grid(steps, work, 1074)
        bounds = []
        for index in range(N):
            work.checkpoint()
            linear = exact_pixel_dot(matrix["H"][N+index], vector, exponent, work)
            square = quadratic(T["diagonal"][index], squares, exponent, work)
            value = work.add(linear, work.div(square, work.checked(F(2))))
            bounds.append(record(value))
            observation["completed_nominal_pixel_checks"] = index+1
        bad = [i for i, raw in enumerate(bounds) if int(raw["numerator_hex"], 16) > 0]
        qualified = reference["qualified"] and not bad
        status = ("ray_word_reference_and_nominal_PSD_qualified" if qualified else
                  "ray_word_nominal_PSD_rejected" if bad else reference["status"])
        answer = dict(schema=SCHEMA, seed=matrix["seed"], k=k, complete=True,
            qualified=qualified, status=status, reference_slot=reference,
            alpha=record(alpha), alpha_cap=record(cap), alpha_grid_bits=ALPHA_BITS,
            source_interior_proposal=dict(ray["source_interior_proposal"]),
            actual_stored_displacement_recomputed=True, original_reference_rows_checked=2048,
            nominal_pixel_rows_checked=512, nominal_pixel_exact_bounds=bounds,
            nominal_pixel_positive_indices=bad, no_second_copy_of_linear_rounding_error=True,
            direction_and_T_full_provenance_required_externally=True,
            separately_saved_ray_must_be_independently_verified=True,
            delta=None, machine_difference_bound=None, actual_endpoint_feasibility=None,
            actual_nine_gates_evaluated=False, finite_grid_success_guaranteed=False,
            new_model_calls=0, new_AD_calls=0, new_LP_solves=0)
        if saved is not None:
            need(same(answer, saved), "all_saved_ray_word_and_PSD_fields_reconstructed")
        observation.update(complete=True, status="formed" if saved is None else "verified",
                           reference_status=status, qualified=qualified)
        return answer
    except BaseException as error:
        observation.update(complete=False, failure=dict(type=type(error).__name__, message=str(error)))
        raise
    finally:
        observation.update(arithmetic=work.bound_report(), word_calls=dict(work.word_calls),
            partial_words={key:list(value) for key, value in work.partial_words.items()})


def form(matrix, original, checked, ray, T, k, account, role, observation):
    return run(matrix, original, checked, ray, T, k, account, role, observation)


def verify(matrix, original, checked, ray, T, k, saved, account, role, observation):
    return run(matrix, original, checked, ray, T, k, account, role, observation, saved)["qualified"]
