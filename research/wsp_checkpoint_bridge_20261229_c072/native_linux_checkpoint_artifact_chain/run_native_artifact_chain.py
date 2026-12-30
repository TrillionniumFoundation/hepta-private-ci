#!/usr/bin/env python3
"""Run a fixed checkpoint byte-edit qualification through an existing Rust MCP."""
import hashlib
import json
import os
from pathlib import Path
import resource
import select
import signal
import stat
import subprocess
import sys
import time

BASE = Path("/home/qian/hepta-hia-release-e8e4620c-270d-r3")
BINARY = BASE / "bin/hepta-runtime"
CONFIG = BASE / "binary-readiness-v1/ordinary-stdio/runtime.json"
WORKSPACE = BASE / "binary-readiness-v1/ordinary-stdio/workspace"
STATE = BASE / "binary-readiness-v1/ordinary-stdio/state"
TASK = WORKSPACE / "c072-native-checkpoint-chain-20261230"
SOURCE = TASK / "source_adapter.safetensors"
REQUEST = TASK / "exact_patch_request.private.json"
PROTOCOL = TASK / "PROTOCOL.json"
RESULT = TASK / "RESULT.json"
BINARY_SHA = "ac9ff7670a861deb3fe1f88c41df8f3bb0f391c43441c83477f618c8ea350664"
CONFIG_SHA = "8aacd687664f4fd8d71a904565471541ebd303c58690091b2e6bfc68f15e4134"
SOURCE_SHA = "94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0"
CANDIDATE_SHA = "39f85685dbdbcc33a4468b330828cdf8a3be81d2176863bc9c752111f4698a68"
EXPECTED_BYTE_ERROR = "tensor element 0 does not match its exact expected bytes"


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(name, value):
    path = TASK / name
    raw = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def owned_config_processes():
    found = []
    for item in Path("/proc").iterdir():
        if not item.name.isdigit():
            continue
        try:
            if item.stat().st_uid != os.geteuid():
                continue
            args = [part.decode("utf-8", "replace") for part in
                    (item / "cmdline").read_bytes().split(b"\0") if part]
            if str(CONFIG) in args:
                found.append(int(item.name))
        except OSError:
            continue
    return found


def store_names():
    root = STATE / "weight-artifacts-v1"
    return sorted(item.name for item in root.iterdir()) if root.exists() else []


def file_record(path):
    path = Path(path)
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1, "not a regular single-link file")
    return {"path": str(path), "bytes": st.st_size, "sha256": digest(path),
            "uid": st.st_uid, "mode": stat.S_IMODE(st.st_mode),
            "device": st.st_dev, "inode": st.st_ino}


class Stdio:
    def __init__(self, error_stream):
        self.sequence = 0
        self.buffer = b""
        self.proc = subprocess.Popen(
            [str(BINARY), "mcp", "--path", str(WORKSPACE),
             "--runtime-config", str(CONFIG)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=error_stream,
            cwd=str(TASK), start_new_session=True)
        os.set_blocking(self.proc.stdout.fileno(), False)

    def pin_loaded_binary(self):
        path = Path("/proc") / str(self.proc.pid) / "exe"
        st = path.stat()
        loaded = {"proc_path": str(path), "resolved_path": os.readlink(path),
                  "bytes": st.st_size, "sha256": digest(path),
                  "device": st.st_dev, "inode": st.st_ino}
        require(loaded["sha256"] == BINARY_SHA, "executed binary differs")
        return loaded

    def send(self, message):
        self.proc.stdin.write((json.dumps(message, separators=(",", ":")) + "\n").encode())
        self.proc.stdin.flush()

    def rpc(self, method, params, label):
        self.sequence += 1
        call_id = self.sequence
        self.send({"jsonrpc": "2.0", "id": call_id, "method": method, "params": params})
        deadline = time.monotonic() + 60
        while True:
            while b"\n" in self.buffer:
                line, self.buffer = self.buffer.split(b"\n", 1)
                if not line.strip():
                    continue
                reply = json.loads(line)
                if reply.get("id") == call_id:
                    record = save(label + ".response.json", reply)
                    return reply, record
                require("id" not in reply, "unexpected response identity")
            remaining = deadline - time.monotonic()
            require(remaining > 0, "MCP response deadline exceeded")
            ready, _, _ = select.select([self.proc.stdout], [], [], min(1, remaining))
            if not ready:
                require(self.proc.poll() is None, "MCP exited before reply")
                continue
            chunk = os.read(self.proc.stdout.fileno(), 65536)
            require(bool(chunk), "MCP EOF before reply")
            self.buffer += chunk
            require(len(self.buffer) <= 4 * 1024 * 1024, "MCP frame exceeds bounded reader")

    def close(self):
        forced = []
        if not self.proc.stdin.closed:
            self.proc.stdin.close()
        try:
            rc = self.proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            forced.append("SIGTERM_owned_child_group")
            os.killpg(self.proc.pid, signal.SIGTERM)
            try:
                rc = self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                forced.append("SIGKILL_owned_child_group")
                os.killpg(self.proc.pid, signal.SIGKILL)
                rc = self.proc.wait(timeout=5)
        return {"exit_code": rc, "normal_eof": not forced, "cleanup_signals": forced}


def tool_value(reply):
    require("error" not in reply, "JSON-RPC returned an error")
    result = reply.get("result", {})
    require(result.get("isError") is not True, "native tool returned an error")
    texts = [item["text"] for item in result.get("content", []) if item.get("type") == "text"]
    require(len(texts) == 1, "native tool receipt is not one JSON text item")
    return json.loads(texts[0])


def verify_artifact(receipt, expected_sha, expected_kind):
    require(receipt.get("schema") == "hepta.weight.native-artifact-receipt.v1", "receipt schema")
    require(receipt.get("kind") == expected_kind, "receipt kind")
    require(receipt.get("sha256") == expected_sha and receipt.get("byte_length") == 9988,
            "receipt output commitment")
    require(receipt.get("source_modified") is False and
            receipt.get("production_eligible") is False and
            receipt.get("behavior_evaluated") is False, "receipt scope")
    path = Path(receipt["artifact_path"])
    root = (STATE / "weight-artifacts-v1").resolve(strict=True)
    require(path.resolve(strict=True).is_relative_to(root), "artifact escaped configured state")
    actual = file_record(path)
    require(actual["sha256"] == expected_sha and actual["bytes"] == 9988, "actual artifact bytes")
    require(actual["uid"] == os.geteuid() and actual["mode"] == 0o600, "artifact privacy")
    return actual


def main():
    os.umask(0o077)
    started = time.monotonic()
    result = {"schema": "hepta.wsp.actual-checkpoint-native-artifact-chain.v1",
              "status": "STARTED", "runtime_source_commit": "2d6af0fc259986e2a048c1fc783b800fe987805f",
              "runtime_binary_sha256": BINARY_SHA, "new_0d1_full_ci_inherited": False,
              "new_first_passage_guard_qualification_inherited": False,
              "inference_or_training": False, "production_activation": False,
              "native_edit_implementation": "existing Rust weight_artifact via stdio MCP",
              "python_role": "transport, exact-input checks and read-only output verification",
              "native_patch_completed": False, "native_restore_completed": False,
              "negative_control_byte_mismatch_confirmed": False}
    client = None
    before_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        require(TASK.is_dir() and not TASK.is_symlink(), "private task directory missing")
        require(stat.S_IMODE(TASK.stat().st_mode) == 0o700, "task directory mode")
        require(not RESULT.exists(), "result already exists; do not replay frozen qualification")
        protocol = json.loads(PROTOCOL.read_text())
        require(digest(Path(__file__)) == protocol["driver_sha256"], "frozen driver differs")
        require(digest(REQUEST) == protocol["private_request_sha256"], "frozen request differs")
        require(digest(BINARY) == BINARY_SHA, "installed binary identity changed")
        require(digest(CONFIG) == CONFIG_SHA, "existing config identity changed")
        config = json.loads(CONFIG.read_text())
        require(config["controller_workspace_roots"] == [str(WORKSPACE)], "existing workspace changed")
        require(config["state_dir"] == str(STATE), "existing state root changed")
        prior_processes = owned_config_processes()
        result["same_config_processes_before"] = prior_processes
        require(not prior_processes, "existing configuration is already in use")
        result["before"] = {"binary": file_record(BINARY), "config": file_record(CONFIG),
                            "source": file_record(SOURCE)}
        require(result["before"]["source"]["sha256"] == SOURCE_SHA, "staged source hash")
        source_bytes = SOURCE.read_bytes()
        require(len(source_bytes) == 9988, "staged source length")
        request = json.loads(REQUEST.read_text())
        require(request["path"] == str(SOURCE) and request["expected_sha256"] == SOURCE_SHA and
                request["tensor_name"] == "model.scorer.3.A", "fixed request identity")
        edits = request["edits"]
        require(len(edits) == 768, "fixed edit count")
        for i, edit in enumerate(edits):
            require(edit["index"] == i and edit["expected_hex"] ==
                    source_bytes[6912 + 4*i:6916 + 4*i].hex(), "exact source edit mismatch")
            require(len(bytes.fromhex(edit["replacement_hex"])) == 4, "replacement width")
        result["protocol_sha256"] = digest(PROTOCOL)
        result["private_request_sha256"] = digest(REQUEST)
        result["initial_store_names"] = store_names()
        err_fd = os.open(TASK / "controller.stderr", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(err_fd, "wb") as error_stream:
            client = Stdio(error_stream)
            result["loaded_binary"] = client.pin_loaded_binary()
            init, init_ref = client.rpc("initialize",
                {"protocolVersion": "2026-07-28", "capabilities": {},
                 "clientInfo": {"name": "fixed-checkpoint-native-artifact-qualification", "version": "1"}},
                "initialize")
            require("result" in init and "error" not in init, "MCP initialization failed")
            client.send({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
            catalog, catalog_ref = client.rpc("tools/list", {}, "tools_list")
            require("result" in catalog and "error" not in catalog, "tools/list failed")
            require(not catalog["result"].get("nextCursor"), "unexpected catalog pagination")
            tools = {tool["name"]: tool for tool in catalog["result"]["tools"]}
            for name in ["weight_artifact_patch", "weight_artifact_restore"]:
                require(name in tools, "required native tool is not installed: " + name)
            result["capability_receipt"] = save("selected_native_capabilities.json",
                {name: tools[name] for name in ["weight_artifact_patch", "weight_artifact_restore"]})
            result["initialize_receipt"] = init_ref
            result["tools_list_receipt"] = catalog_ref
            wrong = json.loads(json.dumps(request))
            prior = bytes.fromhex(wrong["edits"][0]["expected_hex"])
            wrong["edits"][0]["expected_hex"] = bytes([prior[0] ^ 1]).hex() + prior[1:].hex()
            refused, refused_ref = client.rpc("tools/call",
                {"name": "weight_artifact_patch", "arguments": wrong}, "expected_bytes_negative")
            refused_text = json.dumps(refused, sort_keys=True)
            error_flag = ("error" in refused or refused.get("result", {}).get("isError") is True)
            require(error_flag and EXPECTED_BYTE_ERROR in refused_text, "different refusal than expected bytes")
            require(digest(SOURCE) == SOURCE_SHA, "source changed after refusal")
            require(store_names() == result["initial_store_names"], "negative control left artifact or staging")
            result["negative_control_byte_mismatch_confirmed"] = True
            result["negative_control_receipt"] = refused_ref
            patched, patch_ref = client.rpc("tools/call",
                {"name": "weight_artifact_patch", "arguments": request}, "native_patch")
            patch = tool_value(patched)
            actual_candidate = verify_artifact(patch, CANDIDATE_SHA, "patch")
            require(patch["source_sha256"] == SOURCE_SHA, "patch parent hash")
            candidate_bytes = Path(patch["artifact_path"]).read_bytes()
            require(candidate_bytes[:6912] == source_bytes[:6912] and
                    candidate_bytes[9984:] == source_bytes[9984:], "non-target bytes changed")
            require(all(candidate_bytes[6912+4*i:6916+4*i].hex() == e["replacement_hex"]
                        for i, e in enumerate(edits)), "native replacement bytes differ")
            require(digest(SOURCE) == SOURCE_SHA, "source changed after native patch")
            result["native_patch_completed"] = True
            result["native_patch_receipt"] = patch
            result["native_patch_rpc"] = patch_ref
            result["native_candidate_file"] = actual_candidate
            restored, restore_ref = client.rpc("tools/call",
                {"name": "weight_artifact_restore", "arguments": {"artifact_id": patch["artifact_id"]}},
                "native_restore")
            restore = tool_value(restored)
            actual_restore = verify_artifact(restore, SOURCE_SHA, "restore")
            require(restore["source_sha256"] == CANDIDATE_SHA, "restore parent hash")
            require(Path(restore["artifact_path"]).read_bytes() == source_bytes, "restore not byte exact")
            require(digest(SOURCE) == SOURCE_SHA, "source changed after native restore")
            require(digest(patch["artifact_path"]) == CANDIDATE_SHA, "native candidate changed after restore")
            result["native_restore_completed"] = True
            result["native_restore_receipt"] = restore
            result["native_restore_rpc"] = restore_ref
            result["restored_file"] = actual_restore
            result["process_exit"] = client.close()
            client = None
            require(result["process_exit"]["exit_code"] == 0 and
                    result["process_exit"]["normal_eof"], "MCP did not exit normally by EOF")
        require(digest(BINARY) == BINARY_SHA and digest(CONFIG) == CONFIG_SHA, "binary or config changed")
        result["after"] = {"binary": file_record(BINARY), "config": file_record(CONFIG),
                           "source": file_record(SOURCE),
                           "candidate": file_record(result["native_patch_receipt"]["artifact_path"]),
                           "restored": file_record(result["native_restore_receipt"]["artifact_path"])}
        result["same_config_processes_after"] = owned_config_processes()
        require(not result["same_config_processes_after"], "same-config process remained after EOF")
        result["status"] = "PASS"
    except Exception as error:
        result["status"] = "FAIL_OR_BLOCKED"
        result["error_type"] = type(error).__name__
        result["error"] = str(error)
    finally:
        if client is not None:
            result["process_exit"] = client.close()
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        result["elapsed_seconds"] = time.monotonic() - started
        result["child_cpu_user_seconds"] = usage.ru_utime - before_usage.ru_utime
        result["child_cpu_system_seconds"] = usage.ru_stime - before_usage.ru_stime
        result["child_peak_rss_kib"] = usage.ru_maxrss
        result["driver_peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["declared_outer_limits"] = {"memory_max_bytes": 536870912,
            "cpu_quota_percent": 100, "timeout_seconds": 180, "nice": 10}
        result["final_source_sha256"] = digest(SOURCE) if SOURCE.is_file() else None
        result["final_config_sha256"] = digest(CONFIG)
        result["final_binary_sha256"] = digest(BINARY)
        receipt = save("RESULT.json", result)
        print(json.dumps({"status": result["status"], "result": receipt,
                          "native_patch_completed": result["native_patch_completed"],
                          "native_restore_completed": result["native_restore_completed"],
                          "negative_control_byte_mismatch_confirmed":
                              result["negative_control_byte_mismatch_confirmed"],
                          "error": result.get("error")}, sort_keys=True))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
