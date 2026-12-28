"""Run the actual Hepta binary against a private schema-v5 compatibility fixture.

The fixture is retained from hepta-runtime's original immutable-open tests at
8ac08058580e8546e7aa8433dbaf05cec4c57db6. Its public test keys are never production
credentials. The product opens the existing files through its normal reader.
"""
import argparse
from contextlib import contextmanager
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import signal
import socket
import sqlite3
import struct
import subprocess
import tempfile
import time

FIXTURE_REVISION = "8ac08058580e8546e7aa8433dbaf05cec4c57db6"
CHECKS = ("binary-identity", "live-shell-contract", "loopback-startup", "health",
          "schema-v5-status", "canonical-wire-v2", "post-refused", "unsupported-wire-refused",
          "state-unchanged", "graceful-shutdown", "restart-existing-state")
CLOSED_EFFECT_ENV_VARS = (
    "HEPTA_GATEWAY_ENABLE_TELEGRAM_PLUGIN", "HEPTA_NATIVE_POST_REAL_HANDLER_APPROVED",
    "HEPTA_NATIVE_POST_REAL_HANDLERS", "HEPTA_NATIVE_TELEGRAM_CODEX_CORE_RUNNER",
    "HEPTA_NATIVE_TELEGRAM_DELIVERY_APPROVED", "HEPTA_NATIVE_TELEGRAM_HEPTA_KERNEL_RUNNER",
    "HEPTA_NATIVE_TELEGRAM_IN_PROCESS_MODEL_RUNNER", "HEPTA_NATIVE_TELEGRAM_LIVE_READ",
    "HEPTA_NATIVE_TELEGRAM_MODEL_TURN", "HEPTA_NATIVE_TELEGRAM_POLL_LOOP", "HEPTA_NATIVE_TELEGRAM_SEND",
    "HEPTA_OPERATOR_MUTATION_ENABLED", "HEPTA_RUNTIME_MUTATION_CANARY", "HEPTA_TELEGRAM_AUTHORITY_ENABLED",
    "HEPTA_ENFORCE_ENABLED", "HEPTA_PROMOTION_ENABLED", "HEPTA_OUTBOUND_ENABLED", "HEPTA_RETIREMENT_ENABLED",
)
AUTHORITY = {name: False for name in (
    "telegram", "outbound", "model_invocation", "operator_mutation", "enforce",
    "promotion", "retirement", "automatic_transition")}
CONTRACT = {"schema": "hepta_vnext_live_shell_contract_v1", "status": "ready", "protocol_version": 1,
    "routes": ["GET /", "GET /api/hepta/runtime", "GET /healthz"],
    "runtime": {"loopback_only": True, "read_only": True, "open_mode": "immutable-query-only-open-existing",
                "schema_version": 5, "requires_empty_wal": True, "keyed_integrity_required": True},
    "authority": AUTHORITY}
SCHEMA_STATEMENTS = (
    "CREATE TABLE hepta_v2_schema (singleton INTEGER PRIMARY KEY, version INTEGER NOT NULL)",
    "CREATE TABLE hepta_v2_write_lock (singleton INTEGER PRIMARY KEY, generation INTEGER NOT NULL)",
    "CREATE TABLE hepta_v2_integrity (singleton INTEGER PRIMARY KEY, algorithm TEXT NOT NULL, key_id TEXT NOT NULL)",
    "CREATE TABLE hepta_v2_outcome_records (receipt_id TEXT PRIMARY KEY, attempt_id TEXT NOT NULL, payload_json TEXT NOT NULL, storage_hash TEXT NOT NULL)",
    "CREATE TABLE hepta_v2_outcome_intents (attempt_id TEXT PRIMARY KEY, receipt_id TEXT NOT NULL, state TEXT NOT NULL, payload_json TEXT NOT NULL, storage_hash TEXT NOT NULL)",
    "CREATE TABLE hepta_v2_execution_intents (attempt_id TEXT PRIMARY KEY, idempotency_key TEXT NOT NULL, payload_json TEXT NOT NULL, storage_hash TEXT NOT NULL)",
    "CREATE TABLE hepta_v2_execution_effect_acks (attempt_id TEXT PRIMARY KEY, idempotency_key TEXT NOT NULL, effect_plan_hash TEXT NOT NULL, payload_json TEXT NOT NULL, storage_hash TEXT NOT NULL)",
    "CREATE TABLE hepta_v2_preference_genesis (preference_id TEXT NOT NULL, subject_id TEXT NOT NULL, payload_json TEXT NOT NULL, storage_hash TEXT NOT NULL)",
    "CREATE TABLE hepta_v2_preference_heads (preference_id TEXT NOT NULL, subject_id TEXT NOT NULL, payload_json TEXT NOT NULL, storage_hash TEXT NOT NULL)",
    "CREATE TABLE hepta_v2_preference_transitions (sequence INTEGER PRIMARY KEY, transition_id TEXT NOT NULL, evidence_id TEXT NOT NULL, receipt_id TEXT NOT NULL, preference_id TEXT NOT NULL, subject_id TEXT NOT NULL, payload_json TEXT NOT NULL, storage_hash TEXT NOT NULL)",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def framed(value):
    return len(value).to_bytes(8, "big") + value


def tag(key, payload):
    return "hmac-sha256:" + hmac.digest(key,
        framed(b"hepta.memory.durable-integrity.row-mac.v1") + framed(payload), "sha256").hex()


def fixture(root):
    root.mkdir(mode=0o700)
    runtime = root / "runtime-v2"
    runtime.mkdir(mode=0o700)
    keys = runtime / "keys"
    keys.mkdir(mode=0o700)
    runtime_key, preference_key, ingress_key = (bytes([value]) * 32 for value in (0x41, 0x42, 0x43))
    for name, key in (("runtime-integrity.key", runtime_key), ("preference-integrity.key", preference_key),
                      ("preference-ingress-auth.key", ingress_key)):
        path = keys / name
        path.write_text(key.hex() + "\n")
        path.chmod(0o600)
    for name, key in (("outcomes.sqlite3", runtime_key), ("preferences.sqlite3", preference_key)):
        path = runtime / name
        connection = sqlite3.connect(path)
        try:
            for sql in SCHEMA_STATEMENTS:
                connection.execute(sql)
            connection.execute("INSERT INTO hepta_v2_schema VALUES (1, 5)")
            connection.execute("INSERT INTO hepta_v2_write_lock VALUES (1, 0)")
            key_id = "sha256:" + hashlib.sha256(
                framed(b"hepta.memory.durable-integrity.key-id.v1") + framed(key)).hexdigest()
            connection.execute("INSERT INTO hepta_v2_integrity VALUES (1, ?, ?)", ("hmac-sha256-v1", key_id))
            payload = '{"fixture":true}'
            connection.execute("INSERT INTO hepta_v2_outcome_records VALUES ('receipt', 'attempt', ?, ?)",
                               (payload, tag(key, payload.encode())))
            connection.commit()
        finally:
            connection.close()
        path.chmod(0o600)
    payload = '{"version":1,"generation":0,"snapshot":{"sessions":[],"memories":[],"transcripts":[]}}'
    state = runtime / "runtime-state.json"
    state.write_text('{"payload":' + payload + ',"integrity_tag":' + json.dumps(tag(runtime_key, payload.encode())) + '}')
    state.chmod(0o600)


def state_snapshot(root):
    result = {}
    for path in (root, *sorted(root.rglob("*"))):
        require(not path.is_symlink(), "runtime fixture acquired a symbolic link")
        metadata = path.stat()
        result[str(path.relative_to(root))] = {
            "kind": "directory" if path.is_dir() else "file", "mode": metadata.st_mode & 0o7777,
            "device": metadata.st_dev, "inode": metadata.st_ino,
            "sha256": digest(path) if path.is_file() else None,
            "bytes": metadata.st_size if path.is_file() else None,
            "modified_ns": metadata.st_mtime_ns, "changed_ns": metadata.st_ctime_ns,
        }
    return result


def request(port, message):
    with socket.create_connection(("127.0.0.1", port), timeout=5) as stream:
        stream.sendall(message)
        stream.shutdown(socket.SHUT_WR)
        response = bytearray()
        while True:
            data = stream.recv(16 * 1024)
            if not data:
                break
            response.extend(data)
            require(len(response) <= 256 * 1024, "unbounded Hepta HTTP response")
    header, separator, body = bytes(response).partition(b"\r\n\r\n")
    require(separator, "Hepta HTTP response has no complete header")
    lines = header.decode("ascii").split("\r\n")
    version, code, _ = lines[0].split(" ", 2)
    require(version == "HTTP/1.1", "unexpected Hepta HTTP response protocol")
    headers = {}
    for line in lines[1:]:
        name, value = line.split(":", 1)
        name = name.strip().lower()
        require(name not in headers, "duplicate Hepta HTTP response field")
        headers[name] = value.strip()
    require(int(headers["content-length"]) == len(body), "Hepta HTTP body length differs")
    return int(code), headers, body


def wire_status(data):
    require(len(data) >= 54 and data[:4] == b"HPTA", "runtime response is not an HPTA frame")
    version, schema_length, producer_length, generation = struct.unpack_from(">HHHQ", data, 4)
    payload_length = struct.unpack_from(">I", data, 50)[0]
    require(version == 2 and generation == 1 and 1 <= schema_length <= 128
            and 1 <= producer_length <= 128
            and len(data) == 54 + schema_length + producer_length + payload_length,
            "runtime HPTA frame boundary or metadata differs")
    schema = data[54:54 + schema_length]
    producer = data[54 + schema_length:54 + schema_length + producer_length]
    payload = data[54 + schema_length + producer_length:]
    require(schema == b"hepta.runtime.status.v1" and producer == b"runtime.codex",
            "runtime HPTA schema or producer differs")
    original_parts = [b"HPTA-WIRE-V2\0", data[:4], data[4:6], data[6:8], data[8:10],
                      data[10:18], data[50:54], schema, producer, payload]
    require(hashlib.sha256(b"".join(original_parts)).digest() == data[18:50],
            "runtime HPTA canonical metadata digest differs")
    return json.loads(payload)


def check_status(value, root):
    require(value.get("schema") == "hepta_vnext_live_runtime_status_v1"
            and value.get("product") == "hepta" and value.get("status") == "ready"
            and value.get("state_root") == str(root) and value.get("authority") == AUTHORITY,
            "Hepta runtime status or default authority differs")
    state = value.get("state")
    require(state == {"adapter": "schema-v5-open-existing", "schema_version": 5,
        "outcome_generation": 0, "preference_generation": 0,
        "runtime_snapshot_version": 1, "runtime_snapshot_generation": 0,
        "integrity_binding_present": True,
        "integrity_verification": "hmac-sha256-v1-key-id-and-row-macs-verified",
        "open_mode": "immutable-query-only-open-existing"},
        "Hepta runtime did not read the exact original private fixture")


def start(binary, root, environment, log):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    process = subprocess.Popen([str(binary), "--serve-ui", "--listen", f"127.0.0.1:{port}",
        "--state-root", str(root)], env=environment, cwd=root.parent,
        stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
    try:
        deadline = time.monotonic() + 30
        while True:
            require(process.poll() is None, "Hepta live shell exited before serving")
            try:
                result = request(port, b"GET /healthz HTTP/1.1\r\nHost: localhost\r\n\r\n")
                require(result[0] == 200, "Hepta live shell is not healthy")
                return process, port
            except (ConnectionError, TimeoutError):
                require(time.monotonic() < deadline, "Hepta live shell did not start")
                time.sleep(0.02)
    except BaseException:
        if process.poll() is None:
            process.send_signal(signal.SIGINT)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        raise


def stop(process):
    require(process.poll() is None, "Hepta live shell exited before graceful shutdown")
    process.send_signal(signal.SIGINT)
    try:
        require(process.wait(timeout=10) == 0, "Hepta live shell did not shut down successfully")
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
        raise ValueError("Hepta live shell did not acknowledge shutdown") from None


@contextmanager
def running(binary, root, environment, log):
    process, port = start(binary, root, environment, log)
    try:
        yield port
    except BaseException as primary:
        try:
            stop(process)
        except Exception as cleanup:
            primary.add_note("Hepta fixture cleanup: " + repr(cleanup))
        raise
    else:
        stop(process)


def probe(binary, expected, server_log):
    require(binary.is_absolute() and binary.is_file() and not binary.is_symlink()
            and os.access(binary, os.X_OK) and re.fullmatch(r"[0-9a-f]{64}", expected)
            and digest(binary) == expected, "Hepta binary identity differs")
    completed = [CHECKS[0]]
    environment = dict(os.environ)
    for name in CLOSED_EFFECT_ENV_VARS:
        environment.pop(name, None)
    contract = subprocess.run([str(binary), "--hepta-vnext-live-shell-contract-v1"],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        env=environment, timeout=20, check=True)
    require(json.loads(contract.stdout) == CONTRACT, "Hepta live shell contract differs")
    completed.append(CHECKS[1])
    with tempfile.TemporaryDirectory(prefix="hia-hepta-entrypoint-") as temporary:
        directory = Path(temporary)
        root = directory / "state"
        fixture(root)
        environment["HEPTA_STATE_ROOT"] = str(root)
        before = state_snapshot(root)
        with server_log.open("xb") as log:
            with running(binary, root, environment, log) as port:
                completed.append(CHECKS[2])
                code, _, body = request(port, b"GET /healthz HTTP/1.1\r\nHost: localhost\r\n\r\n")
                require(code == 200 and json.loads(body) == {"product": "hepta", "status": "ok"}, "health differs")
                completed.append(CHECKS[3])
                code, _, body = request(port, b"GET /api/hepta/runtime HTTP/1.1\r\nHost: localhost\r\n\r\n")
                require(code == 200, "runtime status refused")
                status = json.loads(body)
                check_status(status, root)
                completed.append(CHECKS[4])
                wire_request = b"GET /api/hepta/runtime HTTP/1.1\r\nHost: localhost\r\nAccept: application/x-hepta-wire; version=2\r\n\r\n"
                code, headers, body = request(port, wire_request)
                require(code == 200 and headers["content-type"] == "application/x-hepta-wire; version=2"
                        and wire_status(body) == status, "typed runtime publication differs")
                completed.append(CHECKS[5])
                require(request(port, b"POST /api/hepta/runtime HTTP/1.1\r\nHost: localhost\r\nContent-Length: 0\r\n\r\n")[0] == 405,
                        "Hepta live shell accepted a mutation")
                completed.append(CHECKS[6])
                require(request(port, b"GET /api/hepta/runtime HTTP/1.1\r\nHost: localhost\r\nAccept: application/x-hepta-wire; version=99\r\n\r\n")[0] == 406,
                        "Hepta live shell accepted an unsupported wire version")
                completed.append(CHECKS[7])
                require(state_snapshot(root) == before, "Hepta live shell mutated the existing private state")
                completed.append(CHECKS[8])
            completed.append(CHECKS[9])
            with running(binary, root, environment, log) as port:
                code, _, body = request(port, wire_request)
                require(code == 200 and wire_status(body) == status and state_snapshot(root) == before,
                        "Hepta restart changed the existing state or typed publication")
            require(state_snapshot(root) == before, "Hepta shutdown mutated the existing state")
            completed.append(CHECKS[10])
            log.flush()
            os.fsync(log.fileno())
        fixture_files = {path: value for path, value in before.items() if value["kind"] == "file"}
    require(tuple(completed) == CHECKS and digest(binary) == expected, "incomplete or stale Hepta probe")
    return {"schema": "codex.hia.hepta-entrypoint-runtime.v1", "passed": True, "skipped": 0,
            "executable": str(binary), "executable_sha256": expected, "completed_checks": len(completed),
            "checks": [{"name": name, "passed": True} for name in completed],
            "fixture_revision": FIXTURE_REVISION,
            "server_log": {"path": str(server_log), "bytes": server_log.stat().st_size,
                           "sha256": digest(server_log)},
            "fixture_files": fixture_files, "state_unchanged": True, "restart_qualified": True,
            "whole_product_rewritten": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--report", type=Path, required=True)
    arguments = parser.parse_args()
    arguments.report.parent.mkdir(parents=True, exist_ok=True)
    server_log = arguments.report.with_suffix(".server.log").resolve()
    try:
        result = probe(arguments.binary, arguments.sha256, server_log)
    except Exception as error:
        result = {"schema": "codex.hia.hepta-entrypoint-runtime.v1", "passed": False,
                  "executable": str(arguments.binary), "executable_sha256": arguments.sha256,
                  "error": type(error).__name__ + ": " + str(error),
                  "notes": getattr(error, "__notes__", []), "server_log": str(server_log)}
        arguments.report.write_text(json.dumps(result, indent=2) + "\n")
        raise
    arguments.report.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
