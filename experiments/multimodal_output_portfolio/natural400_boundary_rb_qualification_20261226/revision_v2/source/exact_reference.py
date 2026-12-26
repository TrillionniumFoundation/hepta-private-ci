"""Independent full-output SSE and exhaustive three-byte edit alignments."""
from fractions import Fraction as F

LENGTHS = (64, 3072, 16000, 12288)


class ExactReference:
    def __init__(self, store):
        self.store = store
        self.counts = {"numeric_baseline_calls": 0, "numeric_baseline_samples": 0,
                       "numeric_candidate_calls": 0, "numeric_candidate_samples": 0,
                       "edit_calls": 0, "complete_alignment_paths": 0}

    def numeric(self, mode, values, target, label, baseline=False):
        self.store.check_time("exact_numeric_entry:" + label)
        phase = "baseline" if baseline else "candidate"
        self.counts["numeric_" + phase + "_calls"] += 1
        self.store.event("exact_reference_request", label, mode=mode, phase=phase,
                         values=values, target=target)
        n = LENGTHS[mode]
        if len(values) != n or len(target) != n:
            raise ValueError("Independent full-output reference extent")
        squared = 0
        for position, (a, b) in enumerate(zip(values, target)):
            if position % 1024 == 0:
                self.store.check_time("exact_numeric_loop:" + label + ":" + str(position))
            squared += (a - b) * (a - b)
            self.counts["numeric_" + phase + "_samples"] += 1
        span = 65535 if mode == 2 else 255
        result = {"sse": squared, "quality": 1 - F(squared, n * span * span),
                  "samples": n, "span": span}
        self.store.event("exact_reference_return", label, result=result)
        self.store.check_time("exact_return_written:" + label)
        return result["quality"]

    def text(self, values, target, label):
        self.store.check_time("exact_text_entry:" + label)
        self.counts["edit_calls"] += 1
        self.store.event("exact_reference_request", label, mode=0, values=values, target=target)
        if len(values) != 3 or len(target) != 3:
            raise ValueError("The independent exhaustive reference is fixed to three bytes")
        costs = []
        def visit(i, j, cost):
            if i == 3 and j == 3:
                costs.append(cost)
                self.counts["complete_alignment_paths"] += 1
                return
            if i < 3:
                visit(i + 1, j, cost + 1)
            if j < 3:
                visit(i, j + 1, cost + 1)
            if i < 3 and j < 3:
                visit(i + 1, j + 1, cost + int(values[i] != target[j]))
        visit(0, 0, 0)
        result = {"all_alignment_costs": tuple(costs),
                  "quality": 1 - F(min(costs), 3), "complete_paths": len(costs)}
        self.store.event("exact_reference_return", label, result=result)
        return result["quality"]


def original_joint(values):
    return sum(values, F()) / 8 + min(values) / 2


def independent_table(request, reference, label):
    mode = request.get("mode", 0)
    qualities, values, target = request["qualities"], request["values"], request["target"]
    index = request["index"]
    rows = []
    for code in request["codes"]:
        replaced = values[:index] + (code,) + values[index + 1:]
        q = (reference.text(replaced, target, label + ":" + str(code)) if mode == 0 else
             reference.numeric(mode, replaced, target, label + ":" + str(code)))
        all_q = qualities[:mode] + (q,) + qualities[mode + 1:]
        rows.append({"code": code, "quality": q, "gross_quality": original_joint(all_q),
                     "quality_delta": q - qualities[mode]})
    return tuple(rows)
