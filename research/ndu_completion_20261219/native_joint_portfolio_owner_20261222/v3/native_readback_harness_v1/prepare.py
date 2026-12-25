"""Materialize external crates and exact input wires after root authorization."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
sys.dont_write_bytecode = True
COMMIT = "ca4bf923d0be4ce3679f4a067134b1d0a81513c3"
PRODUCER = "2b6a8fb95c29b2bb747d62ccc5d6460c5f6659365907a6169401e35d716d4216"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path, limit=1048576):
    with path.open("rb") as handle:
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise ValueError("READ_LIMIT")
    return data


def require(ok, code):
    if not ok:
        raise ValueError(code)


def git(native, *args):
    done = subprocess.run(["git", "-C", str(native), *args], stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=20, check=False)
    require(done.returncode == 0 and len(done.stdout) <= 65536 and len(done.stderr) <= 65536,
            "NATIVE_GIT_PREFLIGHT_FAILED")
    return done.stdout.decode().strip()


def main():
    base = Path(__file__).resolve().parent
    auth = json.loads(read(base / "MATERIALIZATION_AUTHORIZATION.json", 65536))
    manifest_bytes = read(base / "SOURCE_MANIFEST.json")
    require(auth["schema"] == "hepta.native-readback.materialization-authorization.v1"
            and auth["parent_authorized"] is True and auth["published_source_commits"]
            and auth["source_manifest_sha256"] == sha(manifest_bytes), "ROOT_PUBLICATION_REQUIRED")
    manifest = json.loads(manifest_bytes)
    input_pins = json.loads(read(base / "INPUT_PINS.json"))
    require(auth["producer_result_sha256"] == input_pins["producer_result"]["sha256"],
            "FIXED_PRODUCER_RESULT_REQUIRED")
    for entry in manifest["files"]:
        value = read(base / entry["path"])
        require(len(value) == entry["bytes"] and sha(value) == entry["sha256"], "FROZEN_SOURCE_CHANGED")
    native = Path(auth["native_checkout"]).resolve()
    require(re.fullmatch(r"/[A-Za-z0-9._/-]+", str(native)) is not None, "NATIVE_PATH_FORMAT")
    require(git(native, "rev-parse", "--show-toplevel") == str(native)
            and git(native, "rev-parse", "HEAD") == COMMIT
            and not git(native, "status", "--porcelain=v1", "--untracked-files=no"),
            "NATIVE_CHECKOUT_NOT_CLEAN_PINNED_COMMIT")
    bindings = json.loads(read(base / "SOURCE_BINDINGS.json"))
    for entry in bindings["native_files"]:
        data = read(native / entry["path"], 4194304)
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        require(blob == entry["git_blob"], "NATIVE_SOURCE_BLOB_MISMATCH")
    lock = read(native / "codex-rs/Cargo.lock", 4194304)
    require(hashlib.sha1(b"blob " + str(len(lock)).encode() + b"\0" + lock).hexdigest()
            == git(native, "rev-parse", "HEAD:codex-rs/Cargo.lock"), "NATIVE_LOCK_NOT_PINNED")
    producer = Path(auth["producer_dir"]).resolve()
    require(sha(read(producer / "SOURCE_MANIFEST.json")) == PRODUCER, "PRODUCER_SOURCE_MISMATCH")
    result_bytes = read(producer / "run_v1/RESULT.json")
    require(sha(result_bytes) == auth["producer_result_sha256"], "PRODUCER_RESULT_MISMATCH")
    result = json.loads(result_bytes)
    require(result["failure"] is None and result["completed_predeclared_schedule"] is True
            and result["source_manifest_sha256"] == PRODUCER, "PRODUCER_INCOMPLETE")
    artifacts = {a["path"]: a for a in result["artifacts"]}
    def source_artifact(relative):
        data = read(producer / "run_v1" / relative)
        item = artifacts[relative]
        require(len(data) == item["bytes"] and sha(data) == item["sha256"], "PRODUCER_ARTIFACT_CHANGED")
        return json.loads(data)
    from bridge_io import CASES, target_wire, state_wire
    prepared = base / "prepared_v1"
    prepared.mkdir(exist_ok=False)
    records = []
    def write(relative, data):
        path = prepared / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        records.append(dict(path=relative, bytes=len(data), sha256=sha(data)))
    write("shared/wire.rs", read(base / "shared/wire.rs"))
    write(".cargo/config.toml", read(native / "codex-rs/.cargo/config.toml"))
    for stage in ("core", "state_id"):
        text = read(base / stage / "Cargo.toml.in").decode().replace("@NATIVE_ROOT@", str(native))
        require("@NATIVE_ROOT@" not in text, "UNRENDERED_MANIFEST")
        write(stage + "/Cargo.toml", text.encode())
        write(stage + "/Cargo.lock", lock)
        write(stage + "/src/main.rs", read(base / stage / "src/main.rs"))
    for case in CASES:
        initial = source_artifact(case + "/INPUT.json")
        packet = source_artifact(case + "/FROZEN_CONTINUATION.json")
        proof = source_artifact(case + "/RESULT.json")
        require(proof["status"] == "enclosed"
                and proof["packet_check"]["status"] == "source_derived_packet_verified"
                and proof["packet_check"]["target_digest"] == packet["target_digest"], "PACKET_NOT_VERIFIED")
        graph = initial["graph"]
        value = dict(case=case, graph=graph, packet=packet, producer_manifest_sha256=PRODUCER,
                     producer_predeclared_checks_all_true=proof["predeclared_checks_all_true"])
        write("cases/" + case + "/BINDING.json",
              (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode())
        write("cases/" + case + "/core.stdin", target_wire(case, graph, packet, PRODUCER))
        write("cases/" + case + "/state_id.stdin", state_wire(case, graph, packet, PRODUCER))
    report = dict(schema="hepta.native-readback.prepared.v1", files=records,
                  harness_source_manifest_sha256=sha(manifest_bytes),
                  producer_manifest_sha256=PRODUCER, producer_result_sha256=sha(result_bytes),
                  native_checkout=str(native), native_commit=COMMIT, native_lock_sha256=sha(lock),
                  compiled=False, native_executions=0)
    data = (json.dumps(report, sort_keys=True, separators=(",", ":")) + "\n").encode()
    write("PREPARED.json", data)
    print(json.dumps(dict(path=str(prepared / "PREPARED.json"), bytes=len(data), sha256=sha(data))))
if __name__ == "__main__":
    main()
