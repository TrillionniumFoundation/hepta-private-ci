"""One fresh producer OR a separate saved-only process, never both."""
import argparse
import os
from pathlib import Path
import resource
import sys
import time
import traceback
import jp_role_io as I

INPUT_NAMES = {"JOINT_INPUT.json", "FIXED_INPUTS.json", "PHYSICAL_INPUT.original.json"}
ROLE_META = {"REQUEST.json", "BINDING.original.json", "SOURCE_BEFORE.json", "SOURCE_AFTER.json",
             "INPUTS_BEFORE.json", "INPUTS_AFTER.json", "INPUT_JOIN.json", "SPEC.json",
             "RESULT.json", "PROCESS.json"}
MATH_NAMES = {"INPUT.original.json", "DURATION_INPUT.original.json", "PHYSICAL_INPUT.original.json",
              "STATE_BEFORE.json", "BASELINE_FIXED_OWN.json", "BASELINE_FIXED_DECOMPOSITION.json",
              "FRESH_CALLS.json", "CANDIDATE_RECORD.json", "STATE_PENDING.json", "SUMMARY.json",
              "MATH_INDEX.json", "NEGATIVE_INDEX.json"} | {
              "P%02d.%s.json" % (i, k) for i in range(13)
              for k in ("GRAPH", "CHARGES", "OPTIMAL", "SELECTED_OWN", "DECOMPOSITION", "MOMENT", "REVERSE")} | {
              "N%02d.json" % i for i in range(1, 17)}


def producer_result(logical_pin, summary_pin, roots, selection_status):
    I.need(type(roots) is int and 5616 <= roots <= 8320 and (roots - 5616) % 4 == 0,
           "Complete value and fixed-selected-policy direction roots")
    return {"schema": "ndu.q4.joint-policy-parameter-producer-result.v1", "passed": True,
            "math_manifest_sha256": I.MATH_MF, "logical_files": 119,
            "logical_index": logical_pin, "summary": summary_pin, "fresh_graph_calls": 13,
            "full_nodes": 7332, "value_tables": 27, "point_calls": 5616, "root_constructions": roots,
            "complete_negatives": 16, "parameter_state_committed": False,
            "selection_status": selection_status, "root_actual_admission": None}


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
           and index["schema"] == "ndu.q4.joint-policy-parameter-role-index.v1"
           and set(index["files"]) | {"INDEX.json", "RECEIPT.json"} == set(rows), "Complete producer files")
    for name, file_pin in index["files"].items():
        I.need(I.same(rows[name]["pin"], file_pin), "Every producer original body")
    for key, name in (("process", "PROCESS.json"), ("result", "RESULT.json")):
        I.need(I.same(rows[name]["pin"], b[key]), "Actual producer close join")
    expected = {"schema": "ndu.q4.joint-policy-parameter-role-receipt.v1", "task": I.TASK,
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
    I.need(set(logical["files"]) == MATH_NAMES, "All 119 mathematical originals")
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
        if sys.argv[1:3] == ["--role", "reader"]:
            I.WORK, I.ABSOLUTE, I.CPU_LIMITS = 240, 300, (210, 240)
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
            "math_manifest_sha256", "math_root", "inputs_root", "out", "root_plan", "producer", "runtime_kind"}
            and binding["schema"] == "ndu.q4.joint-policy-parameter-role-binding.v1" and binding["task"] == I.TASK
            and binding["role"] == args.role and binding["math_manifest_sha256"] == I.MATH_MF
            and binding["runtime_kind"] in ("root_local_process", "colab_private_cpu600"),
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
        I.need(plan["task"] == I.TASK and plan["runtime_kind"] == binding["runtime_kind"]
               and plan["approved"] is True and plan["flags"]["mechanical_reader_binding_authorized"] is True
               and plan["carrier_manifest_sha256"] == binding["carrier_manifest_sha256"],
               "Prior fixed-rule authorization with explicit runtime kind")
        inputs_before = I.inventory(inputs_root, 256 << 10, 1 << 20, 3)
        I.need(set(inputs_before) == INPUT_NAMES, "All complete fixed new inputs")
        raw_inputs = {n: I.read(inputs_root / n, 256 << 10)[0] for n in INPUT_NAMES}
        sys.path.insert(0, str(math_root))
        import dc_contract as K
        import jp_contract as J
        registry = J.registry(raw_inputs["JOINT_INPUT.json"], raw_inputs["FIXED_INPUTS.json"],
                              raw_inputs["PHYSICAL_INPUT.original.json"])
        I.need(I.same(I.pin(raw_inputs["PHYSICAL_INPUT.original.json"]),
                     {"bytes": 14846, "sha256": K.PHYSICAL_INPUT_SHA}), "Complete fixed physical input")
        spec = {"operator_id": K.OPERATOR, "experiment": J.EXPERIMENT, "theta_registry": registry,
                "gamma": K.GAMMA, "h": K.H, "beta": K.BETA,
                "compute_unit_price": K.P, "time_unit_price": K.TIME_PRICE,
                "old_target_values_or_derivatives_imported": False}
        join = {"schema": "ndu.q4.joint-policy-parameter-input-join.v1", "math_manifest_sha256": I.MATH_MF,
                "inputs": {n: I.pin(raw_inputs[n]) for n in sorted(INPUT_NAMES)},
                "new_operator_id": K.OPERATOR, "old_actual_inherited": False}
        I.need(I.same(before["mathematics"], I.source_snapshot(math_root, I.MATH_MF)), "Stable admitted source")
        I.need((binding["producer"] is None) == (args.role == "producer"), "Lineage by role")
        out.mkdir(mode=0o700); I.sync(raw_root)
        writer = I.Writer(out)
        writer.json("REQUEST.json", {"schema": "ndu.q4.joint-policy-parameter-role-request.v1", "role": args.role,
                    "argv": sys.argv, "cwd": str(Path.cwd()), "python_executable": sys.executable,
                    "binding": I.pin(raw_binding), "source_manifest_sha256": binding["carrier_manifest_sha256"],
                    "math_manifest_sha256": I.MATH_MF, "pid": os.getpid(), "started_ns": clock.started})
        writer.put("BINDING.original.json", raw_binding)
        writer.json("SOURCE_BEFORE.json", before); writer.json("INPUTS_BEFORE.json", inputs_before)
        writer.json("INPUT_JOIN.json", join); writer.json("SPEC.json", spec)
        clock.phase = args.role + "/mathematics"
        if args.role == "producer":
            import jp_suite
            import jp_negatives
            summary = jp_suite.produce(raw_inputs["JOINT_INPUT.json"], raw_inputs["FIXED_INPUTS.json"],
                       raw_inputs["PHYSICAL_INPUT.original.json"], writer.emit, clock.guard)
            clock.phase = "producer/complete_negatives"
            def original(name):
                clock.guard()
                return I.load_logical(out, writer.logical_index(complete=False), name, complete=False)
            jp_negatives.produce(original, writer.emit, clock.guard)
            writer.json("LOGICAL_INDEX.json", writer.logical_index())
            result = producer_result(writer.completed["LOGICAL_INDEX.json"],
                     writer.logical["SUMMARY.json"]["pin"],
                     5616 + summary["direction_root_constructions"], summary["selection_status"])
        else:
            producer, original_rows, logical = producer_originals(binding)
            import q4_read_exact as R
            import jp_registry as Registry
            import jpr_main
            import jpr_negatives
            def read_original(name):
                clock.guard()
                return I.load_logical(producer, logical, name)
            def load(name):
                return R.unpack(I.parse(read_original(name)))
            all_pins = {n: v["pin"] for n, v in logical["files"].items()}
            positive_pins = {n: all_pins[n] for n in Registry.POSITIVE_NAMES}
            review, commit, context = jpr_main.verify(raw_inputs["JOINT_INPUT.json"],
                raw_inputs["FIXED_INPUTS.json"], raw_inputs["PHYSICAL_INPUT.original.json"],
                load, positive_pins, clock.guard)
            clock.phase = "reader/complete_negatives"
            negative_review = jpr_negatives.verify(read_original, all_pins, context, clock.guard)
            I.need(not ({"physical_model", "gplus_kernel", "q4_control", "dc_control", "jp_directions",
                         "jp_suite", "jp_negatives", "as2_exact", "as2_support", "q4_boxes"}
                         & set(sys.modules)), "No producer math imports")
            expected = producer_result(I.pin(I.read(producer / "LOGICAL_INDEX.json", 256 << 10)[0]),
                       all_pins["SUMMARY.json"], review["total_square_pairs"], review["selection_status"])
            I.need(I.same(I.parse(I.read(producer / "RESULT.json", 256 << 10)[0]), expected),
                   "Producer result reconstructed from independently verified complete mathematics")
            final_rows = I.inventory(producer)
            I.need(I.same(original_rows, final_rows), "Whole producer original bytes/inodes unchanged")
            writer.json("PRODUCER_ORIGINALS.json", {"path": str(producer), "before": original_rows,
                                                    "after": final_rows})
            writer.json("INDEPENDENT_REVIEW.json", review)
            writer.json("NEGATIVE_REVIEW.json", negative_review)
            writer.json("JOINT_STATE_COMMIT.json", commit)
            result = {"schema": "ndu.q4.joint-policy-parameter-reader-result.v1", "passed": True,
                      "math_manifest_sha256": I.MATH_MF, "complete_math_files": 119, "complete_graphs": 13,
                      "full_nodes": 7332, "value_tables": 27, "total_square_pairs": review["total_square_pairs"],
                      "complete_negatives_rejected": 16, "new_root_constructions": 0,
                      "producer_mathematics_imported": False,
                      "independent_review": writer.completed["INDEPENDENT_REVIEW.json"],
                      "negative_review": writer.completed["NEGATIVE_REVIEW.json"],
                      "joint_state_commit": writer.completed["JOINT_STATE_COMMIT.json"],
                      "joint_state_status": commit["status"], "selection_status": review["selection_status"],
                      "parameter_status": review["parameter_status"], "root_actual_admission": None}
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
                inputs_after = I.inventory(inputs_root, 256 << 10, 1 << 20, 3)
                writer.json("SOURCE_AFTER.json", after); writer.json("INPUTS_AFTER.json", inputs_after)
                I.need(I.same(before, after) and I.same(inputs_before, inputs_after)
                       and I.read(binding_path, 65536) == (raw_binding, binding_token), "Final original stability")
            except BaseException as exc:
                passed = False
                errors.append({"stage": "source_after", "type": type(exc).__name__, "message": str(exc)})
            try:
                process = {"schema": "ndu.q4.joint-policy-parameter-role-process.v1", "task": I.TASK,
                           "runtime_kind": binding["runtime_kind"], "role": binding["role"],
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
                    writer.json("INDEX.json", {"schema": "ndu.q4.joint-policy-parameter-role-index.v1", "files": files,
                                               "reserved_before_index": writer.state[0]})
                    receipt = {"schema": "ndu.q4.joint-policy-parameter-role-receipt.v1", "task": I.TASK,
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
