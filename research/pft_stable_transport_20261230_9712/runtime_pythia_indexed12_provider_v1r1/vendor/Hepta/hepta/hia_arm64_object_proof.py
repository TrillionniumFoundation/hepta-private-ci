"""Explicit Agent adapter for the independently modeled supplied ARM64 object.

The public CLI is an installed, source-bound resource. Original owner reports,
streams and SMT2 files remain raw artifacts; a compact projection is never an
execution capability. No object is emitted, linked, loaded or executed here.
"""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import importlib
import json
import math
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import time

from . import clang_capture
from .hia_agent_store import _agent_resource_path, digest, reject
from . import hia_arm64_object_validation as validator
from .hia_arm64_object_format import bind_arm64_scalar_object, TARGETS

PROFILE = validator.PROFILE
METHOD = "arm64-scalar-supplied-object-smt-v1"
SERVICE_PROFILE = "hia.agent.arm64.scalar-supplied-object.v1"
CHECKER = "hepta.hia_arm64_object_validation._validate"
DOMAIN = (SERVICE_PROFILE + ": exact retained primitive-v8 Core and one supplied ARM64 scalar object; "
          "all-input full-x0 result equivalence, initialized private-frame accesses, integer saved state "
          "and normal return under explicit caller and independent model/solver assumptions. "
          "No final executable, loaded bytes, complete ISA/ABI or execution authority is established.")
PROPERTY = ("The identified independent Core/A64/object models establish full zero-extended x0 equivalence, "
            "modeled private-stack bounds/initialization, saved integer state and normal return for this "
            "exact supplied unsigned scalar object under the explicit caller assumptions.")
OBLIGATIONS = (
    ("caller_precondition_is_satisfiable", "sat"),
    ("stack_accesses_within_owned_initialized_frame", "unsat"),
    ("integer_callee_state_and_sp_preserved", "unsat"),
    ("complete_straight_line_returns_to_restored_lr", "unsat"),
    ("full_x0_equals_zero_extended_core_result", "unsat"),
)
CLAIMS = {"core_result_equivalent": True, "bounded_private_stack_only": True,
          "integer_callee_state_preserved": True, "finite_normal_return": True,
          "nonvacuous_caller_precondition": True}
MAX_DOCUMENT_BYTES = 36 * 1024 * 1024
MAX_RETAINED_BYTES = 128 * 1024 * 1024
RAW_KIND = "arm64-object-proof-raw"
CLI_RESOURCE = "tools/check_hia_arm64_scalar_object.py"


def _require(condition, message):
    if not condition:
        reject("E_HIA_PROOF_SCOPE", message, "verification")


def _json(data):
    _require(type(data) is bytes and 0 < len(data) <= MAX_DOCUMENT_BYTES,
             "ARM owner document exceeds its bounded raw capture")
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate owner document key")
            result[key] = value
        return result
    def constant(value):
        raise ValueError("nonfinite owner document value: " + value)
    return json.loads(data.decode("utf-8"), object_pairs_hook=pairs, parse_constant=constant)


def import_locations():
    root = Path(validator.__file__).resolve().parent
    return {"hepta": str(root / "__init__.py"),
            **{"hepta." + name: str(root / (name + ".py")) for name in
               ("clang_capture", "hia_arm64_object_validation", "hia_arm64_object_format", "hia_arm64_object_machine")}}


def source_identity(budget=None):
    budget = validator.Budget() if budget is None else budget
    cli = _agent_resource_path(CLI_RESOURCE).resolve(strict=True)
    capture = lambda path: validator.capture_regular(path, 8 * 1024 * 1024, budget)
    checker = validator._checker_identity(budget)
    capture_path = Path(clang_capture.__file__).resolve()
    owner = {"tool": capture(cli), "process_capture": capture(capture_path),
             "validation_owner_helpers": capture(Path(validator.__file__).resolve())}
    helper = ("windows_capture.py" if os.name == "nt" else
              "darwin_capture.py" if sys.platform == "darwin" else None)
    if helper is not None:
        owner["platform_process_capture"] = {
            "file": helper, **capture(capture_path.with_name(helper))}
    return {"checker": checker, "owner": owner,
            "adapter": capture(Path(__file__).resolve()), "cli_path": str(cli),
            "import_locations": import_locations()}


def solver_projection(snapshot):
    if snapshot is None:
        return None
    _require(type(snapshot) is dict and snapshot.get("name") == "Z3"
             and snapshot.get("version") == validator.PINNED_Z3_VERSION,
             "ARM proof requires the original pinned solver identity")
    return {"name": snapshot["name"], "version": snapshot["version"],
            "binding_sha256": digest(snapshot["binding_files"]),
            "library_sha256": snapshot["library"]["sha256"]}


def compact_validation(value):
    if value is None:
        return None
    result = deepcopy(value)
    for row in result.get("obligations", []):
        row.pop("smt2", None)
    return result


def _raw_file(path, budget):
    budget.check()
    _require(not path.is_symlink() and path.is_file(), "ARM proof capture is not an ordinary file")
    if path.stat().st_size:
        return validator.capture_regular(path, MAX_DOCUMENT_BYTES, budget, retain=True)[0]
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | getattr(os, "O_NOFOLLOW", 0))
    try:
        before = os.fstat(fd)
        _require(stat.S_ISREG(before.st_mode) and before.st_size == 0 and os.read(fd, 1) == b"",
                 "empty ARM proof capture changed")
        after = os.fstat(fd)
        _require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                 (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                 "empty ARM proof capture identity changed")
    finally:
        os.close(fd)
    budget.check()
    return b""


def _bind_owner(records, evidence):
    """Bind actual public stdout/exit to its original owner and child files."""
    binding, owner, identity = (evidence[key] for key in ("artifact_binding", "owner", "source_identity"))
    _require(owner.get("leader_reaped") is True and owner.get("cleanup_confirmed") is True
             and owner.get("returncode") in {0, 1}, "ARM public CLI terminal is not complete")
    attempt_bytes = records["owner/attempt.json"]
    stdout = _json(records["outer.stdout"])
    attempt = _json(attempt_bytes)
    worker_bytes = records["owner/worker.json"]
    worker = _json(worker_bytes)
    request = _json(records["owner/request.json"])
    workspace = Path(owner["workspace"])
    expected_argv = [sys.executable, "-B", identity["cli_path"],
        "--source", str(workspace / "source.core.hepta"), "--object", str(workspace / "candidate.o"),
        "--target", binding["target"], "--output", str(workspace / "owner"),
        "--timeout-ms", str(owner["internal_timeout_ms"]),
        "--source-sha256", binding["input_sha256"], "--object-sha256", binding["object_sha256"]]
    _require(owner.get("argv") == expected_argv and stdout.get("output") == str(workspace / "owner")
             and stdout.get("receipt_sha256") == sha256(attempt_bytes).hexdigest(),
             "ARM public CLI argv or stdout receipt differs from its actual attempt bytes")
    _require(attempt.get("schema") == "hepta.hia.arm64-scalar-object-check.v1"
             and worker.get("schema") == "hepta.hia.arm64-scalar-object-worker.v1"
             and attempt.get("target") == binding["target"]
             and attempt.get("timeout_ms") == owner["internal_timeout_ms"]
             and 100 <= owner["internal_timeout_ms"] <= 15000
             and attempt.get("owner_before") == identity["owner"]
             and attempt.get("owner_after") == identity["owner"]
             and attempt.get("import_locations") == identity["import_locations"]
             and worker.get("import_locations") == identity["import_locations"],
             "ARM owned entry, imported implementation or internal budget differs")
    _require(attempt.get("finality") == {"requires_command_exit_zero": True,
             "requires_stdout_receipt_sha256_match": True, "isolated_file_is_execution_authority": False}
             and all(attempt.get(key) is False for key in ("compiler_invoked", "linker_invoked",
                 "native_execution_observed", "adopted", "final_image_checked", "loaded_image_checked")),
             "ARM owner exceeded its supplied-object authority")
    process = attempt.get("process", {})
    _require(process.get("started") is True and process.get("launch_state") == "completed"
             and process.get("leader_reaped") is True and process.get("cleanup_confirmed") is True
             and process.get("detached_descendant_containment") is False
             and process.get("argv") == [sys.executable, "-B", identity["cli_path"], "--worker"]
             and attempt.get("worker_report") == {"bytes": len(worker_bytes),
                  "sha256": sha256(worker_bytes).hexdigest(), "path": "worker.json"},
             "ARM worker was not the original bounded, reaped child")
    for name in ("stdout", "stderr"):
        data = records["owner/worker." + name]
        _require(process.get(name) == {"bytes": len(data), "sha256": sha256(data).hexdigest(),
                                      "total_bytes": len(data)}, "ARM worker capture bytes differ")
    _require(request.get("source") == str(workspace / "source.core.hepta")
             and request.get("object") == str(workspace / "candidate.o")
             and request.get("output") == str(workspace / "owner")
             and request.get("target") == binding["target"]
             and request.get("timeout_ms") == owner["internal_timeout_ms"]
             and request.get("expected_sha256") == {"source": binding["input_sha256"], "object": binding["object_sha256"]},
             "ARM child request differs from the supplied object and Core pins")
    for kind, filename, expected in (("source", "source.core.hepta", binding["input_sha256"]),
                                      ("object", "candidate.o", binding["object_sha256"])):
        data = records["owner/" + filename]
        _require(data == records[filename] and sha256(data).hexdigest() == expected,
                 "ARM immutable input snapshot differs")
        value = {"bytes": len(data), "sha256": expected, "snapshot": filename}
        _require(attempt.get("inputs", {}).get(kind) == value and worker.get("inputs", {}).get(kind) == value,
                 "ARM owner/worker input capture identity differs")
    _require(stdout.get("inputs") == attempt.get("inputs")
             and stdout.get("ok") is attempt.get("ok") and stdout.get("status") == attempt.get("status")
             and owner["returncode"] == (0 if attempt.get("ok") is True else 1)
             and type(stdout.get("elapsed_seconds")) in (int, float)
             and math.isfinite(stdout["elapsed_seconds"])
             and 0 <= stdout["elapsed_seconds"] < owner["internal_timeout_ms"] / 1000,
             "late or inconsistent ARM public CLI terminal cannot approve")
    validation = attempt.get("validation")
    _require(type(validation) is dict and worker.get("validation") == validation
             and worker.get("ok") is attempt.get("ok") and worker.get("status") == attempt.get("status")
             and process.get("returncode") == (0 if worker.get("ok") is True else 1),
             "ARM owner and original worker model result differ")
    _require(compact_validation(validation) == evidence.get("validation"),
             "ARM compact projection differs from its original owner bytes")
    return validation


def _retain(store, workspace, budget, evidence):
    records, total = {}, 0
    paths = []
    for path in workspace.rglob("*"):
        _require(not path.is_symlink(), "ARM proof capture contains a symbolic link")
        if not path.is_dir():
            paths.append(path)
    paths.sort()
    _require(len(paths) <= 64, "ARM proof capture exceeds its file count bound")
    for path in paths:
        name = path.relative_to(workspace).as_posix()
        data = _raw_file(path, budget)
        total += len(data)
        _require(total <= MAX_RETAINED_BYTES, "ARM proof capture exceeds its total byte bound")
        ref = store.put(data, RAW_KIND)
        evidence["raw_artifacts"].append({"name": name, "bytes": len(data),
                                          "sha256": sha256(data).hexdigest(), "artifact": ref})
        records[name] = data
        budget.check()
        if name.startswith("owner/queries/") and name.endswith(".smt2"):
            evidence["queries"].append({"name": Path(name).name, "bytes": len(data),
                                        "sha256": sha256(data).hexdigest(), "artifact": ref})
    evidence["retention_complete"] = True
    return records


def run(store, core_bytes, object_bytes, binding, *, timeout_ms, budget=None):
    """Invoke the actual packaged public CLI once within the remaining context."""
    evidence = {"method": METHOD, "profile": PROFILE, "service_profile": SERVICE_PROFILE,
                "artifact_binding": deepcopy(binding), "source_identity": None, "checker_sha256": None,
                "solver": None, "validation": None, "raw_artifacts": [], "queries": [],
                "retention_complete": False, "deadline_met": False,
                "owner": {"started": False, "leader_reaped": False, "cleanup_confirmed": False,
                          "terminal_accepted": False, "detached_descendant_containment": False}}
    status, reason, workspace = "unknown", "ARM validation did not obtain an original terminal result", None
    try:
        if type(timeout_ms) is not int or timeout_ms < 7500:
            raise validator.ValidationDeadline("less than the owned CLI startup/cleanup/publication reserve remains")
        if budget is None:
            budget = validator.Budget(min(timeout_ms, 60000))
        budget.check()
        identity = source_identity(budget)
        evidence.update(source_identity=identity, checker_sha256=digest(identity))
        _require(type(core_bytes) is bytes and sha256(core_bytes).hexdigest() == binding["input_sha256"]
                 and type(object_bytes) is bytes and sha256(object_bytes).hexdigest() == binding["object_sha256"],
                 "ARM launch bytes differ from the retained candidate/object binding")
        workspace = Path(tempfile.mkdtemp(prefix="arm64-object-proof-", dir=store.root))
        (workspace / "source.core.hepta").write_bytes(core_bytes)
        (workspace / "candidate.o").write_bytes(object_bytes)
        internal = min(15000, budget.remaining_ms() - 3750)
        if internal < 3500:
            raise validator.ValidationDeadline("no complete original CLI deadline remains")
        argv = [sys.executable, "-B", identity["cli_path"], "--source", str(workspace / "source.core.hepta"),
                "--object", str(workspace / "candidate.o"), "--target", binding["target"],
                "--output", str(workspace / "owner"), "--timeout-ms", str(internal),
                "--source-sha256", binding["input_sha256"], "--object-sha256", binding["object_sha256"]]
        owner = evidence["owner"]
        owner.update(argv=argv, workspace=str(workspace), internal_timeout_ms=internal,
                     deadline_monotonic=budget.deadline, started=None, launch_state="requested")
        outer_timeout = min(internal / 1000 + 0.5, budget.remaining_ms() / 1000 - 3.25)
        if outer_timeout <= 0:
            raise validator.ValidationDeadline("outer CLI deadline exhausted before launch")
        owner.update(timeout_seconds=outer_timeout, cleanup_budget_seconds=3.0)
        started = time.monotonic()
        try:
            completed = clang_capture.run_bounded(argv, cwd=str(workspace),
                timeout=outer_timeout, stdout_limit=65536, stderr_limit=131072)
        except Exception as exc:
            failure = getattr(exc, "capture", None)
            if failure is not None:
                (workspace / "outer.stdout").write_bytes(failure.stdout)
                (workspace / "outer.stderr").write_bytes(failure.stderr)
                owner.update(returncode=failure.returncode, capture_error=getattr(exc, "code", None),
                    stdout_total_bytes=failure.stdout_total_bytes, stderr_total_bytes=failure.stderr_total_bytes)
            raise
        owner.update(started=True, launch_state="completed", returncode=completed.returncode,
                     elapsed_seconds=time.monotonic() - started, leader_reaped=True, cleanup_confirmed=True)
        (workspace / "outer.stdout").write_bytes(completed.raw_stdout if completed.raw_stdout is not None else completed.stdout.encode())
        (workspace / "outer.stderr").write_bytes(completed.raw_stderr if completed.raw_stderr is not None else completed.stderr.encode())
        records = _retain(store, workspace, budget, evidence)
        attempt = _json(records["owner/attempt.json"])
        evidence["validation"] = compact_validation(attempt.get("validation"))
        validation = _bind_owner(records, evidence)
        owner["terminal_accepted"] = True
        if source_identity(budget) != identity:
            raise RuntimeError("ARM adapter/checker/CLI source identity changed before proof publication")
        if validation.get("solver_before") == validation.get("solver_after"):
            evidence["solver"] = solver_projection(validation.get("solver_before"))
        status = {"smt_validated_not_executed": "proved", "refuted": "refuted",
                  "unsupported": "unsupported"}.get(validation.get("status"), "unknown")
        reason = None if status == "proved" else validation.get("error", {}).get("message", validation.get("status", "unknown"))
        budget.check()
    except Exception as exc:
        status, reason = "unknown", type(exc).__name__ + ": " + str(exc)
        evidence["owner"]["terminal_accepted"] = False
        if workspace is not None and budget is not None and not evidence["retention_complete"]:
            try:
                # Continue only in the original remaining deadline; never restart an owner.
                if not evidence["raw_artifacts"]:
                    _retain(store, workspace, budget, evidence)
            except Exception as retention:
                evidence["retention_error"] = type(retention).__name__ + ": " + str(retention)
    if workspace is not None:
        complete = evidence["owner"]["cleanup_confirmed"] and evidence["retention_complete"]
        evidence["owner"]["workspace_retained"] = not complete
        if complete:
            try:
                shutil.rmtree(workspace)
            except OSError as exc:
                evidence["owner"]["workspace_retained"] = True
                evidence["workspace_cleanup_error"] = str(exc)
                status, reason = "unknown", "ARM proof workspace cleanup did not complete"
    if budget is not None:
        evidence["deadline_met"] = time.monotonic() < budget.deadline
        if not evidence["deadline_met"]:
            status, reason = "unknown", "the frozen proof deadline expired before publication"
    evidence["outcome"] = status
    if reason is not None:
        evidence["reason"] = reason
    return status, DOMAIN, evidence


def check_retained(store, evidence, binding, object_bytes, *, budget=None):
    """Read original raw files and queries; do not execute a second validator."""
    budget = validator.Budget() if budget is None else budget
    budget.check()
    _require(evidence.get("artifact_binding") == binding, "retained ARM proof subject binding differs")
    rows = evidence.get("raw_artifacts")
    _require(type(rows) is list and len(rows) <= 64, "ARM raw proof inventory is invalid")
    records, total = {}, 0
    for row in rows:
        budget.check()
        _require(type(row) is dict and set(row) == {"name", "bytes", "sha256", "artifact"}
                 and type(row["name"]) is str and row["name"] not in records,
                 "ARM raw proof artifact inventory repeats or omits identity fields")
        data, _ = store.get(row["artifact"], kind=RAW_KIND)
        total += len(data)
        _require(total <= MAX_RETAINED_BYTES and len(data) == row["bytes"]
                 and sha256(data).hexdigest() == row["sha256"], "ARM raw proof bytes differ")
        records[row["name"]] = data
        budget.check()
    validation = evidence.get("validation")
    if evidence.get("owner", {}).get("terminal_accepted") is True:
        raw_validation = _bind_owner(records, evidence)
        _require(compact_validation(raw_validation) == validation, "ARM compact model changed")
        current = source_identity(budget)
        _require(evidence.get("source_identity") == current, "retained ARM owner implementation changed")
        if "object_binding" in validation:
            parsed = bind_arm64_scalar_object(object_bytes, binding["entry_symbol"], binding["target"])
            _require(validation["object_binding"] == parsed.binding,
                     "ARM supplied object layout differs from its original model binding")
            budget.check()
    else:
        _require(evidence.get("outcome") == "unknown", "nonterminal ARM evidence cannot establish a result")
    queries = evidence.get("queries")
    _require(type(queries) is list and len(queries) <= 5, "ARM original query list is invalid")
    reports = [] if validation is None else validation.get("obligations", [])
    if evidence.get("owner", {}).get("terminal_accepted") is True:
        _require(len(queries) == len(reports), "ARM original query count differs")
    for index, query in enumerate(queries):
        budget.check()
        _require(type(query) is dict and set(query) == {"name", "bytes", "sha256", "artifact"},
                 "ARM query reference is invalid")
        data, _ = store.get(query["artifact"], kind=RAW_KIND)
        _require(records.get("owner/queries/" + query["name"]) == data
                 and sha256(data).hexdigest() == query["sha256"] and len(data) == query["bytes"],
                 "ARM original SMT2 artifact bytes differ")
        if evidence.get("owner", {}).get("terminal_accepted") is True:
            report = reports[index]
            _require(report.get("query_file") == query["name"]
                     and report.get("smt2_sha256") == query["sha256"] and report.get("bytes") == len(data)
                     and raw_validation["obligations"][index].get("smt2", "").encode() == data,
                     "ARM SMT2 differs from the original owner result")
    budget.check()


def consume(status, subject, evidence, *, budget=None):
    """Check the compact conclusion; the service separately consumes every raw artifact."""
    budget = validator.Budget() if budget is None else budget
    budget.check()
    _require(type(evidence) is dict and evidence.get("method") == METHOD
             and evidence.get("profile") == PROFILE and evidence.get("service_profile") == SERVICE_PROFILE
             and evidence.get("outcome") == status, "ARM proof method, profile or status differs")
    binding = evidence.get("artifact_binding", {})
    _require(type(binding) is dict and binding.get("candidate_core_sha256") == subject["candidate_core_sha256"]
             and binding.get("candidate") == subject["candidate"]
             and binding.get("native_artifact") == subject["native_artifact"]
             and binding.get("build_receipt") == subject["build_receipt"]
             and binding.get("target") in TARGETS and binding.get("output_kind") == "object"
             and binding.get("foreign_buffer_exports") == []
             and binding.get("hosted_scalar_object_proof_profile") == PROFILE,
             "ARM proof belongs to different exact candidate, object, build or target")
    _require(status in {"proved", "refuted", "unknown", "unsupported"}, "invalid ARM proof outcome")
    validation = evidence.get("validation")
    if status in {"unknown", "unsupported"}:
        _require(type(evidence.get("reason")) is str and bool(evidence["reason"]),
                 "incomplete ARM proof lacks its original reason")
    if validation is None:
        _require(status == "unknown" and evidence.get("solver") is None,
                 "absent ARM model result cannot establish a conclusion")
        return METHOD
    _require(type(validation) is dict and validation.get("schema") == validator.SCHEMA
             and validation.get("profile") == PROFILE and validation.get("target") == binding["target"]
             and validation.get("input_sha256") == binding["input_sha256"]
             and validation.get("object_sha256") == binding["object_sha256"]
             and validation.get("assumptions") == list(validator.ASSUMPTIONS),
             "ARM compact model differs from the actual supplied input identity")
    rows = validation.get("obligations")
    _require(type(rows) is list and 0 <= len(rows) <= 5 and all(type(row) is dict for row in rows)
             and tuple((row.get("name"), row.get("expected")) for row in rows) == OBLIGATIONS[:len(rows)],
             "ARM obligation names, order or expected outcomes differ")
    for index, row in enumerate(rows, 1):
        _require(row.get("query_file") == f"{index:02d}-{row['name']}.smt2"
                 and type(row.get("smt2_sha256")) is str and len(row["smt2_sha256"]) == 64
                 and "smt2" not in row, "ARM compact query identity is invalid")
    if status not in {"proved", "refuted"}:
        _require(status == "unknown" or validation.get("status") == "unsupported",
                 "unsupported ARM outcome contradicts its model result")
        return METHOD
    identity = source_identity(budget)
    _require(evidence.get("source_identity") == identity and evidence.get("checker_sha256") == digest(identity)
             and validation.get("checker_before") == identity["checker"]
             and validation.get("checker_after") == identity["checker"],
             "ARM checker or owned CLI source identity changed")
    solver = validator._solver_identity(importlib.import_module("z3"), budget)
    _require(validation.get("solver_before") == solver and validation.get("solver_after") == solver
             and evidence.get("solver") == solver_projection(solver), "ARM solver file identity changed")
    _require(validation.get("core_sha256") == binding["candidate_core_sha256"]
             and evidence.get("deadline_met") is True
             and evidence.get("owner", {}).get("terminal_accepted") is True,
             "late or nonterminal ARM result cannot establish refinement or refutation")
    scope = validation.get("scope", {})
    _require(scope == {"supplied_object_only": True, "re_emission_used": False,
                      "final_image_checked": False, "loaded_image_checked": False,
                      "native_execution_observed": False, "adopted": False,
                      "whole_isa_proved": False, "whole_abi_proved": False, "fp_simd_proved": False,
                      "lean_kernel_proved": False, "loaded_python_correspondence_proved": False,
                      "mcp_arm_proof_enabled": False}, "standalone ARM model scope was broadened")
    _require(rows and rows[0].get("result") == "sat", "ARM caller precondition is not established satisfiable")
    witness = rows[0].get("witness", {})
    _require(set(witness) == {"sp", *("x" + str(i) for i in range(31))}
             and all(type(value) is int and 0 <= value < 1 << 64 for value in witness.values())
             and 576 <= witness["sp"] <= (1 << 64) - 16 and witness["sp"] % 16 == 0
             and witness["x30"] != 0 and witness["x30"] % 4 == 0,
             "ARM nonvacuity witness is incomplete or outside its caller precondition")
    if status == "proved":
        _require(validation.get("ok") is True and validation.get("status") == "smt_validated_not_executed"
                 and validation.get("claims") == CLAIMS and len(rows) == 5
                 and all(row.get("result") == row["expected"] for row in rows)
                 and evidence["owner"].get("returncode") == 0,
                 "incomplete or failing ARM obligations cannot establish refinement")
    else:
        _require(validation.get("ok") is False and validation.get("status") == "refuted"
                 and validation.get("claims") == {} and len(rows) >= 2
                 and all(row.get("result") == row["expected"] for row in rows[:-1])
                 and rows[-1].get("result") == "sat" and rows[-1]["expected"] == "unsat"
                 and type(rows[-1].get("witness")) is dict
                 and {"sp", *("x" + str(i) for i in range(31))} <= set(rows[-1]["witness"])
                 and evidence["owner"].get("returncode") == 1,
                 "ARM refutation lacks its complete original violation witness")
    budget.check()
    return METHOD
