"""Prepare-only until an exact root approval authorizes tiny or one data run."""
from collections import Counter
from fractions import Fraction as F
import hashlib
import io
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
import unittest


def boot(path, expected_sha, cap=2 << 20):
    if not path.is_absolute() or path.resolve(strict=True) != path:
        raise ValueError("BOOT_PATH")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > cap:
            raise ValueError("BOOT_EXTENT")
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
            after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
        raise ValueError("BOOT_READ_CHANGED")
    if len(raw) > cap or hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError("BOOT_SHA")
    return raw


class Inputs:
    def __init__(self, index, helper, counter):
        self.index, self.h, self.counter = index, helper, counter
        self.roots = {key: Path(path) for key, path in index["roots"].items()}
        for root in self.roots.values():
            helper.require(root.is_absolute() and root.resolve(strict=True) == root, "FIXED_INPUT_ROOT")
        self.maps = {key: index[key + "_members"] for key in ("train", "saved")}

    def read(self, kind, name):
        self.h.require(kind in self.maps and name in self.maps[kind], "FIXED_INPUT_ALLOWLIST")
        raw = self.h.checked_file(self.roots[kind] / name, self.maps[kind][name], 16 << 20)
        self.counter[kind + "_file_reads_completed"] += 1
        self.counter[kind + "_bytes_hashed"] += len(raw)
        return raw

    def all(self):
        return {kind + "/" + name: self.h.pin(self.read(kind, name))
                for kind in ("train", "saved") for name in sorted(self.maps[kind])}


def bind_index(index, raw, sg, helper):
    old_index = sg.strict_json(raw["reference/ORIGINAL_INPUTS_ROG.private.json"])
    old_manifest = sg.strict_json(raw["reference/ORIGINAL_MANIFEST.json"])["files"]
    worlds = [f"{i:04d}" for i in range(128)]
    helper.require(index["world_ids"] == old_index["world_ids"] == worlds
        and index["roots"]["train"] == old_index["direct_train_root"] + "/worlds",
        "ORIGINAL_128_WORLD_INDEX")
    expected_train = {name.removeprefix("phases/train/worlds/"): value
                      for name, value in old_index["train_members"].items()}
    helper.require(index["train_members"] == expected_train and len(expected_train) == 384,
                   "UNCHANGED_384_ORIGINAL_TRAIN_PINS")
    names = {f"{kind}/{world}.{extension}" for world in worlds
             for kind, extension in (("baseline", "json"), ("suffixes", "jsonl.gz"),
                                     ("local_choices", "jsonl.gz"), ("plans", "jsonl.gz"))}
    names |= {"POOLED_BASELINE.json", "POOLED_REPORT.json", "SOURCE_AFTER.json", "INPUTS_AFTER.json"}
    expected_saved = {name: old_manifest[name] for name in names}
    expected_saved["RESULT.json"] = helper.pin(raw["reference/ORIGINAL_RESULT.json"])
    expected_saved["MANIFEST.json"] = helper.pin(raw["reference/ORIGINAL_MANIFEST.json"])
    helper.require(index["saved_members"] == expected_saved and len(expected_saved) == 518,
                   "UNCHANGED_518_SAVED_ARTIFACT_PINS")
    terminal = sg.strict_json(raw["reference/ORIGINAL_TRUSTED_TERMINAL.json"])
    helper.require(terminal["job_id"] == "1a2b08fcc63-d253-2c100" and terminal["state"] == "succeeded"
        and type(terminal["exit_code"]) is int and terminal["exit_code"] == 0
        and terminal["output_complete"] is True and terminal["output_durable"] is True
        and terminal["terminal_publication_confirmed"] is True, "ORIGINAL_TRUSTED_ANTICHAIN_COMPLETION")


def main():
    if len(sys.argv) != 5 or sys.argv[1] not in ("tiny", "data") or not sys.flags.isolated or not sys.flags.no_site:
        raise ValueError("isolated ENTRY.py tiny|data protocol-SHA freeze-SHA approval-SHA")
    mode = sys.argv[1]
    here = Path(__file__).resolve().parent
    protocol_raw = boot(here / "PROTOCOL.json", sys.argv[2])
    protocol = json.loads(protocol_raw)
    freeze_raw = boot(here / "FREEZE.json", sys.argv[3])
    freeze = json.loads(freeze_raw)
    approval_name = "ROOT_" + mode.upper() + "_APPROVAL.json"
    approval_raw = boot(here / approval_name, sys.argv[4], 65536)
    approval = json.loads(approval_raw)
    if not (protocol["state"] == "PREPARED_NOT_EXECUTED" and approval["approved"] is True
            and approval["operation_key"] == protocol["operation_keys"][mode]
            and approval["mode"] == mode and approval["protocol_sha256"] == sys.argv[2]
            and approval["freeze_sha256"] == sys.argv[3]):
        raise ValueError("EXACT_SEPARATE_ROOT_APPROVAL")
    helper_raw = boot(here / "evidence_io.py", protocol["sources"]["evidence_io.py"]["sha256"])
    h = types.ModuleType("evidence_io"); h.__file__ = str(here / "evidence_io.py")
    if "evidence_io" in sys.modules:
        raise ValueError("FRESH_BOOT_MODULE")
    sys.modules["evidence_io"] = h
    exec(compile(helper_raw, h.__file__, "exec"), h.__dict__)
    need = h.require
    limits = protocol["resources"][mode]
    resource.setrlimit(resource.RLIMIT_AS, (limits["address_space_bytes"],) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, tuple(limits["cpu_seconds"]))
    resource.setrlimit(resource.RLIMIT_FSIZE, (limits["per_file_bytes"],) * 2)
    original_affinity = sorted(os.sched_getaffinity(0))
    need(bool(original_affinity), "AFFINITY")
    os.sched_setaffinity(0, {original_affinity[0]})
    if os.getpriority(os.PRIO_PROCESS, 0) < 19:
        os.nice(19 - os.getpriority(os.PRIO_PROCESS, 0))
    os.umask(0o077); sys.dont_write_bytecode = True; sys.set_int_max_str_digits(100000)
    def expired(sig, _frame):
        if sig == signal.SIGXCPU:
            signal.signal(sig, signal.SIG_IGN)
        raise TimeoutError("FROZEN_RESOURCE_LIMIT")
    signal.signal(signal.SIGALRM, expired); signal.signal(signal.SIGXCPU, expired)
    signal.alarm(limits["alarm_seconds"])
    start, cpu = time.monotonic(), time.process_time()
    output = here / (mode + "_q1"); output.mkdir(mode=0o700, exist_ok=False)
    artifacts = h.Artifacts(output, limits["total_output_bytes"], limits["per_file_bytes"])
    counts = {key: Counter() for key in ("io", "graph", "exact")}
    result = {"schema": "hepta.e6.saved-multitick.result.v1", "mode": mode, "passed": False,
        "operation_key": protocol["operation_keys"][mode], "phase": "preflight", "worlds_completed": 0,
        "source_after_complete": False, "inputs_after_complete": False, "decision": None,
        "production_eligible": False, "parameter_realizability_verified": False,
        "new_model_calls": 0, "new_fit_calls": 0, "new_backward_calls": 0, "new_worlds": 0,
        "new_Core_calls": 0, "new_native_calls": 0, "TEST_reads": 0, "independent_law_reads": 0,
        "new_parameter_writes": 0, "new_action_selection_passes": 0, "new_suffix_DP_passes": 0}
    before_sources = inputs = before_inputs = None
    extra_controls = {}
    try:
        before_sources, raw = h.checked_tree(here, freeze, keep=True)
        need(h.pin(protocol_raw) == before_sources["PROTOCOL.json"]
             and h.pin(helper_raw) == before_sources["evidence_io.py"]
             and approval["entry"] == before_sources["ENTRY.py"], "FULL_FREEZE_ENTRY_BINDING")
        environment = h.verify_python(protocol["python_environment"])
        sg = h.load_checked_module("source_graph", raw["source_graph.py"], here / "source_graph.py")
        ae = h.load_checked_module("antichain_exact", raw["antichain_exact.py"], here / "antichain_exact.py")
        co = h.load_checked_module("composite", raw["composite.py"], here / "composite.py")
        saved = h.load_checked_module("saved", raw["saved.py"], here / "saved.py")
        group_raw = Path("/proc/self/cgroup").read_text()
        groups = [row.split(":", 2)[2] for row in group_raw.splitlines() if row.startswith("0::")]
        need(len(groups) == 1 and ".." not in Path(groups[0]).parts, "CGROUP_V2_PATH")
        cg = Path("/sys/fs/cgroup") / groups[0].lstrip("/")
        memory_max, cpu_max = (cg / "memory.max").read_text().strip(), (cg / "cpu.max").read_text().strip()
        need(memory_max == str(limits["memory_max_bytes"]), "ACTUAL_MEMORY_LIMIT")
        quota, period = cpu_max.split(); need(quota != "max" and int(quota) == int(period), "ONE_CPU_QUOTA")
        artifacts.put_json("RUN_CLAIM.json", {"protocol": h.pin(protocol_raw), "freeze": h.pin(freeze_raw),
            "approval": h.pin(approval_raw), "operation_key": result["operation_key"]})
        artifacts.put_json("SOURCE_BEFORE.json", before_sources)
        artifacts.put_json("ENVIRONMENT.json", {"python": environment, "cgroup": group_raw,
            "memory_max": memory_max, "cpu_max": cpu_max, "original_affinity": original_affinity,
            "affinity": sorted(os.sched_getaffinity(0)), "nice": os.getpriority(os.PRIO_PROCESS, 0),
            "rlimits": {name: resource.getrlimit(which) for name, which in (("AS", resource.RLIMIT_AS),
                ("CPU", resource.RLIMIT_CPU), ("FSIZE", resource.RLIMIT_FSIZE))}})
        if mode == "tiny":
            tests = h.load_checked_module("test_tiny", raw["test_tiny.py"], here / "test_tiny.py")
            stream = io.StringIO(); result["phase"] = "synthetic_tests"
            suite = unittest.defaultTestLoader.loadTestsFromTestCase(tests.Tiny)
            observed = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
            artifacts.put("UNITTEST.raw.txt", stream.getvalue().encode())
            artifacts.put_json("API_COUNTS.json", tests.API)
            artifacts.put_json("WORK_COUNTS.json", tests.WORK)
            result.update(test_methods=observed.testsRun, failures=len(observed.failures), errors=len(observed.errors))
            need(observed.wasSuccessful() and observed.testsRun == tests.EXPECTED["methods"], "FIXED_SYNTHETIC_METHODS")
            need(dict(tests.API) == {k: tests.EXPECTED[k] for k in ("attempts", "returns", "expected_refusals")},
                 "FIXED_SYNTHETIC_API_COUNTS")
            for key in ("world_certificate_attempts", "world_certificates_completed", "baseline_root_pmfs", "composite_root_pmfs"):
                need(tests.WORK[key] == tests.EXPECTED[key], "FIXED_TINY_WORK_COUNT_" + key)
            result["synthetic_counts_passed"] = True
            result["inputs_after_complete"] = True  # No external scientific inputs in tiny mode.
        else:
            tiny = approval["tiny_qualification"]
            for name, identity in (("tiny_q1/RESULT.json", tiny["result"]),
                                   ("TINY_TRUSTED_TERMINAL.json", tiny["trusted_terminal"])):
                extra_controls[name] = (identity, h.checked_file(here / name, identity))
            tiny_result = sg.strict_json(extra_controls["tiny_q1/RESULT.json"][1])
            tiny_terminal = sg.strict_json(extra_controls["TINY_TRUSTED_TERMINAL.json"][1])
            need(tiny_result["passed"] is True and tiny_result["synthetic_counts_passed"] is True
                and tiny_result["test_methods"] == 12 and tiny_result["source_after_complete"] is True
                and tiny_result["operation_key"] == protocol["operation_keys"]["tiny"]
                and tiny_terminal["job_id"] == tiny["job_id"] and tiny_terminal["state"] == "succeeded"
                and type(tiny_terminal["exit_code"]) is int and tiny_terminal["exit_code"] == 0
                and tiny_terminal["output_complete"] is True and tiny_terminal["output_durable"] is True
                and tiny_terminal["terminal_publication_confirmed"] is True, "REQUIRED_TRUSTED_TINY_PASS")
            need(tiny_result["protocol"] == h.pin(protocol_raw) and tiny_result["freeze"] == h.pin(freeze_raw),
                 "TINY_SAME_EXACT_FREEZE")
            index = sg.strict_json(raw["INPUTS.private.json"]); bind_index(index, raw, sg, h)
            inputs = Inputs(index, h, counts["io"])
            before_inputs = inputs.all(); artifacts.put_json("INPUTS_BEFORE.json", before_inputs)
            original_result = sg.strict_json(inputs.read("saved", "RESULT.json"))
            need(original_result["passed"] is True and original_result["baseline_worlds_completed"] == 128
                 and original_result["diagnostic_worlds_completed"] == 128
                 and original_result["source_after_complete"] is True
                 and original_result["all_384_inputs_after_complete"] is True, "ORIGINAL_ANTICHAIN_SUCCESS")
            pooled_saved = sg.strict_json(inputs.read("saved", "POOLED_BASELINE.json"))
            eta = F(protocol["fixed_eta"])
            need(pooled_saved["metrics"]["eta"] == str(eta)
                 and pooled_saved["eta_fixed_before_any_local_selection"] is True, "FROZEN_OLD_POOLED_ETA")
            old_pool_saved = ae.rows_pmf(pooled_saved["joint_pmf"], ae.POOL_BITS, ae.MAX_POOL_ATOMS)
            baseline_pool, composite_pool, summed = {}, {}, co.zero()
            for world in index["world_ids"]:
                result.update(phase="one_fixed_composite_per_world", current_world=world)
                blobs = [inputs.read("train", world + "." + ext) for ext in ("json.gz", "fees.json", "npz")]
                g = sg.load_world(*blobs, counts["graph"])
                old, mu0 = saved.baseline(g, inputs.read("saved", "baseline/" + world + ".json"), world, counts["exact"])
                values, indices = saved.suffixes(g, inputs.read("saved", "suffixes/" + world + ".jsonl.gz"),
                    world, index["train_members"][world + ".fees.json"], eta, counts["exact"])
                selected = saved.selections(g, inputs.read("saved", "local_choices/" + world + ".jsonl.gz"),
                    inputs.read("saved", "plans/" + world + ".jsonl.gz"), world, mu0, values, indices, eta, counts["exact"])
                out = co.certify_world(g, values, old, mu0, selected, eta, counts["exact"])
                ae.add_equal_world(baseline_pool, out["old_pmf"], 128, counts["exact"])
                ae.add_equal_world(composite_pool, out["composite_pmf"], 128, counts["exact"])
                co.add_scaled(summed, out["report"]["mean_calls_hinge_change"], F(1, 128), ae.POOL_BITS)
                policy_pin = artifacts.put("policies/" + world + ".u8", out["policy_bytes"])
                artifacts.gzip_lines("occupancy/" + world + ".jsonl.gz", iter(out["occupancy_rows"]))
                artifacts.put_json("worlds/" + world + ".json", {"world": world, **out["report"],
                    "full_policy": policy_pin, "policy_key_order": index["train_members"][world + ".fees.json"],
                    "root_baseline_pmf": ae.pmf_rows(out["old_pmf"]), "root_composite_pmf": ae.pmf_rows(out["composite_pmf"])})
                result["worlds_completed"] += 1
                artifacts.progress({"phase": result["phase"], "world": world, "counts": counts,
                    "cpu_seconds": time.process_time() - cpu, "wall_seconds": time.monotonic() - start})
            report = co.pooled_certificate(baseline_pool, composite_pool, summed, eta, old_pool_saved, counts["exact"])
            artifacts.put_json("POOLED_REPORT.json", report)
            artifacts.gzip_lines("POOLED_COMPOSITE.jsonl.gz", iter(ae.pmf_rows(composite_pool)))
            for key, value in protocol["exact_success_counts"].items():
                group, name = key.split("/", 1)
                need(counts[group][name] == value, "PREDECLARED_COMPLETION_COUNT_" + key)
            need(report["strict_J_certified_on_saved_TRAIN"] is True, "NONEMPTY_SOURCE_TARGET_STRICTNESS")
            result["pooled_report"] = artifacts.files["POOLED_REPORT.json"]
        result["phase"] = "computation_complete_pending_after"
    except BaseException as error:
        result.update(phase="NOT_COMPLETED", error_type=type(error).__name__, error=str(error))
        try:
            artifacts.put("FAILURE.txt", traceback.format_exc().encode())
        except BaseException as write_error:
            result["failure_record_error"] = str(write_error)
    finally:
        signal.alarm(0)
        try:
            after_sources, _ = h.checked_tree(here, freeze)
            need(after_sources == before_sources, "ALL_SOURCES_AFTER")
            need(boot(here / "PROTOCOL.json", sys.argv[2]) == protocol_raw
                 and boot(here / "FREEZE.json", sys.argv[3]) == freeze_raw
                 and boot(here / approval_name, sys.argv[4], 65536) == approval_raw, "CONTROL_AFTER")
            for name, (identity, before_raw) in extra_controls.items():
                need(h.checked_file(here / name, identity) == before_raw, "TINY_EVIDENCE_AFTER")
            h.verify_python(protocol["python_environment"])
            need("numpy" not in sys.modules and "torch" not in sys.modules, "NO_MODEL_IMPORTS")
            artifacts.put_json("SOURCE_AFTER.json", after_sources); result["source_after_complete"] = True
            if mode == "data":
                need(inputs is not None and before_inputs is not None, "INPUTS_WERE_BOUND")
                after_inputs = inputs.all(); need(after_inputs == before_inputs, "ALL_902_INPUTS_AFTER")
                artifacts.put_json("INPUTS_AFTER.json", after_inputs); result["inputs_after_complete"] = True
        except BaseException as error:
            result["after_error"] = {"type": type(error).__name__, "message": str(error)}
        result.update(counts=counts, protocol=h.pin(protocol_raw), freeze=h.pin(freeze_raw),
            cpu_before_finalization_seconds=time.process_time() - cpu,
            wall_before_finalization_seconds=time.monotonic() - start,
            maxrss_KiB_linux=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            finalization_covered_by_hard_cpu_and_outer_timeout=True,
            cost_scope="All parsing, complete exact vectors, two forwards/world, serialization and checks before this timestamp; terminal includes finalization")
        result["passed"] = (result["phase"] == "computation_complete_pending_after"
            and result["source_after_complete"] and result["inputs_after_complete"] and "after_error" not in result)
        result["phase"] = "COMPLETED" if result["passed"] else "NOT_COMPLETED"
        observed_files = artifacts.finish()
        final_raw, manifest_raw = h.json_bytes(result), h.json_bytes({"files": observed_files})
        need(len(final_raw) <= limits["per_file_bytes"] and len(manifest_raw) <= limits["per_file_bytes"]
             and sum(pin["bytes"] for pin in observed_files.values()) + len(final_raw) + len(manifest_raw)
             <= limits["total_output_bytes"], "FINAL_INCLUSIVE_OUTPUT_CAP")
        for name, body in (("MANIFEST.json", manifest_raw), ("RESULT.json", final_raw)):
            with (output / name).open("xb") as stream:
                stream.write(body); stream.flush(); os.fsync(stream.fileno())
    print(json.dumps({"passed": result["passed"], "phase": result["phase"], "result": h.pin(final_raw)}, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
