"""Refold saved forward/reverse attempt records only; no graph or law is evaluated here."""
from collections import Counter

FIELDS = ("attempts", "completed", "dense_attempted", "dense_returned", "dense_validated",
          "macs_attempted", "macs_returned", "generator_macs", "actor_macs",
          "reverse_attempted", "reverse_returned", "reverse_validated",
          "reverse_wall_ns", "reverse_cpu_ns", "nodes_attempted", "nodes_returned")
MACS = {"encoder.0": 4096, "encoder.2": 512, "text_head": 160, "image_head": 1024,
        "text_refiner.0": 2880, "text_refiner.2": 320, "image_refiner.0": 2880, "image_refiner.2": 2048}
REFERENCE = (("generator", "encoder.0", 1), ("generator", "encoder.2", 1),
    ("generator", "text_head", 1), ("generator", "image_head", 1),
    ("generator", "text_refiner.0", 10), ("generator", "text_refiner.2", 10),
    ("generator", "image_refiner.0", 10), ("generator", "image_refiner.2", 10),
    ("generator", "text_refiner.0", 10), ("generator", "text_refiner.2", 10),
    ("generator", "image_refiner.0", 100), ("generator", "image_refiner.2", 100),
    ("actor", "x0", 10), ("actor", "xt", 100), ("actor", "xi", 10))


class SavedWork:
    def __init__(self, need):
        self.need = need
        self.phases = {p: Counter() for p in ("reference", "witness", "endpoint")}

    def fold(self, phase, record, node_count):
        need = self.need
        data = record["path"] if phase == "witness" else record
        dense = data["forward"] if phase == "reference" else data["dense"]
        complete = data.get("complete", data.get("completed"))
        need(complete is True and dense["binding_restore_observed"] is True, "saved_return_and_binding")
        calls, reverse, nodes = dense["calls"], data.get("reverse_calls", []), data.get("nodes", [])
        need(len(nodes) == node_count and all(n["returned"] is True and "compiled" in n for n in nodes),
             "saved_complete_qplus_nodes")
        local = Counter(attempts=1, completed=1, dense_attempted=len(calls),
            dense_returned=len(calls), dense_validated=len(calls),
            nodes_attempted=node_count, nodes_returned=node_count)
        cost = 0
        for index, call in enumerate(calls):
            kind, name = call["kind"], call["name"]
            rows = call["rows"] if phase == "reference" else 1
            need(kind in ("generator", "actor") and type(rows) is int and rows > 0
                 and call["index"] == index and call["operation_returned"] is True
                 and call["returned"] is True and call["cumulative_before"] == cost,
                 "saved_actual_dense_return")
            need(call["macs"] == rows * (288 if kind == "actor" else MACS[name]), "saved_layer_MAC")
            cost += call["macs"]
            need(call["cumulative_after"] == cost, "saved_cumulative_MAC")
            local[kind + "_macs"] += call["macs"]
        local.update(macs_attempted=cost, macs_returned=cost)
        need(dense["attempted_macs"] == dense["returned_macs"] == cost
             and dense["generator_macs"] == local["generator_macs"]
             and dense["actor_macs"] == local["actor_macs"], "saved_forward_ledger")
        if phase == "reference":
            need(tuple((c["kind"], c["name"], c["rows"]) for c in calls) == REFERENCE
                 and cost == 646432 and data["observer_restored"] is True
                 and data["backward_macs"] is None, "saved_reference_sequence")
            need(len(reverse) == 3 and [c["name"] for c in reverse] == ["moment", "quality", "pixel_error"],
                 "saved_reverse_order")
            for index, call in enumerate(reverse):
                need(call["operation_returned"] is True and call["validated"] is True
                     and call["retain_graph"] is (index < 2) and call["create_graph"] is False
                     and call["allow_unused"] is False
                     and all(type(call[k]) is int and call[k] >= 0 for k in ("wall_ns", "cpu_ns")),
                     "saved_actual_reverse_return")
                local["reverse_wall_ns"] += call["wall_ns"]
                local["reverse_cpu_ns"] += call["cpu_ns"]
            local.update(reverse_attempted=3, reverse_returned=3, reverse_validated=3)
        else:
            need(not reverse, "no_unregistered_reverse")
        if phase == "endpoint":
            need(len(calls) == 384 and cost == 646432 and node_count == 141, "saved_endpoint_work")
        self.phases[phase].update(local)

    def report(self):
        phases = {p: {k: values[k] for k in FIELDS} for p, values in self.phases.items()}
        total = {k: sum(v[k] for v in phases.values()) for k in FIELDS}
        return dict(phases=phases, totals=total)

    def compare(self, saved, plan):
        actual = self.report()
        self.need(actual["phases"] == saved["phases"] and actual["totals"] == saved["totals"]
                  and saved["reverse_macs"] is None, "all_saved_actual_work_refolded")
        for phase in self.phases:
            wanted = plan["reference" if phase == "reference" else phase]
            attempts = wanted["graphs"] if phase == "reference" else wanted["paths"] if phase == "witness" else wanted["rows"]
            values = actual["phases"][phase]
            self.need(values["attempts"] == values["completed"] == attempts
                      and values["dense_returned"] == wanted["forward_Dense_calls"]
                      and values["macs_returned"] == wanted["forward_MAC"], "planned_actual_phase:" + phase)
        totals = plan["totals"]
        for field, key in (("attempts", "attempts"), ("dense_returned", "forward_Dense_calls"),
                           ("macs_returned", "forward_MAC"), ("reverse_returned", "reverse_API_calls"),
                           ("nodes_returned", "qplus_nodes")):
            self.need(actual["totals"][field] == totals[key], "planned_actual_total:" + field)
        self.need(saved["pair_rows"] == 1536 and saved["volumes"] == 48, "all_saved_pairs")
        return actual["totals"]
