"""One local fresh producer OR a separate saved-only process, never both."""
import argparse
import os
from pathlib import Path
import resource
import sys
import time
import traceback
import ff_role_io as I

INPUT_NAMES = {"OUTPUT_MANIFEST.json", "RESULT.json", "PROCESS.json", "RECEIPT.json",
               "ADMITTED_EVIDENCE.json", "CANDIDATE_ENCLOSURES.json", "SELECTION_RECORD.json",
               "FORWARD_HANDOFF.json", "ROOT_COMPLETE_ACTUAL.json", "FIXED_INPUTS.json"}
ROLE_META = {"REQUEST.json", "BINDING.original.json", "SOURCE_BEFORE.json", "SOURCE_AFTER.json",
             "INPUTS_BEFORE.json", "INPUTS_AFTER.json", "PARENT_JOIN.json", "SPEC.json",
             "RESULT.json", "PROCESS.json"}
MATH_NAMES = {"PARAMETER_STATE_BEFORE.json", "PARAMETER_STATE_PENDING.json", "FRESH_CALLS.json",
              "FRESH_SUMMARY.json", "FRESH_MATH_INDEX.json"} | {
              r + "." + k + ".json" for r in ("BASELINE", "SELECTED")
              for k in ("GRAPH", "OWN", "MOMENT", "REVERSE", "DECOMPOSITION")}


def producer_originals(binding):
    b = binding["producer"]
    I.need(type(b) is dict and set(b) == {"path", "index", "receipt", "process", "result",
                                        "lifecycle", "stdout", "stderr"}, "Exact producer binding")
    root = I.canonical(b["path"])
    I.need(root == I.canonical(binding["out"]).parent / "producer", "One original producer namespace")
    rows = I.inventory(root)
    raw_index, _ = I.read(root / "INDEX.json", 256 << 10)
    raw_receipt, _ = I.read(root / "RECEIPT.json", 256 << 10)
    index, receipt = I.parse(raw_index), I.parse(raw_receipt)
    I.need(I.same(I.pin(raw_index), b["index"]) and I.same(I.pin(raw_receipt), b["receipt"]),
           "Mechanically pinned producer close")
    I.need(type(index) is dict and set(index) == {"schema", "files", "reserved_before_index"}
           and index["schema"] == "ndu.q4.fresh-role-index.v1"
           and set(index["files"]) | {"INDEX.json", "RECEIPT.json"} == set(rows), "Complete producer files")
    for name, file_pin in index["files"].items():
        I.need(I.same(rows[name]["pin"], file_pin), "Every producer original body")
    for key, name in (("process", "PROCESS.json"), ("result", "RESULT.json")):
        I.need(I.same(rows[name]["pin"], b[key]), "Actual producer close join")
    expected = {"schema": "ndu.q4.fresh-role-receipt.v1", "task": I.TASK,
                "role": "producer", "passed": True,
                "carrier_manifest_sha256": binding["carrier_manifest_sha256"],
                "math_manifest_sha256": I.MATH_MF, "index": b["index"],
                "process": b["process"], "result": b["result"],
                "external_exit_and_full_logs_required": True}
    I.need(I.same(receipt, expected), "Full producer receipt")
    process = I.parse(I.read(root / "PROCESS.json", 256 << 10)[0])
    I.need(process["status"] == "COMPLETE" and process["preservation_errors"] == []
           and process["role"] == "producer" and process["math_manifest_sha256"] == I.MATH_MF,
           "Complete producer process, no prefix promotion")
    life_raw, _ = I.read(root.parent / "meta/producer.LIFECYCLE.json", 256 << 10)
    stdout, _ = I.read(root.parent / "logs/producer.stdout", 512 << 10)
    stderr, _ = I.read(root.parent / "logs/producer.stderr", 512 << 10)
    I.need(I.same(I.pin(life_raw), b["lifecycle"]) and I.same(I.pin(stdout), b["stdout"])
           and I.same(I.pin(stderr), b["stderr"]), "Full actual lifecycle and streams")
    life = I.parse(life_raw)
    I.need(life["complete"] is True and I.same(life["returncode"], 0)
           and life["term_sent"] is False and life["kill_sent"] is False and life["error"] is None,
           "Successful original producer child")
    for name, raw in (("stdout", stdout), ("stderr", stderr)):
        I.need(I.same(life["streams"][name], {"seen": len(raw), "stored": len(raw),
               "eof": True, "pin": I.pin(raw)}), "Complete original stream EOF")
    I.need(stderr == b"" and I.same(I.parse(stdout), receipt), "Full stdout is the producer receipt")
    logical = I.parse(I.read(root / "LOGICAL_INDEX.json", 256 << 10)[0])
    I.need(set(logical["files"]) == MATH_NAMES, "All fifteen mathematical originals")
    names = ROLE_META | {"LOGICAL_INDEX.json", "INDEX.json", "RECEIPT.json"}
    for record in logical["files"].values():
        for part in record["parts"]:
            names.add(part["file"])
    I.need(set(rows) == names, "Complete producer namespace")
    return root, rows, logical


def main():
    clock, writer, binding, before, inputs_before = None, None, None, None, None
    passed, errors, result = False, [], None
    try:
        clock = I.Clock.__new__(I.Clock); I.Clock.__init__(clock)
        p = argparse.ArgumentParser()
        p.add_argument("--role", choices=("producer", "reader"), required=True)
        p.add_argument("--binding", required=True); p.add_argument("--binding-sha", required=True)
        args = p.parse_args()
        binding_path = I.canonical(args.binding)
        raw_binding, binding_token = I.read(binding_path, 65536)
        I.need(I.pin(raw_binding)["sha256"] == args.binding_sha, "Mechanical binding original")
        binding = I.parse(raw_binding)
        I.need(type(binding) is dict and set(binding) == {"schema", "task", "role", "carrier_manifest_sha256",
            "math_manifest_sha256", "math_root", "inputs_root", "out", "root_plan", "producer"}
            and binding["schema"] == "ndu.q4.fresh-role-binding.v1" and binding["task"] == I.TASK
            and binding["role"] == args.role and binding["math_manifest_sha256"] == I.MATH_MF,
            "Exact bounded role binding")
        own = Path(__file__).resolve().parent
        math_root, inputs_root, out = (I.canonical(binding[n]) for n in ("math_root", "inputs_root", "out"))
        raw_root = out.parent
        I.need(out == raw_root / args.role and math_root == raw_root / "math_source"
               and inputs_root == raw_root / "parent_inputs" and raw_root.name == "raw"
               and own == raw_root.parent / "carrier_source"
               and binding_path == raw_root / "meta" / (args.role.upper() + "_BINDING.json"),
               "Fixed owner paths before any role write")
        for path in (own, math_root, inputs_root):
            I.disjoint(out, path)
        I.need(not out.exists(), "Create-only role")
        before = {"carrier": I.source_snapshot(own, binding["carrier_manifest_sha256"]),
                  "mathematics": I.source_snapshot(math_root, I.MATH_MF)}
        plan_raw, _ = I.read(raw_root / "inputs/ROOT_PLAN.json", 65536)
        I.need(I.same(I.pin(plan_raw), binding["root_plan"]), "Actual root plan bytes")
        plan = I.parse(plan_raw)
        I.need(plan["task"] == I.TASK and plan["runtime_kind"] == "root_local_process"
               and plan["approved"] is True and plan["flags"]["mechanical_reader_binding_authorized"] is True
               and plan["carrier_manifest_sha256"] == binding["carrier_manifest_sha256"],
               "Prior local fixed-rule authorization, never cloud qualification")
        inputs_before = I.inventory(inputs_root, 256 << 10, 1 << 20, 10)
        I.need(set(inputs_before) == INPUT_NAMES, "All complete parent originals")
        raw_inputs = {n: I.read(inputs_root / n, 256 << 10)[0] for n in INPUT_NAMES}
        sys.path.insert(0, str(math_root))
        import ff_parent_bundle as Parent
        spec, join = Parent.validate(raw_inputs)
        I.need(I.same(before["mathematics"], I.source_snapshot(math_root, I.MATH_MF)), "Stable admitted source")
        I.need((binding["producer"] is None) == (args.role == "producer"), "Lineage by role")
        out.mkdir(mode=0o700); I.sync(raw_root)
        writer = I.Writer(out)
        writer.json("REQUEST.json", {"schema": "ndu.q4.fresh-role-request.v1", "role": args.role,
                    "argv": sys.argv, "cwd": str(Path.cwd()), "python_executable": sys.executable,
                    "binding": I.pin(raw_binding), "source_manifest_sha256": binding["carrier_manifest_sha256"],
                    "math_manifest_sha256": I.MATH_MF, "pid": os.getpid(), "started_ns": clock.started})
        writer.put("BINDING.original.json", raw_binding)
        writer.json("SOURCE_BEFORE.json", before); writer.json("INPUTS_BEFORE.json", inputs_before)
        writer.json("PARENT_JOIN.json", join); writer.json("SPEC.json", spec)
        clock.phase = args.role + "/mathematics"
        if args.role == "producer":
            import ff_producer
            summary = ff_producer.produce(spec, writer.emit, clock.guard)
            writer.json("LOGICAL_INDEX.json", writer.logical_index())
            result = {"schema": "ndu.q4.fresh-producer-result.v1", "passed": True,
                      "math_manifest_sha256": I.MATH_MF, "logical_files": 15,
                      "logical_index": writer.completed["LOGICAL_INDEX.json"],
                      "summary": writer.logical["FRESH_SUMMARY.json"]["pin"],
                      "fresh_graph_calls": 2, "full_nodes": 1128, "own_tables": 2,
                      "point_calls": 416, "root_constructions": 464, "parameter_state_committed": False,
                      "eligible_for_independent_saved_commit": summary["eligible_for_independent_saved_commit"],
                      "root_actual_admission": None}
        else:
            producer, original_rows, logical = producer_originals(binding)
            import q4_read_exact as R
            import ff_reader
            def load(name):
                clock.guard()
                return R.unpack(I.parse(I.load_logical(producer, logical, name)))
            pins = {n: v["pin"] for n, v in logical["files"].items() if n != "FRESH_MATH_INDEX.json"}
            review, commit = ff_reader.verify(spec, load, pins, clock.guard)
            I.need(not ({"physical_model", "gplus_kernel", "q4_control", "q4_directions", "ff_producer",
                         "as2_exact", "as2_support", "q4_boxes"} & set(sys.modules)), "No producer math imports")
            final_rows = I.inventory(producer)
            I.need(I.same(original_rows, final_rows), "Whole producer original bytes/inodes unchanged")
            writer.json("PRODUCER_ORIGINALS.json", {"path": str(producer), "before": original_rows,
                                                    "after": final_rows})
            writer.json("INDEPENDENT_REVIEW.json", review); writer.json("PARAMETER_STATE_COMMIT.json", commit)
            result = {"schema": "ndu.q4.fresh-reader-result.v1", "passed": True,
                      "math_manifest_sha256": I.MATH_MF, "complete_math_files": 15, "complete_graphs": 2,
                      "full_nodes": 1128, "own_tables": 2, "total_square_pairs": 464,
                      "new_root_constructions": 0, "producer_mathematics_imported": False,
                      "independent_review": writer.completed["INDEPENDENT_REVIEW.json"],
                      "parameter_state_commit": writer.completed["PARAMETER_STATE_COMMIT.json"],
                      "parameter_state_status": commit["status"], "root_actual_admission": None}
        clock.close(); writer.json("RESULT.json", result)
        passed = True
    except BaseException as exc:
        if clock is None or not hasattr(clock, "signals"):
            os._exit(124)
        clock.close()
        errors.append({"stage": "work", "type": type(exc).__name__, "message": str(exc)})
        if writer is not None:
            try:
                writer.put("ERROR.original.txt", traceback.format_exc().encode("utf-8"))
            except BaseException as preservation:
                errors.append({"stage": "error_preservation", "type": type(preservation).__name__,
                               "message": str(preservation)})
    finally:
        if clock is not None and hasattr(clock, "signals"):
            clock.close()
        if writer is not None:
            try:
                after = {"carrier": I.source_snapshot(own, binding["carrier_manifest_sha256"]),
                         "mathematics": I.source_snapshot(math_root, I.MATH_MF)}
                inputs_after = I.inventory(inputs_root, 256 << 10, 1 << 20, 10)
                writer.json("SOURCE_AFTER.json", after); writer.json("INPUTS_AFTER.json", inputs_after)
                I.need(I.same(before, after) and I.same(inputs_before, inputs_after)
                       and I.read(binding_path, 65536) == (raw_binding, binding_token), "Final original stability")
            except BaseException as exc:
                passed = False
                errors.append({"stage": "source_after", "type": type(exc).__name__, "message": str(exc)})
            try:
                process = {"schema": "ndu.q4.fresh-role-process.v1", "task": I.TASK,
                           "runtime_kind": "root_local_process", "role": binding["role"],
                           "status": "COMPLETE" if passed and not errors else "FAILED",
                           "carrier_manifest_sha256": binding["carrier_manifest_sha256"],
                           "math_manifest_sha256": I.MATH_MF, "pid": os.getpid(),
                           "started_ns": clock.started, "elapsed_ns": time.monotonic_ns() - clock.started,
                           "close_deadline_ns": clock.state[1], "first_work_alarm": clock.alarm,
                           "preservation_errors": errors, "reserved_before_process": writer.state[0],
                           "logical_reserved_bytes": writer.logical_reserved[0],
                           "resource_observation": {"cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
                               "as": list(resource.getrlimit(resource.RLIMIT_AS)),
                               "fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                               "nofile": list(resource.getrlimit(resource.RLIMIT_NOFILE)),
                               "affinity": sorted(os.sched_getaffinity(0)),
                               "nice": os.getpriority(os.PRIO_PROCESS, 0)}, "root_actual_admission": None}
                writer.json("PROCESS.json", process)
                if passed and not errors:
                    files = dict(writer.completed)
                    writer.json("INDEX.json", {"schema": "ndu.q4.fresh-role-index.v1", "files": files,
                                               "reserved_before_index": writer.state[0]})
                    receipt = {"schema": "ndu.q4.fresh-role-receipt.v1", "task": I.TASK,
                               "role": binding["role"], "passed": True,
                               "carrier_manifest_sha256": binding["carrier_manifest_sha256"],
                               "math_manifest_sha256": I.MATH_MF, "index": writer.completed["INDEX.json"],
                               "process": writer.completed["PROCESS.json"], "result": writer.completed["RESULT.json"],
                               "external_exit_and_full_logs_required": True}
                    writer.json("RECEIPT.json", receipt)
                    print(I.encode(receipt).decode("ascii"), end="", flush=True)
            except BaseException as exc:
                passed = False
                print("Role close preservation failed: " + type(exc).__name__, file=sys.stderr, flush=True)
        if not passed or errors:
            print(I.encode({"passed": False, "errors": errors, "actual": None}).decode("ascii"),
                  file=sys.stderr, end="", flush=True)
    return 0 if passed and not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
