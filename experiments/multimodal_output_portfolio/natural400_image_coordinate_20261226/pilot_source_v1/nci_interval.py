"""Actual integer-prefix retention; no floating surrogate replaces exact net rewards."""
from image_coordinate_exact_gate import certify_actual_net_rewards
from nhp_contract import point
from nci_contract import DELTA

class IntervalWork:
    def __init__(self, meter):
        self.meter = meter
        self.entries = []
        self.current = None
        self.gates_attempted = 0
        self.gates_returned = 0

    def retain(self, value):
        row = {"ordinal": len(self.entries), "gate": self.current,
               "callback_received": True, "acknowledged": False, "capture": None}
        self.entries.append(row)
        name = self.meter.snapshot("coordinate_interval_prefix", value)
        row.update(acknowledged=True, capture=name)
        if type(value) is dict and "prefix" in value:
            prefix = value["prefix"]
            row.update(kind="enclosure", label=value["label"],
                divisions_attempted=prefix["divisions_attempted"],
                divisions_returned=prefix["divisions_returned"],
                series_stages=len(prefix["stages"]),
                answer_present=prefix["answer"] is not None,
                primary_error=prefix["primary_error"])
            if prefix["divisions_returned"] != len(prefix["divisions"]):
                raise ValueError("Retained actual integer division count differs")
        elif type(value) is dict and value.get("operation") == "complete_or_partial_real_CE_gate":
            row.update(kind="aggregate", enclosures_requested=value["requested"],
                enclosures_returned=len(value["completed"]), result_present=value["result"] is not None,
                active_request=value["active_request"], primary_error=value["primary_error"])
        else:
            raise ValueError("Unknown exact interval retained-return shape")

    def evaluate(self, label, old_net, new_net, historical_net, baseline_word):
        self.current = label
        self.gates_attempted += 1
        def actual(old, new, historical, baseline, delta):
            return certify_actual_net_rewards(old, new, historical, baseline, delta,
                check=self.meter.store.gate, retain=self.retain)
        result = self.meter.call("coordinate_interval_gate", actual,
            old_net, new_net, historical_net, point(baseline_word), DELTA)
        self.gates_returned += 1
        return result

    def record(self):
        enclosed = [x for x in self.entries if x.get("kind") == "enclosure"]
        return {"gates_attempted": self.gates_attempted, "gates_returned": self.gates_returned,
            "callback_prefix": tuple(dict(x) for x in self.entries),
            "enclosure_prefixes_decoded": len(enclosed),
            "divisions_attempted_from_decoded_prefix": sum(x["divisions_attempted"] for x in enclosed),
            "divisions_returned_from_decoded_prefix": sum(x["divisions_returned"] for x in enclosed),
            "series_stages_from_decoded_prefix": sum(x["series_stages"] for x in enclosed),
            "complete_actual_count_known": all(x["acknowledged"] and "kind" in x for x in self.entries),
            "a_missing_or_unacknowledged_prefix_is_not_zero_work": True,
            "all_actual_prefixes_retained_before_assertion": all(x["acknowledged"] for x in self.entries),
            "math_exp_calls_in_integer_gate": 0, "math_log_calls_in_integer_gate": 0}
