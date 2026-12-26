"""Finite graph and bookkeeping for the frozen v2 single-path arithmetic."""
import math
import time
from single_path_support import CAPS, ORDER, Q32, Q52, need

CALL_CAP, NODE_CAP, FRONTIER_CAP = 320, 141, 461
AUX_CAPS = dict(operations=5000, frontier_enqueues=461, frontier_pops=461,
    prefix_steps_reserved=4096, node_observations=1280, node_records=141,
    word_checks_reserved=160000, image_exports=20480, context_exports=28800,
    fixed_at_word_checks_reserved=115200, result_leaves=320,
    mass_multiplications_reserved=1280, mass_shifts_reserved=320,
    integer_ops_reserved=1000000)
NETWORK_CAPS = {name: CALL_CAP * value for name, value in CAPS.items()}
MASS_DENOMINATOR = Q52 ** 4


def new_law_work():
    return dict(schema="hepta.canonical-single-path-law.work.v1", started=False,
        completed=False, policy=None, calls_started=0, calls_returned=0,
        network_reserved={k: 0 for k in CAPS},
        network_attempted={k: 0 for k in CAPS},
        network_returned={k: 0 for k in CAPS}, network_events=0,
        aux_attempted={k: 0 for k in AUX_CAPS},
        aux_returned={k: 0 for k in AUX_CAPS}, active_aux=None,
        active_call=None, calls=[], first_error=None, secondary_errors=[],
        compiler_totals=dict(integer_boundary_count=0, integer_divisions=0,
                             ratio_conversions=0, completed_records=0),
        compiler_max=dict(largest_weight_bits=0, total_weight_bits=0),
        zero_mass_leaves=None, positive_mass_leaves=None,
        reverse_calls=0, full_tree_calls=0, training_updates=0,
        random_draws=0, physical_cost=None, decoder_cost=None,
        source_and_data_admission="caller_obligation",
        prefix_caching=False)


def remember_error(work, error):
    row = dict(type=type(error).__name__, message=str(error)[:1000])
    if work["first_error"] is None:
        work["first_error"] = row
    else:
        need(len(work["secondary_errors"]) < 4, "secondary_error_cap")
        work["secondary_errors"].append(row)


class Aux:
    """Reservation units are upper bounds for named bounded blocks, not CPU ticks."""
    def __init__(self, work, deadline):
        need(type(work) is dict and work == new_law_work(), "fresh_law_work")
        need(type(deadline) in (int, float) and math.isfinite(deadline)
             and time.monotonic() < deadline, "law_deadline")
        self.work, self.deadline = work, deadline
        work["started"] = True

    def run(self, name, charges, function):
        need(time.monotonic() < self.deadline, "law_deadline")
        charges = dict(charges)
        charges["operations"] = charges.get("operations", 0) + 1
        need(all(k in AUX_CAPS and type(n) is int and n >= 0
                 for k, n in charges.items()), "law_charge_layout")
        need(all(self.work["aux_attempted"][k] + n <= AUX_CAPS[k]
                 for k, n in charges.items()), "law_aux_cap")
        self.work["active_aux"] = dict(name=name, charges=charges)
        for k, n in charges.items():
            self.work["aux_attempted"][k] += n
        value = function()
        for k, n in charges.items():
            self.work["aux_returned"][k] += n
        self.work["active_aux"] = None
        need(time.monotonic() < self.deadline, "law_deadline")
        return value


def node_spec(prefix):
    """The key is the complete selected internal outcome prefix, not a coarse state."""
    need(type(prefix) is tuple and len(prefix) <= 3
         and all(type(v) is int for v in prefix), "node_prefix")
    if not prefix:
        return "p0", 10, tuple(range(10)), None
    i = prefix[0]
    need(0 <= i < 10, "initial_token_index")
    if len(prefix) == 1:
        return "a0/" + str(i), 3, (0, 1, 2), "a0"
    action = prefix[1]
    if len(prefix) == 2 and action == 1:
        return "pt/" + str(i), 10, tuple(range(10)), None
    if len(prefix) == 2 and action == 2:
        return "ai/" + str(i), 3, (0, 1), "ai"
    if len(prefix) == 3 and action == 1 and 0 <= prefix[2] < 10:
        return "at/" + str(i) + "/" + str(prefix[2]), 3, (0, 2), "at"
    if len(prefix) == 3 and action == 2 and prefix[2] == 1:
        return "pit/" + str(i), 10, tuple(range(10)), None
    raise ValueError("terminal_or_illegal_node_prefix")


def leaf_specs():
    rows = []
    for i in range(10):
        rows.append(dict(leaf_index=i, route="STOP", token=i,
                         initial_token=i, refined_token=None, choices=(i, 0)))
    for route, base, last in (("T", 10, 0), ("TI", 110, 2)):
        for i in range(10):
            for j in range(10):
                rows.append(dict(leaf_index=base + 10 * i + j, route=route,
                    token=j, initial_token=i, refined_token=j, choices=(i, 1, j, last)))
    for i in range(10):
        rows.append(dict(leaf_index=210 + i, route="I", token=i,
                         initial_token=i, refined_token=None, choices=(i, 2, 0)))
    for i in range(10):
        for j in range(10):
            rows.append(dict(leaf_index=220 + 10 * i + j, route="IT", token=j,
                initial_token=i, refined_token=j, choices=(i, 2, 1, j)))
    need(len(rows) == 320 and all(row["leaf_index"] == i for i, row in enumerate(rows)),
         "fixed_320_leaf_layout")
    return rows


def cell_ticket(counts, selected):
    need(type(selected) is int and 0 <= selected < len(counts)
         and counts[selected] > 0, "positive_requested_cell")
    lo = sum(counts[:selected])
    ticket = lo + (counts[selected] - 1) // 2
    need(0 <= ticket < Q52 and lo <= ticket < lo + counts[selected], "cell_midpoint")
    return ticket


def forced_tickets(target, nodes):
    need(type(target) is tuple and len(target) <= 4, "frontier_prefix_length")
    values = []
    for depth, selected in enumerate(target):
        key = target[:depth]
        need(key in nodes, "frontier_parent_observed")
        values.append(cell_ticket(nodes[key]["counts"], selected))
    return tuple(values + [0] * (4 - len(values)))


def check_words(values, width):
    need(type(values) in (tuple, list) and len(values) == width
         and all(type(v) is str and 0 < len(v) <= 32 for v in values), "bounded_word_vector")
    return tuple(values)


def mass_for(spec, nodes):
    product, prefix = 1, ()
    for selected in spec["choices"]:
        need(prefix in nodes, "positive_prefix_node_missing")
        count = nodes[prefix]["counts"][selected]
        if count == 0:
            return 0
        product *= count
        prefix += (selected,)
    numerator = product << (52 * (4 - len(spec["choices"])))
    need(0 < numerator <= MASS_DENOMINATOR and numerator.bit_length() <= 209,
         "lifted_q52_probability")
    return numerator
