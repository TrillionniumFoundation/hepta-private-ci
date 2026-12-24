"""Reservation and observations for one fixed 1536-graph diagnostic, with partial states."""
from e96_arithmetic import need

SEEDS, ROWS, MACS = (7103, 8207, 9301), 512, 646432
NAMES = ("moment", "quality", "pixel_error")


class Work:
    def __init__(self):
        self.reserved, self.observed = [], set()
        self.counts = dict(graphs_returned=0, rows_qualified=0, dense_calls_attempted=0,
            dense_calls_returned=0, dense_calls_validated=0, forward_MAC_attempted=0,
            forward_MAC_returned=0, reverse_API_attempted=0, reverse_API_returned=0,
            reverse_API_validated=0, reverse_wall_ns=0, reverse_cpu_ns=0)

    def reserve(self, seed, index):
        position = len(self.reserved)
        need(position < 1536 and seed == SEEDS[position//ROWS] and type(index) is int
             and index == position % ROWS, "fixed_graph_order_and_cap")
        self.reserved.append((seed,index))
        return dict(seed=seed, input_index=index, ordinal=position, graph_cap=1,
            forward_MAC_upper=MACS, reverse_API_upper=3, old_coordinates=64, new_coordinates=32)

    def observe(self, seed, index, row):
        key = (seed,index)
        need(key in self.reserved and key not in self.observed, "one_graph_observation")
        self.observed.add(key)
        forward = row.get("forward", {})
        calls, reverse = forward.get("calls", []), row.get("reverse_calls", [])
        need(len(calls) <= 15 and len(reverse) <= 3, "bounded_actual_call_lists")
        for i, call in enumerate(reverse):
            need(call["name"] == NAMES[i], "fixed_reverse_order")
        attempted, returned = forward.get("attempted_macs", 0), forward.get("returned_macs", 0)
        need(type(attempted) is int and type(returned) is int and 0 <= returned <= attempted <= MACS,
             "bounded_actual_MAC")
        c = self.counts
        c["graphs_returned"] += int(row.get("completed") is True)
        c["rows_qualified"] += int(row.get("complete") is True)
        c["dense_calls_attempted"] += len(calls)
        c["dense_calls_returned"] += sum(x.get("operation_returned") is True for x in calls)
        c["dense_calls_validated"] += sum(x.get("returned") is True for x in calls)
        c["forward_MAC_attempted"] += attempted
        c["forward_MAC_returned"] += returned
        c["reverse_API_attempted"] += len(reverse)
        c["reverse_API_returned"] += sum(x.get("operation_returned") is True for x in reverse)
        c["reverse_API_validated"] += sum(x.get("validated") is True for x in reverse)
        c["reverse_wall_ns"] += sum(x.get("wall_ns",0) for x in reverse)
        c["reverse_cpu_ns"] += sum(x.get("cpu_ns",0) for x in reverse)

    def finish(self):
        c = self.counts
        need(len(self.reserved) == len(self.observed) == c["graphs_returned"] == c["rows_qualified"] == 1536,
             "all_fixed_reference_graphs")
        need(c["dense_calls_attempted"] == c["dense_calls_returned"] == c["dense_calls_validated"] == 23040
             and c["forward_MAC_attempted"] == c["forward_MAC_returned"] == 992919552
             and c["reverse_API_attempted"] == c["reverse_API_returned"] == c["reverse_API_validated"] == 4608,
             "all_fixed_observed_work")

    def report(self):
        return dict(graphs_reserved=len(self.reserved), graphs_observed=len(self.observed),
            reserved_forward_MAC_upper=len(self.reserved)*MACS, counts=dict(self.counts),
            graph_cap=1536, reverse_API_cap=4608, registered_forward_MAC_cap=992919552,
            backward_MAC=None, old_upstream_reverse_API_calls=4608,
            new_optimizer_steps=0, new_LP_calls=0, formed_candidates=0, new_endpoint_trials=0,
            scope="New dense forward MAC and actual reverse calls; Python/NumPy/IO work is separate.")
