"""One new HIA authority; two fixed whole-checkpoint/fresh-quality/inverse trials.

This is a proposed live entry, not a test invocation.  All six newly reviewed
V11 modules and the previously executed F64 page program are pinned unchanged.
The two fresh scientific children use the native-produced complete checkpoints.
The HIA page kernel copies finite binary64 words; Python owns exact norm gates,
fresh Actor/PMF validation, durable whole-object transactions and cost accounting.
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


def version(metadata):
    # Opening a legitimate file may change atime. Content, inode and protection
    # fields are the version; atime is deliberately not a source identity.
    return tuple(getattr(metadata, name) for name in
        ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns",
         "st_mode", "st_uid", "st_gid", "st_nlink"))


def checked_file(path, identity):
    path = Path(path)
    before = path.lstat()
    need(path.is_absolute() and stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and before.st_size == identity["bytes"], "fixed regular file extent: " + path.name)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        need(version(os.fstat(stream.fileno())) == version(before), "opened source version")
        raw = stream.read(identity["bytes"] + 1)
    need(version(path.lstat()) == version(before)
         and pin(raw) == {key: identity[key] for key in ("bytes", "sha256")},
         "fixed source/input identity: " + path.name)
    return raw


def save(path, value):
    raw = value if type(value) is bytes else wire(value) + b"\n"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)


def normal_admission_counts(measurements, expected_q):
    need(measurements["planned_workload_complete"] is True
         and measurements["planned_cases"] == 1 and measurements["outcome"] == "unchanged",
         "the one fixed normal admission workload completed")
    native_count = vm_count = 0
    for role in ("baseline", "candidate"):
        run = measurements["native_runs"][role]["normal"]
        report = run["report"]
        need(run["termination_confirmed"] is True and run["status"] == "returned"
             and report["complete"] is True and report["completed_cases"] == 1
             and report["measured_calls"] == 1 and report["warmup"] == 0
             and report["repetitions"] == 1, "one actual native admission call")
        output = report["observations"][0]
        need(output["status"] == "returned" and output["values"] == [0]
             and {"argument": 1, "byte_length": 1176, "kind": "mutbuf",
                  "sha256": pin(expected_q)["sha256"]} in output["buffers"],
             "actual native admission output words")
        native_count += report["measured_calls"]
        reference = measurements["reference_runs"][role]
        rr = reference["report"]
        need(reference["termination_confirmed"] is True and reference["status"] == "returned"
             and rr["complete"] is True and rr["completed_cases"] == 1
             and rr["native_code_executed"] is False and rr["warmup"] == 0
             and rr["repetitions"] == 1, "one actual VM admission case")
        vm_count += rr["completed_cases"]
    need(native_count == vm_count == 2, "fixed admission costs")
    return {"normal_admission_native_calls": native_count, "normal_admission_VM_cases": vm_count}


def main():
    need(len(sys.argv) == 3, "PROTOCOL_PATH PROTOCOL_SHA256 required")
    protocol_path = Path(sys.argv[1]).absolute()
    protocol_raw = protocol_path.read_bytes()
    need(len(protocol_raw) <= 131072 and sha256(protocol_raw).hexdigest() == sys.argv[2],
         "protocol identity differs")
    protocol = json.loads(protocol_raw)
    need(protocol["schema"] == "hepta.wsp.two-endpoint-fresh-quality-native.v11",
         "exact live protocol schema")
    root = protocol_path.parent
    need(str(root) == protocol["remote_root"], "execution root differs")
    need(not (root / "run").exists() and not (root / "forbidden-pycache").exists(),
         "retained execution or bytecode prefix exists; no replay")
    sys.dont_write_bytecode = True
    sys.pycache_prefix = str(root / "forbidden-pycache")
    # The child hard CPU limit is91. A parent hard limit70 would make the
    # reviewed preexec90/91 impossible. Only this carrier hard limit becomes91;
    # its soft limit remains65 and every transaction has its own15-second cap.
    resource.setrlimit(resource.RLIMIT_CPU, (65, 91))
    resource.setrlimit(resource.RLIMIT_AS, (2147483648, 2147483648))
    resource.setrlimit(resource.RLIMIT_FSIZE, (67108864, 67108864))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS, 0) < 15:
        os.setpriority(os.PRIO_PROCESS, 0, 15)
    started, cpu = time.monotonic(), time.process_time()
    deadline = started + protocol["outer_process"]["wall_seconds"]
    need(protocol["outer_process"]["wall_seconds"] == 400, "fixed whole carrier wall cap")
    need(str(Path(sys.executable).resolve(strict=True)) == protocol["python"]["path"],
         "interpreter path differs")
    checked_file(protocol["python"]["path"], protocol["python"])
    checked_file(protocol["git"]["path"], protocol["git"])
    for relative, identity in protocol["files"].items():
        parts = Path(relative).parts
        need(not Path(relative).is_absolute() and parts and ".." not in parts, "source path escape")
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
    need(clean.returncode == 0, "tracked compiler source differs")
    out = root / "run"
    out.mkdir(mode=0o700)
    (out / "endpoints").mkdir(mode=0o700)
    save(out / "INTENT.json", {"protocol": pin(protocol_raw), "new_authority": True,
         "no_prior_owner_or_lease_adoption": True, "no_replay": True,
         "endpoint_order": protocol["endpoint_order"], "operations": protocol["endpoint_scopes"]})
    report = {"schema": "hepta.wsp.two-endpoint-fresh-quality-native-result.v11",
        "completed": False, "acceptance_passed": False, "production_applied": False,
        "compiler_commit": head, "protocol": pin(protocol_raw), "endpoints": {},
        "parameter_native_calls": 0, "fresh_children_confirmed": 0,
        "fresh_Actor_predict_calls_confirmed": 0, "fresh_PMF_calls_confirmed": 0,
        "solver_calls": 0, "training_calls": 0, "new_worlds": 0,
        "independent_confirmation": False, "new_authority": True,
        "prior_owner_or_lease_copied": False, "installation_or_default_pointer_changed": False,
        "HIA_F64_parameter_arithmetic": False, "HIA_native_F64_raw_word_kernel": True,
        "whole_owner_cost_norm_quality_validation_and_Actor_PMF_are_Python": True}
    service = journal = batch_log = None
    lease = None
    counts, owners, backends, binders, scopes, configs = {}, {}, {}, {}, {}, {}
    page_intents = []
    all_restored = False
    try:
        sys.path[:0] = [str(root / "candidate"), str(compiler)]
        from hepta.hia_agent_contract import installation_manifest
        from hepta.hia_agent_service import HIAAgentService
        from tools.hia_agent_native_qualification import Session, ToolClient
        from bounded_backend import BudgetBackend
        from fresh_quality_owner_v11 import FreshQualityOwner
        from fresh_producer_v11 import FixedFreshProducer
        from rn32_target012_binding_v11 import PinnedRN32Endpoint
        import quality_contract_v11 as q
        from word_patch import TARGET, pack
        need(protocol["endpoint_order"] == ["guard_rn32_v92", "naive_rn32_v91"]
             and protocol["parameter_cost_contract"] == q.FIXED_COST,
             "two fixed endpoints and original reviewed whole cost contract")
        for name in protocol["task_python_modules"]:
            module = sys.modules.get(name)
            if module is not None:
                need(Path(module.__file__).resolve() == root / "candidate" / (name + ".py"),
                     "task module source path differs")
        identities = installation_manifest()
        need(wire(identities) == wire(protocol["installation"]), "actual installation/selection differs")
        save(out / "INSTALLATION_ACTUAL.json", identities)
        host = json.loads((root / "evidence/HOST_RESULT.json").read_bytes())
        host_gates = json.loads((root / "evidence/HOST_ENDPOINT_STORAGE_GATES.json").read_bytes())
        need(host["completed"] is True and host["passed"] is True and host["tests"] == 14
             and host["Actor_calls"] == host["PMF_calls"] == host["HIA_calls"] == host["native_calls"] == 0,
             "actual finite source qualification, not fresh model evidence")
        for name in protocol["endpoint_order"]:
            directory = root / "inputs" / name
            inputs = {path.name: checked_file(path, protocol["files"][str(path.relative_to(root))])
                      for path in directory.iterdir()}
            binder = PinnedRN32Endpoint(name, inputs)
            raw_config = (root / "configurations" / (name + ".json")).read_bytes()
            config = json.loads(raw_config)
            need(pin(raw_config) == protocol["configurations"][name], "original whole producer configuration")
            scope = binder.validate_scope(protocol["endpoint_scopes"][name])
            need(scope["quality_contract_sha256"] == pin(raw_config)["sha256"], "scope/configuration join")
            wanted, gate = binder.admit(binder.parent, binder.edits(), scope)
            need(wanted == binder.candidate_q and gate == host_gates[name],
                 "unchanged original radius; both gates before all native effects")
            binders[name], scopes[name], configs[name] = binder, scope, config
            save(out / (name + ".PRE_EFFECT_STORAGE_GATE.json"), gate)
            save(out / (name + ".ENDPOINT_PROVENANCE_ONLY.json"), binder.provenance)
        reservation = protocol["whole_batch_reservation"]
        need(reservation["endpoint_order"] == protocol["endpoint_order"]
             and reservation["parameter_native_calls_max"] == 4
             and reservation["fresh_children_max"] == 2
             and reservation["actual_Actor_predict_calls_max"] == 307936
             and reservation["complete_PMF_calls_max"] == 1416
             and reservation["parameter_and_fresh_CPU_cap_ms"] == 216000
             and reservation["transaction_wall_sum_cap_ms"] == 320000,
             "immutable whole batch reservation before normal code admission")
        need(deadline - time.monotonic() > 370, "whole two-trial/admission/cleanup reservation fits")
        save(out / "BATCH_RESERVATION.json", {"protocol": pin(protocol_raw),
            "reservation": reservation, "endpoint_scopes": scopes,
            "native_code_admission_separately_reserved": protocol["hia_budget"],
            "charged_up_front_parameter_and_quality_cpu_cap_ms": 216000,
            "committed_before_first_native_effect": True, "replay_or_budget_reset": False})
        batch_log = (out / "BATCH_EVENTS.jsonl").open("xb")
        os.fchmod(batch_log.fileno(), 0o600)

        def batch_event(event):
            batch_log.write(wire(event) + b"\n")
            batch_log.flush()
            os.fsync(batch_log.fileno())

        state = out / "hia-state"
        need(not state.exists(), "new HIA authority only")
        service = HIAAgentService(state, artifact_roots=(root / "inputs",))
        need(wire(service.identities) == wire(identities), "service installation changed")
        need(all(getattr(service, key) is None for key in protocol["required_default_service_components"]),
             "selected service scope differs from the pinned default direct authority")
        journal = (out / "HIA_CALLS.jsonl").open("xb")
        os.fchmod(journal.fileno(), 0o600)

        def journal_event(event):
            journal.write(wire(event) + b"\n")
            journal.flush()
            os.fsync(journal.fileno())

        def call(tool, arguments):
            need(tool in protocol["hia_call_caps"], "unexpected HIA tool")
            counts[tool] = counts.get(tool, 0) + 1
            need(counts[tool] <= protocol["hia_call_caps"][tool], "HIA cumulative call cap")
            return service.call(tool, arguments)

        session = Session(ToolClient(call, journal=journal_event), prefix=protocol["campaign"])
        need(session.catalog_sha256 == identities["catalog_sha256"], "discovered catalog differs")
        admission_binder = binders["guard_rn32_v92"]
        first = list(struct.unpack("<147Q", admission_binder.parent_q))
        raw_case = pack(first, first, admission_binder.edits())
        workload = {"schema": "hepta.hia.agent.workload.v2",
            "foreign_buffer_exports": [{"function": TARGET, "max_buffer_bytes": 5944}],
            "cases": [{"function": TARGET, "arguments": [{"bytes_hex": raw_case.hex()},
                {"byte_length": 1176, "fill_byte": 165}], "expected": {"status": "returned", "values": [0]}}],
            "warmup_iterations": 0, "repetitions": 1}
        need(len(raw_case) == 5944 and wire(workload) == (root / "inputs/ADMISSION_WORKLOAD.json").read_bytes(),
             "one fixed actual147 code-admission case")
        batch_event({"phase": "normal_code_admission_intent", "native_calls_cap": 2, "VM_cases_cap": 2})
        session.freeze(workload, budget=protocol["hia_budget"])
        program = session.import_program((root / "candidate/word_patch.hepta").read_text(), format="hia-asm.v1")
        verified = session.verify(program)
        need(all(item["status"] == "proved" for item in verified["checks"]), "Core admission failed")
        built = session.emit(program, receipts=[verified["verification_receipt"]])
        encoded = session.encoding(program, built)
        need(all(item["status"] == "proved" for item in encoded["checks"]), "encoding rederivation failed")
        receipts = [verified["verification_receipt"], encoded["verification_receipt"]]
        evaluated = session.evaluate(built, built, receipts=receipts)
        need(evaluated["planned_workload_complete"] is True and evaluated["outcome"] == "unchanged",
             "normal same-program admission workload did not complete")
        save(out / "ADMISSION_EVALUATION.json", evaluated)
        admission_records = {}
        for field in ("evaluation_receipt", "measurements", "full_cost_ledger"):
            raw = session.read(evaluated[field])
            save(out / ("ADMISSION_" + field.upper() + ".json"), raw)
            admission_records[field] = json.loads(raw)
        report.update(normal_admission_counts(admission_records["measurements"], admission_binder.candidate_q))
        batch_event({"phase": "normal_code_admission_completed", **normal_admission_counts(
            admission_records["measurements"], admission_binder.candidate_q)})
        adopted = session.client.result("hia_adopt", session.arguments(
            target_slot=protocol["target_slot"], expected_current={"generation": "0", "epoch": "0"},
            candidate_artifact=built["native_artifact"], evaluation_receipt=evaluated["evaluation_receipt"],
            verification_receipts=receipts))
        save(out / "CODE_ADOPTION.json", adopted)
        lease = service.acquire_slot(protocol["target_slot"])
        need(wire(lease["artifact"]) == wire(built["native_artifact"])
             and lease["generation"] == adopted["current"]["generation"], "same actual new-authority lease")
        save(out / "CODE_LEASE.json", lease)
        for ordinal, name in enumerate(protocol["endpoint_order"]):
            need(deadline - time.monotonic() > (2 - ordinal) * 160 + 20,
                 "remaining fixed trials and final retained-evidence reserve")
            binder, scope = binders[name], scopes[name]
            endpoint_out = out / "endpoints" / name
            endpoint_out.mkdir(mode=0o700)
            backend = BudgetBackend(service)
            backends[name] = backend

            def page_hook(index, actual_lease, function, arguments, *, endpoint=name):
                need(wire(actual_lease) == wire(lease) and function == TARGET
                     and index in (0, 1) and len(page_intents) < 4,
                     "same whole code lease and cumulative four parameter calls")
                row = {"phase": "parameter_native_intent", "endpoint": endpoint,
                    "local_index": index, "cumulative_index": len(page_intents),
                    "lease_sha256": pin(wire(actual_lease))["sha256"],
                    "arguments_sha256": pin(wire(arguments))["sha256"]}
                batch_event(row)
                page_intents.append(row)

            backend.page_hook = page_hook
            producer = FixedFreshProducer(configs[name], scope["quality_contract_sha256"],
                                           root / "candidate", endpoint_out / "fresh")
            owner = FreshQualityOwner(endpoint_out / "owner.sqlite3", backend,
                binder=binder, container_scope=scope, producer=producer)
            owners[name] = owner
            parent = backend.put(binder.parent, "wsp-v11-complete-E6-parent", {"scope": scope})
            parent_head = owner.initialize(parent)
            save(endpoint_out / "PARENT_HEAD.json", parent_head)
            batch_event({"phase": "whole_trial_intent", "endpoint": name, "ordinal": ordinal,
                         "scope_sha256": pin(wire(scope))["sha256"], "whole_CPU_cap_ms": 108000})
            result = owner.run_trial(parent_head, lease)
            save(endpoint_out / "TRIAL_RESULT.json", result)
            stage, quality, inverse = (result[k] for k in ("stage", "quality", "inverse"))
            need(stage is not None and quality is not None and inverse is not None,
                 "full planned trial did not complete")
            for label, value in (("STAGE", stage), ("QUALITY", quality), ("INVERSE", inverse)):
                save(endpoint_out / (label + "_RESULT.json"), value)
            staged_bytes = owner.read(stage["candidate_artifact"])
            restored_bytes = owner.read(inverse["inverse_artifact"])
            staged_q = owner.read(stage["pages"][0]["invocation"]["buffers"][1]["artifact"])
            restored_q = owner.read(inverse["pages"][0]["invocation"]["buffers"][1]["artifact"])
            need(staged_bytes == binder.candidate and restored_bytes == binder.parent
                 and staged_q == binder.candidate_q and restored_q == binder.parent_q,
                 "complete actual native checkpoint, inverse and raw147 words")
            save(endpoint_out / "STAGED.json.gz", staged_bytes)
            save(endpoint_out / "RESTORED.json.gz", restored_bytes)
            save(endpoint_out / "STAGED_Q147.f64le", staged_q)
            save(endpoint_out / "RESTORED_Q147.f64le", restored_q)
            final_head = owner.inspect()
            cost = owner.budget_status(scope["stage_request_key"])
            internal_raw = owner.read(quality["quality_artifact"])
            internal = json.loads(internal_raw)
            receipt = internal["process_receipt"]
            need(wire(final_head["artifact"]) == wire(parent_head["artifact"])
                 and final_head["generation"] == 0 and final_head["epoch"] == 3
                 and final_head["state"] == "ready" and final_head["reservation"] is None,
                 "full parent head and transaction generation after inverse")
            need(len(backend.log) == 2 and cost["status"] == "complete"
                 and cost["pages_charged"] == cost["native_calls_charged"] == 2
                 and cost["quality_cpu_charged_ns"] == 91000000000
                 and len(cost["quality_calls"]) == 1 and cost["quality_calls"][0]["outcome"] == "complete"
                 and all(c["outcome"] == "complete" and c["actual_native_calls"] == 1 for c in cost["calls"])
                 and all(c["termination_confirmed"] is True for c in backend.log),
                 "native/fresh/inverse costs share one completed original owner")
            save(endpoint_out / "FINAL_HEAD.json", final_head)
            save(endpoint_out / "WHOLE_COST.json", cost)
            save(endpoint_out / "NATIVE_PAGE_RECEIPTS.json", backend.log)
            save(endpoint_out / "INTERNAL_QUALITY.json", internal_raw)
            save(endpoint_out / "OWNER_OPERATIONS.json", [dict(row) for row in owner.db.execute(
                "SELECT * FROM operations ORDER BY request_key")])
            report["parameter_native_calls"] += len(backend.log)
            endpoint_result = {"whole_trial_restored": True, "parent": pin(binder.parent),
                "candidate": pin(staged_bytes), "restored": pin(restored_bytes),
                "actual_native_Q147": pin(staged_q), "actual_inverse_Q147": pin(restored_q),
                "quality_qualified": internal["qualified"], "inverse_reason": inverse["reason"],
                "process_classification": receipt["classification"], "full_parent_restored": True,
                "owner_generation": final_head["generation"], "owner_epoch": final_head["epoch"],
                "parameter_native_calls": 2, "charged_transaction_CPU_cap_ms": 108000,
                "quality_artifact": quality["quality_artifact"], "internal_quality": pin(internal_raw),
                "whole_cost": pin(wire(cost)), "production_applied": False}
            report["endpoints"][name] = endpoint_result
            batch_event({"phase": "whole_trial_restored", "endpoint": name, **endpoint_result})
            # Timeout/protocol rejection may safely restore a retained candidate,
            # but it is not the planned real scientific negative-path evidence.
            need(receipt["classification"] == "FRESH_COMPLETE" and receipt["child_launched"] is True
                 and receipt["termination_confirmed"] is True and receipt["process_group_quiescent"] is True
                 and receipt["exit_code"] == 0 and not receipt["timed_out"] and not receipt["interrupted"],
                 "fresh scientific completion required; timeout/failure is not a quality result")
            evidence = receipt["evidence"]
            need(evidence["actual_Actor_calls"] == 153968 and evidence["fresh_full_PMFs"] == 708,
                 "both full fresh endpoints and laws")
            report["fresh_children_confirmed"] += 1
            report["fresh_Actor_predict_calls_confirmed"] += evidence["actual_Actor_calls"]
            report["fresh_PMF_calls_confirmed"] += evidence["fresh_full_PMFs"]
            endpoint_result.update(statistics=evidence["statistics"], quality_by_law=evidence["quality_by_law"],
                fresh_quality_complete=True, actual_Actor_predict_calls=153968, complete_PMF_calls=708)
            owner.close()
            owners[name] = None
        need(report["parameter_native_calls"] == len(page_intents) == 4
             and report["fresh_children_confirmed"] == 2
             and report["fresh_Actor_predict_calls_confirmed"] == 307936
             and report["fresh_PMF_calls_confirmed"] == 1416, "whole reserved batch completed exactly")
        all_restored = True
        released = service.release_slot(lease)
        need(released["released"] is True and released["artifact_retained"] is True,
             "original normal code lease release confirmed after both full inverses")
        save(out / "LEASE_RELEASE.json", released)
        need(wire(installation_manifest()) == wire(identities), "implementation changed during lifecycle")
        for relative, identity in protocol["files"].items():
            checked_file(root / relative, identity)
        for identity in protocol["external_sources"]:
            checked_file(identity["path"], identity)
        need(not (root / "forbidden-pycache").exists(), "no task bytecode written")
        positive = report["endpoints"]["guard_rn32_v92"]
        negative = report["endpoints"]["naive_rn32_v91"]
        passed = (positive["quality_qualified"] is True
            and positive["inverse_reason"] == "QUALITY_PASSED_ISOLATED_TRIAL_RESTORED"
            and negative["quality_qualified"] is False
            and negative["inverse_reason"] == "QUALITY_FAILED_AUTOMATIC_INVERSE")
        report.update(completed=True, acceptance_passed=passed, both_full_parents_restored=True,
            same_code_authority_both_trials=True, lease_release_confirmed=True,
            source_and_input_bytes_unchanged=True, whole_parameter_and_quality_CPU_cap_ms=216000,
            all_native_calls_including_admission=6, all_VM_cases=2,
            positive_cleanup_not_counted_as_failure_rollback=True,
            true_negative_quality_failure_observed=negative["quality_qualified"] is False)
        batch_event({"phase": "batch_complete", "acceptance_passed": passed,
                     "both_parents_restored": True, "lease_released": True})
    except BaseException as error:
        report.update(error_type=type(error).__name__, error=str(error),
            error_code=getattr(error, "code", None), all_trials_restored_before_error=all_restored,
            unknown_or_failed_effects_replayed=False)
    finally:
        report["hia_tool_calls"] = counts
        report["parameter_native_intents"] = page_intents
        report["elapsed_wall_seconds"] = time.monotonic() - started
        report["parent_cpu_seconds"] = time.process_time() - cpu
        children = resource.getrusage(resource.RUSAGE_CHILDREN)
        report["all_children_user_seconds_observed"] = children.ru_utime
        report["all_children_system_seconds_observed"] = children.ru_stime
        for name, owner in owners.items():
            if owner is not None:
                endpoint_out = out / "endpoints" / name
                try:
                    save(endpoint_out / "FINAL_OBSERVED_HEAD.json", owner.inspect())
                    save(endpoint_out / "FINAL_OBSERVED_COST.json", owner.budget_status(scopes[name]["stage_request_key"]))
                    save(endpoint_out / "FINAL_OBSERVED_NATIVE_LOG.json", backends[name].log)
                except BaseException as observed_error:
                    report.setdefault("final_observation_errors", {})[name] = type(observed_error).__name__
                owner.close()
        if journal is not None:
            journal.close()
        if batch_log is not None:
            batch_log.close()
        if service is not None:
            service.close()
        save(out / "RESULT.json", report)
        print(json.dumps({"completed": report["completed"], "acceptance_passed": report["acceptance_passed"],
                          "result": str(out / "RESULT.json"),
                          "fresh_children_confirmed": report["fresh_children_confirmed"],
                          "parameter_native_calls": report["parameter_native_calls"]}, sort_keys=True))
    return 0 if report["completed"] and report["acceptance_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
