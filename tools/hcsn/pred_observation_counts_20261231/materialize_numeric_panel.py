"""Materialize frozen count-kernel numerical inputs; never import/execute HIA.

Positive output bytes are copied from the separately qualified combinatorial
oracle capsule. Negative cases are fixed byte mutations with declared pre-write
return codes. This file does not implement a count recurrence or a native owner.
"""
import base64
import hashlib
import json
import struct
from pathlib import Path

CAPSULE_SHA256 = "d8b06772203664aaf6139de22466b9b4112c2e6257f46d749f50e17b9bd00207"
CAPSULE_GIT_BLOB = "d972c188c74cc288bfe1d770a0b722b567918fcd"
FRAME_BYTES = 66688
OBSERVATION_BYTES = 32
EXPORT = "pred_count_step_v1"
POSITIVE_IDS = (
    "genesis_append_0", "genesis_append_1", "zero_t1_append_0",
    "zero_t1_append_1", "zero_t63_append_0", "zero_t63_append_1",
    "alternating_t63_append_0", "alternating_t63_append_1",
)
NEGATIVE_IDS = (
    "reject_current_extent", "reject_observation_extent", "reject_next_extent",
    "reject_current_magic", "reject_uncommitted_current", "reject_t64_update",
    "reject_current_cursor", "reject_observation_symbol", "reject_next_cursor",
    "reject_reserved_header", "reject_active_history_bit", "reject_unused_history",
    "reject_inactive_count", "reject_unsigned_plane_overbudget",
    "reject_plane_missing_mass", "reject_observation_reserved",
)

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def snapshot(row, size):
    require(type(row) is dict and row["encoding"] == "base64", "snapshot encoding")
    raw = base64.b64decode(row["content"], validate=True)
    require(len(raw) == size and identity(raw) == {"bytes": row["bytes"], "sha256": row["sha256"]}, "snapshot identity")
    return raw

def changed(raw, offset, replacement):
    require(type(offset) is int and 0 <= offset <= len(raw), "mutation offset")
    require(type(replacement) is bytes and len(replacement) <= len(raw) - offset, "mutation extent")
    return raw[:offset] + replacement + raw[offset + len(replacement):]

def word32(raw, offset, value):
    return changed(raw, offset, struct.pack("<I", value))

def word64(raw, offset, value):
    return changed(raw, offset, struct.pack("<Q", value))

def make_observation(cursor, symbol):
    return struct.pack("<8I", 0x31454350, 1, cursor, symbol, cursor + 1, 0, 0, 0)

def build(capsule_raw):
    require(identity(capsule_raw)["sha256"] == CAPSULE_SHA256, "independent oracle capsule differs")
    capsule = json.loads(capsule_raw)
    require(tuple(row["id"] for row in capsule["cases"]) == POSITIVE_IDS, "positive identities/order")
    frozen = {}
    for row in capsule["cases"]:
        current = snapshot(row["current"], FRAME_BYTES)
        observation = snapshot(row["observation"], OBSERVATION_BYTES)
        expected = snapshot(row["expected"], FRAME_BYTES)
        t, symbol = row["completed_observations"], row["symbol"]
        require(type(t) is int and type(symbol) is int and 0 <= t <= 63 and symbol in (0, 1), "positive domain")
        require(struct.unpack_from("<4I", current) == (0x31544350, 1, 1, t), "current header")
        require(struct.unpack_from("<4I", expected) == (0x31544350, 1, 1, t + 1), "expected header")
        require(observation == make_observation(t, symbol), "observation binding")
        require(expected[64:64+t] == current[64:64+t] and expected[64+t] == symbol, "prefix binding")
        require(row["expected_logical_return"] == 0, "positive return")
        frozen[row["id"]] = (current, observation, expected, t, symbol)

    # All cases start with an already-1 commit marker and unrelated sentinel
    # bytes. A rejection must not make that old marker a new success receipt.
    initial = word32(bytes([0xA5]) * FRAME_BYTES, 8, 1)
    require(struct.unpack_from("<I", initial, 8)[0] == 1, "initial marker")
    rows = []
    for name in POSITIVE_IDS:
        current, observation, expected, t, symbol = frozen[name]
        rows.append({"id": name, "kind": "positive_independent_oracle",
            "arguments": (current, observation, initial), "expected": expected,
            "return_code": 0, "source_id": name, "mutations": [],
            "input_t": t, "symbol": symbol,
            "source_derived_success_steps": 537744 if t == 0 else 537690 + 184*t*t + 200*t + 32})

    current, observation, _, _, _ = frozen["zero_t1_append_0"]
    def negative(name, cur=current, obs=observation, out=initial, code=11,
                 mutations=(), source_id="zero_t1_append_0"):
        rows.append({"id": name, "kind": "negative_prewrite",
            "arguments": (cur, obs, out), "expected": out, "return_code": code,
            "source_id": source_id, "mutations": list(mutations),
            "initial_output_commit_marker": struct.unpack_from("<I", out, 8)[0]})

    negative("reject_current_extent", cur=current[:-1], code=10,
             mutations=("current: drop last byte",))
    negative("reject_observation_extent", obs=observation[:-1], code=10,
             mutations=("observation: drop last byte",))
    negative("reject_next_extent", out=initial[:-1], code=10,
             mutations=("initial output: drop last byte; keep marker 1",))
    negative("reject_current_magic", cur=changed(current, 0, b"BAD!"), code=10,
             mutations=("current[0:4] = BAD!",))
    negative("reject_uncommitted_current", cur=word32(current, 8, 0), code=10,
             mutations=("current.commit = 0",))
    terminal = frozen["zero_t63_append_0"][2]
    negative("reject_t64_update", cur=terminal, obs=make_observation(64, 0),
             source_id="zero_t63_append_0.expected",
             mutations=("use complete independent T64 output as current", "observation cursor=64,next=65,symbol=0"))
    negative("reject_current_cursor", obs=word32(observation, 8, 0),
             mutations=("observation.expected_current = 0 while current.t = 1",))
    negative("reject_observation_symbol", obs=word32(observation, 12, 2),
             mutations=("observation.symbol = 2",))
    negative("reject_next_cursor", obs=word32(observation, 16, 3),
             mutations=("observation.expected_next = 3 while current.t = 1",))
    negative("reject_reserved_header", cur=changed(current, 32, b"\x01"),
             mutations=("current reserved byte 32 = 1",))
    negative("reject_active_history_bit", cur=changed(current, 64, b"\x02"),
             mutations=("current observed prefix byte 64 = 2",))
    negative("reject_unused_history", cur=changed(current, 65, b"\x01"),
             mutations=("current unused prefix byte 65 = 1 for t = 1",))
    negative("reject_inactive_count", cur=word64(current, 128 + 65*8, 1),
             mutations=("current N(z=0,f=1,c=0)=1, inactive at t=1",))
    require(struct.unpack_from("<Q", current, 136)[0] == 1, "source active cell")
    negative("reject_unsigned_plane_overbudget", cur=word64(current, 136, (1 << 63) + 1),
             mutations=("current active N(0,0,1)=2^63+1, exceeds plane budget 1",))
    negative("reject_plane_missing_mass", cur=word64(current, 136, 0),
             mutations=("current active N(0,0,1)=0, leaves plane budget unconsumed",))
    negative("reject_observation_reserved", obs=changed(observation, 24, b"\x01"), code=10,
             mutations=("observation reserved byte 24 = 1",))
    require(tuple(row["id"] for row in rows) == POSITIVE_IDS + NEGATIVE_IDS, "full panel order")

    cases, metadata, frame_parts = [], [], []
    offset = 0
    total_bytes = 0
    for i, row in enumerate(rows):
        arguments = row["arguments"]
        expected = row["expected"]
        total_bytes += sum(map(len, arguments))
        buffers = []
        for j, (kind, raw) in enumerate(zip(("readbuf", "readbuf", "mutbuf"),
                                            (arguments[0], arguments[1], expected))):
            buffers.append({"argument": j, "kind": kind, "byte_length": len(raw),
                            "sha256": identity(raw)["sha256"]})
        cases.append({"function": EXPORT, "arguments": [{"bytes_hex": x.hex()} for x in arguments],
                      "expected": {"status": "returned", "values": [row["return_code"]], "buffers": buffers}})
        info = {k: v for k, v in row.items() if k not in ("arguments", "expected")}
        info.update(index=i, initial_arguments=[identity(x) for x in arguments],
                    expected_output=identity(expected), expected_output_offset=offset,
                    expected_buffers=buffers, initial_output_marker=1,
                    required_runtime_allocation_policy="three distinct roots from original snapshot profile")
        metadata.append(info)
        frame_parts.append(expected)
        offset += len(expected)
    workload = {"schema": "hepta.hia.agent.workload.v2",
        "foreign_buffer_exports": [{"function": EXPORT, "max_buffer_bytes": FRAME_BYTES}],
        "cases": cases, "warmup_iterations": 0, "repetitions": 1}
    workload_raw = canonical(workload)
    expected_raw = b"".join(frame_parts)
    require(len(workload_raw) < 8 * 1024 * 1024 and total_bytes <= 32 * 1024 * 1024, "original workload budget")
    panel = {"schema": "hepta.pred-count.numeric-panel.v1",
        "status": "materialized_not_executed", "capsule_git_blob": CAPSULE_GIT_BLOB,
        "capsule_sha256": CAPSULE_SHA256, "positive_cases": 8, "negative_cases": 16,
        "case_count": 24, "initial_commit_marker": 1,
        "aggregate_external_snapshot_bytes": total_bytes,
        "workload": identity(workload_raw), "expected_output_frames": identity(expected_raw),
        "reference_steps_per_case": 10000000, "cases": metadata,
        "scope": "Frozen exact bytes and independent positive oracle only; no HIA/VM/native invocation.",
        "alias_boundary": "Original snapshot profile allocates three distinct roots. Repeated equal bytes are not aliases. Arbitrary caller pointers or overlapping roots are not represented or qualified.",
        "owner_boundary": "No current business owner or observation authenticity is supplied by this panel.",
        "expected_output_source": "Positive frames copied exactly from independent run-composition oracle; negative outputs equal their exact initial bytes."}
    return {"NUMERIC_WORKLOAD.json": workload_raw,
            "NUMERIC_PANEL.json": canonical(panel) + b"\n",
            "EXPECTED_OUTPUT_FRAMES.bin": expected_raw}

def materialize(capsule_path, destination):
    root = Path(destination)
    root.mkdir(mode=0o700, exist_ok=False)
    files = build(Path(capsule_path).read_bytes())
    for name, raw in files.items():
        with (root/name).open("xb") as f:
            f.write(raw)
    return {name: identity(raw) for name, raw in files.items()}
