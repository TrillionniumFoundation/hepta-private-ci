"""Incremental summaries of already schema-validated cost rows; no dispatch."""
from copy import deepcopy


class Aggregate:
    """Owned counters. Only the enclosing stopped/commit gate may mutate them."""
    def __init__(self, schema):
        self.schema = schema
        self.n = self.active = self.cpu_sum = self.cpu_lower = self.cpu_missing = 0
        self.bytes_sum = self.bytes_lower = 0
        self.all_terminal = self.cpu_complete = self.bytes_complete = True
        self.tree_bound = self.all_simultaneous = self.all_output_known = True
        self.rss, self.clocks = {}, {}
        self.cgroup_peak = self.last_output = None
        self.unresolved, self.noncomplete = [], []
        self.training = {1: 0, 2: 0}
        self.counts = {k: {"reserved": 0, "lower": 0, "upper": 0, "exact": 0}
                       for k in schema.INTERVAL_COUNTS}
        self.counts.update({k: 0 for k in schema.SCALAR_COUNTS})

    def add(self, row):
        terminal = row["finished_ns"] is not None
        self.n += 1
        self.active += row["observed_through_ns"] - row["started_ns"]
        self.all_terminal &= terminal
        cpu = row["cpu_ns"]
        self.cpu_complete &= cpu is not None and row["cpu_coverage"] == "COMPLETE_PROCESS_TREE" and terminal
        self.cpu_sum += cpu or 0
        self.cpu_lower += cpu or 0
        self.cpu_missing += int(cpu is None or row["cpu_coverage"] != "COMPLETE_PROCESS_TREE")
        written = row["bytes_written"]
        self.bytes_complete &= written is not None and terminal
        self.bytes_sum += written or 0
        self.bytes_lower += written or 0
        rss, basis = row["rss_bytes"], row["rss_basis"]
        if rss is not None:
            self.rss[basis] = max(self.rss.get(basis, 0), rss)
        self.tree_bound &= (basis in ("SIMULTANEOUS_TREE_PEAK", "TREE_PEAK_UPPER_BOUND")
                            and rss is not None and rss <= self.schema.RSS_LIMIT_BYTES and terminal)
        self.all_simultaneous &= basis == "SIMULTANEOUS_TREE_PEAK"
        peak = row["cgroup_memory_peak_bytes"]
        if peak is not None:
            self.cgroup_peak = peak if self.cgroup_peak is None else max(self.cgroup_peak, peak)
        clock = self.clocks.setdefault(row["clock_id"], {
            "first_start_ns": row["started_ns"], "last_observed_ns": row["observed_through_ns"],
            "terminal_only": True,
        })
        clock["first_start_ns"] = min(clock["first_start_ns"], row["started_ns"])
        clock["last_observed_ns"] = max(clock["last_observed_ns"], row["observed_through_ns"])
        clock["terminal_only"] &= terminal
        if row["status"] in self.schema.UNRESOLVED:
            self.unresolved.append(row["phase_id"])
        if row["status"] != "COMPLETE":
            self.noncomplete.append(row["phase_id"])
        for name in self.schema.INTERVAL_COUNTS:
            source, target = row["counts"][name], self.counts[name]
            for field in ("reserved", "lower", "upper"):
                target[field] += source[field]
            target["exact"] = (None if target["exact"] is None or source["exact"] is None
                               else target["exact"] + source["exact"])
        for name in self.schema.SCALAR_COUNTS:
            self.counts[name] += row["counts"][name]
        if row["stage"] == "train":
            self.training[row["learning_generation"]] += row["counts"]["reader_calls"]["reserved"]
        output = row["retained_unit_output_bytes"]
        self.all_output_known &= output is not None
        if output is not None:
            self.last_output = output

    def summary(self):
        clocks = deepcopy(self.clocks)
        for clock in clocks.values():
            clock["observed_calendar_span_ns"] = clock["last_observed_ns"] - clock["first_start_ns"]
        return {
            "phase_count": self.n,
            "active_ns": self.active if self.all_terminal else None,
            "active_ns_known_lower_bound": self.active,
            "cpu_ns_complete_tree": self.cpu_sum if self.cpu_complete else None,
            "cpu_ns_recorded_lower_bound": self.cpu_lower,
            "cpu_missing_or_partial_phases": self.cpu_missing,
            "rss_max_by_basis": dict(self.rss),
            "cgroup_memory_peak_bytes_max": self.cgroup_peak,
            "bytes_written": self.bytes_sum if self.bytes_complete else None,
            "bytes_written_known_lower_bound": self.bytes_lower,
            "unresolved_phases": list(self.unresolved),
            "noncomplete_phases": list(self.noncomplete),
            "counts": deepcopy(self.counts),
            "calendar_spans_by_clock": clocks,
        }

    def unit_report(self):
        result = self.summary()
        if self.active > self.schema.ACTIVE_LIMIT_NS:
            active = "VIOLATION"
        elif self.n and self.all_terminal:
            active = "WITHIN_RECORDED_ACTIVE_TIME"
        else:
            active = "INCOMPLETE"
        if any(value > self.schema.RSS_LIMIT_BYTES for basis, value in self.rss.items()
               if basis != "TREE_PEAK_UPPER_BOUND"):
            rss = "VIOLATION"
        elif self.n and self.tree_bound:
            rss = "WITHIN_RECORDED_TREE_BOUND"
        else:
            rss = "INCOMPLETE"
        if self.last_output is not None and self.last_output > self.schema.OUTPUT_LIMIT_BYTES:
            output = "VIOLATION"
        elif self.n and self.all_output_known and self.all_terminal:
            output = "WITHIN_RECORDED_RETAINED_BYTES"
        else:
            output = "INCOMPLETE"
        result.update({
            "training_reader_reservation_by_generation": {str(g): n for g, n in self.training.items()},
            "training_reader_budget": {str(g): (
                "VIOLATION" if n > self.schema.READER_TRAIN_LIMIT else "WITHIN_RECORDED_RESERVATIONS")
                for g, n in self.training.items()},
            "retained_unit_output_bytes": self.last_output,
            "budget_status": {"active_time": active, "rss": rss, "retained_output": output},
            "recorded_costs_complete": bool(self.n) and not self.unresolved
                and result["cpu_ns_complete_tree"] is not None and result["bytes_written"] is not None
                and self.all_simultaneous and self.all_output_known
                and all(result["counts"][k]["exact"] is not None for k in self.schema.INTERVAL_COUNTS),
            "scientific_completion_established": False,
        })
        return result


def combine(first, second, schema):
    """Match reference concatenation: unit science rows precede shared science."""
    out = {}
    for key in ("phase_count", "active_ns_known_lower_bound", "cpu_ns_recorded_lower_bound",
                "cpu_missing_or_partial_phases", "bytes_written_known_lower_bound"):
        out[key] = first[key] + second[key]
    for key in ("active_ns", "cpu_ns_complete_tree", "bytes_written"):
        out[key] = None if first[key] is None or second[key] is None else first[key] + second[key]
    out["rss_max_by_basis"] = dict(first["rss_max_by_basis"])
    for key, value in second["rss_max_by_basis"].items():
        out["rss_max_by_basis"][key] = max(out["rss_max_by_basis"].get(key, 0), value)
    peaks = [x["cgroup_memory_peak_bytes_max"] for x in (first, second)
             if x["cgroup_memory_peak_bytes_max"] is not None]
    out["cgroup_memory_peak_bytes_max"] = max(peaks) if peaks else None
    for key in ("unresolved_phases", "noncomplete_phases"):
        out[key] = first[key] + second[key]
    out["counts"] = {}
    for name in schema.INTERVAL_COUNTS:
        a, b = first["counts"][name], second["counts"][name]
        out["counts"][name] = {key: a[key] + b[key] for key in ("reserved", "lower", "upper")}
        out["counts"][name]["exact"] = None if a["exact"] is None or b["exact"] is None else a["exact"] + b["exact"]
    for name in schema.SCALAR_COUNTS:
        out["counts"][name] = first["counts"][name] + second["counts"][name]
    clocks = deepcopy(first["calendar_spans_by_clock"])
    for name, value in second["calendar_spans_by_clock"].items():
        if name not in clocks:
            clocks[name] = dict(value)
        else:
            old = clocks[name]
            old["first_start_ns"] = min(old["first_start_ns"], value["first_start_ns"])
            old["last_observed_ns"] = max(old["last_observed_ns"], value["last_observed_ns"])
            old["terminal_only"] &= value["terminal_only"]
    for value in clocks.values():
        value["observed_calendar_span_ns"] = value["last_observed_ns"] - value["first_start_ns"]
    out["calendar_spans_by_clock"] = clocks
    return out
