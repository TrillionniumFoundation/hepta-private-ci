"""Source-only conditional compiler for independent one-coordinate families.

The full-artifact admission seam is intentionally not implemented here. This
module has no entry point and has never been imported or evaluated in this task.
It does not construct a checkpoint, select a rank, or evaluate any value law.
"""
from planning_contracts import (COORDINATES, EMPTY, FAMILIES_SHA256, H48_SHA256,
    PARENT_SHA256, STATES, BoundPlanningProblem, HalfLine, RankInterval, need)
from f32_direct_projection import halfline_complement, intersect, project

WORLD_SHA256 = "f9f118b5931dd7f1e57854c8b02893d08b9fe9657cd6a95c60bc84fc6b67206f"
INNER_RESULT_SHA256 = "6126425d038dd221a247b1eb007b9c6a90148c55a8f8f346f45b398e4484e0f0"
OUTER_RESULT_SHA256 = "e9ee25c958f53930707cfdb3ef9f7402827e4e5e5ce86573b358a39612f647e0"


def _digest(value):
    return (type(value) is str and len(value) == 64 and value != "0" * 64 and
            all(c in "0123456789abcdef" for c in value))


def _validate_declared_problem(problem, backend, work):
    need(type(problem) is BoundPlanningProblem, "explicit conditional input type")
    need(problem.parent_checkpoint_sha256 == PARENT_SHA256 and
         problem.original_families_sha256 == FAMILIES_SHA256 and
         problem.h48_sha256 == H48_SHA256 and problem.world_sha256 == WORLD_SHA256,
         "same563a families and fixed old33_08 state/H identities")
    need(problem.inner_qualification_sha256 == INNER_RESULT_SHA256 and
         problem.outer_qualification_sha256 == OUTER_RESULT_SHA256,
         "the two already exported, distinct action-set results")
    need(problem.complete_parent_non_q_and_h_provenance_bound is True and
         _digest(problem.admission_receipt_sha256),
         "future complete-artifact admission is a prerequisite, not supplied by this check")
    need(_digest(backend.implementation_sha256) and _digest(backend.numeric_profile_sha256),
         "explicit backend and semantic profile identities")
    need(type(problem.families) is tuple and len(problem.families) == COORDINATES and
         type(problem.parent_q147_words) is tuple and len(problem.parent_q147_words) == COORDINATES,
         "all147 declarations and common-parent Q words")
    nonempty = 0
    for coordinate, family in enumerate(problem.families):
        work.check()
        need(family.coordinate == coordinate == family.original_record_index,
             "original family axis, without relabeling or selection")
        need(backend.lift_f32(family.parent_f32_word) == problem.parent_q147_words[coordinate],
             "common-parent F32 word and exact F64 lift, including signed zero")
        backend.validate_finite_bound(problem.parent_q147_words[coordinate], 500)
        if family.geometric is not None:
            need(type(family.geometric) is RankInterval and not family.geometric.empty,
                 "original nonempty F32 geometry")
            nonempty += 1
    need(nonempty == 95, "95 nonempty and52 empty are prior provenance, not a new calculation")
    need(type(problem.states) is tuple and len(problem.states) == STATES,
         "complete319-state axis")
    for number, state in enumerate(problem.states):
        need(state.state == number and len(state.h48_words) == 48 and
             len(state.stop_call_put_words) == 3 and state.stop_call_put_words[0] == 0,
             "complete same-call H48 and literal STOP +0/Call/Put")
        need(type(state.legal_mask) is int and 1 <= state.legal_mask <= 63,
             "fixed nonempty original legal mask")
        for actions in (state.inner_actions, state.outer_actions):
            need(type(actions) is tuple and actions and
                 list(actions) == sorted(set(actions)) and
                 all(type(a) is int and 0 <= a < 6 and state.legal_mask & (1 << a)
                     for a in actions), "nonempty fixed legal allowed-action set")
        need(set(state.inner_actions) <= set(state.outer_actions),
             "actual exported inner/outer inclusion")


def _cache_row(words, hidden, backend, work):
    products, prefixes = [], [0]
    for weight, h in zip(words[:48], hidden):
        work.hit("fixed_parent_mul_intents")
        product = backend.mul(weight, h)
        products.append(product)
        work.hit("fixed_parent_mul_completed")
        work.hit("fixed_parent_add_intents")
        prefixes.append(backend.add(prefixes[-1], product))
        work.hit("fixed_parent_add_completed")
    work.hit("fixed_parent_add_intents")
    score = backend.add(prefixes[-1], words[48])
    work.hit("fixed_parent_add_completed")
    work.hit("fixed_parent_literal_q_rows_completed")
    return tuple(products), tuple(prefixes), score


def _fixed_winner(scores, mask, target, backend, work):
    actions = [a for a in range(6) if a != target and mask & (1 << a)]
    if not actions:
        return None
    winner = actions[0]
    for action in actions[1:]:
        work.hit("fixed_competitor_comparisons")
        if backend.compare(scores[action], scores[winner]) > 0:
            winner = action
    return winner


def _shared_suffix(threshold, products, bias, backend, work):
    thresholds = [None] * 49
    work.hit("suffix_inverse_add_intents")
    thresholds[48] = backend.inverse_add(threshold, bias)
    work.hit("suffix_inverse_add_completed")
    for feature in range(47, 0, -1):
        work.hit("suffix_inverse_add_intents")
        thresholds[feature] = backend.inverse_add(thresholds[feature + 1], products[feature])
        work.hit("suffix_inverse_add_completed")
    return tuple(thresholds)


def _product_winning(domain, feature, prefix, suffix_threshold, h_units, backend, work):
    work.hit("prefix_inverse_add_intents")
    product_threshold = backend.inverse_add(suffix_threshold, prefix)
    work.hit("prefix_inverse_add_completed")
    trace = {"kind": "variable_product", "feature": feature,
             "prefix_word": prefix, "product_threshold_word": product_threshold,
             "hidden_signed_units1074": h_units}
    if h_units == 0:
        accepts = backend.compare(0, product_threshold) >= 0
        work.hit("zero_hidden_constant_comparisons")
        trace.update(kind="zero_hidden", accepts=accepts)
        return (domain if accepts else EMPTY), trace
    numerator, closed = backend.lower_midpoint_scaled1075(product_threshold)
    work.hit("variable_product_midpoint_cuts")
    cut = (HalfLine("GE", numerator, 2 * h_units, closed) if h_units > 0 else
           HalfLine("LE", -numerator, -2 * h_units, closed))
    trace.update(direction=cut.direction, numerator=cut.numerator,
                 denominator=cut.denominator, closed=cut.closed)
    return project(cut, domain, work), trace


def _bias_winning(domain, prefix48, threshold, backend, work):
    # A direct unrounded bias cut, deliberately not inverse_add/ceil64.
    numerator, closed = backend.lower_midpoint_scaled1075(threshold)
    numerator -= 2 * backend.signed_units1074(prefix48)
    need(abs(numerator).bit_length() <= 1586, "bounded direct bias difference")
    cut = HalfLine("GE", numerator, 1 << 1075, closed)
    work.hit("bias_direct_midpoint_minus_prefix_cuts")
    return project(cut, domain, work), {
        "kind": "variable_bias_direct", "prefix_word": prefix48,
        "threshold_word": threshold, "direction": "GE", "numerator": numerator,
        "denominator": 1 << 1075, "closed": closed}


def _allowed_interval(domain, winning, losing, allowed, target, competitor):
    target_in, competitor_in = target in allowed, competitor in allowed
    if target_in and competitor_in:
        return domain
    if not target_in and not competitor_in:
        return EMPTY
    return winning if target_in else losing


def _interval_record(interval):
    return None if interval.empty else [interval.lower, interval.upper]


def _new_accumulator(domain):
    return {"lower": domain.lower, "upper": domain.upper,
            "lower_witness": None, "upper_witness": None, "empty_states": []}


def _absorb(accumulator, state, local):
    if local.empty:
        accumulator["empty_states"].append(state)
        return
    if local.lower > accumulator["lower"]:
        accumulator["lower"], accumulator["lower_witness"] = local.lower, state
    if local.upper < accumulator["upper"]:
        accumulator["upper"], accumulator["upper_witness"] = local.upper, state


def _aggregate_record(accumulator):
    empty = accumulator["empty_states"] or accumulator["lower"] > accumulator["upper"]
    return dict(accumulator, interval=None if empty else
                [accumulator["lower"], accumulator["upper"]])


def compile_bound_world(problem, backend, work, emit_event, emit_state):
    """Conditional exact core; the admission stub must not be bypassed in use.

    emit_event/emit_state must later be a bounded durable sink. A sink error
    propagates; no row, empty interval, or adverse outcome is silently skipped.
    No execution contract or such sink is supplied in this source-only design.
    """
    _validate_declared_problem(problem, backend, work)
    active = [f for f in problem.families if f.geometric is not None]
    cumulative = {f.coordinate: {"inner": _new_accumulator(f.geometric),
                                "outer": _new_accumulator(f.geometric)} for f in active}
    for state in problem.states:
        work.check()
        emit_event({"kind": "state_started", "state": state.state})
        work.hit("state_intents")
        hidden_units = tuple(backend.signed_units1074(w) for w in state.h48_words)
        need(all(abs(h) <= 1 << 1074 for h in hidden_units), "all48 |H|<=1")
        for word in state.stop_call_put_words:
            backend.validate_finite_bound(word, 500)
        caches = []
        for row in range(3):
            emit_event({"kind": "fixed_parent_row_started", "state": state.state, "row": row})
            cache = _cache_row(problem.parent_q147_words[49 * row:49 * (row + 1)],
                               state.h48_words, backend, work)
            caches.append(cache)
            emit_event({"kind": "fixed_parent_row_completed", "state": state.state, "row": row})
        scores = (state.stop_call_put_words[0], caches[0][2], caches[1][2], caches[2][2],
                  state.stop_call_put_words[1], state.stop_call_put_words[2])
        row_records, family_records = [], []
        for row in range(3):
            target = row + 1
            row_families = [f for f in active if f.coordinate // 49 == row]
            products, prefixes, _ = caches[row]
            competitor = _fixed_winner(scores, state.legal_mask, target, backend, work)
            target_legal = bool(state.legal_mask & (1 << target))
            threshold, suffix = None, None
            if target_legal and competitor is not None:
                threshold = (scores[competitor] if target < competitor else
                             backend.next_distinct(scores[competitor]))
                if any(f.coordinate % 49 < 48 for f in row_families):
                    suffix = _shared_suffix(threshold, products,
                        problem.parent_q147_words[49 * row + 48], backend, work)
            row_records.append({"row": row, "target": target, "fixed_winner": competitor,
                "target_legal": target_legal, "threshold_word": threshold,
                "products": products, "prefixes": prefixes,
                "suffix_thresholds_1_through48": None if suffix is None else suffix[1:]})
            for family in row_families:
                coordinate, domain = family.coordinate, family.geometric
                feature = coordinate % 49
                emit_event({"kind": "family_started", "state": state.state,
                            "coordinate": coordinate})
                if not target_legal:
                    need(competitor is not None, "some fixed legal action")
                    inner = domain if competitor in state.inner_actions else EMPTY
                    outer = domain if competitor in state.outer_actions else EMPTY
                    winning, trace = EMPTY, {"kind": "target_illegal"}
                elif competitor is None:
                    inner = domain if target in state.inner_actions else EMPTY
                    outer = domain if target in state.outer_actions else EMPTY
                    winning, trace = domain, {"kind": "only_target_legal"}
                else:
                    if feature == 48:
                        winning, trace = _bias_winning(domain, prefixes[48], threshold, backend, work)
                    else:
                        need(suffix is not None, "complete fixed suffix cache")
                        winning, trace = _product_winning(domain, feature, prefixes[feature],
                            suffix[feature + 1], hidden_units[feature], backend, work)
                    losing = halfline_complement(domain, winning)
                    inner = _allowed_interval(domain, winning, losing, state.inner_actions, target, competitor)
                    outer = _allowed_interval(domain, winning, losing, state.outer_actions, target, competitor)
                need(inner.empty or (not outer.empty and
                     outer.lower <= inner.lower <= inner.upper <= outer.upper),
                     "projected inner remains within projected outer")
                _absorb(cumulative[coordinate]["inner"], state.state, inner)
                _absorb(cumulative[coordinate]["outer"], state.state, outer)
                family_records.append({"coordinate": coordinate,
                    "original_domain": _interval_record(domain),
                    "target_winning_interval": _interval_record(winning),
                    "inner": _interval_record(inner), "outer": _interval_record(outer),
                    "inverse_trace": trace})
                work.hit("family_state_constraints_completed")
                emit_event({"kind": "family_completed", "state": state.state,
                            "coordinate": coordinate})
        need(len(family_records) == len(active), "all original nonempty families retained")
        emit_state({"state": state.state, "mask": state.legal_mask,
                    "inner_actions": state.inner_actions, "outer_actions": state.outer_actions,
                    "parent_score_words": scores, "shared_rows": row_records,
                    "families": family_records})
        work.hit("states_completed")
        emit_event({"kind": "state_completed", "state": state.state})
    results = []
    for family in problem.families:
        if family.geometric is None:
            results.append({"coordinate": family.coordinate,
                "status": "PRIOR_GEOMETRIC_EMPTY_NO_NEW_INVERSION"})
        else:
            results.append({"coordinate": family.coordinate,
                "status": "ALL319_CONDITIONAL_CONSTRAINTS_COMPLETED",
                "inner": _aggregate_record(cumulative[family.coordinate]["inner"]),
                "outer": _aggregate_record(cumulative[family.coordinate]["outer"])})
    return {"status": "CONDITIONAL_MATHEMATICAL_CORE_COMPLETE",
        "parent_sha256": PARENT_SHA256, "geometry_sha256": FAMILIES_SHA256,
        "world_sha256": WORLD_SHA256, "all147_families": results,
        "independent_families_only": True, "simultaneous_edit_claimed": False,
        "new_parameter_or_checkpoint_selected": False,
        "value_or_ndu_optimum_claimed": False,
        "production_admission_supplied_by_this_module": False}
