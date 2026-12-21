"""One new raw96 target: complete prescribed calls with direct gzip custody."""
from collections import Counter
import ctypes as C
from datetime import datetime, timezone
import gzip
import io
import json
from pathlib import Path
import resource
import sys
import time
import traceback

from owned_vectors import NativeVector, OwnedVectors
from vector_identity import (PLAN, dump, environment, identity, local_module, members,
    parser, require, space_guard, target_spec, verify)


def main():
    options = parser(__doc__)
    for name in ("build", "build-completion", "output", "run-root"):
        options.add_argument("--" + name, type=Path, required=True)
    for name in ("target", "build-completion-sha256"):
        options.add_argument("--" + name, required=True)
    args = options.parse_args()
    output, run = args.output.resolve(), args.run_root.resolve()
    require(output != run and output.is_relative_to(run) and not output.is_relative_to(args.build.resolve())
            and not run.is_relative_to(args.hepta_source.resolve()), "Separate fresh worker directory in this run")
    output.mkdir(parents=True, exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (PLAN["worker_cpu_seconds"],) * 2)
    resource.setrlimit(resource.RLIMIT_AS, (PLAN["worker_address_space_bytes"],) * 2)
    begin, cpu_start, code, native = time.monotonic(), time.process_time(), 1, None
    record = dict(schema="hepta.raw-f64-actor-native.worker.v1", command=sys.argv, target_id=args.target,
        source_freeze_sha256=args.freeze_sha256, build_completion_sha256=args.build_completion_sha256,
        started_utc=datetime.now(timezone.utc).isoformat(), automatic_retry=False,
        calls_attempted=0, calls_returned=0, calls_verified=0, trace_rows=0,
        training=False, model_inference=False, development_data_read=False, targets_read=False,
        complete_profile_json_decoded=False, raw_f64_parameter_hex_decoded_to_numbers=False)
    dump(output / "START.json", record)
    groups, statuses, ffi_by_status, reference_by_group = (Counter() for _ in range(4))
    buffer_prepare_ns, verified_actor_macs = 0, 0
    try:
        record["runtime"] = environment()
        require(C.sizeof(C.c_void_p) == C.sizeof(C.c_long) == C.sizeof(C.c_uint64) == 8, "Fixed LP64 ABI")
        record["space_before"] = space_guard(run)
        record["identity_before"] = verify(args)
        target = target_spec(args, args.target)
        record["target"] = target
        profile = None
        if target["kind"] == "actor":
            profile = json.loads((args.profiles / target["profile_name"]).read_bytes())
            record["complete_profile_json_decoded"] = True
        native = NativeVector(args, target, record["identity_before"])
        record["build_binding"] = native.binding
        fixtures, reference_module = local_module("vector_cases"), local_module("vector_reference")
        require(fixtures.TOTAL_CALLS == PLAN["native_calls"]
                and {str(k): v for k, v in fixtures.TOTAL_STATUSES.items()} == PLAN["status_counts"],
                "Fixture global inventory differs")
        expected_statuses = {str(k): v for k, v in fixtures.planned_statuses(target["kind"], target["arm"]).items()}
        blind = target["arm"] == "blind"
        expected_groups = dict(anchors=3 if blind else 30, lane_boundaries=864, nonfinite=384,
            midpoints=12, tiny_normals=4, dense_dyadics=8, structure=3 if blind else 6,
            remaining=10, priority=7 if blind else 11, buffers=24 if target["kind"] == "diagnostic" else 26)
        record["expected_status_counts"], record["expected_group_counts"] = expected_statuses, expected_groups
        with (output / "calls.jsonl.gz").open("xb") as raw:
            with gzip.GzipFile(filename="", fileobj=raw, mode="wb", compresslevel=1, mtime=0) as compressed:
                with io.TextIOWrapper(compressed, encoding="utf-8", write_through=True) as stream:
                    def emit(value):
                        stream.write(json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n")
                        stream.flush()
                        raw.flush()
                        record["trace_rows"] += 1
                    for case in fixtures.cases(target["kind"], target["arm"], target["scale"]):
                        if (case["ordinal"] - 1) % PLAN["space_check_every_calls"] == 0:
                            record["last_space_checkpoint"] = dict(ordinal=case["ordinal"], **space_guard(run))
                        started = time.perf_counter_ns()
                        reference = reference_module.reference_case(case, target["arm"], target["scale"], target["kind"], profile)
                        reference_by_group[case["group"]] += time.perf_counter_ns() - started
                        started = time.perf_counter_ns()
                        frame = OwnedVectors(case, target["output_bytes"])
                        buffer_prepare_ns += time.perf_counter_ns() - started
                        emit(dict(phase="attempted", target_id=args.target, ordinal=case["ordinal"],
                                  case=case, reference=reference, owned=frame.description))
                        record["calls_attempted"] += 1
                        observed = frame.call(native.function)
                        record["calls_returned"] += 1
                        emit(dict(phase="returned", target_id=args.target, ordinal=case["ordinal"], observation=observed))
                        frame.verify(observed, reference)
                        record["calls_verified"] += 1
                        groups[case["group"]] += 1
                        statuses[str(observed["returned_u64"])] += 1
                        ffi_by_status[str(observed["returned_u64"])] += observed["ffi_wall_ns"]
                        verified_actor_macs += 288 * int(target["kind"] == "actor" and observed["returned_u64"] == 0)
        expected_calls = sum(expected_groups.values())
        require(record["calls_attempted"] == record["calls_returned"] == record["calls_verified"] == expected_calls
                and record["trace_rows"] == 2 * expected_calls and dict(groups) == expected_groups
                and dict(statuses) == expected_statuses, "Incomplete vector calls/groups/statuses")
        require(verified_actor_macs == 288 * expected_statuses["0"] * int(target["kind"] == "actor"),
                "Verified successful actor MAC inventory")
        record["space_after_calls"] = space_guard(run)
        code = 0
    except BaseException:
        record["failure"] = traceback.format_exc()
        print(record["failure"], file=sys.stderr, flush=True)
    for name, operation in (("identity_after", lambda: verify(args)),
                            ("build_unchanged", lambda: native.verify_unchanged() if native else None)):
        try:
            value = operation()
            if name == "identity_after":
                record[name] = value
                require(value == record["identity_before"], "Worker source identity changed")
            else:
                record[name] = native is not None
                require(native is not None, "Native build validation did not complete")
        except BaseException:
            code = 1
            record[name + "_failure"] = traceback.format_exc()
    record.update(passed=code == 0, exit_code=code, group_counts=dict(groups), status_counts=dict(statuses),
        ffi_wall_ns_by_status=dict(ffi_by_status), reference_wall_ns_by_group=dict(reference_by_group),
        buffer_prepare_wall_ns=buffer_prepare_ns, verified_actor_linear_macs=verified_actor_macs,
        elapsed_seconds=time.monotonic() - begin, process_cpu_seconds=time.process_time() - cpu_start,
        peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        ended_utc=datetime.now(timezone.utc).isoformat())
    dump(output / "RESULT.json", record)
    dump(output / "MANIFEST.json", members(output))
    print(json.dumps(dict(passed=code == 0, exit_code=code, target=args.target,
                         calls_verified=record["calls_verified"])), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
