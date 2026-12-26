"""Single-controller V4 cost prefix. No authority to dispatch or to release E."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from bindings import decode, json_bytes, put, require


class _Unit:
    def __init__(self, schema, oracle):
        self.s = schema
        self.r = oracle.unit_costs([])
        self.tree = self.simultaneous = self.known_output = True

    def extend(self, row):
        """Private in-place merge, only while admissions are disabled."""
        s, r = self.s, self.r
        end = row["finished_ns"] is not None
        phase = row["phase_id"]
        r["phase_count"] += 1
        if row["status"] in s.UNRESOLVED:
            r["unresolved_phases"].append(phase)
        if row["status"] != "COMPLETE":
            r["noncomplete_phases"].append(phase)
        elapsed = row["observed_through_ns"] - row["started_ns"]
        r["active_ns_known_lower_bound"] += elapsed
        if r["active_ns"] is not None:
            r["active_ns"] = r["active_ns"] + elapsed if end else None
        partial = row["cpu_ns"] is None or row["cpu_coverage"] != "COMPLETE_PROCESS_TREE"
        r["cpu_missing_or_partial_phases"] += int(partial)
        r["cpu_ns_recorded_lower_bound"] += row["cpu_ns"] or 0
        if r["cpu_ns_complete_tree"] is not None:
            r["cpu_ns_complete_tree"] = None if partial or not end else (
                r["cpu_ns_complete_tree"] + row["cpu_ns"])
        written = row["bytes_written"]
        r["bytes_written_known_lower_bound"] += written or 0
        if r["bytes_written"] is not None:
            r["bytes_written"] = None if written is None or not end else r["bytes_written"]+written
        peak = "cgroup_memory_peak_bytes_max"
        if row["cgroup_memory_peak_bytes"] is not None:
            r[peak] = max(r[peak] or 0, row["cgroup_memory_peak_bytes"])
        memory = r["rss_max_by_basis"]
        n, basis = row["rss_bytes"], row["rss_basis"]
        if n is not None:
            memory[basis] = max(n, memory.get(basis, 0))
        self.simultaneous &= basis == "SIMULTANEOUS_TREE_PEAK"
        self.tree &= (end and basis in ("SIMULTANEOUS_TREE_PEAK", "TREE_PEAK_UPPER_BOUND")
                      and n is not None and n <= s.RSS_LIMIT_BYTES)
        clock = r["calendar_spans_by_clock"].setdefault(row["clock_id"], {
            "first_start_ns": row["started_ns"], "terminal_only": True,
            "last_observed_ns": row["observed_through_ns"]})
        clock["first_start_ns"] = min(clock["first_start_ns"], row["started_ns"])
        clock["last_observed_ns"] = max(clock["last_observed_ns"], row["observed_through_ns"])
        clock["observed_calendar_span_ns"] = clock["last_observed_ns"] - clock["first_start_ns"]
        clock["terminal_only"] &= end
        for name in s.SCALAR_COUNTS:
            r["counts"][name] += row["counts"][name]
        for name in s.INTERVAL_COUNTS:
            total = r["counts"][name]
            for key, value in row["counts"][name].items():
                if total[key] is not None:
                    total[key] = None if value is None else total[key]+value
        if row["stage"] == "train":
            gen = str(row["learning_generation"])
            reserved = r["training_reader_reservation_by_generation"]
            reserved[gen] += row["counts"]["reader_calls"]["reserved"]
            if reserved[gen] > s.READER_TRAIN_LIMIT:
                r["training_reader_budget"][gen] = "VIOLATION"
        output = "retained_unit_output_bytes"
        self.known_output &= row[output] is not None
        if row[output] is not None:
            r[output] = row[output]
        b = r["budget_status"]
        b["active_time"] = ("VIOLATION" if r["active_ns_known_lower_bound"] > s.ACTIVE_LIMIT_NS
                            else "INCOMPLETE" if r["active_ns"] is None
                            else "WITHIN_RECORDED_ACTIVE_TIME")
        violation = any(key != "TREE_PEAK_UPPER_BOUND" and val > s.RSS_LIMIT_BYTES
                        for key, val in memory.items())
        b["rss"] = ("VIOLATION" if violation else
                    "WITHIN_RECORDED_TREE_BOUND" if self.tree else "INCOMPLETE")
        b["retained_output"] = ("VIOLATION" if (r[output] or 0) > s.OUTPUT_LIMIT_BYTES else
                                "WITHIN_RECORDED_RETAINED_BYTES" if self.known_output
                                and r["active_ns"] is not None else "INCOMPLETE")
        r["recorded_costs_complete"] = (
            not r["unresolved_phases"] and r["cpu_ns_complete_tree"] is not None
            and r["bytes_written"] is not None and self.simultaneous and self.known_output
            and all(r["counts"][k]["exact"] is not None for k in s.INTERVAL_COUNTS))


class VerifiedCostPrefix:
    """Not a reusable cache. Single owner, no concurrent mutation, no admission during writes."""

    def __init__(self, references, root, source_root, config_pin, go_pin):
        self._schema = references["ledger_schema"]
        self._oracle = references["cost_ledger"]
        self._bound = self._owner(root, source_root, config_pin, go_pin)
        self._tip = sha256(self._bound).digest()
        self._units = {u: _Unit(self._schema, self._oracle) for u in self._schema.UNITS}
        self._ids, self._receipts, self._ends = {}, set(), {}
        self._rows = []
        self._state = "READY"
        self.full_report()

    @staticmethod
    def _owner(root, source_root, config_pin, go_pin):
        return json_bytes([str(root), str(source_root), config_pin, go_pin])

    def check_owner(self, references, root, source_root, config_pin, go_pin):
        self._ready()
        require(self._owner(root, source_root, config_pin, go_pin) == self._bound
                and references["ledger_schema"] is self._schema
                and references["cost_ledger"] is self._oracle, "different study or source")

    def _ready(self):
        require(self._state == "READY", "unfinished COST, original full review required")

    def __len__(self):
        return len(self._rows)

    def __iter__(self):
        self._ready()
        return map(decode, tuple(self._rows))

    def __contains__(self, record):
        self._ready()
        return (type(record) is dict and
                self._ids.get(record.get("phase_id")) == json_bytes(record))

    def unit_report(self, identity):
        self._ready()
        return deepcopy(self._units[identity].r)

    def full_report(self):
        self._ready()
        result = self._oracle.audit(list(self))
        require(result["units"] == {u: v.r for u, v in self._units.items()},
                "incremental/full audit mismatch")
        return result

    def _validate(self, record):
        s = self._schema
        require(len(self._rows) < s.MAX_RECORDS, "record list bound")
        row = s.validate_phase(record)
        require(row["phase_id"] not in self._ids, "duplicate phase identity")
        require(row["receipt_sha256"] not in self._receipts, "same raw receipt double counted")
        if row["category"] == "unit_science":
            u = row["unit"]
            r = self._units[u].r
            require(not r["unresolved_phases"], "new phase after unresolved unit work")
            require(row["started_ns"] >= self._ends.get((u, row["clock_id"]), 0),
                    "overlapping/reordered phases")
            size = row["retained_unit_output_bytes"]
            require(size is None or size >= (r["retained_unit_output_bytes"] or 0),
                    "create-only retained output decreased")

    def _install(self, raw):
        row = decode(raw)
        if row["category"] == "unit_science":
            self._units[row["unit"]].extend(row)
            if row["finished_ns"] is not None:
                self._ends[row["unit"], row["clock_id"]] = row["finished_ns"]
        self._receipts.add(row["receipt_sha256"])
        self._ids[row["phase_id"]] = raw
        self._rows.append(raw)
        self._tip = sha256(self._tip + raw).digest()

    def _append(self, record, persist):
        self._ready()
        self._state = "PENDING"
        try:
            self._validate(record)
            raw = json_bytes(record)
            version = (len(self._rows), self._tip)
            if persist is not None:
                persist(raw)
            require(version == (len(self._rows), self._tip) and self._state == "PENDING"
                    and raw == json_bytes(record), "stale or changed COST")
            self._install(raw)
        except BaseException:
            self._state = "STOPPED"
            raise
        self._state = "READY"

    def retain(self, path, projection):
        def persist(raw):
            body = json_bytes(projection)
            require(json_bytes(decode(body)["cost_record"]) == raw, "retained cost identity")
            pin = put(Path(path), body, 8 * 1048576)
            require(pin["sha256"] == sha256(body).hexdigest() and pin["bytes"] == len(body)
                    and pin["path"] == str(path), "retained projection differs")

        self._append(projection["cost_record"], persist)
