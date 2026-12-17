"""One create-only, bounded, pure-IR common-CB policy analysis.

Usage: pinned_python run_policy.py EXPECTED_PACKAGE_SOURCE_LOCK_SHA256
This file must itself be pinned by the outer, reviewable execution request.
"""
from collections import defaultdict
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

HERE = Path(__file__).resolve().parent
THREADS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
           "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS")

def need(ok, message):
    if not ok:
        raise ValueError(message)

def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def source_read(path, maximum):
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size <= maximum,
             "bounded regular package source")
        blocks, size = [], 0
        while True:
            block = os.read(fd, min(1024 * 1024, maximum + 1 - size))
            if not block:
                break
            blocks.append(block); size += len(block)
            need(size <= maximum, "bounded package source read")
        stable = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        need(stable(before) == stable(os.fstat(fd)) == stable(path.lstat()),
             "stable package source identity")
        return b"".join(blocks)
    finally:
        os.close(fd)

def package(expected):
    need(len(expected) == 64 and all(c in "0123456789abcdef" for c in expected),
         "outer request full source-lock SHA")
    raw = source_read(HERE / "SOURCE_LOCK.json", 1024 * 1024)
    need(ident(raw)["sha256"] == expected, "pinned package source lock")
    lock = json.loads(raw)
    need(lock["schema"] == "hepta.wsp.r22.t6-cb-policy.source-lock.v1", "package lock schema")
    files = {}
    for name, pin in lock["files"].items():
        need(Path(name).name == name and name != "SOURCE_LOCK.json",
             "flat new source roster")
        content = source_read(HERE / name, 1024 * 1024)
        need(ident(content) == pin, "whole package source pin:" + name)
        files[name] = content
    need({"run_policy.py", "policy_core.py", "retained_io.py", "resume_ir.py", "qualify.py",
          "PROTOCOL.json", "PROTOCOL_V1.json", "PARENT_SOURCE_LOCK.json",
          "PARENT_QUALIFICATION.json", "QUALIFICATION.json"} <= set(files),
         "required qualified continuation package")
    return files, ident(raw)

def module_from_bytes(name, raw):
    need(name not in sys.modules, "fresh own module namespace")
    module = types.ModuleType(name)
    module.__file__ = str(HERE / (name + ".py"))
    sys.modules[name] = module
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    return module

def cgroup_admission(expected):
    lines = Path("/proc/self/cgroup").read_text().splitlines()
    paths = [line.split("::", 1)[1] for line in lines if line.startswith("0::")]
    need(len(paths) == 1, "one cgroup-v2 membership")
    root = Path("/sys/fs/cgroup").resolve()
    leaf = (root / paths[0].lstrip("/")).resolve()
    need(leaf == root or root in leaf.parents, "cgroup membership within mounted tree")
    memory, cpu = [], []
    for node in (leaf, *leaf.parents):
        if node != root and root not in node.parents:
            break
        m = node / "memory.max"
        c = node / "cpu.max"
        if m.is_file():
            text = m.read_text().strip()
            if text != "max":
                memory.append(int(text))
        if c.is_file():
            quota, period = c.read_text().split()
            if quota != "max":
                cpu.append(F(int(quota), int(period)))
        if node == root:
            break
    need(memory and min(memory) <= expected["memory_max_bytes"],
         "outer task must enforce finite memory.max no greater than frozen cap")
    need(cpu and min(cpu) <= F(expected["cpu_quota_percent"], 100),
         "outer task must enforce finite CPU quota no greater than frozen cap")
    return {"effective_memory_max_bytes": min(memory),
            "effective_cpu_cores_exact": str(min(cpu)), "cgroup_path": paths[0]}

def main(expected):
    start, cpu_start = time.monotonic(), time.process_time()
    os.umask(0o077)
    sys.dont_write_bytecode = True
    sys.set_int_max_str_digits(10000)
    files, package_pin = package(expected)
    io = module_from_bytes("retained_io", files["retained_io.py"])
    core = module_from_bytes("policy_core", files["policy_core.py"])
    resume = module_from_bytes("resume_ir", files["resume_ir.py"])
    protocol = io.parse(files["PROTOCOL.json"])
    previous = io.parse(files["PROTOCOL_V1.json"])
    prior = protocol["continuation"]
    need(ident(files["PROTOCOL_V1.json"]) == prior["prior_protocol"]
         and ident(files["PARENT_SOURCE_LOCK.json"]) == prior["prior_source_lock"]
         and ident(files["PARENT_QUALIFICATION.json"]) == prior["prior_qualification"],
         "exact published v1 protocol/source/qualification")
    parent_lock = io.parse(files["PARENT_SOURCE_LOCK.json"])
    need(all(ident(files[name]) == parent_lock["files"][name]
             for name in ("policy_core.py", "retained_io.py")),
         "unchanged v1 exact policy core and original302 reader")
    resume.validate_amendment(protocol, previous, prior)
    qualification = io.parse(files["QUALIFICATION.json"])
    need(qualification["status"] == "PASS" and
         qualification["source_sha256"] ==
         {name: ident(files[name])["sha256"]
          for name in ("policy_core.py", "retained_io.py", "resume_ir.py", "run_policy.py",
                       "qualify.py", "PROTOCOL.json", "PROTOCOL_V1.json",
                       "PARENT_SOURCE_LOCK.json", "PARENT_QUALIFICATION.json")} and
         qualification["scientific_input_files_read"] == 0 and
         qualification["model_calls"] == 0,
         "qualification bound to this exact source, no actual input")
    exe = protocol["execution"]
    need(sys.version_info[:3] == (3, 12, 16) and sys.byteorder == "little",
         "frozen original Python and little-endian word parser")
    original = io.source_bundle(protocol["original_source"]["directory"], protocol)
    python_pin = io.parse(original["vendor/RUNTIME_BINDING.json"])["python"]
    need(Path(sys.executable).resolve() == Path(exe["python_path"]).resolve()
         and python_pin["sha256"] == exe["python_sha256"], "fixed interpreter identity")
    io.read_bound(python_pin["path"], {k: python_pin[k] for k in ("bytes", "sha256")},
                  32 * 1024 * 1024)
    os.sched_setaffinity(0, set(exe["cpu_affinity"]))
    need(os.sched_getaffinity(0) == set(exe["cpu_affinity"])
         and all(os.environ.get(k) == "1" for k in THREADS), "frozen CPU/thread intent")
    for kind, want in (
        (resource.RLIMIT_AS, (exe["address_space_bytes"], exe["address_space_bytes"])),
        (resource.RLIMIT_CPU, (exe["cpu_soft_seconds"], exe["cpu_hard_seconds"])),
        (resource.RLIMIT_FSIZE, (protocol["caps"]["output_file_bytes"],) * 2),
        (resource.RLIMIT_CORE, (0, 0)),
    ):
        old = resource.getrlimit(kind)
        need(old[1] == resource.RLIM_INFINITY or old[1] >= want[1],
             "do not raise inherited finite resource hard limit")
        resource.setrlimit(kind, want)
    current_nice = os.getpriority(os.PRIO_PROCESS, 0)
    if current_nice < exe["nice"]:
        os.nice(exe["nice"] - current_nice)
    resources = cgroup_admission(exe)
    out = Path(protocol["output_directory"])
    need(out.is_absolute() and out.parent.resolve() == out.parent, "owned output parent")
    fs = os.statvfs(out.parent)
    need(fs.f_bavail * fs.f_frsize >= exe["minimum_free_output_bytes"], "free output reserve")
    def alarm(*_):
        raise TimeoutError("frozen finalization alarm")
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(exe["alarm_seconds"])
    def check():
        if time.monotonic() - start > exe["science_seconds"]:
            raise TimeoutError("frozen scientific wall cap")
    snapshot = out / "frozen_original"
    modules = io.bind_modules(original, snapshot)
    evidence = modules["common"].Evidence(out)  # Refuses every existing output directory.
    counts, phase = defaultdict(int), "source admission"
    try:
        evidence.save("STARTED.json", {
            "package_source_lock": package_pin, "protocol": ident(files["PROTOCOL.json"]),
            "original_source_lock": ident(original["SOURCE_LOCK.json"]),
            "prepared_only_source_flag": protocol["preparation_only"],
            "actual_execution_explicitly_started": True, "new_holdout": False,
            "original_input_writes": 0, "production_writes": 0,
        })
        for name, raw in sorted(original.items()):
            evidence.raw("frozen_original/" + name, raw)
        for name, raw in sorted(files.items()):
            evidence.raw("frozen_package/" + name, raw)
        evidence.save("RESOURCE_ADMISSION.json", resources)
        phase = "sealed v1 IR import without original302 reread"
        evidence.save("SEALED_IR_IMPORT_STARTED.json", {
            "prior_complete": prior["prior_complete"], "prior_job": prior["prior_job_id"],
            "original302_reads_before_positive_witness": 0, "new_model_calls": 0})
        ir, prior_root_records, prior_hidden, topology, statistics, provenance = resume.read_prior(
            protocol, io, core, modules["terminal_substitution"], counts, check, evidence.raw)
        evidence.save("SEALED_IR_IMPORT_COMPLETE.json", {
            "prior_complete": prior["prior_complete"], "prior_manifest": prior["prior_manifest"],
            "all64_root_coefficients_reconstructed": True, "original302_input_reads": 0,
            "positive_occurrences": ir["positive_occurrence_count"],
            "active_classes": len(ir["active_classes"]),
            "post_topology8to10_resource_revision": True, "scientific_gates_changed": False})
        evidence.save("RATIONAL_STATISTICS.json", statistics)
        evidence.save("NATIVE_AGGREGATE_FIXTURE.json",
                      resume.native_aggregate_fixture(ir, provenance, core, protocol["caps"]))
        phase = "topology cap before policy enumeration"
        evidence.save("TOPOLOGY.json", core.jsonable(topology))
        component_manifest = []
        def emit_component(part):
            check()
            item = {k: v for k, v in part.items() if k != "options"}
            chunks, current, length, ledger = [], [], 0, hashlib.sha256()
            for option in part["options"]:
                raw = modules["common"].canonical(core.jsonable(option)) + b"\n"
                need(len(raw) <= protocol["caps"]["option_chunk_bytes"],
                     "one local option within output chunk cap")
                if current and length + len(raw) > protocol["caps"]["option_chunk_bytes"]:
                    name = f"private/components/{part['index']:03d}/options_{len(chunks):03d}.jsonl"
                    chunks.append({"file": name, **evidence.raw(name, b"".join(current))})
                    current, length = [], 0
                current.append(raw); length += len(raw); ledger.update(raw)
            if current:
                name = f"private/components/{part['index']:03d}/options_{len(chunks):03d}.jsonl"
                chunks.append({"file": name, **evidence.raw(name, b"".join(current))})
            item.update(feasible_options=len(part["options"]),
                        all_option_records_sha256=ledger.hexdigest(), option_chunks=chunks)
            evidence.save(f"components/{part['index']:03d}.json", core.jsonable(item))
            component_manifest.append(item)
        if topology["status"] == "TOPOLOGY_CAP":
            analysis = {"status": "TOPOLOGY_CAP", "strict_improvement_possible": None,
                        "policy_optimum": None, "witness": None,
                        "weight_representability": None, "local_search_complete": False}
        else:
            phase = "complete bounded local exact policy enumeration"
            parts, work = core.enumerate_components(
                ir, topology, protocol["caps"], check, emit_component)
            counts.update(work)
            phase = "bounded exact four-group master"
            analysis = core.master(parts, protocol["caps"], check)
            counts["master_combinations_examined"] = analysis["master_combinations_examined"]
            counts["independent_argmax_corner_checks"] = analysis["independent_argmax_corner_checks"]
            if analysis.get("development_gate") is True:
                phase = "original302 reread only for independent positive-policy validation"
                evidence.save("ORIGINAL302_POSITIVE_WITNESS_VALIDATION_STARTED.json", {
                    "new_model_calls": 0, "roles": 302, "bytes": 202684069,
                    "reason": "Independently verify positive abstract policy against original inputs"})
                worlds, classes = io.load_worlds(
                    original, snapshot, modules, protocol, counts, check, evidence.save)
                original_ir = core.build_ir(
                    worlds, modules["terminal_substitution"], protocol["caps"], check)
                need([core.export_root(r) for r in original_ir["roots"]] == prior_root_records
                     and classes.export_active(original_ir["active_classes"]) ==
                     prior_hidden["active_classes"],
                     "fresh original302 reconstruction exactly equals imported v1 IR/hidden")
                phase = "unchanged original full64 positive-policy validation"
                validated = io.validate_witness(
                    worlds, original_ir, analysis["witness"], modules, check)
                gate = validated["gate"]
                need(gate["development_gate"] is True and
                     F(gate["equal_weight64_mean_delta_exact"]) == analysis["policy_optimum"],
                     "independent original gate and exact primary optimum")
                need(tuple(F(gate["groups"][g]["mean_delta_primary_exact"])
                           for g in core.GROUPS) == tuple(analysis["group_deltas"]),
                     "independent four group deltas")
                evidence.save("private/JOINT_POLICY_WITNESS.json", validated)
                counts["independent_positive_policy_root_replays"] = 64
                analysis["independent_original_gate_passed"] = True
        phase = "final source and scope verification"
        check()
        need(io.source_bundle(protocol["original_source"]["directory"], protocol) == original,
             "original frozen source bytes unchanged")
        need(package(expected)[0] == files, "new qualified package bytes unchanged")
        need(not any(n in sys.modules for n in io.FORBIDDEN_IMPORTS),
             "no hidden model/numeric execution")
        evidence.save("POLICY_ANALYSIS.json", core.jsonable(analysis))
        result = {
            "schema": "hepta.wsp.r22.t6-common-cb-policy-result.v2",
            "status": analysis["status"], "policy_analysis": core.jsonable(analysis),
            "source_lock": package_pin, "protocol": ident(files["PROTOCOL.json"]),
            "original_source_lock": ident(original["SOURCE_LOCK.json"]),
            "sealed_IR_import_complete": True, "old_root_laws_verified_in_v1": 64,
            "original302_roles_read_this_attempt": counts.get("input_reads_completed", 0),
            "prior_complete": prior["prior_complete"], "post_topology_resource_revision": True,
            "active_classes": len(ir["active_classes"]),
            "T6_classes_in_sealed_v1": protocol["dataset"]["T6_classes_expected"],
            "positive_occurrences": ir["positive_occurrence_count"],
            "topology": core.jsonable(topology), "local_components": core.jsonable(component_manifest),
            "new_model_calls": 0, "new_neural_decodes": 0,
            "new_graphs": 0, "new_DP_calls": 0, "new_occupancy_calls": 0,
            "weight_edit_executed": False, "weight_representability": None,
            "production_adoption": False, "new_holdout": False,
            "root_risk_and_development_only": True, "counts": dict(counts),
            "scientific_seconds": time.monotonic() - start,
            "cpu_seconds": time.process_time() - cpu_start,
            "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        }
        complete = evidence.complete(result)
        print(json.dumps({"status": result["status"], "complete": complete,
                          "result": evidence.files["RESULTS.json"],
                          "counts": dict(counts), "seconds": result["scientific_seconds"]},
                         sort_keys=True), flush=True)
    except BaseException as error:
        failure = {"status": "FAILED_OR_INCOMPLETE_NO_NEGATIVE_POLICY_CLAIM",
                   "phase": phase, "error_type": type(error).__name__, "error": str(error),
                   "traceback": traceback.format_exc(), "counts": dict(counts),
                   "new_model_calls": 0, "production_writes": 0,
                   "scientific_seconds": time.monotonic() - start,
                   "complete_policy_search": False, "automatic_retry": False}
        if isinstance(error, core.CapExceeded):
            failure["cap"] = {"name": error.name, "observed": error.observed,
                              "maximum": error.maximum}
        try:
            evidence.save("FAILED.json", failure)
        except BaseException as write_error:
            failure["failure_receipt_write_error"] = str(write_error)
        print(json.dumps(failure, sort_keys=True), flush=True)
        raise
    finally:
        signal.alarm(0)

if __name__ == "__main__":
    need(not sys.flags.optimize, "qualification and real runner reject Python -O")
    need(len(sys.argv) == 2, "one prepublished exact package source-lock SHA is required")
    main(sys.argv[1])

