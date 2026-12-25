# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Join the existing HIA owner and original read job, then one immutable inverse.

No module import below can dispatch this lifecycle. The reviewed executable
entry requires the exact separately frozen protocol SHA-256.
"""
from pathlib import Path
import base64
import copy
import hashlib
import json
import os
import re
import stat
import sys
import time
import types


def need(condition, code):
    if not condition:
        raise ValueError(code)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def strict(body):
    def pairs(rows):
        out = {}
        for key, value in rows:
            need(key not in out, "DUPLICATE_JSON_KEY")
            out[key] = value
        return out
    def constant(value):
        raise ValueError("NONFINITE_JSON_" + value)
    return json.loads(body, object_pairs_hook=pairs, parse_constant=constant)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def encoded(value):
    return canonical(value) + b"\n"


def identity(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns,
            st.st_mode, st.st_nlink, st.st_uid)


def no_links(path):
    need(path.is_absolute() and ".." not in path.parts, "ABSOLUTE_PATH")
    for part in (path, *path.parents):
        need(not part.is_symlink(), "NO_SOURCE_LINK_COMPONENT")


def stable(path, cap, pin=None):
    no_links(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_size <= cap and before.st_uid == os.geteuid(), "BOUNDED_REGULAR_OWNED_SOURCE")
        body = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    need(len(body) == before.st_size and identity(before) == identity(after) == identity(path.lstat()),
         "COMPLETE_STABLE_SOURCE")
    if pin is not None:
        need(len(body) == pin["bytes"] and sha(body) == pin["sha256"], "EXACT_SOURCE_PIN_" + path.name)
    return body


def exclusive(path, body):
    no_links(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())
    parent_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(parent_fd)
    finally:
        os.close(parent_fd)
    need(stable(path, len(body)) == body, "FULL_WRITE_READBACK")


def load_exact_module(name, body, path):
    # Compile only already pinned source bytes. No .pyc lookup or write.
    module = types.ModuleType(name)
    module.__file__ = str(path)
    exec(compile(body, str(path), "exec"), module.__dict__)
    return module


def pinned_executable(pin):
    path = Path(pin["path"])
    no_links(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_uid == os.geteuid()
             and before.st_mode & 0o111 and 0 < before.st_size <= 200 * 1024 * 1024,
             "OWNED_REGULAR_EXECUTABLE")
        header = os.read(fd, 64)
        need(header[:6] == b"\x7fELF\x02\x01" and int.from_bytes(header[18:20], "little") == 62,
             "ELF64_LITTLE_ENDIAN_X86_64_CONTROLLER")
        os.lseek(fd, 0, os.SEEK_SET)
        digest = hashlib.sha256()
        size = 0
        while True:
            block = os.read(fd, 65536)
            if not block:
                break
            size += len(block)
            digest.update(block)
        need(size == pin["bytes"] == before.st_size and digest.hexdigest() == pin["sha256"]
             and identity(before) == identity(os.fstat(fd)) == identity(path.lstat()),
             "COMPLETE_QUALIFIED_BINARY_PIN")
        os.lseek(fd, 0, os.SEEK_SET)
        return fd, identity(before)
    except BaseException:
        os.close(fd)
        raise


class Lifecycle:
    def __init__(self, root, output_root, protocol, protocol_sha, helper, verify):
        self.root = root
        self.output_root = output_root
        self.protocol = protocol
        self.protocol_sha = protocol_sha
        self.helper = helper
        self.verify = verify
        self.deadline = time.monotonic() + protocol["limits"]["cooperative_seconds"]
        self.counter = {}
        self.labels = set()
        self.client = None
        self.first_hia = {}
        self.bound_jobs = {}
        self.read_jobs = {}

    def save(self, name, value):
        exclusive(self.output_root / name, encoded(value))

    def check_time(self, seconds):
        need(time.monotonic() + seconds <= self.deadline, "COOPERATIVE_RPC_ADMISSION_DEADLINE")

    def call(self, label, tool, args, seconds, counter=None):
        if tool in {"process_wait", "process_read"}:
            job_id = args.get("job_id")
            need(job_id in self.read_jobs and args.get("host") == "x230",
                 "ONLY_REGISTERED_ACCEPTED_READ_JOBS_CAN_BE_OBSERVED")
            accepted_label = self.read_jobs[job_id]["label"]
            if tool == "process_wait":
                need(set(args) == {"host", "job_id", "timeout_seconds"}
                     and args["timeout_seconds"] == 30 and counter == "original_job_wait"
                     and label.startswith(accepted_label + "_WAIT_"), "EXACT_READ_WAIT_SCOPE")
            else:
                need(set(args) == {"host", "job_id", "stdout_offset", "stderr_offset", "limit"}
                     and args["limit"] == 16384 and counter == "original_job_read"
                     and label.startswith(accepted_label + "_WORKER_READ_")
                     and all(type(args[n]) is int and args[n] >= 0 for n in ["stdout_offset", "stderr_offset"]),
                     "EXACT_READ_LOG_SCOPE")
        else:
            need(tool in {"hia_read", "rea_inspect_model", "weight_hia_cohort_patch",
                          "weight_hia_cohort_restore", "weight_hia_cohort_status"},
                 "CONTINUATION_CANNOT_DISPATCH_EVALUATE_VERIFY_EMIT_OR_PROCESS_START")
        need(label not in self.labels and re.fullmatch("[A-Za-z0-9_]+", label), "UNIQUE_CALL_LABEL")
        self.labels.add(label)
        self.check_time(seconds)
        if counter is not None:
            self.counter[counter] = self.counter.get(counter, 0) + 1
            need(self.counter[counter] <= self.protocol["limits"]["call_caps"][counter],
                 "FROZEN_CALL_CAP_" + counter)
        self.save(label + "_INTENT.json", {"tool": tool, "arguments": args,
                                        "protocol_sha256": self.protocol_sha,
                                        "automatic_retry": False, "phase": "before_send"})
        result = self.client.call(tool, args, seconds)
        self.save(label + "_REPLY.json", result)
        return result

    @staticmethod
    def terminal(status, job_id):
        need(status["job_id"] == job_id, "SAME_ORIGINAL_JOB_STATUS")
        if status["state"] in {"running", "starting", "launching"}:
            return False
        need(status["state"] == "succeeded" and status["exit_code"] == 0
             and status["output_complete"] is True and status["output_durable"] is True
             and status["terminal_publication_confirmed"] is True,
             "ORIGINAL_JOB_MUST_HAVE_AUTHORITATIVE_COMPLETE_SUCCESS")
        for stream in ["stdout", "stderr"]:
            need(status["log_errors"][stream] is None
                 and status["log_synced"][stream] is True and status["log_truncated"][stream] is False
                 and status["log_bytes"][stream]["seen"] == status["log_bytes"][stream]["stored"],
                 "ORIGINAL_COMPLETE_UNTRUNCATED_LOGS")
        return True

    def wait_original(self, label, job_id):
        need(type(job_id) is str and re.fullmatch("[A-Za-z0-9_-]{1,128}", job_id), "ORIGINAL_JOB_ID")
        for index in range(4):
            status = self.call(label + "_WAIT_" + str(index), "process_wait",
                               {"host": "x230", "job_id": job_id, "timeout_seconds": 30}, 45,
                               counter="original_job_wait")
            if self.terminal(status, job_id):
                return status
        raise ValueError("ORIGINAL_JOB_NOT_TERMINAL_WITHIN_FOUR_OBSERVATIONS")

    def read_original_logs(self, label, job_id, status, max_pages=4):
        accumulated = {"stdout": bytearray(), "stderr": bytearray()}
        for page in range(max_pages):
            args = {"host": "x230", "job_id": job_id, "stdout_offset": len(accumulated["stdout"]),
                    "stderr_offset": len(accumulated["stderr"]), "limit": 16384}
            response = self.call(label + "_READ_" + str(page), "process_read", args, 45,
                                 counter="original_job_read")
            need(response["job_id"] == job_id, "LOG_ORIGINAL_JOB")
            for stream in accumulated:
                item = response[stream]
                body = bytes.fromhex(item["bytes_hex"])
                need(item["offset"] == len(accumulated[stream]) and item["next_offset"] == item["offset"] + len(body)
                     and item["size"] == status["log_bytes"][stream]["stored"],
                     "CONTIGUOUS_COMPLETE_LOG_PAGE")
                accumulated[stream].extend(body)
            if all(response[stream]["eof"] is True for stream in accumulated):
                for stream, body in accumulated.items():
                    need(len(body) == status["log_bytes"][stream]["stored"], "COMPLETE_ORIGINAL_LOG")
                    exclusive(self.output_root / (label + "." + stream), bytes(body))
                return {name: bytes(body) for name, body in accumulated.items()}
        raise ValueError("ORIGINAL_LOG_EXCEEDS_FROZEN_PAGE_CAP")

    def read_request_identity(self, args):
        binding = self.protocol["read_report_binding"]
        body = {"schema": "hia-agent-worker-request-v1", "tool": "hia_read",
                "arguments": args, "profile_sha256": binding["profile_sha256"],
                "catalog_sha256": binding["catalog_sha256"]}
        return sha(canonical(body))

    def read_response(self, response, args):
        need(set(response) == {"contract_version", "request_id", "result", "status"}
             and response["contract_version"] == "hepta.hia.agent-native.v1"
             and response["status"] == "completed"
             and type(response["request_id"]) is str
             and re.fullmatch("r-[0-9a-f]{64}", response["request_id"]),
             "CLOSED_SUCCESSFUL_ORIGINAL_READ_RESPONSE")
        result = response["result"]
        need(type(result) is dict and set(result) == {"artifact", "content", "encoding", "next_cursor"}
             and result["artifact"] == args["artifact"]
             and type(result["content"]) is str
             and result["encoding"] in {"utf8", "base64"}
             and (result["next_cursor"] is None
                  or (type(result["next_cursor"]) is str and 0 < len(result["next_cursor"]) <= 256)),
             "CLOSED_READ_PAGE_AND_ORIGINAL_ARTIFACT")
        self.verify.exact_ref(result["artifact"])
        return result

    def hia(self, label, tool, args, counter):
        need(tool == "hia_read" and counter == "hia_read_page", "CONTINUATION_READ_ONLY_DOMAIN")
        need(label not in self.first_hia, "NO_SECOND_FIRST_DOMAIN_CALL")
        self.first_hia[label] = {"tool": tool, "arguments": copy.deepcopy(args)}
        expected_request = self.read_request_identity(args)
        pending = self.protocol["pending_read_operations"].get(label)
        if pending is not None:
            # The original read was already sent. Only its existing job is
            # observed; no second hia_read request is issued for this page.
            need(pending["intent"]["tool"] == tool
                 and pending["intent"]["arguments"] == args
                 and pending["intent"]["automatic_retry"] is False,
                 "EXACT_PREVIOUSLY_ACCEPTED_READ_ARGUMENTS")
            first = pending["accepted_reply"]
            self.save(label + "_REUSED_ORIGINAL_ACCEPTANCE.json", pending)
        else:
            first = self.call(label, tool, args, 180, counter=counter)
        if first["status"] == "completed":
            need(pending is None, "PINNED_PENDING_READ_REQUIRES_ITS_ORIGINAL_JOB")
            return self.read_response(first, args)
        need(set(first) == {"contract_version", "request_id", "status", "operation"}
             and first["contract_version"] == "hepta.hia.agent-native.v1"
             and first["status"] == "accepted"
             and first["request_id"] == "hia_" + expected_request,
             "UNKNOWN_OR_REJECTED_READ_STOPS_WITHOUT_REISSUE")
        operation = first["operation"]
        need(type(operation) is dict
             and set(operation) == {"host", "job_id", "request_sha256", "report_artifact"}
             and operation["host"] == "x230"
             and operation["request_sha256"] == expected_request
             and operation["report_artifact"] is None
             and type(operation["job_id"]) is str
             and re.fullmatch("[A-Za-z0-9_-]{1,128}", operation["job_id"]),
             "EXACT_ACCEPTED_READ_WORKER_BINDING")
        job_id = operation["job_id"]
        need(job_id not in self.read_jobs, "ONE_ORIGINAL_JOB_PER_READ_PAGE")
        self.read_jobs[job_id] = {"operation": copy.deepcopy(operation),
                                  "arguments": copy.deepcopy(args), "label": label}
        status = self.wait_original(label, job_id)
        logs = self.read_original_logs(label + "_WORKER", job_id, status, max_pages=4)
        need(logs["stderr"] == b"", "ORIGINAL_READ_WORKER_NO_ERROR")
        report = strict(logs["stdout"])
        need(type(report) is dict and set(report) == {
            "schema", "tool", "request_sha256", "profile_sha256", "catalog_sha256",
            "worker_sha256", "backend_sha256", "complete", "response"},
            "EXACT_LEGACY_READ_REPORT_FIELD_SET")
        binding = self.protocol["read_report_binding"]
        need(report["schema"] == "hia-agent-worker-report-v1"
             and report["tool"] == "hia_read"
             and report["complete"] is True
             and report["request_sha256"] == expected_request
             and all(report[name] == binding[name] for name in binding),
             "FULL_ORIGINAL_READ_REPORT_MATCHES_REQUEST_PROFILE_AND_INSTALLATION")
        observed = self.read_response(report["response"], args)
        self.bound_jobs[label] = {"operation": operation, "status": status,
                                  "worker_report_sha256": sha(logs["stdout"]),
                                  "worker_report_bytes": len(logs["stdout"]),
                                  "hia_read_reissued": False}
        self.save(label + "_ORIGINAL_WORKER_READ_JOIN.json", self.bound_jobs[label])
        return observed


    def retain_issued_json(self, label, reference):
        self.verify.exact_ref(reference)
        retained = self.protocol["retained_issued_documents"].get(label)
        if retained is not None:
            need(reference == retained["reference"], "EXACT_PREVIOUSLY_ISSUED_DOCUMENT_REFERENCE")
            body = stable(Path(retained["pin"]["path"]), 1048576, retained["pin"])
            need(sha(body) == reference["sha256"], "COMPLETE_RETAINED_ISSUED_DOCUMENT")
            exclusive(self.output_root / "evidence" / (label + ".json"), body)
            return strict(body)
        args = {"catalog_sha256": self.protocol["catalog_sha256"], "artifact": reference, "max_bytes": 65536}
        body = bytearray()
        previous_cursors = set()
        for index in range(16):
            page = self.hia(label + "_PAGE_" + str(index), "hia_read", copy.deepcopy(args), "hia_read_page")
            need(page["artifact"] == reference, "ISSUED_REFERENCE_PRESERVED")
            if page["encoding"] == "utf8":
                part = page["content"].encode("utf-8")
            elif page["encoding"] == "base64":
                part = base64.b64decode(page["content"], validate=True)
            else:
                raise ValueError("UNSUPPORTED_ISSUED_PAGE_ENCODING")
            need(0 < len(part) <= 65536, "NONEMPTY_BOUNDED_ISSUED_PAGE")
            body.extend(part)
            need(len(body) <= 1048576, "ONE_MIB_DOCUMENT_CAP")
            cursor = page["next_cursor"]
            if cursor is None:
                result = bytes(body)
                need(sha(result) == reference["sha256"], "FULL_ISSUED_DOCUMENT_SHA")
                exclusive(self.output_root / "evidence" / (label + ".json"), result)
                return strict(result)
            need(type(cursor) is str and len(cursor) <= 256 and cursor not in previous_cursors,
                 "SERVER_ISSUED_FORWARD_CURSOR")
            previous_cursors.add(cursor)
            args["cursor"] = cursor
        raise ValueError("ISSUED_DOCUMENT_EXCEEDS_SIXTEEN_PAGES")

    def legacy_records(self, arguments):
        key = "hia-agent-" + sha(canonical({"tool": "hia_evaluate", "key": arguments["request_key"]}))
        directory = self.root / "controller-state/hia-legacy-evaluation-owners-v1"
        records = {}
        for suffix in ["intent", "entry", "binding"]:
            body = stable(directory / (key + "." + suffix + ".json"), 4 * 1024 * 1024)
            exclusive(self.output_root / ("LEGACY_OWNER_" + suffix.upper() + ".raw.json"), body)
            records[suffix] = {"bytes": len(body), "sha256": sha(body), "value": strict(body)}
        intent, entry, binding = [records[k]["value"] for k in ["intent", "entry", "binding"]]
        need(intent["schema"] == "hepta.hia.legacy-evaluation-intent.v1"
             and intent["owner_key"] == key and intent["transport_arguments"] == arguments,
             "EXACT_ORIGINAL_OWNED_INTENT")
        need(entry["schema"] == "hepta.hia.legacy-evaluation-entry.v1"
             and entry["owner_key"] == key and entry["intent_sha256"] == records["intent"]["sha256"]
             and entry["boundary"] == "native_local_ssh_spawn_entry"
             and entry["remote_execution_confirmed"] is False,
             "ORIGINAL_CONSUMED_ENTRY_IS_NOT_REMOTE_SUCCESS")
        need(binding["schema"] == "hepta.hia.legacy-evaluation-binding.v1"
             and binding["owner_key"] == key and binding["host"] == "x230"
             and binding["intent_sha256"] == records["intent"]["sha256"]
             and binding["entry_sha256"] == records["entry"]["sha256"]
             and binding["native_request_digest"] == entry["native_request_digest"],
             "COMPLETE_ORIGINAL_CUSTODY_CHAIN")
        authority = intent["authority"]
        need(authority["host"] == "x230" and authority["controller_state_dir"] == str(self.root / "controller-state")
             and authority["worker_state_root"] == self.protocol["worker_state_root"],
             "SAME_NEW_CONTROLLER_AND_WORKER_AUTHORITY")
        self.save("CLIENT_OWNER_READBACK.json", {
            "schema": "hepta.owned-hia-one-word.client-owner-readback.v86",
            "records": {k: {field: v[field] for field in ["bytes", "sha256"]} for k, v in records.items()},
            "native_authentication_performed_by_this_client": False,
            "client_sha_is_not_owner_authority": True})
        return records

    def read_native(self, label, receipt, request, mapping, expected_bytes, expected_origin, parent=None, restored_sha=None):
        aid = receipt["artifact_id"]
        need(type(aid) is str and re.fullmatch("whiav1_[0-9a-f]{64}", aid), "NATIVE_ARTIFACT_ID")
        destination = self.root / "controller-state/weight-artifacts-v1" / aid
        journal = self.root / "controller-state/weight-cohort-journal-v1" / ("f32-hia-v1-" + request["request_id"])
        model = stable(destination / "model.safetensors", 16364)
        manifest_bytes = stable(destination / "manifest.json", 1048576)
        intent_bytes = stable(journal / "intent.json", 1048576)
        outcome_bytes = stable(journal / "outcome.json", 1048576)
        for suffix, body in [("MODEL.safetensors", model), ("MANIFEST.raw.json", manifest_bytes),
                             ("OWNER_INTENT.raw.json", intent_bytes), ("OWNER_OUTCOME.raw.json", outcome_bytes)]:
            exclusive(self.output_root / (label + "_" + suffix), body)
        manifest, intent, outcome = [strict(b) for b in [manifest_bytes, intent_bytes, outcome_bytes]]
        result = self.verify.verify_cohort(
            receipt, manifest, manifest_bytes, intent, outcome, request, mapping, expected_bytes, model,
            self.protocol["cohort_implementation_sha256"], str(self.root), expected_origin, parent, restored_sha)
        self.save(label + "_READBACK.json", result)
        return result, manifest

    def main(self):
        profiles = strict(stable(self.root / "PROFILE_BINDINGS.json", 65536))["profiles"]
        mapping = strict(stable(self.root / "WORD_MAPPING.json", 65536))
        config = strict(stable(self.root / "runtime-config-owned-v86.json", 65536))
        installation = {name: config["hia_worker"][name] for name in ["catalog_sha256", "worker_sha256", "backend_sha256"]}
        baseline = stable(self.root / "inputs/BASELINE_RANK4.safetensors", 16364)
        expected = stable(self.root / "inputs/EXPECTED_ONE_WORD.safetensors", 16364)
        workload_bytes = stable(self.root / "inputs/workload.json", 1048576)
        workload = strict(workload_bytes)
        key = self.protocol["key_prefix"]
        catalog_sha = self.protocol["catalog_sha256"]
        self.check_time(30)
        initialization = self.client.request("initialize", {
            "protocolVersion": "2025-03-26", "capabilities": {},
            "clientInfo": {"name": "hepta-owned-hia-one-word-v86", "version": "1"}}, 30)
        self.save("INITIALIZE_RESPONSE.json", initialization)
        self.client.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self.check_time(30)
        catalogue = self.client.request("tools/list", {}, 30)
        self.save("ACTUAL_COMPLETE_CATALOGUE.json", catalogue)
        need(not catalogue.get("nextCursor"), "COMPLETE_UNPAGED_CATALOGUE")
        tools = catalogue["tools"]
        need(len({t["name"] for t in tools}) == len(tools), "UNIQUE_CATALOGUE_NAMES")
        by_name = {t["name"]: t for t in tools}
        names = ["hia_artifact", "hia_context", "hia_candidate", "hia_verify", "hia_emit", "hia_evaluate",
                 "hia_evaluate_owned", "hia_read", "process_start", "process_wait", "process_read",
                 "process_status", "rea_inspect_model", "weight_hia_cohort_patch",
                 "weight_hia_cohort_restore", "weight_hia_cohort_status"]
        need(all(n in by_name for n in names), "ALL_SOURCE_BOUND_TOOLS_PRESENT")
        for field in ["inputSchema", "outputSchema"]:
            need(by_name["hia_evaluate_owned"].get(field) == by_name["hia_evaluate"].get(field),
                 "OWNED_EVALUATION_KEEPS_NORMAL_DOMAIN_SCHEMA")
        required = {"weight_hia_cohort_patch": {"hia_origin", "request_id", "path", "expected_sha256",
                                              "plan", "members", "maximum_stored_update_l2_norm"},
                    "weight_hia_cohort_restore": {"request_id", "artifact_id"},
                    "weight_hia_cohort_status": {"request_id"}}
        for name, fields in required.items():
            schema = by_name[name]["inputSchema"]
            need(schema["additionalProperties"] is False and set(schema["required"]) == fields
                 and set(schema["properties"]) == fields, "CLOSED_NATIVE_INPUT_" + name)

        # Reuse only the exact already-completed original evaluation.
        # Never call hia_evaluate_owned: its absent-owner branch may dispatch.
        evaluation_args = strict(stable(self.root / "EVALUATION_ARGUMENTS.json", 65536))
        evaluated = strict(stable(self.root / "EVALUATION_RESULT.json", 65536))
        need(evaluation_args == self.protocol["original_evaluation_arguments"]
             and evaluated == self.protocol["original_evaluation_result"], "EXACT_ORIGINAL_COMPLETED_EVALUATION")
        original_workload = strict(stable(self.root / "ARTIFACT_WORKLOAD_OBSERVE_REPLY.json", 65536))
        need(original_workload["status"] == "completed", "ORIGINAL_COMPLETED_WORKLOAD_ARTIFACT")
        artifacts = {"WORKLOAD": self.verify.exact_ref(original_workload["result"]["artifact"])}
        need(artifacts["WORKLOAD"]["sha256"] == sha(workload_bytes), "ORIGINAL_WORKLOAD_BYTES")
        records = self.legacy_records(evaluation_args)
        original_binding = records["binding"]["value"]
        original_status = strict(stable(self.root / "EVALUATION_RETAINED_STATUS_REPLY.json", 65536))
        need(self.terminal(original_status, original_binding["job_id"]), "PINNED_ORIGINAL_TERMINAL")
        # Saved original status is not a claim of a fresh status observation.
        # The native join itself re-observes the existing owner and original job.
        original_report = strict(stable(self.root / "EVALUATION_ORIGINAL.stdout", 65536))
        need(original_report["schema"] == "hia-agent-worker-report-v1"
             and original_report["tool"] == "hia_evaluate"
             and original_report["complete"] is True
             and original_report["response"]["status"] == "completed"
             and original_report["response"]["result"] == evaluated, "ORIGINAL_FULL_WORKER_RESULT")
        receipt = self.retain_issued_json("EVALUATION_RECEIPT", evaluated["evaluation_receipt"])
        measured = self.retain_issued_json("MEASUREMENTS", evaluated["measurements"])
        cost = self.retain_issued_json("FULL_COST_LEDGER", evaluated["full_cost_ledger"])
        need(measured["workload"] == artifacts["WORKLOAD"], "ACTUAL_WORKLOAD_REFERENCE")
        client_check = self.verify.verify_evaluation(evaluated, evaluation_args, receipt, measured, cost,
                                                    workload, mapping, installation)
        self.save("ACTUAL_WORD_OBSERVATION.json", client_check)

        patch = strict(stable(self.root / "PATCH_TEMPLATE.json", 65536))
        patch["hia_origin"] = {"evaluation_arguments": evaluation_args,
                              "evaluation_receipt_path": str(self.output_root / "evidence/EVALUATION_RECEIPT.json"),
                              "measurements_path": str(self.output_root / "evidence/MEASUREMENTS.json"),
                              "full_cost_ledger_path": str(self.output_root / "evidence/FULL_COST_LEDGER.json"),
                              "workload_path": str(self.root / "inputs/workload.json")}
        descriptor = self.call("INSPECT", "rea_inspect_model",
                               {"path": patch["path"], "hash": "full", "collection": "tensors", "offset": 0, "limit": 64},
                               30, "native_inspect")
        self.verify.verify_descriptor(descriptor, patch["path"], mapping["source"]["sha256"])
        # Admit the first publication only with room for both normal 340-second
        # RPC envelopes, two status calls, and bounded local readback overhead.
        # Unknown native effects still stop this driver; this is no replay right.
        self.parameter_journal_preflight()
        self.check_time(760)
        forward = self.call("PATCH", "weight_hia_cohort_patch", patch, 340, "native_patch")
        forward_origin = forward["hia_origin_admission"]
        owner = self.verify.verify_forward_origin(forward_origin, evaluation_args, evaluated, mapping, installation, records)
        need(owner["response_sha256"] == sha(canonical(original_report["response"]))
             and owner["worker_request_sha256"] == original_report["request_sha256"]
             and owner["profile_sha256"] == original_report["profile_sha256"], "ACTUAL_OWNER_REPORT_EQUALITY")
        forward_check, forward_manifest = self.read_native("PATCH", forward, patch, mapping, expected, forward_origin)
        status_forward = self.call("PATCH_STATUS", "weight_hia_cohort_status", {"request_id": patch["request_id"]},
                                   30, "native_status")
        self.verify.verify_status(status_forward, forward, forward_check["manifest_sha256"], patch["request_id"])
        rejection = strict(stable(self.root / "PARTIAL_REJECTION.json", 65536))
        need(rejection["decision"] == "UNQUALIFIED_PARTIAL_EDIT"
             and rejection["scientific_evaluation"] == "NO_SCIENTIFIC_EVALUATION"
             and rejection["quality_qualified"] is False, "PARTIAL_EDIT_NOT_SCIENTIFICALLY_QUALIFIED")
        self.save("DECISION.json", {**rejection, "artifact_id": forward["artifact_id"],
                                   "reason_for_inverse": "predeclared immutable mechanism qualification complete"})
        restore_request = {"request_id": self.protocol["restore_request_id"], "artifact_id": forward["artifact_id"]}
        restored = self.call("RESTORE", "weight_hia_cohort_restore", restore_request, 340, "native_restore")
        inverse_request = copy.deepcopy(patch)
        inverse_request["request_id"] = restore_request["request_id"]
        inverse_request["path"] = forward["artifact_path"]
        inverse_request["expected_sha256"] = forward["sha256"]
        edit = inverse_request["members"][0]["edits"][0]
        edit["expected_hex"], edit["replacement_hex"] = edit["replacement_hex"], edit["expected_hex"]
        inverse_origin = {"schema": "hepta.weight.hia-native-inverse.v1",
                          "kind": "native_inverse_of_authenticated_hia_forward",
                          "forward_artifact_id": forward["artifact_id"],
                          "forward_manifest_sha256": forward_check["manifest_sha256"],
                          "forward_source_sha256": patch["expected_sha256"], "forward_target_sha256": forward["sha256"],
                          "forward_origin": forward_origin, "new_hia_execution": False,
                          "inverse_words_hia_evaluated": False, "behavior_quality_qualified": False,
                          "production_eligible": False}
        reverse_check, _ = self.read_native("RESTORE", restored, inverse_request, mapping, baseline, inverse_origin,
                                            parent=forward["artifact_id"], restored_sha=patch["expected_sha256"])
        status_reverse = self.call("RESTORE_STATUS", "weight_hia_cohort_status",
                                   {"request_id": restore_request["request_id"]}, 30, "native_status")
        self.verify.verify_status(status_reverse, restored, reverse_check["manifest_sha256"], restore_request["request_id"])
        return {"status": "OWNED_HIA_ONE_WORD_RETAINED_CONTINUATION_COMPLETED",
                "hia_evaluation": {"request_key": evaluation_args["request_key"], "owner": owner,
                                   "result": evaluated, "original_native_job_id": original_binding["job_id"]},
                "native_forward": forward_check, "native_inverse": reverse_check,
                "actual_word_observation": client_check, "quality_qualified": False,
                "effective_parent_budget_evaluated": False, "production_eligible": False,
                "full_3072_join_qualified": False, "live_model_or_incumbent_modified": False,
                "inverse_is_new_immutable_artifact": True}

    def verify_proof(self, result, claim, core, context):
        need(result["adopted"] is False and result["candidate"] == core, "EXACT_PROOF_CANDIDATE")
        checks = self.verify.array(result, "checks", 1)
        need(checks[0]["claim"] == claim and checks[0]["status"] == "proved"
             and checks[0]["subject"]["candidate_core_sha256"] == core["sha256"]
             and checks[0]["subject"]["context"] == context
             and checks[0]["execution_authority_granted"] is False
             and checks[0]["global_safety_proved"] is False, "EXPLICIT_SCOPED_PROOF")


def entry():
    output = Path(__file__).resolve().parent
    need(len(sys.argv) == 2 and re.fullmatch("[0-9a-f]{64}", sys.argv[1]), "EXACT_PROTOCOL_ARGUMENT")
    protocol_bytes = stable(output / "CONTINUATION_PROTOCOL.json", 1048576)
    need(sha(protocol_bytes) == sys.argv[1], "EXACT_CONTINUATION_PROTOCOL")
    protocol = strict(protocol_bytes)
    need(protocol["schema"] == "hepta.owned-hia-one-word.retained-async-continuation.v8"
         and str(output) == protocol["output_root"] and protocol["state"] == "FROZEN_NOT_EXECUTED",
         "FROZEN_CONTINUATION_SCOPE")
    authority = Path(protocol["authority_root"])
    need(output.parent == authority and not (output / "__pycache__").exists(), "SAME_AUTHORITY_CHILD_SCOPE")
    no_links(output)
    need(stat.S_IMODE(output.stat().st_mode) == 0o700 and output.stat().st_uid == os.geteuid(), "PRIVATE_CONTINUATION_ROOT")
    before = {}
    for item in protocol["readonly_history"]:
        need(item["path"] not in before, "UNIQUE_RETAINED_PIN")
        before[item["path"]] = stable(Path(item["path"]), 1048576, item)
    for item in protocol["files"]:
        relative = Path(item["path"])
        need(not relative.is_absolute() and ".." not in relative.parts, "CONFINED_CONTINUATION_SOURCE")
        before[str(output / relative)] = stable(output / relative, 1048576, item)
    previous_protocol = strict(before[str(authority / "PROTOCOL_FROZEN.json")])
    for item in previous_protocol["files"]:
        path = authority / item["path"]
        before[str(path)] = stable(path, 1048576, item)
    previous = strict(before[str(authority / "RESULT.json")])
    need(previous["status"] == "FAILED_OR_UNKNOWN"
         and previous["error"] == {"type":"FileNotFoundError", "message":protocol["original_error_message"]}
         and previous["call_attempts"] == protocol["first_call_attempts"]
         and previous["source_unchanged_check_completed"] is True
         and previous["old_history_config_unchanged"] is True
         and previous["runtime_close"]["exit_observed"] is True
         and previous["runtime_close"]["exit_code"] == 0
         and previous["runtime_close"]["forced_signal_sent"] is False,
         "EXACT_CLOSED_PREWRITE_FAILURE")
    need(all(previous["call_attempts"].get(k, 0) == 0 for k in
             ["native_inspect", "native_patch", "native_restore", "native_status"]), "NO_PREVIOUS_PARAMETER_CALL")
    trace = before[str(authority / "MCP_TRANSCRIPT.jsonl")]
    seen = {}
    for line in trace.splitlines():
        row = strict(line)
        need(row["direction"] in {"request", "response"}, "ORIGINAL_TRACE_DIRECTION")
        if row["direction"] == "request" and row["message"].get("method") == "tools/call":
            name = row["message"]["params"]["name"]
            seen[name] = seen.get(name, 0) + 1
    need(seen == protocol["original_tool_request_counts"], "COMPLETE_ORIGINAL_TOOL_TRACE")
    need(not any(name.startswith("weight_") or name == "rea_inspect_model" for name in seen),
         "ORIGINAL_TRACE_HAS_NO_PARAMETER_DISPATCH")
    original_stdout = before[str(authority / "MCP_STDOUT.jsonl")]
    need(original_stdout.endswith(b"\n"), "COMPLETE_ORIGINAL_STDOUT_LINE")
    for line in original_stdout.splitlines(): strict(line)
    config = strict(before[str(authority / "runtime-config-owned-v86.json")])
    need(config["state_dir"] == str(authority / "controller-state")
         and config["controller_workspace_roots"] == [str(authority)]
         and config["hia_worker"]["state_root"] == protocol["worker_state_root"], "UNCHANGED_ORIGINAL_AUTHORITY")
    owner_key = protocol["original_owner_key"]
    for suffix in ["intent", "entry", "binding"]:
        live = str(authority / "controller-state/hia-legacy-evaluation-owners-v1" / (owner_key + "." + suffix + ".json"))
        copy_path = str(authority / ("LEGACY_OWNER_" + suffix.upper() + ".raw.json"))
        need(before[live] == before[copy_path], "ORIGINAL_LIVE_CUSTODY_EQUALS_SAVED_RECORD")
    patch = strict(before[str(authority / "PATCH_TEMPLATE.json")])
    def no_previous_parameter_journal():
        for request_id in [patch["request_id"], protocol["restore_request_id"]]:
            journal = authority / "controller-state/weight-cohort-journal-v1" / ("f32-hia-v1-" + request_id)
            no_links(journal)
            need(not journal.exists(), "EXISTING_PARAMETER_JOURNAL_REFUSED")
    prior_root = Path(protocol["previous_continuation_root"])
    prior = strict(before[str(prior_root / "RESULT.json")])
    need(prior["status"] == "FAILED_OR_UNKNOWN"
         and prior["error"] == {"type":"ValueError", "message":"SYNCHRONOUS_HIA_READ_REQUIRED_NO_WAIT_OR_REISSUE"}
         and prior["continuation_call_attempts"] == {"hia_read_page":2}
         and prior["cumulative_call_attempts"] == protocol["original_call_attempts"]
         and prior["old_history_config_owner_unchanged"] is True
         and prior["source_unchanged_check_completed"] is True
         and prior["runtime_close"]["exit_observed"] is True
         and prior["runtime_close"]["exit_code"] == 0
         and prior["runtime_close"]["forced_signal_sent"] is False,
         "EXACT_PREVIOUS_READ_ONLY_ASYNC_STOP")
    need(prior["sum_active_driver_wall_seconds"] == protocol["original_active_wall_seconds"]
         and prior["prior_active_wall_seconds"] == previous["wall_seconds"],
         "RETAIN_ALL_PREVIOUS_ACTIVE_WALL")
    prior_requests = {}
    prior_trace = before[str(prior_root / "MCP_TRANSCRIPT.jsonl")]
    need(prior_trace.endswith(b"\n"), "COMPLETE_PREVIOUS_TRACE_LINE")
    for line in prior_trace.splitlines():
        row = strict(line)
        need(row["direction"] in {"request", "response"}, "PREVIOUS_TRACE_DIRECTION")
        if row["direction"] == "request" and row["message"].get("method") == "tools/call":
            name = row["message"]["params"]["name"]
            prior_requests[name] = prior_requests.get(name, 0) + 1
    need(prior_requests == {"hia_read":2}, "PREVIOUS_FULL_TRACE_HAS_ONLY_TWO_READS")
    prior_stdout = before[str(prior_root / "MCP_STDOUT.jsonl")]
    need(prior_stdout.endswith(b"\n"), "COMPLETE_PREVIOUS_STDOUT_LINE")
    for line in prior_stdout.splitlines(): strict(line)
    pending = protocol["pending_read_operations"]["MEASUREMENTS_PAGE_0"]
    need(pending["intent"] == strict(before[str(prior_root / "MEASUREMENTS_PAGE_0_INTENT.json")])
         and pending["accepted_reply"] == strict(before[str(prior_root / "MEASUREMENTS_PAGE_0_REPLY.json")]),
         "ORIGINAL_ACCEPTED_READ_BINDING_UNCHANGED")
    no_previous_parameter_journal()
    exclusive(output / "RUN_ONCE_CLAIM.json", encoded({"schema":"hepta.owned-hia-one-word.continuation-claim.v8",
        "protocol_sha256":sys.argv[1],"pid":os.getpid(),"automatic_retry":False,
        "same_original_authority":True,"new_evaluation_calls":0,"maximum_first_patch_calls":1,"maximum_inverse_calls":1}))
    evidence = output / "evidence"
    evidence.mkdir(mode=0o700)
    need(stat.S_IMODE(evidence.lstat().st_mode) == 0o700 and evidence.stat().st_uid == os.geteuid(),
         "PRIVATE_NEW_EVIDENCE_DIRECTORY")
    directory_fd = os.open(output, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try: os.fsync(directory_fd)
    finally: os.close(directory_fd)
    helper = load_exact_module("native_stdio_retained_v8", before[str(authority / "native_stdio.py")], authority / "native_stdio.py")
    verify = load_exact_module("verify_one_word_retained_v8", before[str(authority / "verify_one_word.py")], authority / "verify_one_word.py")
    lifecycle = Lifecycle(authority, output, protocol, sys.argv[1], helper, verify)
    # Called again by main after normal initialize and just before first patch;
    # the normal controller inventory lock is held at that point.
    lifecycle.parameter_journal_preflight = no_previous_parameter_journal
    result = {"schema":"hepta.owned-hia-one-word.continuation-result.v8","status":"FAILED_OR_UNKNOWN",
        "protocol_sha256":sys.argv[1],"original_failed_result_sha256":protocol["original_failed_result_sha256"],
        "original_evaluation_job_id":protocol["original_evaluation_job_id"],
        "new_hia_evaluations":0,"new_worker_namespace_calls":0,"old_owner_copied":False,
        "new_evaluate_emit_verify_process_start_calls":0,"quality_qualified":False,"production_eligible":False,
        "runtime_installed":False,"model_forwards":0,"gradient_steps":0,"full_3072_join_qualified":False,
        "original_runtime_config_changed":False,"source_unchanged_check_completed":False}
    executable_fd = None
    started = time.monotonic()
    try:
        executable_fd, executable_identity = pinned_executable(protocol["runtime"])
        build = strict(before[protocol["build_result"]["path"]])
        need(build["status"] == "BUILD_AND_FINITE_TESTS_COMPLETED", "ORIGINAL_BUILD_QUALIFIED")
        lifecycle.client = helper.MCP(executable_fd, output, authority / "runtime-config-owned-v86.json")
        no_previous_parameter_journal()
        result.update(lifecycle.main())
        need(identity(os.fstat(executable_fd)) == executable_identity
             == identity(Path(protocol["runtime"]["path"]).lstat()), "UNCHANGED_QUALIFIED_BINARY")
    except BaseException as exc:
        result["error"] = {"type":type(exc).__name__,"message":str(exc)[:2048]}
        result["further_mutation_refused"] = True
        result["original_identity_preserved_no_replay"] = True
    finally:
        if lifecycle.client is not None: result["runtime_close"] = lifecycle.client.close()
        if executable_fd is not None: os.close(executable_fd)
        try:
            for path, body in before.items():
                need(stable(Path(path), len(body)) == body, "ORIGINAL_OR_SOURCE_POSTCHECK_" + Path(path).name)
            need(stable(output / "CONTINUATION_PROTOCOL.json", len(protocol_bytes)) == protocol_bytes,
                 "CONTINUATION_PROTOCOL_POSTCHECK")
            result["source_unchanged_check_completed"] = True
            result["old_history_config_owner_unchanged"] = True
        except BaseException as exc:
            result["postcheck_error"] = {"type":type(exc).__name__,"message":str(exc)[:2048]}
            result["status"] = "FAILED_OR_UNKNOWN"
        result["continuation_call_attempts"] = lifecycle.counter
        result["cumulative_call_attempts"] = {key:protocol["original_call_attempts"].get(key,0)+lifecycle.counter.get(key,0)
            for key in set(protocol["original_call_attempts"]) | set(lifecycle.counter)}
        if any(count > protocol["original_call_caps"][key]
               for key, count in result["cumulative_call_attempts"].items()):
            result["budget_failure"] = "CUMULATIVE_ORIGINAL_CALL_CAP"
            result["status"] = "FAILED_OR_UNKNOWN"
        result["wall_seconds"] = time.monotonic() - started
        result["prior_active_wall_seconds"] = protocol["original_active_wall_seconds"]
        result["sum_active_driver_wall_seconds"] = result["wall_seconds"] + protocol["original_active_wall_seconds"]
        result["elapsed_time_between_controllers_is_not_active_wall"] = True
        result["read_only_jobs_known"] = lifecycle.read_jobs
        result["read_only_jobs_joined"] = lifecycle.bound_jobs
        result["phase_prefix"] = sorted(lifecycle.labels)
        exclusive(output / "RESULT.json", encoded(result))
        print(json.dumps({"status":result["status"],"result_sha256":sha(encoded(result)),
            "result_bytes":len(encoded(result)),"continuation_call_attempts":lifecycle.counter},sort_keys=True),flush=True)
    return 0 if result["status"] == "OWNED_HIA_ONE_WORD_RETAINED_CONTINUATION_COMPLETED" else 2

if __name__ == "__main__":
    raise SystemExit(entry())
