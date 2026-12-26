"""Six fixed value-snapshot checks; no filesystem/model/process calls."""
import json

NAMES = (
    "empty_snapshot_survives_later_append",
    "persisted_completed_sample_survives_final_append",
    "partial_sample_and_nested_error_are_detached",
    "returned_snapshot_cannot_mutate_meter",
    "two_Owner_receipts_keep_their_original_prefix",
    "all_ninety_six_sample_records_are_detached",
)

def wire(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")

def need(ok, why):
    if not ok:
        raise AssertionError(why)

def row(index, complete=True):
    return dict(root="/fixed/unit-only", started_ns=1000+index,
                completed_ns=2000+index if complete else None,
                complete=complete, bytes=30+index, files=4, directories=2,
                transient_absent=0, first_error=None)

def run_case(index, Meter, work):
    meter = Meter("/fixed/unit-only")
    def take():
        work["report_started"] += 1
        saved = meter.report()
        work["report_calls"] += 1
        return saved
    if index == 0:
        saved = take()
        before = wire(saved)
        meter.samples.append(row(0))
        need(wire(saved) == before and saved["samples"] == [],
             "empty_snapshot_was_live")
        return 1
    if index == 1:
        meter.samples.append(row(0))
        saved = take()
        persisted = wire(saved)
        meter.samples.append(row(1))
        need(wire(saved) == persisted and len(saved["samples"]) == 1,
             "completed_snapshot_appended_after_persistence")
        return 1
    if index == 2:
        current = row(0, False)
        current["first_error"] = dict(type="OSError", message="original")
        meter.samples.append(current)
        saved = take()
        persisted = wire(saved)
        current["complete"] = True
        current["completed_ns"] = 4000
        current["first_error"]["message"] = "later mutation"
        need(wire(saved) == persisted and
             saved["samples"][0]["first_error"]["message"] == "original",
             "partial_or_nested_error_alias")
        return 1
    if index == 3:
        current = row(0, False)
        current["first_error"] = dict(type="OSError", message="original")
        meter.samples.append(current)
        before = wire(meter.samples)
        saved = take()
        saved["samples"][0]["first_error"]["message"] = "caller mutation"
        saved["samples"].append(row(1))
        need(wire(meter.samples) == before,
             "report_consumer_mutated_live_meter")
        return 1
    if index == 4:
        meter.samples.append(row(0))
        teacher = dict(returncode=0, eof=dict(stdout=True, stderr=True),
                       disk_measurement=take())
        teacher_file = wire(teacher)
        test = dict(returncode=0, eof=dict(stdout=True, stderr=True),
                    disk_measurement=take())
        test_file = wire(test)
        meter.samples.append(row(1))
        final = take()
        need(wire(teacher) == teacher_file and wire(test) == test_file and
             len(final["samples"]) == 2 and
             final["samples"][:1] == teacher["disk_measurement"]["samples"] ==
             test["disk_measurement"]["samples"],
             "later_final_sample_changed_prior_Owner_receipt")
        return 3
    if index == 5:
        meter.samples.extend(row(i) for i in range(96))
        meter.samples[-1]["first_error"] = dict(type="OSError", message="last")
        saved = take()
        persisted = wire(saved)
        for sample in meter.samples:
            sample["bytes"] += 1
        meter.samples[-1]["first_error"]["message"] = "later"
        need(wire(saved) == persisted and len(saved["samples"]) == 96,
             "bounded_maximum_report_not_detached")
        return 1
    raise ValueError("fixed_six_cases_only")

def run_cases(Meter, record):
    record.update(schema="hepta.pen-meter-snapshot-cases.v1", passed=False,
                  attempted=[], complete=[], report_started=0, report_calls=0, first_error=None,
                  model_calls=0, Owner_calls=0, filesystem_calls=0)
    for index, name in enumerate(NAMES):
        record["attempted"].append(name)
        try:
            before = record["report_calls"]
            expected = run_case(index, Meter, record)
            need(record["report_calls"] - before == expected, "fixed_report_call_count")
            record["complete"].append(name)
        except BaseException as exc:
            record["first_error"] = dict(case=name, type=type(exc).__name__,
                                         message=str(exc))
            return record
    record["passed"] = (len(record["complete"]) == 6 and
                        record["report_started"] == record["report_calls"] == 8)
    return record
