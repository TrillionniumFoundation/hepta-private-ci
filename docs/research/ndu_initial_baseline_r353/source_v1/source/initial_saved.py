"""Direct theta0 NN with the fixed joint/r3 q and centers; no fresh solve."""
from enclosure.interval_model import evaluate_saved_intervals
from radial_binding import canonical, parse_saved, require_pin, words
from initial_input import failure
from initial_network import InitialEncoding

MAX_SAVED_BYTES = 16 * 1024 * 1024
ENVIRONMENT_FIELDS = ("length", "price", "event_weights", "deadline_targets",
                      "late_targets", "dt", "discount", "utility_curvature", "risk_weight")


def enclose_initial_saved(solution_bytes, original_case_bytes, public_context, encoding, receipt):
    if type(encoding) is not InitialEncoding:
        raise ValueError("actual interval encoder return required")
    if type(receipt) is not dict or receipt:
        raise ValueError("empty caller-owned saved-control receipt required")
    work, point = encoding.work, encoding.point
    receipt.update({"schema": "ndu.initial-baseline.saved-control.v1", "complete": False,
                    "first_error": None, "cleanup_errors": [], "stage": "binding",
                    "parameter_binding": point.binding, "encoding_binding": encoding.binding,
                    "seed": point.seed,
                    "anchor_rule": "old joint/radius_power=3; fixed before theta0 results",
                    "interval_local_prefix_available": False})
    try:
        encoding.claim_control()
        candidate, candidate_pin = parse_saved(solution_bytes, work, receipt, "saved_solution",
                                               MAX_SAVED_BYTES)
        old_case, _ = parse_saved(original_case_bytes, work, receipt, "original_case",
                                  MAX_SAVED_BYTES)
        if type(candidate) is not dict or type(old_case) is not dict:
            raise ValueError("saved solution/case object required")
        if (candidate.get("complete") is not True
                or candidate.get("status") != "ObservedGapAccepted"
                or candidate.get("first_error") is not None
                or candidate.get("final_gate", {}).get("accepted") is not True):
            raise ValueError("original accepted saved solution required; no rerun")
        if old_case.get("complete") is not True or old_case.get("first_error") is not None:
            raise ValueError("completed original V2 case required; keep historical failures separately")
        require_pin(old_case.get("solve_file"), candidate_pin)
        identity = old_case.get("case")
        if type(identity) is not dict:
            raise ValueError("original case identity required")
        expected = point.anchor_identity()
        observed = tuple(identity.get(key) for key in ("proposal_id", "seed", "arm", "radius_power"))
        if observed != expected:
            raise ValueError("wrong saved proposal/seed/arm/radius identity")
        context_keys = set(ENVIRONMENT_FIELDS) | {"id", "split", "public_observation"}
        if type(public_context) is not dict or set(public_context) != context_keys:
            raise ValueError("exact frozen public-context schema required")
        if (identity.get("context_id") != public_context.get("id")
                or identity.get("split") != public_context.get("split")):
            raise ValueError("wrong original public context/split metadata")
        encoded = encoding.report()
        old_words = old_case.get("input_observation_words")
        if old_words != encoded["public_observation_words"]:
            raise ValueError("old control context is not this interval NN observation")
        public_words = words(public_context.get("public_observation"), work, size=3)
        if public_words != old_words:
            raise ValueError("original public observation word identity required")
        profile = candidate.get("profile")
        if type(profile) is not dict or canonical(old_case.get("profile")) != canonical(profile):
            raise ValueError("original case/solution profile identity mismatch")
        for field in ENVIRONMENT_FIELDS:
            if canonical(profile.get(field)) != canonical(public_context.get(field)):
                raise ValueError("fixed public environment differs: " + field)
        if (words(profile.get("initial"), work) != old_case.get("z_words")
                or words(profile.get("alpha"), work) != old_case.get("alpha_words")):
            raise ValueError("saved point-reference initial/alpha word binding")
        receipt["case_identity"] = dict(identity)
        receipt["source_boundary"] = (
            "hashes bind these saved bytes; the Root input freeze authenticates their "
            "original archive provenance, not an arbitrary caller label")
        receipt["encoder_reference_boundary"] = (
            "old forward IDs are retained evidence only; the new interval NN is computed "
            "from the admitted complete direct theta0 parameters and public words")
        receipt["original_encoder_forward_content_id"] = old_case.get("encoder_forward_content_id")
        receipt["original_same_forward_content_id"] = old_case.get("same_forward_content_id")
        receipt["original_failure_retained"] = old_case.get("original_failure_retained")
        receipt["policy"] = candidate["final"]["policy"]
        receipt["five_saved_centers"] = {
            "late": [row[0] for row in candidate["final"]["late_roots"]],
            "outer": candidate["final"]["outer_root"][0]}
        initial, alpha = encoding.ports(work)
        receipt["initial_parameter_box"] = [v.wire() for v in initial]
        receipt["alpha_parameter_box"] = [v.wire() for v in alpha]
        receipt["stage"] = "interval_forward"
        forward, state = evaluate_saved_intervals(candidate, work, initial, alpha)
        receipt["forward"] = forward
        receipt["interval_local_prefix_available"] = True
        receipt["domain"] = {
            "delta": state["delta"].wire(), "a": state["a"].wire(), "b": state["b"].wire(),
            "global_slope_lower": state["c"].wire(),
            "strict_event_margins": [v.wire() for v in state["margins"]],
            "alpha_length_upper": state["kappa"].wire()}
        if len(forward["root_records"]) != 5:
            raise ValueError("four late and one outer root enclosures required")
        value, gap = forward["value"], forward["full_support_gap"]
        if value["denominator_power_of_two"] != gap["denominator_power_of_two"]:
            raise ValueError("common interval grid required")
        lower = int(value["lower_integer"])
        upper = int(value["upper_integer"]) + int(gap["upper_integer"])
        work.hit("initial_optimum_value_interval", lower, upper)
        if int(gap["lower_integer"]) < 0 or int(gap["upper_integer"]) < 0:
            raise ValueError("nonnegative complete support gap required")
        receipt["optimal_value_interval"] = {
            "lower_integer": str(lower), "upper_integer": str(upper),
            "denominator_power_of_two": value["denominator_power_of_two"],
            "proof": "fixed feasible q lower; concavity and full-support-gap upper",
            "new_control_solves": 0, "new_root_searches": 0}
        receipt.update({"stage": "complete", "complete": True,
                        "work": work.report(), "new_torch_or_original_solver_calls": 0,
                        "interval_encoder_result_consumed": encoding.binding,
                        "new_interval_saved_forward_calls": 1,
                        "new_root_enclosures": 5})
        encoding.finish_control()
        return forward, state
    except BaseException as error:
        failure(receipt, receipt["stage"], error, work)
        point.fail("saved_control/" + receipt["stage"], error)
        raise
