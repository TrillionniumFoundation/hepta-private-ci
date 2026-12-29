#!/usr/bin/env python3
"""Bind real MCP byte edits to a rejected cached-head control and exact inverse."""
import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import signal
import stat
import struct
import subprocess
import sys
import tempfile
import time
import traceback

sys.dont_write_bytecode = True


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    return value


def persist(path, value):
    raw = value if isinstance(value, bytes) else (
        json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    need(len(raw) <= 1024 * 1024, "bounded loop artifact")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)


def append_event(path, value):
    with path.open("ab") as stream:
        stream.write((json.dumps(value, sort_keys=True, allow_nan=False) + "\n").encode())
        stream.flush()
        os.fsync(stream.fileno())


def bound_probability(report, row, p, z0, z1):
    """Normalize only the two return forms in the pinned original v2 function."""
    need(report["frozen_profile_id"] == p["action_profile_id"] and
         report["model_or_trade_permission"] is False, "fixed actual inference profile")
    values = report["action_correct_probs"]
    if report["status"] == "NO_TRAINING_SUPPORT_ALL_ESCALATE":
        need(p["action_optimizer_admitted"] is False and values is None and
             report["training_only_temperature"] is None and
             row["recommendation"] == "ESCALATE_ONLY_NO_BALANCED_TRAINING", "original unsupported inference form")
        probability = None
    else:
        need(report["status"] == "FROZEN_TRAIN_TEMPERATURE_RESEARCH_ONLY" and
             p["action_optimizer_admitted"] is True and
             report["training_only_temperature"] == p["temperature"], "fixed actual inference profile")
        need(isinstance(values, list) and len(values) == 1, "original admitted inference probability list")
        probability = values[0]
        ood = abs(z0 - z1) > 10 * p["temperature"]
        need(type(report["ood_abstentions"]) is int and report["ood_abstentions"] == int(ood), "actual OOD count")
        if ood:
            need(probability is None and row["recommendation"] == "ESCALATE_OOD_ACTION_LOGIT_SHIFT", "original OOD inference form")
        else:
            need(type(probability) in (float, int) and math.isfinite(probability) and
                 0 <= probability <= 1, "bounded actual probability")
            expected = "RESEARCH_ONLY_ACT_CANDIDATE" if probability >= 5 / 6 else "ESCALATE_RESEARCH_ONLY"
            need(row["recommendation"] == expected, "actual recommendation threshold")
    need(row["v2_ACT_probability"] == probability and
         report["recommendations"] == [row["recommendation"]], "actual inference fields")
    return probability


def actual_gate(evaluation, logits, baseline, baseline_logits, labels, phase, p):
    """Compute acceptance from actual logits and actual inference outputs, not passed."""
    need(len(logits) == len(baseline_logits) == 576, "complete actual semantic logits")
    need(evaluation["phase"] == phase and evaluation["evaluated_adapter"] == p["expected_adapters"][phase], "evaluated adapter identity")
    need(evaluation["source"] == p["new_sources"]["SEMANTIC_HEAD.py"], "evaluated source identity")
    observations = evaluation["v2_observations"]
    need([r["index"] for r in observations] == list(range(72)), "complete actual inference axis")
    need([r["index"] for r in evaluation["rows"]] == list(range(72)), "complete actual raw axis")
    need([r["index"] for r in labels["rows"]] == list(range(72)), "original label axis")
    raw_correct = coverage = cost_half_units = 0
    mismatches = []
    for index, (row, raw_row) in enumerate(zip(observations, evaluation["rows"])):
        words = logits[index * 8:(index + 1) * 8]
        z0, z1 = struct.unpack("<ff", words)
        need(math.isfinite(z0) and math.isfinite(z1), "finite actual logits")
        action = int(z0 < z1)
        need(row["raw_action"] == action and raw_row["actual_logits"] == pin(words), "raw report binds actual bytes")
        report = row["inference_report"]
        probability = bound_probability(report, row, p, z0, z1)
        if words != baseline_logits[index * 8:(index + 1) * 8]:
            mismatches.append(index)
        if index < 32:
            continue
        correct = labels["rows"][index]["parent_correct"]
        need(type(correct) is bool and row["parent_correct"] is correct and
             row["target"] == int(not correct), "original target identity")
        raw_correct += action == int(not correct)
        coverage += probability is not None
        if row["recommendation"] == "RESEARCH_ONLY_ACT_CANDIDATE":
            need(probability is not None and probability >= 5 / 6, "actual ACT recommendation threshold")
            cost_half_units += 0 if correct else 6
        else:
            need(row["recommendation"] in ("ESCALATE_RESEARCH_ONLY", "ESCALATE_OOD_ACTION_LOGIT_SHIFT", "ESCALATE_ONLY_NO_BALANCED_TRAINING"), "actual escalate recommendation")
            cost_half_units += 1
    original = baseline["diagnostic_ACT40"]
    gates = {"PRICE32_ACT2_logits_byte_preserved": not any(i < 32 for i in mismatches),
             "ACT40_raw_correct_not_lower": raw_correct >= original["raw_correct"],
             "ACT40_recommendation_cost_not_higher": cost_half_units / 80 <= original["recommendation_diagnostic_cost_mean"],
             "ACT40_coverage_not_lower": coverage >= original["v2_covered"]}
    return {"gates": gates, "decision": "ACCEPT" if all(gates.values()) else "REJECT",
            "mismatched_logit_rows": mismatches, "raw_correct": raw_correct,
            "v2_coverage": coverage, "recommendation_cost_half_units": cost_half_units,
            "recommendation_cost_mean": cost_half_units / 80,
            "all_72_logits_equal": not mismatches,
            "all_72_v2_equal": observations == baseline["v2_observations"],
            "computed_from_actual_output_bytes_and_inference": True,
            "evaluator_passed_is_not_acceptance_predicate": True}


def run_semantic(here, protocol_path, p, phase, output, records, checked_read):
    directory = output / (phase + "_evaluation")
    args = ["/usr/bin/python3", "-I", "-S", str(here / "SEMANTIC_HEAD.py"),
            "--protocol", str(protocol_path), "--adapter", str(output / (phase + ".private.safetensors")),
            "--phase", phase, "--output", str(directory)]
    child_env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8",
                 "TMPDIR": p["paths"]["temporary_root"]}
    receipt = {"phase": phase, "argv": args, "status": "starting", "environment": child_env}
    records.append(receipt)
    started = time.monotonic()
    process = None
    primary = None
    with (output / (phase + ".stdout.log")).open("xb") as stdout, (output / (phase + ".stderr.log")).open("xb") as stderr:
        try:
            process = subprocess.Popen(args, cwd=here, stdin=subprocess.DEVNULL, stdout=stdout,
                stderr=stderr, start_new_session=True,
                env=child_env)
            receipt["pid"] = process.pid
            receipt["exit_code"] = process.wait(timeout=135)
        except BaseException as error:
            primary = error
            receipt["process_error"] = {"type": type(error).__name__, "message": str(error)}
        finally:
            if process is not None and process.poll() is None:
                cleanup = []
                for sig in (signal.SIGTERM, signal.SIGKILL):
                    if process.poll() is not None:
                        break
                    try:
                        os.killpg(process.pid, sig)
                        process.wait(timeout=5)
                    except BaseException as error:
                        cleanup.append({"signal": int(sig), "type": type(error).__name__, "message": str(error)})
                receipt["child_cleanup_errors"] = cleanup
            receipt["wall_seconds"] = time.monotonic() - started
            if process is not None:
                receipt["observed_returncode"] = process.returncode
                receipt["child_termination_confirmed"] = process.returncode is not None
    path = directory / "RESULT.json"
    result = None
    try:
        if path.is_file():
            raw = path.read_bytes()
            need(len(raw) <= 512 * 1024, "bounded evaluator result")
            receipt["result"] = pin(raw)
            result = json.loads(raw)
            receipt["counts"] = result.get("counts")
            receipt["evaluator_status"] = result.get("status")
    except BaseException as error:
        receipt["result_read_error"] = {"type": type(error).__name__, "message": str(error)}
        if primary is None:
            primary = error
    receipt["status"] = "process_returned" if primary is None else "process_failed"
    persist(output / (phase + ".process.json"), receipt)
    if primary is not None:
        raise RuntimeError("semantic process error; original recorded") from primary
    need(receipt.get("exit_code") == 0 and result is not None and result["status"] == "passed", "semantic process did not complete successfully")
    need(result["protocol"] == pin(protocol_path.read_bytes()), "semantic result protocol binding")
    raw_logits = checked_read(directory / "ACT2_LOGITS.private.f32le", result["logits_artifact"], 576)
    receipt["status"] = "complete"
    return result, raw_logits


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    os.umask(0o077)
    started, cpu = time.monotonic(), time.process_time()
    protocol_raw = args.protocol.read_bytes()
    p = json.loads(protocol_raw)
    need(p["status"] == "frozen_not_run" and p["schema"] == "hepta.f32-semantic-rollback-protocol.v1", "frozen loop protocol")
    need(pin(Path(__file__).read_bytes()) == p["new_sources"]["RUN_LOOP.py"], "coordinator source identity")
    output = Path(p["operation_root"])
    output.mkdir(mode=0o700, exist_ok=False)
    report = {"schema": "hepta.f32-semantic-rollback-result.v1", "passed": False,
              "protocol": pin(protocol_raw), "production_adoption": False,
              "live_checkpoint_modified": False, "new_holdout": False,
              "runtime_binary_source_commit": p["runtime_source_commit"],
              "native_quality_role_used": False, "native_affine_role_used": False,
              "semantic_backend": "frozen original Torch CPU ACT2 head in isolated child",
              "evaluations": [], "native_calls": [], "failure_records": [],
              "inverse_attempted": False, "bytes_restored": False, "semantics_restored": False,
              "cleanup_confirmed": False, "worker_termination_confirmed": False,
              "original_failures_retained": True}
    server = session = roots = None
    known_stage = None
    watched = {}
    def event(name, **fields):
        append_event(output / "EVENTS.jsonl", {"event": name, "elapsed_seconds": time.monotonic() - started, **fields})
    def expire(*_):
        raise TimeoutError("fixed main-body loop deadline")
    signal.signal(signal.SIGALRM, expire)
    signal.alarm(300)
    try:
        temporary_root = Path(p["paths"]["temporary_root"])
        need(temporary_root == output / "tmp", "task-bound temporary directory")
        temporary_root.mkdir(mode=0o700, exist_ok=False)
        info = temporary_root.lstat()
        need(temporary_root.resolve(strict=True) == temporary_root and
             stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and
             stat.S_IMODE(info.st_mode) == 0o700, "private canonical temporary directory")
        os.environ["TMPDIR"] = str(temporary_root)
        need(tempfile.gettempdir() == str(temporary_root), "coordinator temporary-directory binding")
        fs = os.statvfs(temporary_root)
        report["temporary_storage"] = {"path": str(temporary_root), "mode": 0o700,
            "uid": info.st_uid, "free_bytes_before": fs.f_bavail * fs.f_frsize,
            "worker_native_scratch": "existing Hepta service.store.root contract"}
        need(report["temporary_storage"]["free_bytes_before"] >= p["resources"]["minimum_temporary_filesystem_free_bytes"],
             "temporary filesystem headroom")
        need(pin((here / "SEMANTIC_HEAD.py").read_bytes()) == p["new_sources"]["SEMANTIC_HEAD.py"], "semantic source identity")
        semantics = load_module("semantic_head_io_only", here / "SEMANTIC_HEAD.py")
        read = semantics.read
        for name, expected in p["local_inputs"].items():
            read(here / name, expected)
        route, hepta_source = Path(p["paths"]["runtime_source"]), Path(p["paths"]["hepta_source"])
        binary, kernel = Path(p["paths"]["runtime_binary"]), Path(p["paths"]["kernel"])
        checkpoint = Path(p["paths"]["checkpoint"])
        checks = {str(Path(__file__)): p["new_sources"]["RUN_LOOP.py"],
                  str(here / "SEMANTIC_HEAD.py"): p["new_sources"]["SEMANTIC_HEAD.py"],
                  str(args.protocol): pin(protocol_raw), str(binary): p["runtime_binary"],
                  str(binary.with_name("hepta-runtime-jobctl")): p["jobctl_binary"],
                  str(kernel): p["kernel"], str(checkpoint): p["expected_adapters"]["restored"],
                  p["paths"]["f32_helper"]: p["f32_helper"]}
        checks.update({str(route / name): expected for name, expected in p["route_sources"].items()})
        for name, expected in checks.items():
            read(Path(name), expected, max(expected["bytes"], 512 * 1024))
            watched[name] = expected
        report["watched_sources_before"] = watched
        mem = {k: int(v.split()[0]) * 1024 for k, v in
               (line.split(":", 1) for line in Path("/proc/meminfo").read_text().splitlines())}
        need(mem["MemAvailable"] >= p["resources"]["minimum_host_memory_bytes"], "host memory headroom")
        report["MemAvailable_before"] = mem["MemAvailable"]
        original = read(checkpoint, p["expected_adapters"]["restored"], 16384)
        need(struct.unpack_from("<Q", original)[0] == 464, "fixed header extent")
        header, payload = original[:472], original[472:]
        need(len(payload) == 9516, "fixed payload extent")
        tensor = json.loads(original[8:472])["model.act_head.2.B"]
        need(tensor == {"dtype": "F32", "shape": [2, 1], "data_offsets": [256, 264]}, "fixed B support")
        old_bits = [struct.unpack_from("<I", payload, 4 * i)[0] for i in (64, 65)]
        need(all(bits & 0x7fffffff for bits in old_bits), "nonzero original B words")
        expected_payload = payload[:256] + bytes(8) + payload[264:]
        need(pin(header + expected_payload) == p["expected_adapters"]["stage"], "predeclared failure control bytes")
        persist(output / "source.private.safetensors", original)
        baseline_item, labels_item, logits_item = (p["semantic_inputs"][k]
            for k in ("baseline_result", "labels", "baseline_logits"))
        def bound_item(item):
            return read(Path(item["path"]), {k: item[k] for k in ("bytes", "sha256")})
        baseline = json.loads(bound_item(baseline_item))
        labels = json.loads(bound_item(labels_item))
        baseline_logits = bound_item(logits_item)
        need(baseline["status"] == "passed" and baseline["all_72_noop_word_equal"], "successful original baseline")
        report["environment_preflight"] = semantics.verify_environment(p, here)
        sys.path[:0] = [str(hepta_source), str(route / "workers/weight")]
        helper = load_module("frozen_actual_byte_helper", Path(p["paths"]["f32_helper"]))
        from qualify_native_route_mcp import Mcp, configuration
        from qualify_native_route import database_state
        from weight_runtime.errors import canonical, digest
        from weight_runtime.native_factory import AUTHORITY_SCHEMA, PROVIDER, hepta_source_identity
        from weight_runtime.native_lifecycle import SCHEMA
        from weight_runtime.transport import package_identity
        hepta_identity = hepta_source_identity(hepta_source)
        need(hepta_identity == p["hepta_package_sha256"], "frozen Hepta package")
        imports = canonical, digest, package_identity, hepta_source_identity, SCHEMA, PROVIDER, AUTHORITY_SCHEMA
        entry = route / "workers/weight/worker.py"
        forward = helper.patch_image(2379, [(i, b, 0) for i, b in zip((64, 65), old_bits)])
        inverse = helper.patch_image(2379, [(i, 0, b) for i, b in zip((64, 65), old_bits)])
        persist(output / "stage.private.patch", forward)
        persist(output / "inverse.private.patch", inverse)
        authority, admission, profile_sha = helper.prepare_manifest(output / "services", hepta_source,
            entry, kernel, pin(protocol_raw), pin(original), imports)
        report["compile_admission"] = admission
        store = Path(authority["native_service_roots"][0])
        roots = {"patch": store}
        need(database_state(roots)["patch"]["owned_calls"] == 0, "fresh task store")
        sessions = Path(p["paths"]["sessions_parent"]) / "fsloop1-session"
        need(len(os.fsencode(sessions)) + 40 <= 103, "bounded Unix socket path")
        sessions.mkdir(mode=0o700, exist_ok=False)
        config = configuration(output, sessions, binary, hepta_source, entry, authority)
        config["weight_workers"]["native_fixture"]["max_lifetime_seconds"] = 360
        config_path = output / "runtime.private.json"
        config_pin = persist(config_path, canonical(config) + b"\n")
        server = Mcp(binary, config_path, output, "semantic-controller")
        opened = server.call("weight_open", {"profile": "native_fixture",
            "idempotency_key": p["operation_key"], "params": {"provider": PROVIDER,
            "expected_profile_sha256": profile_sha, "timeout_ms": 30000, "idle_timeout_s": 180, "cpu_threads": 1}})
        session = opened["session_id"]
        open_reply = server.worker_reply(session)
        need(open_reply["ok"] and open_reply["result"]["fresh_official_leases"] == 3
             and open_reply["result"]["torch_initialized"] is False, "typed native open")
        report["open"] = {"admission": opened, "reply": open_reply}
        need(database_state(roots)["patch"]["active"] == 3, "three role leases")
        event("opened", session_id=session, worker_job=opened["job_id"])

        def invoke(label, patch, input_payload, expected):
            nonlocal known_stage
            request = {"session_id": session, "request_id": "semantic-" + label, "op": "probe",
                       "params": {"role": "patch", "function": "patch_f32", "arguments": [
                       {"bytes_hex": patch.hex()}, {"bytes_hex": input_payload.hex()}], "timeout_ms": 30000}}
            persist(output / (label + ".REQUEST.private.json"), request)
            event("native_intent", label=label, request_id=request["request_id"], input=pin(input_payload))
            evidence = {"label": label, "request_id": request["request_id"], "state": "intent"}
            report["native_calls"].append(evidence)
            job = server.call("weight_call", request)
            evidence["client_job"] = job
            reply = server.worker_reply(session, request["request_id"])
            evidence["reply"] = reply
            need(reply["ok"], "native invocation not confirmed: " + label)
            value = reply["result"]
            need(value["status"] == "returned" and value["termination_confirmed"] and value["values"] == [0], "native completion: " + label)
            evidence["state"] = "native_return_confirmed"
            need([(x["argument"], x["kind"]) for x in value["buffers"]] == [(0, "readbuf"), (1, "mutbuf")], "native buffer contract")
            patch_back, patch_pages = helper.mcp_buffer(server, store, value["buffers"][0], database_state)
            actual, payload_pages = helper.mcp_buffer(server, store, value["buffers"][1], database_state)
            need(patch_back == patch and actual == expected, "actual native buffer content")
            changed = [i for i in range(2379) if input_payload[4 * i:4 * i + 4] != actual[4 * i:4 * i + 4]]
            need(changed == [64, 65], "exact two-word support")
            evidence.update(state="buffer_verified", patch_read=patch_pages, payload_read=payload_pages,
                            input_payload=pin(input_payload), actual_payload=pin(actual), changed_words=changed)
            if label == "stage":
                known_stage = actual
            event("native_buffer_verified", label=label, actual_payload=pin(actual))
            return actual, request, job, reply

        def replay_known(request, job, reply):
            before = database_state(roots)
            repeated = server.call("weight_call", request)
            need(repeated["job_id"] == job["job_id"] and server.worker_reply(session, request["request_id"]) == reply, "same-key replay changed identity")
            need(database_state(roots) == before, "same-key replay invoked native code")

        def restore_known(reason):
            need(known_stage is not None and not report["inverse_attempted"], "only one inverse of confirmed bytes")
            report["inverse_attempted"] = True
            event("automatic_inverse_reason", reason=reason, input=pin(known_stage))
            restored, request, job, reply = invoke("inverse", inverse, known_stage, payload)
            need(header + restored == original, "whole checkpoint inverse")
            persist(output / "restored.private.safetensors", header + restored)
            report["bytes_restored"] = True
            report["restored_adapter"] = pin(header + restored)
            replay_known(request, job, reply)
            event("checkpoint_restored", adapter=report["restored_adapter"])

        actual, request, job, reply = invoke("stage", forward, payload, expected_payload)
        known_stage = actual
        persist(output / "stage.private.safetensors", header + actual)
        replay_known(request, job, reply)
        evaluation, logits = run_semantic(here, args.protocol, p, "stage", output, report["evaluations"], read)
        gate = actual_gate(evaluation, logits, baseline, baseline_logits, labels, "stage", p)
        report["candidate_gate"] = gate
        persist(output / "CANDIDATE_DECISION.json", gate)
        event("candidate_evaluated", decision=gate["decision"], gates=gate["gates"],
              actual_logits=pin(logits), evaluation=report["evaluations"][-1]["result"])
        need(gate["decision"] == "REJECT" and not gate["gates"]["PRICE32_ACT2_logits_byte_preserved"], "fixed failure control must be rejected from actual outputs")
        restore_known("ACTUAL_FROZEN_SEMANTIC_GATE_REJECTED")
        evaluation, logits = run_semantic(here, args.protocol, p, "restored", output, report["evaluations"], read)
        restored_gate = actual_gate(evaluation, logits, baseline, baseline_logits, labels, "restored", p)
        report["restored_gate"] = restored_gate
        need(restored_gate["decision"] == "ACCEPT" and restored_gate["all_72_logits_equal"]
             and restored_gate["all_72_v2_equal"], "actual restored semantics")
        report["semantics_restored"] = True
        event("semantics_restored", actual_logits=pin(logits))
        close = None
        for _ in range(8):
            close = server.call("weight_close", {"session_id": session})
            if close.get("closed"):
                break
        report["close"] = close
        need(close and close.get("closed") and close["cleanup_confirmed"] and close["worker_termination_confirmed"], "confirmed cleanup and termination")
        terminal = server.call("weight_status", {"session_id": session, "wait_seconds": 30})
        report["worker_terminal"] = terminal
        need(terminal["state"] in ("succeeded", "cancelled") and terminal.get("terminal_publication_confirmed") is True, "trusted worker terminal")
        final = database_state(roots)
        report["final_store"] = final
        need(final["patch"]["active"] == 0 and final["patch"]["owned_calls"] == 2, "exact call and lease counts")
        report.update(cleanup_confirmed=True, worker_termination_confirmed=True)
        need(helper.pin(config_path) == config_pin, "configuration unchanged")
        for name, expected in watched.items():
            read(Path(name), expected, max(expected["bytes"], 512 * 1024))
        need(hepta_source_identity(hepta_source) == hepta_identity and "torch" not in sys.modules, "coordinator and compiler isolation")
        report.update(watched_sources_unchanged=True, configuration_unchanged=True,
                      hepta_package_unchanged=True, original_source_unchanged=True,
                      duplicate_extra_native_invocations=0, actual_owned_calls=2)
        counts = [r["counts"] for r in report["evaluations"]]
        report["total_semantic_counts"] = {k: sum(row[k] for row in counts) for k in counts[0]}
        need(report["total_semantic_counts"]["head_returned"] == 144 and
             report["total_semantic_counts"]["base_hook_returns"] == 144 and
             report["total_semantic_counts"]["versioned_inference_calls"] == 144, "candidate72 plus restored72")
        report["passed"] = True
    except BaseException as error:
        report["failure_records"].append({"stage": "main", "type": type(error).__name__,
            "message": str(error), "traceback": traceback.format_exc()})
        if known_stage is not None and not report["inverse_attempted"]:
            try:
                restore_known("EVALUATION_OR_COORDINATOR_FAILURE_AFTER_CONFIRMED_STAGE")
            except BaseException as cleanup_error:
                report["failure_records"].append({"stage": "automatic_inverse", "type": type(cleanup_error).__name__,
                    "message": str(cleanup_error), "traceback": traceback.format_exc()})
        elif known_stage is None:
            report["inverse_not_attempted_reason"] = "NO_COMPLETE_VERIFIED_STAGE_BYTES; UNKNOWN EFFECTS ARE NEVER REPLAYED"
    finally:
        signal.alarm(0)
        cleanup_started = time.monotonic()
        if server is not None and session is not None and not report["passed"]:
            observations = []
            for tool, arguments in (("weight_close", {"session_id": session}),
                ("weight_cleanup", {"session_id": session, "request_id": "failed-semantic-cleanup",
                                    "op": "resume_original_close", "attempt": 1})):
                try:
                    observations.append({"tool": tool, "response": server.raw(tool, arguments)})
                except BaseException as error:
                    observations.append({"tool": tool, "error": type(error).__name__ + ": " + str(error)})
            report["failure_cleanup_observations"] = observations
        if server is not None:
            try:
                server.stop()
            except BaseException as error:
                report["passed"] = False
                report["failure_records"].append({"stage": "controller_stop", "type": type(error).__name__, "message": str(error)})
        if roots is not None:
            try:
                report["final_observed_store"] = database_state(roots)
            except BaseException as error:
                report["failure_records"].append({"stage": "final_store", "type": type(error).__name__, "message": str(error)})
        if "temporary_storage" in report:
            try:
                fs = os.statvfs(temporary_root)
                report["temporary_storage"]["free_bytes_after"] = fs.f_bavail * fs.f_frsize
                report["temporary_storage"]["retained_bytes_after"] = sum(
                    f.stat().st_size for f in temporary_root.rglob("*") if f.is_file())
                report["temporary_storage"]["peak_bytes_measured"] = False
            except BaseException as error:
                report["passed"] = False
                report["failure_records"].append({"stage": "temporary_storage_observation", "type": type(error).__name__, "message": str(error)})
        report["cleanup_wall_seconds"] = time.monotonic() - cleanup_started
        report["total_wall_seconds"] = time.monotonic() - started
        report["coordinator_CPU_seconds"] = time.process_time() - cpu
        report["analysis_and_source_preparation_excluded_from_run_clock"] = True
        report["operator_process_is_not_an_OS_sandbox"] = True
        report["artifact_total_bytes_before_result"] = sum(f.stat().st_size for f in output.rglob("*") if f.is_file())
        if report["artifact_total_bytes_before_result"] > 32 * 1024 * 1024:
            report["passed"] = False
            report["failure_records"].append({"stage": "artifact_bound", "message": "32 MiB exceeded"})
        receipt = persist(output / "RESULT.private.json", report)
        print(json.dumps({"passed": report["passed"], "bytes_restored": report["bytes_restored"],
                          "semantics_restored": report["semantics_restored"], "result": receipt,
                          "total_wall_seconds": report["total_wall_seconds"]}, sort_keys=True), flush=True)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
