"""Independent refold of the one fixed history+external-hit IO sequence."""
from baseline_saved import CAPS
from closed_history import OLD


def check(boot, cache, trials, prefix, suffix, audit):
    need = boot.need
    def signature(event):
        return (event["path"], event["observed"], event["expected"])
    events = [signature(e) for e in prefix]
    traces = []
    npz = [(s, start) for s in (7103, 8207, 9301) for start in range(0, 512, 32)]
    for trial in trials:
        seed, k = trial["seed"], trial["k"]
        origin = audit.origins[seed]
        for start in range(0, 512, 32):
            npz.append((seed, start))
            base = str(seed)+"/k0/"
            for family, ending in (("ARRAYS_", ".npz"), ("TRACE_", ".jsonl.gz")):
                name = base+family+str(start).zfill(3)+ending
                expected = origin["files"][name]
                events.append((str(OLD/"science"/name), expected, expected))
            trace = base+"TRACE_"+str(start).zfill(3)+".jsonl.gz"
            extent = origin["raw_trace_bytes"][trace]
            traces.append(dict(seed=seed, k=k, start=start, trace_name=trace, opened=True,
                line_read_calls=32, eof_read_calls=1, lines=32, bytes_read=extent, data_bytes=extent,
                sentinel_bytes=0, eof_checked=True, close_attempted=True, closed=True, complete=True))
    events.extend(signature(e) for e in suffix)
    io = cache["IO"]
    need(io["registered_caps"] == CAPS and len(io["events"]) == len(events) <= 894
         and cache["trace_reads"] == traces and cache["historical_origin_admission"] == audit.report(),
         "entire_external_source_and_current_hit_sequence")
    for row, (path, observed, expected) in zip(io["events"], events, strict=True):
        need(set(row) == {"path", "expected", "observed", "complete", "bytes_read", "reserved_bytes",
                         "wall_ns", "cpu_ns"} and row["path"] == path and row["expected"] == expected
             and row["observed"] == observed and row["bytes_read"] == observed["bytes"]
             and row["reserved_bytes"] == observed["bytes"]+1 and row["complete"] is True
             and all(type(row[n]) is int and row[n] >= 0 for n in ("wall_ns", "cpu_ns")),
             "each_whole_external_read_actual_identity_and_cost")
    total = sum(p["bytes"] for _, p, _ in events)
    decoded = sum(v["npy"]["bytes"] for key in npz for v in audit.members[key].values())
    maximum = max(v["npy"]["bytes"] for key in npz for v in audit.members[key].values())
    wanted = dict(input_file_read_attempts=len(events), input_file_read_returned=len(events),
        input_bytes_read=total, NPZ_open_attempts=len(npz), NPZ_open_returned=len(npz),
        NPY_member_read_attempts=28*len(npz), NPY_member_read_returned=28*len(npz),
        NPY_uncompressed_bytes_read=decoded)
    need(io["registered_work"] == wanted and all(wanted[k] <= CAPS[k] for k in CAPS)
         and io["read_wall_ns"] == sum(e["wall_ns"] for e in io["events"])
         and io["read_cpu_ns"] == sum(e["cpu_ns"] for e in io["events"])
         and io["first_rejection"] is None and io["cleanup_failures"] == []
         and io["physical_model_calls"] == io["exp_log_calls"] == 0,
         "complete_new_read_decode_work_without_historical_forward")
    for field, count, returned, largest in (
        ("input_bytes_read", len(events), total, max(p["bytes"] for _, p, _ in events)),
        ("NPY_uncompressed_bytes_read", 28*len(npz), decoded, maximum)):
        need(io["byte_reservations"][field] == dict(attempted=count, admitted=count, completed=count,
             failed=0, refused=0, reserved_bytes=returned+count, returned_bytes=returned,
             released_unused_bytes=count, outstanding_bytes=0, maximum_outstanding_bytes=largest+1),
             "all_external_IO_reservations_refolded:"+field)
    need(set(io["byte_reservations"]) == {"input_bytes_read", "NPY_uncompressed_bytes_read"},
         "no_unknown_byte_counter")
    return wanted
