"""Explicit fixed-at profiles; reuse the old Ledger and the old fourth ticket.

Only the pure integer functions of at_q52_control are reused. Its historical
decision_record (which requires an at forward) is never reused or forged.
Predicate charges below are reserved source comparison slots, not wall time.
"""
from at_q52_control import Q52, counts_for_refined_token, select_existing_at_ticket
from positive_midpoint import compile_positive_midpoint
from single_path_support import Q32, need

MODES = ("keep_at", "omit_at")
PROFILES = {mode: "hepta.mean600.at-token-halves.q52-" + mode + ".v1" for mode in MODES}
ADMISSION_SLOTS = 8
DECISION_SLOTS = 12
REMOVED = dict(linear_mac=288, linear_bias_add=3, softmax=3, sub=97, div=96,
               sort=10, gather=1, copy=107, predicates=3, float_export=99,
               scalar_flags=2, q52_calls=1, q52_ratio_reserved=3, q52_div_reserved=3)


def begin(mode, root_counts, ti_continuation, ledger, *, at_native=None):
    work = ledger.work
    record = dict(requested_mode=mode if type(mode) is str else None, profile=None,
        admitted=False, reached=False, completed=False, node=None,
        comparison_slot_units="reserved Python source comparisons, not instructions",
        admission_slots=ADMISSION_SLOTS, decision_slots=0,
        selector_physical_cost=None, external_ticket_cost=None,
        original_costs_buffer_unchanged=True, old_q52_receipt_reused=False)
    work["at_control"] = record
    def validate():
        need(type(mode) is str and mode in MODES, "fixed_at_mode")
        need(type(root_counts) is tuple and root_counts == (0, Q32, 0),
             "fixed_at_mean_root")
        need(ti_continuation is None, "fixed_at_no_refiner_switch")
        need(work["internal_tickets_consumed"] == 0 and not work["nodes"],
             "fixed_at_before_first_node")
        record["profile"], record["admitted"] = PROFILES[mode], True
        return record
    admitted = ledger.call("fixed_at/profile", {"predicates": ADMISSION_SLOTS}, validate)
    if at_native is not None:
        from at_hia_native import AtHiaBinding
        need(type(at_native) is AtHiaBinding, "typed_hia_at_binding")
        at_native.bind(admitted, ledger.deadline)
    return admitted


def choose(mode, initial_token, refined_token, probabilities, tickets, ledger, *, at_native=None):
    work, record = ledger.work, ledger.work["at_control"]
    need(record["admitted"] and not record["reached"] and mode in MODES,
         "fixed_at_once_after_admission")
    need(type(initial_token) is int and 0 <= initial_token < 10
         and work["internal_tickets_consumed"] == 3 and len(work["nodes"]) == 3,
         "fixed_at_original_fourth_ticket")
    name = "at/" + str(initial_token) + "/" + str(refined_token)
    node = dict(name=name, provenance=PROFILES[mode], probability_hex=None,
        counts=None, compiler_work=None, network_observation=None, ticket=None,
        selected=None, completed=False)
    record["reached"], record["node"] = True, node
    work["nodes"].append(node)
    if mode == "keep_at":
        need(probabilities is not None and probabilities.numel() == 3
             and probabilities.shape[-1] == 3, "fixed_at_original_network_shape")
        values = ledger.call(name + "/export", {"float_export": 3},
            lambda: tuple(float(v) for v in probabilities.reshape(-1).tolist()))
        compiled = ledger.call(name + "/q52",
            dict(q52_calls=1, q52_ratio_reserved=3, q52_div_reserved=3),
            lambda: compile_positive_midpoint(values, Q52))
        need(compiled["work"]["largest_weight_bits"] <= 1075
             and compiled["work"]["total_weight_bits"] <= 1079,
             "q52_binary64_bit_envelope")
        node["network_observation"] = dict(probability_hex=tuple(v.hex() for v in values),
            counts=compiled["counts"], compiler_work=compiled["work"],
            used_for_fixed_decision=False, original_table_unmodified=True)
    else:
        need(probabilities is None, "fixed_at_no_hidden_network_result")
    record["decision_slots"] = DECISION_SLOTS
    def decide():
        counts = counts_for_refined_token(refined_token)
        need(type(tickets) is tuple and len(tickets) == 4, "fixed_at_four_tickets")
        ticket = tickets[3]
        node["counts"], node["ticket"] = counts, ticket
        work["internal_tickets_consumed"] += 1
        selected = (select_existing_at_ticket(refined_token, ticket) if at_native is None else
                    at_native.select(refined_token, ticket, initial_token=initial_token, work=work))
        need(counts[1] == 0 and sum(counts) == Q52 and counts[selected] > 0,
             "fixed_at_positive_normalized_cell")
        node["selected"], node["completed"] = selected, True
        return selected
    return ledger.call(name + "/fixed_control",
        {"predicates": DECISION_SLOTS, "copy": 3}, decide)


def route_mac(mode, route, original):
    need(mode in MODES and route in original, "fixed_at_cost_profile")
    return original[route] - (288 if mode == "omit_at" and route in ("T", "TI") else 0)


def finish(work, mode, route):
    record = work["at_control"]
    need(record["profile"] == PROFILES[mode] and record["admitted"]
         and record["reached"] == (route in ("T", "TI"))
         and (not record["reached"] or record["node"]["completed"]),
         "fixed_at_complete_record")
    record["completed"] = True
