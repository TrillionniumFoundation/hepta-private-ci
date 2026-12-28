"""Audit retained costs without dispatching, retrying, or inferring task success."""
from fractions import Fraction
from ledger_schema import (UNITS, ACTIVE_LIMIT_NS, RSS_LIMIT_BYTES,
    OUTPUT_LIMIT_BYTES, READER_TRAIN_LIMIT, MAX_RECORDS, INTERVAL_COUNTS,
    SCALAR_COUNTS, UNRESOLVED, require, validate_phase)

def ratio(value):
    if value is None:
        return None
    value = Fraction(value)
    return {"num": value.numerator, "den": value.denominator}

def nullable_sum(records, key, predicate=lambda r: True):
    if any(r[key] is None or not predicate(r) for r in records):
        return None
    return sum(r[key] for r in records)

def combine_interval(records, name):
    values = [r["counts"][name] for r in records]
    return {
        "reserved": sum(v["reserved"] for v in values),
        "lower": sum(v["lower"] for v in values),
        "upper": sum(v["upper"] for v in values),
        "exact": None if any(v["exact"] is None for v in values)
                 else sum(v["exact"] for v in values),
    }

def summarize(records):
    active_lower = sum(r["observed_through_ns"] - r["started_ns"] for r in records)
    active_exact = (None if any(r["finished_ns"] is None for r in records) else active_lower)
    rss, clocks = {}, {}
    for r in records:
        if r["rss_bytes"] is not None:
            basis = r["rss_basis"]
            rss[basis] = max(rss.get(basis, 0), r["rss_bytes"])
        clock = clocks.setdefault(r["clock_id"], {
            "first_start_ns": r["started_ns"], "last_observed_ns": r["observed_through_ns"],
            "terminal_only": True,
        })
        clock["first_start_ns"] = min(clock["first_start_ns"], r["started_ns"])
        clock["last_observed_ns"] = max(clock["last_observed_ns"], r["observed_through_ns"])
        clock["terminal_only"] &= r["finished_ns"] is not None
    for value in clocks.values():
        value["observed_calendar_span_ns"] = value["last_observed_ns"] - value["first_start_ns"]
    return {
        "phase_count": len(records),
        "active_ns": active_exact, "active_ns_known_lower_bound": active_lower,
        "cpu_ns_complete_tree": nullable_sum(
            records, "cpu_ns", lambda r: r["cpu_coverage"] == "COMPLETE_PROCESS_TREE"
            and r["finished_ns"] is not None),
        "cpu_ns_recorded_lower_bound": sum(r["cpu_ns"] or 0 for r in records),
        "cpu_missing_or_partial_phases": sum(
            r["cpu_ns"] is None or r["cpu_coverage"] != "COMPLETE_PROCESS_TREE" for r in records),
        "rss_max_by_basis": rss,
        "cgroup_memory_peak_bytes_max": max(
            (r["cgroup_memory_peak_bytes"] for r in records
             if r["cgroup_memory_peak_bytes"] is not None), default=None),
        "bytes_written": nullable_sum(records, "bytes_written",
                                      lambda r: r["finished_ns"] is not None),
        "bytes_written_known_lower_bound": sum(r["bytes_written"] or 0 for r in records),
        "unresolved_phases": [r["phase_id"] for r in records if r["status"] in UNRESOLVED],
        "noncomplete_phases": [r["phase_id"] for r in records if r["status"] != "COMPLETE"],
        "counts": {
            **{name: combine_interval(records, name) for name in INTERVAL_COUNTS},
            **{name: sum(r["counts"][name] for r in records) for name in SCALAR_COUNTS},
        },
        "calendar_spans_by_clock": clocks,
    }

def unit_costs(records):
    result = summarize(records)
    reserved = {g: sum(r["counts"]["reader_calls"]["reserved"] for r in records
                      if r["stage"] == "train" and r["learning_generation"] == g)
                for g in (1, 2)}
    output = [r["retained_unit_output_bytes"] for r in records]
    known_output = [n for n in output if n is not None]
    require(all(a <= b for a, b in zip(known_output, known_output[1:])),
            "create-only retained output decreased")
    if result["active_ns_known_lower_bound"] > ACTIVE_LIMIT_NS:
        active_status = "VIOLATION"
    elif records and result["active_ns"] is not None:
        active_status = "WITHIN_RECORDED_ACTIVE_TIME"
    else:
        active_status = "INCOMPLETE"
    if any(n > RSS_LIMIT_BYTES for basis, n in result["rss_max_by_basis"].items()
           if basis != "TREE_PEAK_UPPER_BOUND"):
        rss_status = "VIOLATION"
    elif records and all(r["rss_basis"] in ("SIMULTANEOUS_TREE_PEAK", "TREE_PEAK_UPPER_BOUND")
                         and r["rss_bytes"] is not None and r["rss_bytes"] <= RSS_LIMIT_BYTES
                         and r["finished_ns"] is not None for r in records):
        rss_status = "WITHIN_RECORDED_TREE_BOUND"
    else:
        rss_status = "INCOMPLETE"
    if any(n > OUTPUT_LIMIT_BYTES for n in known_output):
        output_status = "VIOLATION"
    elif records and all(n is not None for n in output) and all(
            r["finished_ns"] is not None for r in records):
        output_status = "WITHIN_RECORDED_RETAINED_BYTES"
    else:
        output_status = "INCOMPLETE"
    result.update({
        "training_reader_reservation_by_generation": {str(g): n for g, n in reserved.items()},
        "training_reader_budget": {str(g): (
            "VIOLATION" if n > READER_TRAIN_LIMIT else "WITHIN_RECORDED_RESERVATIONS")
            for g, n in reserved.items()},
        "retained_unit_output_bytes": known_output[-1] if known_output else None,
        "budget_status": {"active_time": active_status, "rss": rss_status,
                          "retained_output": output_status},
        "recorded_costs_complete": bool(records) and not result["unresolved_phases"] and
            result["cpu_ns_complete_tree"] is not None and result["bytes_written"] is not None and
            all(r["rss_basis"] == "SIMULTANEOUS_TREE_PEAK" for r in records) and
            all(n is not None for n in output) and
            all(result["counts"][k]["exact"] is not None for k in INTERVAL_COUNTS),
        "scientific_completion_established": False,
    })
    return result

def audit(records):
    require(type(records) is list and len(records) <= MAX_RECORDS, "record list bound")
    by_unit = {unit: [] for unit in UNITS}
    groups = {"unit_science": [], "shared_science": [], "engineering": []}
    phase_ids, receipts, unresolved, last_end = set(), set(), set(), {}
    for raw in records:
        r = validate_phase(raw)
        require(r["phase_id"] not in phase_ids, "duplicate phase identity")
        require(r["receipt_sha256"] not in receipts, "same raw receipt double counted")
        phase_ids.add(r["phase_id"])
        receipts.add(r["receipt_sha256"])
        groups[r["category"]].append(r)
        if r["category"] != "unit_science":
            continue
        unit = r["unit"]
        require(unit not in unresolved, "new phase after unresolved unit work")
        clock_key = (unit, r["clock_id"])
        if clock_key in last_end:
            require(r["started_ns"] >= last_end[clock_key], "overlapping/reordered phases")
        if r["finished_ns"] is None:
            unresolved.add(unit)
        else:
            last_end[clock_key] = r["finished_ns"]
        by_unit[unit].append(r)
    units = {u: unit_costs(rs) for u, rs in by_unit.items()}
    shared = summarize(groups["shared_science"])
    scientific_records = groups["unit_science"] + groups["shared_science"]
    scientific = summarize(scientific_records)
    return {
        "schema": "hepta.learn.har.cost-audit.v1",
        "fixed_units": len(UNITS),
        "units_with_records": sum(bool(rs) for rs in by_unit.values()),
        "missing_units": [u for u, rs in by_unit.items() if not rs],
        "units": units, "shared_scientific_cost": shared,
        "shared_allocation_denominator": len(UNITS),
        "shared_allocated_per_unit": {
            "active_ns": ratio(None if shared["active_ns"] is None
                              else Fraction(shared["active_ns"], len(UNITS))),
            "active_ns_known_lower_bound": ratio(Fraction(
                shared["active_ns_known_lower_bound"], len(UNITS))),
            "cpu_ns_complete_tree": ratio(None if shared["cpu_ns_complete_tree"] is None
                                         else Fraction(shared["cpu_ns_complete_tree"], len(UNITS))),
            "bytes_written": ratio(None if shared["bytes_written"] is None
                                   else Fraction(shared["bytes_written"], len(UNITS))),
        },
        "scientific_totals_recorded_once": scientific,
        "engineering_cost_separate": summarize(groups["engineering"]),
        "all_recorded_scientific_costs_complete": bool(records) and
            all(v["recorded_costs_complete"] for v in units.values()) and
            scientific["active_ns"] is not None and scientific["cpu_ns_complete_tree"] is not None and
            scientific["bytes_written"] is not None and
            all(scientific["counts"][k]["exact"] is not None for k in INTERVAL_COUNTS) and
            all(r["rss_basis"] == "SIMULTANEOUS_TREE_PEAK" for r in scientific_records),
        "scientific_completion_established": False,
        "authority": "OFFLINE_STRUCTURAL_AUDIT_OF_CALLER_SUPPLIED_ORIGINAL_RECORDS",
        "limits": {"active_ns_per_unit": ACTIVE_LIMIT_NS, "rss_bytes": RSS_LIMIT_BYTES,
                   "retained_output_bytes": OUTPUT_LIMIT_BYTES,
                   "training_reader_reserved_per_generation": READER_TRAIN_LIMIT},
        "native_or_reader_calls_executed_by_auditor": 0,
    }
