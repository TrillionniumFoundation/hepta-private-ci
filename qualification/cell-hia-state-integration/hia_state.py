"""Bounded HIA eligibility state under a caller-owned SQLite transaction.

This adapter has no candidate-acceptance, model-training, or external-effect
authority. Its caller must bind an accepted owner snapshot before invoking it.
"""

import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import struct
import tarfile
import tempfile

Q, E, H = 1 << 24, 4 << 24, 8 << 24
I64_MAX = (1 << 63) - 1
MAGIC = int.from_bytes(b"HVEQ24V1", "little")
PINS = {
    "source_commit": "0ca91ec289ab7440ec02099547adbe69af352c4e",
    "compiler_commit": "1f42d962952a9ab76ac9d09be453d074e587b7fb",
    "manifest_sha256": "9a4a5fa4d7f75a1d3e790ed348b1f8b98f09d4b230ed63f164652cf9a82480a7",
    "archive_sha256": "f2be5efefd46af56edf839209dd779bcb06cd6e2f9d2e564056326afc9f6f633",
    "source_sha256": "9e3e3215117eb24aa1226f2723210534092af2d5d7c9e59efbe3676c90460a5c",
    "core_sha256": "1c027348118be1b192946f1903711c1eb63e5336a9310bd733418d3fab71f64f",
    "machine_sha256": "eb631b5455d79078a891ab6903b7d6b71cd90cad50ee55bf139fb5c1fea80549",
}


class StateError(ValueError):
    """A refused transition; the caller retains transaction ownership."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


def require(condition, code):
    if not condition:
        raise StateError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def sha(value):
    return hashlib.sha256(value).hexdigest()


def is_digest(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def integer(value, lo, hi):
    return type(value) is int and lo <= value <= hi


def identifier(value):
    return isinstance(value, str) and 0 < len(value.encode("utf-8")) <= 512


class NativeKernel:
    """Re-execute a hash-verified archived artifact, without claiming a rebuild.

    The library file's bytes are verified before dlopen. This does not attest the
    loaded RX mapping, loader, operating system, or current compiler behavior.
    """

    def __init__(self, repository_root, cache_directory):
        require(platform.system() == "Linux" and platform.machine() == "x86_64", "unsupported_host")
        base = Path(repository_root) / "qualification/cell_biomimetic_kernel"
        evidence = base / "evidence/vector_state_run_01"
        raw_manifest = (evidence / "MANIFEST.json").read_bytes()
        require(sha(raw_manifest) == PINS["manifest_sha256"], "manifest_identity")
        manifest = json.loads(raw_manifest)
        archive = evidence / manifest["archive"]
        require(sha(archive.read_bytes()) == PINS["archive_sha256"], "archive_identity")
        members = {}
        with tarfile.open(archive, "r:gz") as saved:
            entries = saved.getmembers()
            require(len(entries) == len(manifest["members"])
                    and {item.name for item in entries} == set(manifest["members"]), "archive_inventory")
            for item in entries:
                require(item.isfile(), "archive_member_type")
                payload = saved.extractfile(item).read()
                expected = manifest["members"][item.name]
                require(len(payload) == expected["bytes"] and sha(payload) == expected["sha256"],
                        "archive_member_identity")
                members[item.name] = payload
        require(sha((base / "vector_state_q24.hepta").read_bytes()) == PINS["source_sha256"],
                "current_source_identity")
        report = json.loads(members["RESULT.json"])
        shared = report["builds"]["shared"]
        require(report["hepta_commit"] == PINS["compiler_commit"]
                and report["source_sha256"] == PINS["source_sha256"]
                and shared["core_sha256"] == PINS["core_sha256"]
                and shared["artifact_sha256"] == PINS["machine_sha256"], "build_identity")
        machine = members["vector_state.so"]
        require(sha(machine) == PINS["machine_sha256"] and machine[:6] == b"\x7fELF\x02\x01"
                and struct.unpack_from("<H", machine, 18)[0] == 62, "machine_identity")
        cache = Path(cache_directory)
        cache.mkdir(parents=True, exist_ok=True)
        path = cache / (PINS["machine_sha256"] + ".so")
        if not path.exists():
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(dir=cache, delete=False) as output:
                    temporary = Path(output.name)
                    output.write(machine)
                    output.flush()
                    os.fsync(output.fileno())
                try:
                    os.link(temporary, path)
                except FileExistsError:
                    pass
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
        require(sha(path.read_bytes()) == PINS["machine_sha256"], "cached_machine_identity")
        self._library = ctypes.CDLL(str(path.resolve()))
        self._function = self._library.cell_eligibility_vector
        self._function.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
        self._function.restype = ctypes.c_uint64
        self.identity = dict(PINS, schema="hepta.cell.native-state-identity.v1",
                             target="x86_64-unknown-linux-gnu", abi="HVEQ24V1", reused_artifact=True)
        self.identity_digest = sha(canonical(self.identity))
        self.native_calls = 0

    def transition(self, old, drive, activation, decay):
        raw = struct.pack("<8Q", MAGIC, 1, len(old), decay, 0, 0, 111, 222) + b"".join(
            struct.pack("<4q", e, d, a, 0x1234567890ABCDEF) for e, d, a in zip(old, drive, activation))
        buffer = ctypes.create_string_buffer(raw, len(raw))
        self.native_calls += 1
        status = self._function(ctypes.addressof(buffer), len(raw))
        actual = buffer.raw
        if status:
            require(actual == raw, "native_refusal_mutated_frame")
            raise StateError("native_refused:" + str(status))
        eligibility = [struct.unpack_from("<q", actual, 88 + 32 * i)[0] for i in range(len(old))]
        require(sum(abs(value) for value in eligibility) <= E, "native_state_bound")
        unchanged = bytearray(actual)
        unchanged[48:64] = raw[48:64]
        for i in range(len(old)):
            unchanged[88 + 32 * i:96 + 32 * i] = raw[88 + 32 * i:96 + 32 * i]
        require(bytes(unchanged) == raw, "native_input_mutation")
        norm, projected = struct.unpack_from("<2Q", actual, 48)
        require(projected == int(norm > E), "native_projection_flag")
        return {"eligibility": eligibility, "input_frame_digest": sha(raw),
                "output_frame_digest": sha(actual), "raw_l1_norm": norm, "projected": bool(projected)}


def install_schema(conn):
    """Install only this adapter's tables before the owner's transaction begins."""
    require(not conn.in_transaction, "schema_inside_transaction")
    conn.execute("""CREATE TABLE IF NOT EXISTS hia_cell_states_v1 (
        cell_id TEXT PRIMARY KEY, binding_json TEXT NOT NULL, binding_digest TEXT NOT NULL,
        cursor INTEGER NOT NULL CHECK(cursor >= 0), eligibility BLOB NOT NULL, state_digest TEXT NOT NULL)""")
    for table, key in (("hia_cell_receipts_v1", "invocation_id"), ("hia_cell_resets_v1", "migration_id")):
        conn.execute(f"""CREATE TABLE IF NOT EXISTS {table} (
            cell_id TEXT NOT NULL, {key} TEXT NOT NULL, request_digest TEXT NOT NULL,
            payload TEXT NOT NULL, payload_digest TEXT NOT NULL, PRIMARY KEY(cell_id,{key}))""")


def binding_digest(binding):
    require(set(binding) == {"cell_id", "snapshot_digest", "owner_generation", "width", "kernel_digest"},
            "binding_schema")
    require(identifier(binding["cell_id"]) and is_digest(binding["snapshot_digest"])
            and integer(binding["owner_generation"], 0, I64_MAX)
            and integer(binding["width"], 5, 256) and is_digest(binding["kernel_digest"]), "binding_value")
    return sha(canonical(binding))


def _state_digest(bound, cursor, packed):
    return sha(b"hepta.hia.cell-state.v1\x00" + bytes.fromhex(bound) + struct.pack("<Q", cursor) + packed)


def read_state(conn, binding):
    bound = binding_digest(binding)
    row = conn.execute("SELECT * FROM hia_cell_states_v1 WHERE cell_id=?", (binding["cell_id"],)).fetchone()
    require(row is not None, "state_missing")
    cell_id, stored_binding, stored_bound, cursor, packed, state_hash = row
    require(stored_bound == bound and stored_binding.encode("utf-8") == canonical(binding), "binding_mismatch")
    require(integer(cursor, 0, I64_MAX) and len(packed) == 8 * binding["width"], "state_layout")
    values = list(struct.unpack("<" + "q" * binding["width"], packed))
    require(sum(abs(value) for value in values) <= E
            and state_hash == _state_digest(bound, cursor, packed), "state_integrity")
    return {"cell_id": cell_id, "binding_digest": bound, "cursor": cursor,
            "eligibility": values, "state_digest": state_hash}


def create_state_in_transaction(conn, binding):
    require(conn.in_transaction, "owner_transaction_required")
    bound = binding_digest(binding)
    if conn.execute("SELECT 1 FROM hia_cell_states_v1 WHERE cell_id=?", (binding["cell_id"],)).fetchone():
        return read_state(conn, binding)
    packed = bytes(8 * binding["width"])
    conn.execute("INSERT INTO hia_cell_states_v1 VALUES(?,?,?,?,?,?)",
                 (binding["cell_id"], canonical(binding).decode(), bound, 0, packed, _state_digest(bound, 0, packed)))
    return read_state(conn, binding)


def _replay(conn, table, key, cell_id, identity, request_digest):
    row = conn.execute(f"SELECT request_digest,payload,payload_digest FROM {table} WHERE cell_id=? AND {key}=?",
                       (cell_id, identity)).fetchone()
    if row is None:
        return None
    stored_request, payload, payload_hash = row
    require(stored_request == request_digest, "invocation_conflict")
    require(sha(payload.encode("utf-8")) == payload_hash, "receipt_integrity")
    result = json.loads(payload)
    result["replayed"] = True
    return result


def _receipt(conn, table, cell_id, identity, request_digest, result):
    payload = canonical(result)
    conn.execute(f"INSERT INTO {table} VALUES(?,?,?,?,?)",
                 (cell_id, identity, request_digest, payload.decode(), sha(payload)))


def advance_in_transaction(conn, binding, request, kernel):
    """Advance pure native state and receipt together; caller commits or rolls back.

    An exact replay returns the historical receipt even after later steps. Native
    execution may repeat after an uncommitted crash; the committed state effect is
    deduplicated. The caller must fence current accepted-owner identity first.
    """
    require(conn.in_transaction, "owner_transaction_required")
    bound = binding_digest(binding)
    require(binding["kernel_digest"] == kernel.identity_digest, "kernel_binding_mismatch")
    require(set(request) == {"invocation_id", "expected_cursor", "expected_state_digest", "decay", "drive", "activation"},
            "request_schema")
    require(identifier(request["invocation_id"]) and integer(request["expected_cursor"], 0, I64_MAX - 1)
            and is_digest(request["expected_state_digest"]) and integer(request["decay"], 0, (1 << 64) - 1),
            "request_value")
    for name in ("drive", "activation"):
        require(isinstance(request[name], (list, tuple)) and len(request[name]) == binding["width"]
                and all(integer(value, -(1 << 63), I64_MAX) for value in request[name]), "request_vector")
    current = read_state(conn, binding)
    request_hash = sha(canonical({"binding_digest": bound, "request": request}))
    replay = _replay(conn, "hia_cell_receipts_v1", "invocation_id", binding["cell_id"],
                     request["invocation_id"], request_hash)
    if replay is not None:
        return replay
    require(current["cursor"] == request["expected_cursor"]
            and current["state_digest"] == request["expected_state_digest"], "stale_state")
    native = kernel.transition(current["eligibility"], request["drive"], request["activation"], request["decay"])
    cursor = current["cursor"] + 1
    packed = struct.pack("<" + "q" * binding["width"], *native["eligibility"])
    state_hash = _state_digest(bound, cursor, packed)
    updated = conn.execute("""UPDATE hia_cell_states_v1 SET cursor=?,eligibility=?,state_digest=?
        WHERE cell_id=? AND binding_digest=? AND cursor=? AND state_digest=?""",
                           (cursor, packed, state_hash, binding["cell_id"], bound,
                            current["cursor"], current["state_digest"]))
    require(updated.rowcount == 1, "state_compare_and_swap")
    result = dict(native, schema="hepta.cell.native-state-receipt.v1", invocation_id=request["invocation_id"],
                  binding_digest=bound, old_state_digest=current["state_digest"], new_state_digest=state_hash,
                  cursor=cursor, input_digest=request_hash, native_identity=kernel.identity, replayed=False)
    _receipt(conn, "hia_cell_receipts_v1", binding["cell_id"], request["invocation_id"], request_hash, result)
    return result


def reset_in_transaction(conn, old_binding, new_binding, migration_id, expected_state_digest, reason):
    """Explicitly reset eligibility for a caller-approved new snapshot; preserve cursor.

    This does not certify state compatibility or accept the new owner snapshot.
    It makes loss of the old trace explicit instead of silently carrying it into
    a different parameterization. Caller must roll back on any exception.
    """
    require(conn.in_transaction, "owner_transaction_required")
    old_bound, new_bound = binding_digest(old_binding), binding_digest(new_binding)
    require(old_binding["cell_id"] == new_binding["cell_id"] and old_bound != new_bound
            and identifier(migration_id) and identifier(reason) and is_digest(expected_state_digest), "reset_value")
    request_hash = sha(canonical({"old": old_bound, "new": new_bound, "expected": expected_state_digest, "reason": reason}))
    replay = _replay(conn, "hia_cell_resets_v1", "migration_id", old_binding["cell_id"], migration_id, request_hash)
    if replay is not None:
        read_state(conn, new_binding)
        return replay
    current = read_state(conn, old_binding)
    require(current["state_digest"] == expected_state_digest, "stale_state")
    packed = bytes(8 * new_binding["width"])
    state_hash = _state_digest(new_bound, current["cursor"], packed)
    updated = conn.execute("""UPDATE hia_cell_states_v1 SET binding_json=?,binding_digest=?,eligibility=?,state_digest=?
        WHERE cell_id=? AND binding_digest=? AND state_digest=?""",
                           (canonical(new_binding).decode(), new_bound, packed, state_hash,
                            old_binding["cell_id"], old_bound, expected_state_digest))
    require(updated.rowcount == 1, "state_compare_and_swap")
    result = {"schema": "hepta.cell.native-state-reset.v1", "migration_id": migration_id,
              "old_binding_digest": old_bound, "binding_digest": new_bound, "cursor": current["cursor"],
              "old_state_digest": current["state_digest"], "new_state_digest": state_hash,
              "policy": "explicit_zero_reset", "reason": reason, "replayed": False}
    _receipt(conn, "hia_cell_resets_v1", old_binding["cell_id"], migration_id, request_hash, result)
    return result
