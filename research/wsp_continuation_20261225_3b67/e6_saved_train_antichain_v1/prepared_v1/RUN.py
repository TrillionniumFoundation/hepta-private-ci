"""One separately approved saved-TRAIN diagnosis; never executes a model or fit."""
from collections import Counter
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
import types


def boot_read(path, expected_sha, cap=2 << 20):
    if path.resolve(strict=True) != path:
        raise ValueError("BOOT_CANONICAL_PATH")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > cap:
            raise ValueError("BOOT_SOURCE_EXTENT")
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
            after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
        raise ValueError("BOOT_READ_CHANGED")
    if hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError("BOOT_SOURCE_SHA")
    return raw


def main():
    if len(sys.argv) != 4 or sys.argv[1] != "--run" or not sys.flags.isolated or not sys.flags.no_site:
        raise ValueError("Use the approved isolated --run request-SHA approval-SHA command")
    here = Path(__file__).resolve().parent
    request_raw = boot_read(here / "TRAIN_REQUEST.json", sys.argv[2], 16384)
    request = json.loads(request_raw)
    if request["operation_key"] != "wsp-3b67-e6-saved-train-antichain-v1-q1":
        raise ValueError("FIXED_SCIENTIFIC_OPERATION_KEY")
    approval_raw = boot_read(here / "ROOT_TRAIN_EXECUTION_APPROVAL.json", sys.argv[3], 65536)
    approval = json.loads(approval_raw)
    if not (approval["approved"] is True and approval["operation_key"] == request["operation_key"]
            and approval["request_sha256"] == sys.argv[2]
            and approval["freeze"] == request["freeze"]):
        raise ValueError("SEPARATE_ROOT_TRAIN_APPROVAL")
    helper_raw = boot_read(here / "evidence_io.py", request["helper"]["sha256"])
    helper = types.ModuleType("evidence_io"); helper.__file__ = str(here / "evidence_io.py")
    if "evidence_io" in sys.modules:
        raise ValueError("FRESH_BOOT_MODULE")
    sys.modules[helper.__name__] = helper
    exec(compile(helper_raw, helper.__file__, "exec"), helper.__dict__)
    require, pin = helper.require, helper.pin
    require(pin(helper_raw) == request["helper"], "BOOT_HELPER_PIN")
    freeze_raw = helper.checked_file(here / "FREEZE.json", request["freeze"])
    freeze = json.loads(freeze_raw)
    protocol_raw = helper.checked_file(here / "PROTOCOL.json", request["protocol"])
    protocol = json.loads(protocol_raw)
    require(protocol["state"] == "PREPARED_NOT_EXECUTED" and request["mode"] == "saved_train",
            "PREPARED_SCIENTIFIC_CONTRACT")
    limits = protocol["scientific_resources"]
    resource.setrlimit(resource.RLIMIT_AS, (limits["address_space_bytes"],) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, tuple(limits["cpu_seconds"]))
    resource.setrlimit(resource.RLIMIT_FSIZE, (limits["per_file_bytes"],) * 2)
    original_affinity = sorted(os.sched_getaffinity(0))
    require(original_affinity, "CPU_AFFINITY")
    os.sched_setaffinity(0, {original_affinity[0]})
    current_nice = os.getpriority(os.PRIO_PROCESS, 0)
    if current_nice < 19:
        os.nice(19 - current_nice)
    os.umask(0o077)
    sys.set_int_max_str_digits(100000)
    def expired(sig, _frame):
        if sig == signal.SIGXCPU:
            signal.signal(signal.SIGXCPU, signal.SIG_IGN)
        raise TimeoutError("FROZEN_DIAGNOSTIC_RESOURCE_BUDGET")
    signal.signal(signal.SIGALRM, expired)
    signal.signal(signal.SIGXCPU, expired)
    signal.alarm(limits["alarm_seconds"])
    start, cpu = time.monotonic(), time.process_time()
    output = here / "train_q1"
    output.mkdir(mode=0o700, exist_ok=False)
    artifacts = helper.Artifacts(output, limits["total_output_bytes"], limits["per_file_bytes"])
    work = {name: Counter() for name in ("input_io", "baseline_graph", "diagnostic_graph", "exact")}
    result = {"schema": "hepta.e6.saved-train-antichain.result.v1", "passed": False,
              "phase": "preflight", "operation_key": request["operation_key"], "decision": None,
              "production_eligible": False, "parameter_realizability_verified": False,
              "model_calls": 0, "fit_calls": 0, "parameter_writes": 0, "TEST_member_reads": 0,
              "independent_law_reads": 0, "new_Core_calls": 0, "new_native_calls": 0,
              "baseline_worlds_completed": 0, "diagnostic_worlds_completed": 0,
              "source_after_complete": False, "all_384_inputs_after_complete": False}
    inputs = None
    before_sources = None
    tiny_result_raw = tiny_terminal_raw = None
    try:
        before_sources, raw = helper.checked_tree(here, freeze, keep=True)
        environment_before = helper.verify_python(protocol["python_environment"])
        tiny_gate = approval["tiny_qualification"]
        tiny_result_raw = helper.checked_file(here / "tiny_q1/RESULT.json", tiny_gate["result"])
        tiny_terminal_raw = helper.checked_file(here / "TINY_TRUSTED_TERMINAL.json", tiny_gate["trusted_terminal"])
        tiny_result, tiny_terminal = json.loads(tiny_result_raw), json.loads(tiny_terminal_raw)
        require(tiny_result["passed"] is True and tiny_result["test_methods"] == 11
                and tiny_result["failures"] == tiny_result["errors"] == 0
                and tiny_result["tests_and_counts_passed"] is True
                and tiny_result["source_after_complete"] is True
                and tiny_result["freeze"] == request["freeze"]
                and tiny_result["protocol"] == request["protocol"]
                and tiny_result["operation_key"] == "wsp-3b67-e6-saved-train-antichain-tiny-v1-q1"
                and tiny_terminal["job_id"] == tiny_gate["job_id"]
                and tiny_terminal["state"] == "succeeded"
                and type(tiny_terminal["exit_code"]) is int and tiny_terminal["exit_code"] == 0
                and tiny_terminal["output_complete"] is True and tiny_terminal["output_durable"] is True
                and tiny_terminal["terminal_publication_confirmed"] is True,
                "REQUIRED_TINY_QUALIFICATION_AND_TRUSTED_TERMINAL")
        require(raw["RUN.py"] == helper.checked_file(here / "RUN.py", before_sources["RUN.py"]),
                "EXECUTED_ENTRY_SOURCE")
        require(pin(raw["evidence_io.py"]) == request["helper"], "HELPER_IN_FULL_FREEZE")
        sg = helper.load_checked_module("source_graph", raw["source_graph.py"], here / "source_graph.py")
        ae = helper.load_checked_module("antichain_exact", raw["antichain_exact.py"], here / "antichain_exact.py")
        contract = sg.strict_json(raw["INPUTS_ROG.private.json"])
        historical = sg.strict_json(raw["INPUTS.private.json"])
        require(pin(raw["INPUTS.private.json"]) == contract["historical_input_index"]
                and contract["train_members"] == historical["train_members"]
                and contract["world_ids"] == historical["world_ids"], "UNCHANGED_384_SOURCE_PINS")
        require(not any(n == "torch" or n == "numpy" for n in sys.modules), "NO_MODEL_FRAMEWORK")
        inputs = helper.SavedTrainInputs(contract, work["input_io"])
        artifacts.put_json("RUN_CLAIM.json", {"request": pin(request_raw), "approval": pin(approval_raw),
                           "freeze": pin(freeze_raw), "protocol": pin(protocol_raw)})
        artifacts.put_json("SOURCE_BEFORE.json", before_sources)
        artifacts.put_json("INPUTS_BEFORE.json", inputs.check_all())
        cgroup_raw = Path("/proc/self/cgroup").read_text()
        group = [line.split(":", 2)[2] for line in cgroup_raw.splitlines() if line.startswith("0::")]
        require(len(group) == 1 and ".." not in Path(group[0]).parts, "CGROUP_V2_IDENTITY")
        cgroup = Path("/sys/fs/cgroup") / group[0].lstrip("/")
        memory_max, cpu_max = (cgroup / "memory.max").read_text().strip(), (cgroup / "cpu.max").read_text().strip()
        require(memory_max == str(limits["memory_max_bytes"]), "ACTUAL_MEMORY_MAX")
        quota, period = cpu_max.split()
        require(quota != "max" and int(quota) == int(period), "ACTUAL_ONE_CPU_CGROUP")
        artifacts.put_json("ENVIRONMENT.json", {"verified_python": environment_before,
            "python": sys.version, "executable": sys.executable,
            "executable_sha256": hashlib.sha256(Path(sys.executable).resolve().read_bytes()).hexdigest(),
            "affinity": sorted(os.sched_getaffinity(0)), "original_affinity": original_affinity,
            "nice": os.getpriority(os.PRIO_PROCESS, 0), "cgroup": cgroup_raw,
            "memory_max": memory_max, "cpu_max": cpu_max,
            "limits": {name: resource.getrlimit(which) for name, which in
                       (("AS", resource.RLIMIT_AS), ("CPU", resource.RLIMIT_CPU), ("FSIZE", resource.RLIMIT_FSIZE))}})
        baseline_pool = {}
        for identifier in contract["world_ids"]:
            result.update(phase="baseline_forward", current_world=identifier)
            g = inputs.world(identifier, sg, work["baseline_graph"])
            distribution, mu = ae.forward(g, {}, work["exact"], "baseline")
            ae.add_equal_world(baseline_pool, distribution, 128, work["exact"])
            record = {"world": identifier, "physical_states": g["n"], "augmented_states": len(g["keys"]),
                      "root_joint_pmf": ae.pmf_rows(distribution),
                      "positive_occupancy": [[k, str(mass)] for k, mass in enumerate(mu) if mass]}
            artifacts.put_json("baseline/" + identifier + ".json", record)
            result["baseline_worlds_completed"] += 1
            artifacts.progress({"phase": result["phase"], "world": identifier, "counts": work,
                                "cpu_seconds": time.process_time() - cpu})
        result["phase"] = "fixed_pooled_eta"
        baseline_metrics = ae.tail_metrics(baseline_pool, work["exact"], ae.POOL_BITS, ae.MAX_POOL_ATOMS)
        eta = baseline_metrics["eta"]
        artifacts.put_json("POOLED_BASELINE.json", {"joint_pmf": ae.pmf_rows(baseline_pool),
                           "metrics": baseline_metrics, "eta_fixed_before_any_local_selection": True})
        plans = [{} for _ in range(7)]
        summed = [{name: F() for name in ("mean", "calls", "hinge")} for _ in range(7)]
        for identifier in contract["world_ids"]:
            result.update(phase="suffix_and_seven_layer_plans", current_world=identifier)
            g = inputs.world(identifier, sg, work["diagnostic_graph"])
            saved = sg.strict_json(artifacts.get("baseline/" + identifier + ".json"))
            require(saved["world"] == identifier and saved["physical_states"] == g["n"]
                    and saved["augmented_states"] == len(g["keys"]), "BASELINE_GRAPH_BINDING")
            old = ae.rows_pmf(saved["root_joint_pmf"])
            occupancy, previous = [F()] * len(g["keys"]), -1
            for k, mass_text in saved["positive_occupancy"]:
                require(type(k) is int and previous < k < len(occupancy), "OCCUPANCY_ORDER")
                mass = F(mass_text)
                require(str(mass) == mass_text and 0 < mass <= 1, "OCCUPANCY_EXACT_VALUE")
                occupancy[k] = mass; previous = k
            occupancy = tuple(occupancy)
            require(occupancy[0] == 1, "ROOT_OCCUPANCY")
            kernels = ae.relative_suffixes(g, work["exact"])
            require(kernels[0][g["actions"][0]] == old, "INDEPENDENT_BASELINE_BACKWARD_FORWARD")
            work["exact"]["independent_baseline_suffix_checks"] += 1
            selected, local_records, indices = ae.select_local(g, kernels, occupancy, eta, work["exact"])
            header = {"schema": "hepta.e6.complete-suffix-fee-translation.v1", "world": identifier,
                      "physical_states": g["n"], "augmented_states": len(g["keys"]),
                      "fee_keys": contract["train_members"]["phases/train/worlds/" + identifier + ".fees.json"],
                      "translation": "X=Y-incoming_fee; N=global_terminal_tick+1"}
            def kernel_rows():
                yield header
                for i, menu in enumerate(kernels):
                    for action, distribution in sorted(menu.items()):
                        yield {"physical_id": i, "action": action,
                               "relative_joint_pmf": ae.pmf_rows(distribution)}
            artifacts.gzip_lines("suffixes/" + identifier + ".jsonl.gz", kernel_rows())
            artifacts.gzip_lines("local_choices/" + identifier + ".jsonl.gz",
                                 iter([{"world": identifier, "fixed_eta": eta}, *local_records]))
            plan_records = []
            for tick in range(7):
                distribution, report = ae.verify_layer(g, kernels, indices, occupancy, old,
                                                       selected, tick, eta, work["exact"])
                ae.add_equal_world(plans[tick], distribution, 128, work["exact"])
                for name in summed[tick]:
                    summed[tick][name] = ae.bounded(summed[tick][name] + report["vector_change"][name] / 128,
                                                   ae.POOL_BITS)
                plan_records.append({"world": identifier, **report, "joint_pmf": ae.pmf_rows(distribution)})
            artifacts.gzip_lines("plans/" + identifier + ".jsonl.gz", iter(plan_records))
            result["diagnostic_worlds_completed"] += 1
            artifacts.progress({"phase": result["phase"], "world": identifier, "counts": work,
                                "cpu_seconds": time.process_time() - cpu})
        result["phase"] = "pooled_certificates"
        pooled = ae.pooled_report(baseline_pool, plans, summed, work["exact"])
        require(pooled["baseline"] == baseline_metrics, "UNCHANGED_OPTIMAL_BASELINE_ETA")
        artifacts.put_json("POOLED_REPORT.json", pooled)
        for tick, distribution in enumerate(plans):
            artifacts.gzip_lines(f"pooled/tick{tick}.jsonl.gz", iter(ae.pmf_rows(distribution)))
        require(work["exact"]["baseline_root_pmfs"] == 128 and work["exact"]["plan_root_pmfs"] == 896
                and work["exact"]["independent_joint_replacement_checks"] == 896
                and work["exact"]["independent_vector_replacement_checks"] == 896,
                "EXACT_PREDECLARED_COMPLETED_WORK")
        result.update(phase="scientific_complete_pending_after", pooled_report=artifacts.files["POOLED_REPORT.json"])
    except BaseException as error:
        result.update(phase="DIAGNOSTIC_NOT_COMPLETED", error_type=type(error).__name__, error=str(error))
        try:
            artifacts.put("FAILURE.txt", traceback.format_exc().encode())
        except BaseException as write_error:
            result["failure_record_error"] = str(write_error)
    finally:
        signal.alarm(0)
        try:
            after, _raw = helper.checked_tree(here, freeze)
            require(after == before_sources, "ALL_FROZEN_SOURCE_AFTER")
            helper.verify_python(protocol["python_environment"])
            require(tiny_result_raw is not None and tiny_terminal_raw is not None
                    and helper.checked_file(here / "tiny_q1/RESULT.json", tiny_gate["result"]) == tiny_result_raw
                    and helper.checked_file(here / "TINY_TRUSTED_TERMINAL.json", tiny_gate["trusted_terminal"]) == tiny_terminal_raw,
                    "TINY_QUALIFICATION_AFTER")
            require(helper.checked_file(here / "FREEZE.json", request["freeze"]) == freeze_raw,
                    "FREEZE_AFTER")
            require(boot_read(here / "TRAIN_REQUEST.json", sys.argv[2], 16384) == request_raw
                    and boot_read(here / "ROOT_TRAIN_EXECUTION_APPROVAL.json", sys.argv[3], 65536) == approval_raw,
                    "REQUEST_APPROVAL_AFTER")
            artifacts.put_json("SOURCE_AFTER.json", after)
            result["source_after_complete"] = True
            require(inputs is not None, "INPUT_GATE_NOT_REACHED")
            artifacts.put_json("INPUTS_AFTER.json", inputs.check_all())
            result["all_384_inputs_after_complete"] = True
            require("numpy" not in sys.modules and "torch" not in sys.modules, "NO_MODEL_MODULES_AFTER")
        except BaseException as error:
            result["after_error"] = {"type": type(error).__name__, "message": str(error)}
        result["counts"] = work
        result["output_serialization"] = {"gzip_uncompressed_bytes": artifacts.gzip_raw_bytes,
                                          "charged_written_bytes_before_finalization": artifacts.used}
        result.update(cpu_before_finalization_seconds=time.process_time() - cpu,
                      wall_before_finalization_seconds=time.monotonic() - start,
                      maxrss_KiB_linux=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      finalization_covered_by_outer_timeout=True)
        result["passed"] = (result["phase"] == "scientific_complete_pending_after"
                            and result["source_after_complete"] and result["all_384_inputs_after_complete"]
                            and "after_error" not in result)
        result["phase"] = "COMPLETED_SAVED_TRAIN_ABSTRACT_DIAGNOSTIC" if result["passed"] else "DIAGNOSTIC_NOT_COMPLETED"
        observed = artifacts.finish()
        final_raw = helper.json_bytes(result)
        manifest_raw = helper.json_bytes({"files": observed})
        require(sum(x["bytes"] for x in observed.values()) + len(final_raw) + len(manifest_raw)
                <= limits["total_output_bytes"], "FINAL_COMPLETE_OUTPUT_CAP")
        for name, data in (("MANIFEST.json", manifest_raw), ("RESULT.json", final_raw)):
            with (output / name).open("xb") as stream:
                stream.write(data); stream.flush(); os.fsync(stream.fileno())
    print(json.dumps({"passed": result["passed"], "phase": result["phase"], "result": pin(final_raw)}, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
