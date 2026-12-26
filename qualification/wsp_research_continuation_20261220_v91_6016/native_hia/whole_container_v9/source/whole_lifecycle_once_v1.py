"""One new-authority HIA buffer admission and complete3072 immutable inverse.

The HIA page program is unchanged. Admission and page observations are real native
work; durable complete-object/cost ownership is Python. Model quality is unqualified.
No default service, prior owner or production file is opened for writing.
"""
from hashlib import sha256
import importlib.metadata
import json
import os
from pathlib import Path
import resource
import stat
import struct
import subprocess
import sys
import time


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def checked_file(path, identity):
    path = Path(path)
    metadata = path.lstat()
    need(stat.S_ISREG(metadata.st_mode) and metadata.st_nlink == 1,
         "source/input is not one regular file: " + path.name)
    need(metadata.st_size == identity["bytes"], "source/input extent differs: " + path.name)
    raw = path.read_bytes()
    need(pin(raw) == {k: identity[k] for k in ("bytes", "sha256")},
         "source/input identity differs: " + path.name)
    return raw


def save(path, value):
    raw = value if type(value) is bytes else wire(value) + b"\n"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)


def main():
    need(len(sys.argv) == 3, "PROTOCOL_PATH PROTOCOL_SHA256 required")
    protocol_path = Path(sys.argv[1]).absolute()
    protocol_raw = protocol_path.read_bytes()
    need(len(protocol_raw) <= 131072 and sha256(protocol_raw).hexdigest() == sys.argv[2],
         "protocol identity differs")
    protocol = json.loads(protocol_raw)
    need(protocol["schema"] == "hepta.wsp.whole-container-native-lifecycle.v1", "protocol schema differs")
    root = protocol_path.parent
    need(str(root) == protocol["remote_root"], "execution root differs")
    need(not (root / "run").exists() and not (root / "forbidden-pycache").exists(),
         "a retained execution or bytecode prefix already exists; no replay")
    sys.dont_write_bytecode = True
    sys.pycache_prefix = str(root / "forbidden-pycache")
    resource.setrlimit(resource.RLIMIT_CPU, (65, 70))
    resource.setrlimit(resource.RLIMIT_AS, (2147483648, 2147483648))
    resource.setrlimit(resource.RLIMIT_FSIZE, (67108864, 67108864))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS, 0) < 15:
        os.setpriority(os.PRIO_PROCESS, 0, 15)
    started, cpu = time.monotonic(), time.process_time()
    need(str(Path(sys.executable).resolve(strict=True)) == protocol["python"]["path"],
         "interpreter path differs")
    checked_file(protocol["python"]["path"], protocol["python"])
    checked_file(protocol["git"]["path"], protocol["git"])
    for relative, identity in protocol["files"].items():
        parts = Path(relative).parts
        need(not Path(relative).is_absolute() and parts and ".." not in parts,
             "source path escapes isolated root")
        checked_file(root / relative, identity)
    for identity in protocol["external_sources"]:
        checked_file(identity["path"], identity)
    need(importlib.metadata.version("jsonschema") == protocol["jsonschema_version"],
         "existing schema validator version differs")
    compiler = Path(protocol["compiler_root"])
    git = protocol["git"]["path"]
    git_env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
    head = subprocess.check_output([git, "-C", str(compiler), "rev-parse", "HEAD"],
                                   env=git_env, timeout=10).decode().strip()
    need(head == protocol["compiler_commit"], "compiler source epoch differs")
    clean = subprocess.run([git, "-C", str(compiler), "diff", "--quiet", "HEAD", "--"],
                           env=git_env, timeout=10, capture_output=True)
    need(clean.returncode == 0, "tracked compiler source differs from the fixed commit")
    out = root / "run"
    out.mkdir(mode=0o700)
    save(out / "INTENT.json", {"protocol": pin(protocol_raw), "new_authority": True,
         "no_prior_owner_adoption": True, "no_replay": True,
         "parameter_stage_key": protocol["container_scope"]["stage_request_key"],
         "parameter_inverse_key": protocol["container_scope"]["inverse_request_key"]})
    report = {"schema": "hepta.wsp.whole-container-native-lifecycle-result.v1",
              "completed": False, "production_applied": False, "model_calls": 0,
              "training_calls": 0, "quality_qualified": False,
              "mode": "isolated_in_process_HIA_domain_service_and_Python_cost_owner",
              "compiler_commit": head, "protocol": pin(protocol_raw),
              "parameter_lifecycle_attempts": 0, "new_authority": True,
              "prior_owner_or_lease_copied": False, "installation_or_default_pointer_changed": False}
    service = owner = journal = None
    lease = None
    counts = {}
    owner_completed = False
    try:
        sys.path[:0] = [str(root / "candidate"), str(compiler)]
        from hepta.hia_agent_contract import installation_manifest
        from hepta.hia_agent_service import HIAAgentService
        from tools.hia_agent_native_qualification import Session, ToolClient
        from bounded_backend import BudgetBackend
        from whole_container_owner_v1 import WholeContainerCostOwner
        from safetensors_scope_v1 import admit_write_set, validate_scope
        from f32_page import TARGET, pack
        identities = installation_manifest()
        need(wire(identities) == wire(protocol["installation"]), "actual worker/backend/catalog/selection differs")
        for module_name in ("whole_container_owner_v1", "safetensors_scope_v1", "cost_owner",
                            "paged_owner", "owner_metadata_v2", "bounded_backend", "leased_backend",
                            "f32_page", "word_patch"):
            need(Path(sys.modules[module_name].__file__).resolve() == (root / "candidate" / (module_name + ".py")),
                 "task module source path differs")
        save(out / "INSTALLATION_ACTUAL.json", identities)
        before = (root / "inputs" / "BASELINE_RANK4.safetensors").read_bytes()
        after = (root / "inputs" / "ANALYTIC_RANK4.safetensors").read_bytes()
        edits = json.loads((root / "inputs" / "EDIT_TRIPLES.json").read_bytes())
        decision_raw = (root / "inputs" / "UNQUALIFIED_DECISION.json").read_bytes()
        scope = validate_scope(protocol["container_scope"])
        wanted, storage_gate, layout = admit_write_set(before, edits, scope)
        need(wanted == after, "frozen complete candidate differs from full write set")
        save(out / "PRE_EFFECT_STORAGE_GATE.json", storage_gate)
        state = out / "hia-state"
        need(not state.exists(), "new HIA authority path must be absent")
        service = HIAAgentService(state, artifact_roots=(root / "inputs",))
        need(wire(service.identities) == wire(identities), "service installation changed")
        journal = (out / "HIA_CALLS.jsonl").open("xb")
        os.fchmod(journal.fileno(), 0o600)

        def journal_event(event):
            journal.write(wire(event) + b"\n")
            journal.flush()
            os.fsync(journal.fileno())

        def call(tool, arguments):
            need(tool in protocol["hia_call_caps"], "unexpected HIA tool")
            counts[tool] = counts.get(tool, 0) + 1
            need(counts[tool] <= protocol["hia_call_caps"][tool], "HIA cumulative call cap exceeded")
            return service.call(tool, arguments)

        session = Session(ToolClient(call, journal=journal_event), prefix=protocol["campaign"])
        need(session.catalog_sha256 == identities["catalog_sha256"], "discovered catalog differs")
        # One normal admission case; its two official native executions have a
        # separate ledger. The old 13/16/102-case qualifications are not rerun.
        first = list(struct.unpack("<1024I", before[layout["target_start"]:layout["target_start"] + 4096]))
        raw_case = pack(first, first, edits[:1024])
        need(len(raw_case) == 24640, "normal admission buffer extent differs")
        workload = {"schema": "hepta.hia.agent.workload.v2",
                    "foreign_buffer_exports": [{"function": TARGET, "max_buffer_bytes": 24640}],
                    "cases": [{"function": TARGET,
                               "arguments": [{"bytes_hex": raw_case.hex()},
                                             {"byte_length": 4096, "fill_byte": 165}],
                               "expected": {"status": "returned", "values": [0]}}],
                    "warmup_iterations": 0, "repetitions": 1}
        need(pin(wire(workload)) == protocol["admission_workload"], "admission workload changed")
        session.freeze(workload, budget=protocol["hia_budget"])
        program = session.import_program((root / "candidate" / "f32_page.hepta").read_text(), format="hia-asm.v1")
        verified = session.verify(program)
        need(all(x["status"] == "proved" for x in verified["checks"]), "Core admission failed")
        built = session.emit(program, receipts=[verified["verification_receipt"]])
        encoded = session.encoding(program, built)
        need(all(x["status"] == "proved" for x in encoded["checks"]), "encoding rederivation failed")
        receipts = [verified["verification_receipt"], encoded["verification_receipt"]]
        evaluated = session.evaluate(built, built, receipts=receipts)
        need(evaluated["planned_workload_complete"] is True and evaluated["outcome"] == "unchanged",
             "normal same-program admission workload did not complete")
        save(out / "ADMISSION_EVALUATION.json", evaluated)
        for field in ("evaluation_receipt", "measurements", "full_cost_ledger"):
            save(out / ("ADMISSION_" + field.upper() + ".json"), session.read(evaluated[field]))
        adopted = session.client.result("hia_adopt", session.arguments(
            target_slot=protocol["target_slot"], expected_current={"generation": "0", "epoch": "0"},
            candidate_artifact=built["native_artifact"], evaluation_receipt=evaluated["evaluation_receipt"],
            verification_receipts=receipts))
        save(out / "CODE_ADOPTION.json", adopted)
        lease = service.acquire_slot(protocol["target_slot"])
        need(wire(lease["artifact"]) == wire(built["native_artifact"])
             and lease["generation"] == adopted["current"]["generation"],
             "new normal lease does not bind this authority's actual native artifact")
        save(out / "CODE_LEASE.json", lease)
        backend = BudgetBackend(service)
        trusted_decision = pin(decision_raw)

        def rejection_only(raw):
            need(pin(raw) == trusted_decision and raw == decision_raw,
                 "decision is not the fixed unqualified source document")
            return json.loads(raw)

        owner = WholeContainerCostOwner(out / "whole-owner.sqlite3", backend,
            quality_validator=rejection_only, cost_contract=protocol["parameter_cost_contract"],
            container_scope=scope)
        parent = backend.put(before, "wsp-full-safetensors-parent", {"scope": scope, "parameter_scope": "whole_file"})
        head = owner.initialize(parent)
        decision = backend.put(decision_raw, "wsp-fixed-unqualified-decision", {"quality_evaluated": False})
        save(out / "PARENT_HEAD.json", head)
        report["parameter_lifecycle_attempts"] = 1
        staged = owner.stage(scope["stage_request_key"], head, lease, edits,
                             candidate_sha256=scope["candidate_sha256"], mode="buffer")
        save(out / "STAGE_RESULT.json", staged)
        need(staged["status"] == "staged" and owner.read(staged["candidate_artifact"]) == after,
             "complete candidate was not staged exactly")
        save(out / "STAGED.safetensors", owner.read(staged["candidate_artifact"]))
        restored = owner.reject_unqualified(scope["inverse_request_key"], staged["head"], decision)
        save(out / "INVERSE_RESULT.json", restored)
        need(restored["status"] == "unqualified_candidate_restored", "full inverse was not completed")
        inverse_bytes = owner.read(restored["inverse_artifact"])
        save(out / "RESTORED.safetensors", inverse_bytes)
        final_head = owner.inspect()
        cost = owner.budget_status(scope["stage_request_key"])
        need(inverse_bytes == before and wire(final_head["artifact"]) == wire(head["artifact"])
             and final_head["generation"] == 0 and final_head["epoch"] == 2
             and final_head["state"] == "ready" and final_head["reservation"] is None,
             "full parent bytes or whole-owner generation differ")
        need(len(backend.log) == 6 and cost["status"] == "complete"
             and cost["pages_charged"] == 6 and cost["native_calls_charged"] == 6
             and all(c["outcome"] == "complete" and c["actual_native_calls"] == 1 for c in cost["calls"]),
             "whole forward/inverse native cost evidence is incomplete")
        need(all(x["termination_confirmed"] is True for x in backend.log), "native termination incomplete")
        save(out / "FINAL_HEAD.json", final_head)
        save(out / "PARAMETER_COST.json", cost)
        save(out / "NATIVE_PAGE_RECEIPTS.json", backend.log)
        save(out / "OWNER_OPERATIONS.json", [dict(row) for row in owner.db.execute(
            "SELECT * FROM operations ORDER BY request_key")])
        owner_completed = True
        released = service.release_slot(lease)
        need(released["released"] is True and released["artifact_retained"] is True,
             "normal original lease release not confirmed")
        save(out / "LEASE_RELEASE.json", released)
        need(wire(installation_manifest()) == wire(identities), "implementation changed during lifecycle")
        for relative, identity in protocol["files"].items():
            checked_file(root / relative, identity)
        for identity in protocol["external_sources"]:
            checked_file(identity["path"], identity)
        report.update(completed=True, whole_parameter_transaction_completed=True,
            full_parent_restored=True, storage_factor_budget_passed=True,
            effective_parent_budget_evaluated_by_this_owner=False,
            whole_3072_words_native_forward_and_inverse=True,
            parameter_native_calls=6, parameter_forward_pages=3, parameter_inverse_pages=3,
            normal_admission_cases=1, normal_admission_native_calls_planned=2,
            normal_admission_VM_cases_planned=2, normal_admission_cost_ledger_separate=True,
            parent=pin(before), candidate=pin(after), restored=pin(inverse_bytes),
            native_code_artifact=lease["artifact"], native_code_generation=lease["generation"],
            owner_generation=final_head["generation"], owner_epoch=final_head["epoch"],
            lease_release_confirmed=True, source_and_input_bytes_unchanged=True)
    except BaseException as exc:
        report.update(error_type=type(exc).__name__, error=str(exc),
                      error_code=getattr(exc, "code", None),
                      whole_owner_completed_before_error=owner_completed,
                      unknown_or_failed_effects_replayed=False)
    finally:
        report["hia_tool_calls"] = counts
        report["elapsed_wall_seconds"] = time.monotonic() - started
        report["parent_cpu_seconds"] = time.process_time() - cpu
        children = resource.getrusage(resource.RUSAGE_CHILDREN)
        report["children_user_seconds"] = children.ru_utime
        report["children_system_seconds"] = children.ru_stime
        if owner is not None:
            try:
                save(out / "FINAL_OBSERVED_HEAD.json", owner.inspect())
                save(out / "FINAL_OBSERVED_COST.json", owner.budget_status(protocol["container_scope"]["stage_request_key"]))
            except BaseException as observation_error:
                report["final_observation_error"] = type(observation_error).__name__
            owner.close()
        if journal is not None:
            journal.close()
        if service is not None:
            service.close()
        save(out / "RESULT.json", report)
        print(json.dumps({"completed": report["completed"], "result": str(out / "RESULT.json"),
                          "parameter_lifecycle_attempts": report["parameter_lifecycle_attempts"],
                          "model_calls": 0}, sort_keys=True))
    return 0 if report["completed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
