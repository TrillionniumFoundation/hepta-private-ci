"""Read-only admission and private evidence for one ERROR diagnostic.

This module never instantiates Ledger, never invokes adapter status/logs/artifacts,
and never imports or executes downloaded files. All runtime outputs are private.
"""
from __future__ import annotations
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import sys
import time

LIMIT = 72 << 20
RESERVE = 64 << 10
OLD_PROTOCOL = {"bytes": 2017, "sha256": "2e1af9aab2c0a9e855a11a63aad1c03c09a97d3899b6ce738d20ef59d1401bb3"}
OLD_ENTRY = {"bytes": 8449, "sha256": "f60c4720b78a1e11912ba7eb66e6c89f42761db09eccd8b3a0a0493139134a4d"}
OLD_ACCOUNT = {"bytes": 6455, "sha256": "0b1b3c0650b81f33cc0ddcb0ea7f232e0e2004ee87ce49672b94b0ee138f8c70"}
LOG_ACCOUNT = {"bytes": 2865, "sha256": "71c7eaf973d9f239d2b4e2142c247827724693ca3b8ce090a65b854ff367c092"}
LOG_PROVIDER = {"bytes": 2203, "sha256": "37ef46df983172ad923e10a4915937ef435ba778a4fd7b27d6c6ef93d8092ae1"}
MANIFEST = None  # Not exposed by the original console; authenticated v1 path plus closure gates below.
MANIFEST_NAME = "fresh5_numeric235_v1/EXECUTION_MANIFEST.json"
BUNDLE = {"bytes": 73545, "sha256": "28c954f5c19ac259159afddb372bbb07d037fd292406c9662e582ef42d83ce16"}
WORKER_SHA = "55838455939a7674e11d9b44757364759a9b4a3e781369bf5ca07456b28e57eb"
OWNER_REQUEST_SHA = "05e84450de482f9319cbba54bd6f2b7e2acc79bc8617bcc5a48d6bd3d32b9ba3"
STUDY_ID = "wsp-fresh5-retained32-cp313-numpy235-numeric-4cbd-v1"
PRIOR_KEYS = frozenset(("config", "record", "source", "submit_ack", "status",
                        "account_log", "provider_log"))


class Refusal(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def require(condition, code):
    if not condition:
        raise Refusal(code)


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def expected_pin(value):
    require(isinstance(value, dict) and set(value) == {"bytes", "sha256"}
            and type(value["bytes"]) is int and 0 <= value["bytes"] <= LIMIT
            and isinstance(value["sha256"], str)
            and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]) is not None,
            "INVALID_WHOLE_PIN")
    return value


def read_regular(path, limit=LIMIT):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_uid == os.getuid() and before.st_size <= limit,
                "INPUT_FILE_OWNER_TYPE_OR_SIZE")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(limit + 1)
        after = os.fstat(fd)
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        require(len(raw) <= limit and len(raw) == before.st_size
                and all(getattr(before, k) == getattr(after, k) for k in fields),
                "INPUT_CHANGED_DURING_READ")
        return raw
    finally:
        os.close(fd)


def absolute(value):
    require(isinstance(value, str) and "\0" not in value
            and Path(value).is_absolute() and ".." not in Path(value).parts,
            "ABSOLUTE_PATH_REQUIRED")
    return Path(value)


def read_bound(item, limit=2 << 20):
    require(isinstance(item, dict) and set(item) == {"path", "bytes", "sha256"},
            "INPUT_DESCRIPTOR_SCHEMA")
    wanted = expected_pin({k: item[k] for k in ("bytes", "sha256")})
    raw = read_regular(absolute(item["path"]), limit)
    require(pin(raw) == wanted, "INPUT_WHOLE_PIN_MISMATCH")
    return raw


def load_named(name, path):
    require(name not in sys.modules, "FOREIGN_PRELOADED_MODULE")
    spec = importlib.util.spec_from_file_location(name, path)
    require(spec is not None and spec.loader is not None, "MODULE_SPEC")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    require(Path(module.__file__).resolve() == Path(path).resolve(), "MODULE_ORIGIN")
    return module


class Evidence:
    """Create-only private files; aggregate retained bytes include RPCs and inputs."""
    def __init__(self, root, protocol_sha, request_sha, started_cpu, started_wall):
        self.root = root
        self.used = 0
        self.events = 0
        self.started_cpu = started_cpu
        self.started_wall = started_wall
        self.rpc_attempts = {}
        self.rpc_completed = {}
        self.download_attempts = 0
        self.outputs = []
        self.rpcs = []
        self.prior_unchanged = None
        self.current_remote_state = None
        self.interpreter_admitted = False
        self.error = None
        self.write("INTENT.private.json", encoded({
            "schema": "hepta-error-diagnostic-intent-v1",
            "protocol_sha256": protocol_sha, "request_sha256": request_sha,
            "create_only": True, "provider_notebook_mutations_permitted": 0,
            "source_execution_permitted": 0, "retention_limit_bytes": LIMIT,
        }))

    def remaining(self):
        return max(0, LIMIT - RESERVE - self.used)

    def write(self, name, raw, *, final=False):
        limit = LIMIT - self.used if final else self.remaining()
        require(len(raw) <= limit, "DIAGNOSTIC_RETENTION_LIMIT")
        path = self.root / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            view = memoryview(raw)
            while view:
                n = os.write(fd, view)
                require(n > 0, "EVIDENCE_SHORT_WRITE")
                self.used += n
                view = view[n:]
            os.fsync(fd)
        finally:
            os.close(fd)
        return pin(raw)

    def event(self, kind, **values):
        self.events += 1
        return self.write(f"events/{self.events:04d}.json",
                          encoded({"kind": kind, **values}))

    def response(self, action, value):
        # Original transport returns parsed objects, not HTTP body bytes.
        raw = encoded(value)
        if len(raw) > self.remaining():
            count = self.remaining()
            kept = self.write(f"rpc/{action}.parsed-prefix.bin", raw[:count])
            self.rpcs.append({"action": action, "complete": False,
                              "returned_parsed_serialization": pin(raw), "retained_prefix": kept})
            raise Refusal("RPC_EVIDENCE_EXCEEDS_REMAINING_CAP")
        retained = self.write(f"rpc/{action}.parsed.json", raw)
        self.rpcs.append({"action": action, "complete": True, **retained})
        return retained

    def checkpoint(self):
        # Cooperative deadline, not an asynchronous process/connection killer.
        require(time.monotonic() - self.started_wall <= 600, "BETWEEN_CALL_WALL_LIMIT")
        require(time.process_time() - self.started_cpu <= 30, "BETWEEN_CALL_CPU_LIMIT")

    def finish(self, complete, error):
        self.error = error
        out = {
            "schema": "hepta-error-only-diagnostic-v2",
            "status": "DIAGNOSTIC_COLLECTION_COMPLETE" if complete else "DIAGNOSTIC_INCOMPLETE",
            "original_remote_state": "ERROR",
            "original_scientific_status": "FAILED",
            "newly_observed_remote_state": self.current_remote_state,
            "original_formal_interpreter_admitted": self.interpreter_admitted,
            "scientific_complete": False,
            "original_artifacts_receipt_written": False,
            "original_prior_bytes_unchanged": self.prior_unchanged,
            "rpc_attempts": self.rpc_attempts, "rpc_completed": self.rpc_completed,
            "parsed_rpc_evidence": self.rpcs, "download_attempts": self.download_attempts,
            "outputs": self.outputs, "error": error,
            "retained_bytes_before_final_receipts": self.used,
            "cost_start": "first entry main statement; interpreter/import startup excluded",
            "local_process_CPU_prefix_seconds": time.process_time() - self.started_cpu,
            "local_wall_prefix_seconds": time.monotonic() - self.started_wall,
            "provider_compute_or_GPU_time_measured": False,
            "credential_refresh_may_update_original_oauth_file": True,
            "transport_raw_HTTP_body_available": False,
            "cost_tail_after_receipt_construction": "UNKNOWN",
            "no_model_import_or_execution": True,
        }
        private_pin = self.write("RESULT.private.json", encoded(out), final=True)
        safe = {k: out[k] for k in (
            "schema", "status", "original_remote_state", "original_scientific_status",
            "newly_observed_remote_state", "original_formal_interpreter_admitted",
            "scientific_complete", "original_artifacts_receipt_written",
            "original_prior_bytes_unchanged", "rpc_attempts", "rpc_completed",
            "download_attempts", "local_process_CPU_prefix_seconds",
            "local_wall_prefix_seconds", "provider_compute_or_GPU_time_measured",
            "cost_tail_after_receipt_construction", "no_model_import_or_execution")}
        safe.update(result_pin=private_pin, output_count=len(self.outputs),
                    complete_http_files=sum(x.get("whole_http_verified") is True for x in self.outputs),
                    manifest_verified_files=sum(x.get("payload_manifest_verified") is True for x in self.outputs),
                    provider_extra_files=sum(x.get("role") == "provider_extra" for x in self.outputs),
                    error_code=None if error is None else error["code"])
        self.write("SUMMARY.safe.json", encoded(safe), final=True)
        return safe


def import_original(root):
    require(pin(read_regular(root / "account_run.py", 131072)) == OLD_ENTRY,
            "ORIGINAL_ENTRY_CHANGED")
    require(pin(read_regular(root / "PROTOCOL.json", 65536)) == OLD_PROTOCOL,
            "ORIGINAL_PROTOCOL_CHANGED")
    entry = load_named("frozen_original_account_run", root / "account_run.py")
    protocol = entry.admit(root, OLD_PROTOCOL["sha256"])
    sys.path.insert(0, str(root))
    modules = {}
    for name in ("kaggle_transport", "kaggle_jobs", "kaggle_create_only"):
        module = importlib.import_module(name)
        require(Path(module.__file__).resolve() == root / (name + ".py"),
                "ORIGINAL_ADAPTER_IMPORT_ORIGIN")
        modules[name] = module
    original = entry.load_original()
    require(pin(read_regular(Path(original.__file__), 65536)) == OLD_ACCOUNT,
            "ORIGINAL_ACCOUNT_CHANGED")
    return entry, protocol, original, modules


def decode_logs(raw_account, raw_provider, identity):
    require(pin(raw_account) == LOG_ACCOUNT and pin(raw_provider) == LOG_PROVIDER,
            "ORIGINAL_LOG_PIN")
    wrapper = json.loads(raw_account)
    require(wrapper.get("ok") is True and isinstance(wrapper.get("result"), dict),
            "ORIGINAL_LOG_WRAPPER")
    result = wrapper["result"]
    require(result.get("text", "").encode("utf-8") == raw_provider
            and result.get("eof") is True and result.get("redacted") is False
            and result.get("cursor") == "0:0" and result.get("next_cursor") == "0:2203"
            and result.get("snapshot_bytes") == LOG_PROVIDER["bytes"]
            and result.get("snapshot_sha256") == LOG_PROVIDER["sha256"]
            and all(result.get(k) == identity[k] for k in
                    ("request_id", "notebook_ref", "notebook_version")),
            "ORIGINAL_LOG_BINDING")
    streams = json.loads(raw_provider)
    require(isinstance(streams, list) and len(streams) <= 32, "ORIGINAL_LOG_ARRAY")
    text = ""
    for row in streams:
        require(isinstance(row, dict) and isinstance(row.get("data"), str)
                and row.get("stream_name") in {"stdout", "stderr"}, "ORIGINAL_LOG_STREAM")
        if row["stream_name"] == "stdout":
            text += row["data"]
    external, notebooks = [], []
    for line in text.splitlines():
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if not isinstance(value, dict):
            continue
        if value.get("schema") == "hepta-fresh5-numeric235-external-wait4-v1":
            external.append(value)
        if value.get("request_id") == identity["request_id"]:
            notebooks.append(value)
    require(len(external) == len(notebooks) == 1, "ORIGINAL_FINAL_ACK_COUNT")
    ext, final = external[0], notebooks[0]
    require(ext.get("owner_reaped") is True and ext.get("complete_writer_cleanup") is True
            and ext.get("whole_cost_complete") is True and ext.get("qualified") is False
            and ext.get("owner_exit_code") == 1 and ext.get("timed_out") is False
            and ext.get("automatic_retry") is False
            and ext.get("request_sha256") == OWNER_REQUEST_SHA,
            "ORIGINAL_REAPED_FAILED_OWNER_BINDING")
    expected_pin(ext.get("owner_final"))
    require(set(ext.get("streams", {})) == {"STDOUT.log", "STDERR.log"},
            "ORIGINAL_STREAM_SET")
    for value in ext["streams"].values():
        expected_pin(value)
    require(set(final) == {"artifact_manifest", "qualified", "request_id", "status",
                          "wall_seconds", "whole_cpu_seconds"}
            and final["artifact_manifest"] == MANIFEST_NAME
            and final["qualified"] is False and final["status"] == "FAILED",
            "ORIGINAL_FAILED_NOTEBOOK_BINDING")
    return {"external": ext, "notebook": final}


def admit_request(request, entry, protocol, original, modules):
    require(set(request) == {"schema", "diagnostic_id", "account_alias", "original_entry_root",
                            "output", "identity", "prior_files", "interpreter"}, "REQUEST_KEYS")
    require(request["schema"] == "hepta-error-only-diagnostic-request-v2"
            and isinstance(request["diagnostic_id"], str)
            and re.fullmatch(r"[a-z0-9][a-z0-9-]{7,95}", request["diagnostic_id"]) is not None,
            "REQUEST_SCOPE")
    ident = request["identity"]
    require(isinstance(ident, dict) and set(ident) == {
        "request_id", "notebook_ref", "notebook_version", "kernel_id",
        "kernel_session_id", "input_digest"}, "IDENTITY_KEYS")
    require(ident["request_id"] == entry.REQUEST_ID
            and type(ident["notebook_version"]) is int and ident["notebook_version"] == 1
            and type(ident["kernel_id"]) is int and ident["kernel_id"] > 0
            and (ident["kernel_session_id"] is None or
                 type(ident["kernel_session_id"]) is int and ident["kernel_session_id"] > 0),
            "ORIGINAL_V1_IDENTITY")
    priors = request["prior_files"]
    require(isinstance(priors, dict) and set(priors) == PRIOR_KEYS, "PRIOR_KEYS")
    raw = {name: read_bound(priors[name]) for name in sorted(PRIOR_KEYS)}
    require(absolute(priors["config"]["path"]).resolve() == original.CONFIG.resolve(),
            "CONFIG_PATH_MISMATCH")
    config = json.loads(raw["config"])
    account, _ = original.invocation(request["account_alias"], "batch",
                                     ["inspect", ident["request_id"]], config)
    reqdir = absolute(account["batch_state_dir"]) / "requests" / ident["request_id"]
    require(absolute(priors["record"]["path"]).resolve() == (reqdir / "request.json").resolve()
            and absolute(priors["source"]["path"]).resolve() == (reqdir / "source.txt").resolve(),
            "ORIGINAL_STATE_PATH_MISMATCH")
    ackpath = absolute(priors["submit_ack"]["path"])
    require(ackpath.parent.resolve() == (reqdir / "events").resolve()
            and re.fullmatch(r"[0-9]{6,}\.json", ackpath.name) is not None,
            "ORIGINAL_ACK_EVENT_PATH")
    J, A = modules["kaggle_jobs"], modules["kaggle_create_only"]
    record = json.loads(raw["record"])
    require(record.get("schema") == J.SCHEMA
            and all(record.get(k) == v for k, v in ident.items())
            and record.get("submission_state") == "ACCEPTED"
            and record.get("remote_state") == "ERROR"
            and record.get("identity_verified") is True
            and record.get("artifacts") is None, "ORIGINAL_ERROR_RECORD")
    A.create_only_preflight(record)
    wanted_intent = dict(protocol["remote"])
    wanted_intent.update(source_sha256=protocol["payload"]["sha256"], language="python")
    require(record.get("intent") == wanted_intent
            and record.get("input_digest") == J.digest(wanted_intent)
            and pin(raw["source"]) == protocol["payload"], "ORIGINAL_INTENT_AND_SOURCE")
    event = json.loads(raw["submit_ack"])
    require(event.get("kind") == "remote_submit_response" and isinstance(event.get("payload"), dict)
            and any(x.get("sequence") == event.get("sequence")
                    and x.get("kind") == event.get("kind")
                    and x.get("sha256") == J.digest(event) for x in record.get("events", [])),
            "ORIGINAL_SUBMIT_ACK_EVENT")
    ack = event["payload"]
    require(not ack.get("error") and J.bound_response_ref(ack.get("ref"), ident["notebook_ref"]) == ident["notebook_ref"]
            and J.positive_int(J.attr(ack, "versionNumber", "version_number")) == 1
            and J.positive_int(J.attr(ack, "kernelId", "kernel_id")) == ident["kernel_id"]
            and not any(v for k, v in ack.items() if k.startswith("invalid")),
            "ORIGINAL_SUBMIT_ACK_BINDING")
    observed = json.loads(raw["status"])
    require(observed.get("ok") is True and isinstance(observed.get("result"), dict),
            "ORIGINAL_STATUS_WRAPPER")
    status = observed["result"]
    require(all(status.get(k) == v for k, v in ident.items())
            and status.get("remote_state") == "ERROR"
            and status.get("identity_verified") is True, "ORIGINAL_STATUS_BINDING")
    payload_ack = decode_logs(raw["account_log"], raw["provider_log"], ident)
    return account, reqdir, record, raw, payload_ack
