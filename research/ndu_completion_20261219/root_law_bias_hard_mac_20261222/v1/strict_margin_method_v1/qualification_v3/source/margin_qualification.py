"""Finite source-only boundaries. Import does not run them; root must authorize qualify."""
from copy import deepcopy
from fractions import Fraction as F
from margin_certificate import record, verify_saved, need
from margin_simplex import solve
from strict_slots import form as form_slot, verify as verify_slot


class PlannedInterrupt(Exception):
    pass


def vector(*entries):
    result = [F(0)] * 64
    for index, value in entries:
        result[index] = F(value)
    return tuple(result)


def scaled(row, scale):
    return tuple(F(scale) * value for value in row)


def fixtures():
    z, x, y = vector(), vector((0, 1)), vector((1, 1))
    balanced = (x, vector((0, -1), (1, 1)), y, y)
    return (
        ("same_positive", (x, x, x, x), F(1)),
        ("four_coordinates", tuple(vector((i, 1)) for i in range(4)), F(1)),
        ("balanced_third", balanced, F(1, 3)),
        ("positive_scaling", tuple(scaled(v, s) for v, s in zip(balanced, (2, 3, 5, 7))), F(1, 3)),
        ("opposite_pair", (x, scaled(x, -1), y, y), F(0)),
        ("triangle_zero", (x, y, vector((0, -1), (1, -1)), x), F(0)),
        ("single_zero", (z, x, y, x), None),
        ("all_zero", (z, z, z, z), None),
    )


def arguments(rows):
    return rows[:3] + (tuple(-x for x in rows[3]),)


def qualify(checkpoint, reserve, emit):
    """External callbacks must durably account the whole bounded qualification task."""
    need(__debug__, "qualification_requires_assertions")
    need(callable(checkpoint) and callable(reserve) and callable(emit), "qualification_callbacks")
    completed, saved, verifier_observations = [], {}, []
    def checked_verify(original, proof, label):
        observation = {}
        try:
            return verify_saved(*arguments(original), proof, observation)
        finally:
            item = dict(case=label, observation=observation)
            emit(dict(event="qualification_verifier", record=item))
            verifier_observations.append(item)
    def note(name, outcome, **extra):
        record_out = {"name": name, "outcome": outcome, **extra}
        emit({"event": "qualification_case", "record": record_out})
        completed.append(record_out)

    for name, original, expected in fixtures():
        checkpoint()
        state, events, reservations = {}, [], []
        def reserved(item):
            reserve({"case": name, **item})
            reservations.append(dict(item))
        def event(item):
            emit({"event": "qualification_pivot", "case": name, "record": item})
            events.append(item)
        result = solve(*arguments(original), checkpoint, reserved, event, state)
        assert result["complete"] is True and state["complete"] is True
        status = checked_verify(original, result["certificate"], name)
        assert status == result["status"]
        if expected is None:
            assert result["maxmin_LP_solved"] is False
            assert result["certificate"]["kind"] == "zero_reference_row"
        else:
            assert result["maxmin_LP_solved"] is True
            assert result["certificate"]["kappa"] == record(expected)
            assert status == ("positive_reference_margin" if expected > 0
                              else "no_common_strict_reference_direction")
        assert len(events) == result["pivots"]
        assert result["arithmetic"]["registered_scalar_attempted"] <= sum(
            x["registered_scalar_upper"] for x in reservations)
        saved[name] = (original, result)
        note(name, "accepted_expected_certificate", result=result,
             reservations=reservations, full_pivot_events_emitted=len(events))

    original, base = saved["balanced_third"]
    proof = base["certificate"]
    corruptions = []
    def changed(name, key, value):
        bad = deepcopy(proof)
        bad[key] = value
        corruptions.append((name, original, bad))
    changed("negative_weight", "dual_weights", [record(F(-1)), record(F(2)), record(F(0)), record(F(0))])
    changed("zero_weight_sum", "dual_weights", [record(F(0))] * 4)
    changed("wrong_kappa", "kappa", record(F(1)))
    outside = deepcopy(proof["primal_u"]); outside[0] = record(F(2))
    changed("outside_box", "primal_u", outside)
    changed("failed_margin", "primal_u", [record(F(0))] * 64)
    changed("unknown_field", "unexpected", True)
    bad = deepcopy(proof); del bad["status"]
    corruptions.append(("missing_status", original, bad))
    noncanonical = deepcopy(proof["primal_u"])
    noncanonical[0] = {"numerator_hex": "0x2", "denominator_hex": "0x6"}
    changed("noncanonical_fraction", "primal_u", noncanonical)
    changed("boolean_integer_alias", "primal_dual_equal", 1)
    changed("wrong_dual_bound", "dual_bound", record(F(2)))
    changed("unknown_kind", "kind", "unregistered")
    too_long = deepcopy(proof["primal_u"])
    too_long[0] = {"numerator_hex": "0x" + "f" * 4101, "denominator_hex": "0x1"}
    changed("bounded_hex_admission", "primal_u", too_long)
    zero_rows, zero_result = saved["single_zero"]
    for name, key, value in (("wrong_zero_index", "indices", [1]),
                             ("zero_index_bool_alias", "indices", [False]),
                             ("false_integer_alias", "maxmin_LP_solved", 0)):
        bad = deepcopy(zero_result["certificate"])
        bad[key] = value
        corruptions.append((name, zero_rows, bad))
    for name, original, bad in corruptions:
        checkpoint()
        try:
            checked_verify(original, bad, name)
        except (ValueError, TypeError, KeyError, ZeroDivisionError) as error:
            note(name, "rejected_expected_bad_certificate",
                 failure={"type": type(error).__name__, "message": str(error)})
        else:
            raise AssertionError("invalid_certificate_accepted:" + name)

    original, base = saved["balanced_third"]
    for name, replacement in (("float_input", (1.0,) + original[0][1:]),
                               ("wrong_dimension", original[0][:-1])):
        checkpoint()
        bad_rows = (replacement,) + original[1:]
        try:
            checked_verify(bad_rows, base["certificate"], name)
        except (ValueError, TypeError) as error:
            note(name, "rejected_expected_bad_input",
                 failure={"type": type(error).__name__, "message": str(error)})
        else:
            raise AssertionError("invalid_input_accepted:" + name)

    for target in ("checkpoint", "reserve", "emit"):
        state, count = {}, {"checkpoint": 0, "reserve": 0, "emit": 0}
        name = "interrupt_" + target
        def stop_at(which, item=None):
            count[which] += 1
            trigger = 3 if which == "checkpoint" else 1
            if which == target and count[which] == trigger:
                raise PlannedInterrupt(which)
            if which == "checkpoint":
                checkpoint()
            elif which == "reserve":
                reserve({"case": name, **item})
            else:
                emit({"event": "qualification_pivot", "case": name, "record": item})
        check = lambda: stop_at("checkpoint")
        reserved = lambda x: stop_at("reserve", x)
        event = lambda x: stop_at("emit", x)
        try:
            solve(*arguments(original), check, reserved, event, state)
        except PlannedInterrupt:
            assert state["complete"] is False and state["status"] == "unresolved_incomplete"
            assert "certificate" not in state
            stopped = deepcopy(state)
            try:
                solve(*arguments(original), check, reserved, event, state)
            except ValueError as error:
                assert str(error) == "fresh_observed_solver_callbacks" and state == stopped
            else:
                raise AssertionError("old_state_resumed")
            note(name, "unresolved_and_no_resume", state=state, callback_counts=count)
        else:
            raise AssertionError("planned_interrupt_not_observed")

    name = "oversized_derived_norm_producer_and_verifier"
    denominator = 1 << 16383
    enormous = vector((0, F(1, denominator-1)), (1, F(1, denominator)))
    oversized_rows = (enormous,) * 4
    state = {}
    try:
        solve(*arguments(oversized_rows), checkpoint,
              lambda x: reserve(dict(case=name, **x)),
              lambda x: emit(dict(event="qualification_pivot", case=name, record=x)), state)
    except ValueError as error:
        assert str(error) == "fraction_bit_cap"
        assert state["complete"] is False and state["status"] == "unresolved_incomplete"
        assert state["arithmetic"]["maximum_fraction_bits"] == 32766
        assert "certificate" not in state
    else:
        raise AssertionError("derived_fraction_producer_cap_not_enforced")
    try:
        checked_verify(oversized_rows, saved["balanced_third"][1]["certificate"], name)
    except ValueError as error:
        assert str(error) == "fraction_bit_cap"
        independent = verifier_observations[-1]["observation"]
        assert independent["complete"] is False and independent["status"] == "unresolved_incomplete"
        assert independent["fraction_checks"]["maximum_fraction_bits"] == 32766
    else:
        raise AssertionError("derived_fraction_verifier_cap_not_enforced")
    note(name, "both_roles_reject_derived_fraction", producer_state=state,
         independent_observation=independent, input_denominator_bits_at_most=16384,
         exact_reduced_sum_denominator_bits=32766)


    original,base=saved["same_positive"]
    examples=(("slot_exact_k0","0x0.0p+0",True,[]),
              ("slot_even_halfway_lost","0x1.0000000000000p+49",False,[]),
              ("slot_odd_halfway_one_inward","0x1.0000000000001p+49",False,[0]),
              ("slot_huge_baseline_lost","0x1.0000000000000p+53",False,[]))
    saved_slot=None
    for name,first,eligible,inward in examples:
        checkpoint()
        bias=["0x0.0p+0"]*64;bias[0]=first
        producer,independent={},{}
        slot=form_slot(bias,base["certificate"],arguments(original),0,producer)
        verified=verify_slot(bias,base["certificate"],arguments(original),0,slot,independent)
        assert verified is eligible and slot["qualified"] is eligible
        assert slot["inward_adjustments"]==inward
        note(name,"exact_word_boundary_verified",slot=slot,producer=producer,independent=independent)
        if name=="slot_exact_k0":saved_slot=deepcopy(slot)
    name="slot_saved_boolean_alias_rejected"
    bad=deepcopy(saved_slot);bad["qualified"]=1;independent={}
    try:
        verify_slot(saved_slot["original_bias_hex"],base["certificate"],arguments(original),0,bad,independent)
    except ValueError as error:
        assert str(error)=="complete_exact_saved_slot" and independent["complete"] is False
        note(name,"rejected_saved_slot_type_alias",independent=independent)
    else:
        raise AssertionError("saved_slot_bool_alias_accepted")

    assert len(completed) == 34
    return {"schema": "hepta.strict-reference-margin.boundaries.v3",
            "complete": True, "all_expected_outcomes": True, "cases": completed,
            "independent_verifier_observations": verifier_observations,
            "synthetic_solver_entry_calls": 15, "fresh_solver_calls_attempted": 12,
            "synthetic_solver_calls_returned": 8, "rejected_state_reuse_entries": 3,
            "synthetic_complete_maxmin_LPs": 6, "synthetic_zero_row_results": 2,
            "synthetic_word_slots_formed": 4, "synthetic_word_verifications": 5,
            "new_model_calls": 0, "new_real_seed_LP_solves": 0,
            "scope": "Synthetic mathematical and owner-failure boundaries only; no endpoint qualification."}
