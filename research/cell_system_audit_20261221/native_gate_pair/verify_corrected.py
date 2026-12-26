"""Verify saved native gate/pair evidence without importing its producer or owner.

This checker does no native execution, training, data generation, or retry. Its
memory oracle selects WRITE indices directly within RESET-delimited segments.
The experiment remains one-seed functional qualification, not an RSI result.
"""

import argparse
import bisect
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import struct
import time
import traceback

import numpy as np


Q = 1 << 24
FAMILIES = ("hold_suffix_iid", "hold_suffix_shared", "mixed_iid", "mixed_shared",
            "noise_shift_iid", "noise_shift_shared")
POLICIES = ("learned_q24", "learned_margin_hold_q24")
SOURCE_COMMIT = "cbae9bf26407225452148539dc1cacf6b4ceea1c"
SCIENTIFIC_MANIFEST = "472b4f4bf3ef9919918840d3d5ea703144eca15e5940a62f46b96f5f939ef414"
BOUND_HEADS = "cccb522eab6d95c584201d405ae149592932dbb62b2704dc49d6710922795fd4"
HEAD_LIBRARY = "c8635ebdb6339ee380c46cce1d9aaabe6cb3391d7a8f17ea5f25135168f9c730"
MEM_LIBRARY = "22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8"
QUALIFICATION = Path("research/cell_biomimetic_20261221/continuation_v2/learned_gate/hia_qualification_v1")
SLOTS = ("first", "latest")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def json_digest(value):
    return digest(canonical(value))


def regular(path):
    require(path.is_file() and not path.is_symlink(), "missing regular original: " + str(path))
    return path.read_bytes()


def pinned(path, expected, size=None):
    raw = regular(path)
    require(digest(raw) == expected and (size is None or len(raw) == size),
            "pinned input mismatch: " + str(path))
    return raw


def read_json(path):
    return json.loads(regular(path))


def bounded_integer(value, minimum=0, maximum=(1 << 63) - 1):
    return type(value) is int and minimum <= value <= maximum


def originals(source):
    """Read only already-frozen weights/features/payloads and saved predictions."""
    root = source / QUALIFICATION / "run"
    evidence = root / "upstream/evidence_v1"
    manifest = json.loads(pinned(evidence / "MANIFEST.json", SCIENTIFIC_MANIFEST))
    pins = {row["path"]: row for row in manifest["files"]}
    require(len(pins) == len(manifest["files"]) == 416, "complete unique scientific index")

    def original(name):
        row = pins[name]
        require(Path(name).name == name, "flat original path")
        return pinned(evidence / name, row["sha256"], row["bytes"])

    index = json.loads(original("RAW_INDEX.json"))
    axes = index["policy_axis"]
    require(len(axes) == len(set(axes)) == 7, "seven original policy axes")
    policy_indices = {policy: axes.index(policy) for policy in POLICIES}
    shards = {row["path"]: row for row in index["shards"]}
    require(len(shards) == len(index["shards"]) == 384, "complete original shard index")
    with np.load(io.BytesIO(original("train_s0.npz")), allow_pickle=False) as data:
        weights, bias = data["weight_q24"], data["bias_q24"]
        require(weights.shape == (3, 4) and weights.dtype == np.dtype("int64")
                and bias.shape == (3,) and bias.dtype == np.dtype("int64"), "original head shape")
        weights, bias = weights.tolist(), bias.tolist()
    parameter_bytes = struct.pack("<25i", *([v for row in weights for v in row] + [0] * 8 + bias + [0, 0]))
    binding = json.loads(pinned(root / "source/bound_inputs/BOUND_HEADS.json", BOUND_HEADS))
    require(binding["heads"][0]["native_source_hex"] == parameter_bytes.hex(),
            "original NPZ coefficients and two zero auxiliary rows")
    require(binding["heads"][0]["original_npz"] == pins["train_s0.npz"], "original head file pin")
    result = {}
    for family in FAMILIES:
        name = "raw_s0_" + family + "_b0.npz"
        row = shards[name]
        require(row["seed_index"] == row["episode_start"] == 0 and row["family"] == family
                and row["events"] == 512 and row["episode_count"] == 8
                and row["sha256"] == pins[name]["sha256"] and row["bytes"] == pins[name]["bytes"],
                "fixed seed zero, episode zero source binding")
        with np.load(io.BytesIO(original(name)), allow_pickle=False) as data:
            shapes = {"obs_q24": ((8, 512, 4), "int32"), "payload_code": ((8, 512), "int16"),
                      "actions": ((8, 512, 7), "uint8"), "pred_provenance": ((8, 512, 7, 2), "int16"),
                      "head_q24_gap": ((8, 512), "int64")}
            for key, (shape, dtype) in shapes.items():
                require(data[key].shape == shape and data[key].dtype == np.dtype(dtype),
                        "original scientific schema: " + key)
            result[family] = {key: data[key][0].copy() for key in shapes}
    return result, policy_indices, weights, bias, parameter_bytes


def head_math(features, weights, bias):
    """Scalar unbounded integer dot products, one signed truncation per row."""
    require(len(features) == 4 and all(bounded_integer(v, -8 * Q, 8 * Q) for v in features),
            "head accepts exactly four observed features")
    scores = []
    for row, intercept in zip(weights, bias, strict=True):
        accumulator = intercept * Q
        require(-(1 << 63) < accumulator < (1 << 63), "head bias range")
        for coefficient, observation in zip(row, features, strict=True):
            product = coefficient * observation
            accumulator += product
            require(-(1 << 63) < product < (1 << 63) and -(1 << 63) < accumulator < (1 << 63),
                    "head accumulation range")
        answer = abs(accumulator) // Q
        require(answer <= 8 * Q, "head output remains in the admitted numerical profile")
        scores.append(answer if accumulator >= 0 else -answer)
    winner = max(range(3), key=lambda i: (scores[i], -i))
    gap = scores[winner] - max(scores[i] for i in range(3) if i != winner)
    return scores + [0, 0], (winner, 0 if gap <= Q // 8 else winner), gap


def segment_oracle(actions, payloads, index):
    """Select indices, not a second running-memory implementation."""
    resets = [-1] + [i for i in range(index + 1) if actions[i] == 2]
    writes = [i for i in range(index + 1) if actions[i] == 1]
    active = [i for i in writes if i > resets[-1]]
    provenance = [active[0], active[-1]] if active else [-1, -1]
    values = [int(payloads[i]) * 8192 if i >= 0 else 0 for i in provenance]
    first_writes = len({bisect.bisect_right(resets, i) for i in writes})
    r, w, n = len(resets) - 1, len(writes), index + 1
    return dict(provenance=provenance, values=values, present=bool(active),
                resets=r, writes=w, first_writes=first_writes,
                revisions=[n + r + first_writes, n + r + 2 * w], epochs=[1 + r, 1 + r + w])


def checkpoint(raw):
    require(type(raw) is bytes and len(raw) == 68, "exact width-one checkpoint length")
    fields = [int.from_bytes(raw[i:i + 8], "little") for i in range(0, 64, 8)]
    schema, width, generation, epoch, revision, sequence, present, reserved = fields
    value = int.from_bytes(raw[64:68], "little", signed=True)
    require(schema == width == 1 and reserved == 0 and present in (0, 1)
            and 1 <= generation < (1 << 63) and 1 <= epoch <= revision + 1
            and revision == sequence < (1 << 63) and abs(value) <= 8 * Q
            and (present or value == 0), "canonical checkpoint metadata and value")
    return fields, value


def pair_digest(state):
    return json_digest(["hepta.cell.ordered-persistent-pair.v1", state])


def native_frames(trace, prior, final, schedule, value):
    """Verify every retained command/output byte, using an independent codec."""
    require(len(trace) == len(schedule), "one captured native frame per planned operation")
    current = {slot: bytes.fromhex(prior[slot + "_checkpoint_hex"]) for slot in SLOTS}
    operations = []
    for item, (slot, operation, stage) in zip(trace, schedule, strict=True):
        require((item["slot"], item["operation"], item["stage"]) == (slot, operation, stage),
                "native operation order")
        source = current[slot]
        fields, before_value = checkpoint(source)
        _, _, generation, epoch, revision, _, present, _ = fields
        opcode = {"write": 1, "read": 3, "reset": 4}[operation]
        target_epoch = epoch + (opcode == 4)
        words = [1, opcode, generation, epoch, revision, revision + 1, target_epoch, 0]
        command = b"".join(v.to_bytes(8, "little") for v in words)
        command += (value if opcode == 1 else 0).to_bytes(4, "little", signed=True)
        require(opcode != 1 or present == 0, "native first-cue write must be vacant")
        new_present = 1 if opcode == 1 else 0 if opcode == 4 else present
        new_value = value if opcode == 1 else 0 if opcode == 4 else before_value
        new_words = [1, 1, generation, target_epoch, revision + 1, revision + 1, new_present, 0]
        updated = b"".join(v.to_bytes(8, "little") for v in new_words)
        updated += new_value.to_bytes(4, "little", signed=True)
        expected_output = (present if opcode == 3 else 0).to_bytes(8, "little")
        expected_output += (epoch if opcode == 3 else 0).to_bytes(8, "little") + updated
        expected_output += (before_value if opcode == 3 else 0).to_bytes(4, "little", signed=True)
        require(item["source_checkpoint_hex"] == source.hex() and item["command_hex"] == command.hex()
                and item["output_hex"] == expected_output.hex() and item["native_status"] == 88,
                "native source/command/output byte-exact binding")
        operations.append(dict(slot=slot, operation=operation, stage=stage,
                               source_checkpoint_sha256=digest(source), checkpoint_sha256=digest(updated), native_status=88))
        current[slot] = updated
    require(all(current[slot].hex() == final[slot + "_checkpoint_hex"] for slot in SLOTS),
            "whole native proposal equals settled pair")
    return operations


def verify_macro(item, index, action, actions, scientific, policy_index):
    """Bind an actual action, original payload, native proposals and SQL receipt."""
    before, after = item["before_retained"], item["retained"]
    prior, state = before["state"], after["state"]
    receipt, command = item["receipt"], item["payload"]
    expected = segment_oracle(actions, scientific["payload_code"], index)
    previous = segment_oracle(actions, scientific["payload_code"], index - 1)
    value = int(scientific["payload_code"][index]) * 8192
    wanted_command = dict(schema="hepta.cell.persistent-pair-command.v1", owner_epoch=before["owner_epoch"],
                          source_pair_digest=pair_digest(prior), macro_sequence=index + 1,
                          global_reset=action == 2, write=action == 1, value_q24=value,
                          read_first=True, read_latest=True)
    require(command == wanted_command and type(item["action"]) is int and item["action"] == action,
            "actual gate action to exact pair command")
    require(all(type(command[key]) is bool for key in ("global_reset", "write", "read_first", "read_latest"))
            and type(command["value_q24"]) is int, "canonical command scalar types")
    require(prior["macro_revision"] == prior["macro_sequence"] == index
            and state["macro_revision"] == state["macro_sequence"] == index + 1,
            "each original event settles exactly one ordered macro")
    require(set(state) == set(prior) and all(state[key] == prior[key] for key in
            ("schema", "identity", "execution_binding")), "frozen pair layout and execution binding")
    require(before["owner_epoch"] == after["owner_epoch"] == receipt["epoch"] == 0
            and before["owner_sequence"] == index and after["owner_sequence"] == receipt["sequence"] == index + 1,
            "unchanged owner epoch and exact settlement sequence")
    require(receipt["request_id"] == item["request_id"] and receipt["status"] == "committed"
            and receipt["state_applied"] is True and receipt["requires_recovery"] is False
            and receipt["state_digest"] == json_digest(state), "original accepted owner settlement")
    require(receipt["identity_digest"] == state["identity"] and receipt["population"]["lineage"] == "MEM"
            and receipt["population"]["cell_id"] == "mem" and receipt["population"]["trainable"] == "frozen",
            "original frozen memory cell owns the settlement")
    new_first_write = expected["first_writes"] - previous["first_writes"]
    schedule = []
    if action == 2:
        schedule.extend((slot, "reset", "global-reset") for slot in SLOTS)
    if new_first_write:
        schedule.append(("first", "write", "first-write"))
    if action == 1:
        schedule.extend((("latest", "reset", "latest-reset"), ("latest", "write", "latest-write")))
    schedule.extend((slot, "read", "read") for slot in SLOTS)
    calls, work = len(schedule), 1 + 2 * len(schedule)
    require(2 <= calls <= 5 and work <= 16, "whole macro fits original reservation")
    output = receipt["output"]
    require(output["accepted"] is True and output["reason"] == "accepted"
            and output["owner_epoch"] == 0 and output["source_pair_digest"] == pair_digest(prior)
            and output["pair_digest"] == pair_digest(state)
            and output["macro_revision"] == output["macro_sequence"] == index + 1,
            "pair output causal state binding")
    require(output["operations"] == native_frames(item["native_trace"], prior, state, schedule, value),
            "receipt binds all actual native operations")
    for k, slot in enumerate(SLOTS):
        fields, retained_value = checkpoint(bytes.fromhex(state[slot + "_checkpoint_hex"]))
        old_fields, old_value = checkpoint(bytes.fromhex(prior[slot + "_checkpoint_hex"]))
        require(old_fields[3] == previous["epochs"][k] and old_fields[4] == old_fields[5] == previous["revisions"][k]
                and bool(old_fields[6]) == previous["present"] and old_value == previous["values"][k],
                "admitted source checkpoint equals the previous RESET segment: " + slot)
        require(fields[2] == old_fields[2] and fields[3] == expected["epochs"][k]
                and fields[4] == fields[5] == expected["revisions"][k]
                and bool(fields[6]) == expected["present"] and retained_value == expected["values"][k],
                "RESET-segment first/latest oracle and kernel counters: " + slot)
        require(output["readouts"][slot]["valid"] is expected["present"]
                and output["readouts"][slot] == dict(valid=expected["present"], memory_epoch=fields[3],
                                                value_q24=retained_value), "actual billed readout: " + slot)
    require(scientific["pred_provenance"][index, policy_index].tolist() == expected["provenance"],
            "complete original saved prediction provenance")
    costs = output["costs"]
    require(item["native_calls"] == costs["native_calls"] == calls
            and receipt["work_units"] == costs["work_units"] == work
            and before["remaining"] - after["remaining"] == work and before["remaining"] >= 16,
            "actual work, refund and native call accounting")
    require(costs["planned_command_bytes"] == 68 * calls and costs["raw_pair_checkpoint_bytes"] == 136
            and costs["max_active_native_abi_bytes"] == 224 and costs["max_active_ctypes_buffer_bytes"] == 323
            and costs["input_json_bytes"] == len(canonical(command))
            and costs["state_json_bytes"] == len(canonical(state)), "byte costs reflect original ABI")
    require(all(len(canonical(value)) <= 65536 for value in (command, state, output)),
            "original input/state/output serialization budgets")
    times = [costs["native_ns"], costs["component_wall_ns"], receipt["elapsed_ns"], item["owner_roundtrip_ns"]]
    require(all(bounded_integer(value) for value in times) and times == sorted(times)
            and receipt["elapsed_ns"] <= 60_000_000_000 and bounded_integer(item["inspection_ns"]),
            "separate monotone native/component/owner timings and deadline")
    return dict(native_calls=calls, work_units=work, first_write=new_first_write,
                write=int(action == 1), reset=int(action == 2), native_ns=costs["native_ns"])


def verify_database(path, macros):
    """Inspect durable rows without opening an owner or invoking any component."""
    require(path.is_file() and not path.is_symlink(), "retained SQLite database required")
    require(not path.with_name(path.name + "-wal").exists(), "closed owner database must retain all state in its main file")
    database = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    database.row_factory = sqlite3.Row
    try:
        require(database.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "SQLite structural integrity")
        intents = list(database.execute("SELECT * FROM intents"))
        require(len(intents) == len(macros) and all(row["status"] == "committed" for row in intents),
                "all and only completed macro intents; no hidden pending calls")
        rows = {(row["partition"], row["request"]): row for row in intents}
        require(len(rows) == len(intents), "unique retained request identities")
        terminal = {}
        for item in macros:
            receipt, payload = item["receipt"], item["payload"]
            partition = receipt["partition_digest"]
            row = rows[(partition, item["request_id"])]
            require(json.loads(row["receipt"]) == receipt and row["payload"] == canonical(payload).decode()
                    and row["reserved"] == 16 and row["generation"] == receipt["epoch"],
                    "exact durable receipt, original request and reservation")
            policy = json.loads(row["budget"])
            require(policy == dict(max_work_units=16, max_elapsed_ms=60000, max_input_bytes=65536,
                                   max_output_bytes=65536, max_state_bytes=65536), "unchanged original macro budget")
            identity = json.loads(row["identity"])
            require(json_digest(identity) == receipt["identity_digest"]
                    and identity["bundle_digest"] == receipt["bundle_digest"]
                    and row["fingerprint"] == json_digest([receipt["identity_digest"], row["generation"],
                                                          row["payload"], row["view"], row["budget"]]),
                    "durable original identity and request fingerprint")
            terminal[partition] = item
        attempts = list(database.execute("SELECT * FROM attempts"))
        require(len(attempts) == len(macros) and all(row["phase"] == "settled" and row["outcome"] == "committed"
                for row in attempts), "exactly one successful owner settlement per request")
        attempt_rows = {(row["partition"], row["request"]): row for row in attempts}
        require(len(attempt_rows) == len(macros), "no duplicated native invocations or settlements")
        for item in macros:
            receipt = item["receipt"]
            row = attempt_rows[(receipt["partition_digest"], item["request_id"])]
            require(row["elapsed_ns"] == receipt["elapsed_ns"] and row["work_units"] == receipt["work_units"],
                    "durable settled attempt costs")
        for partition, item in terminal.items():
            row = database.execute("SELECT * FROM cells WHERE partition=?", (partition,)).fetchone()
            saved = item["retained"]
            intent = rows[(partition, item["request_id"])]
            require(row is not None and json.loads(row["state"]) == saved["state"]
                    and row["generation"] == saved["owner_epoch"] and row["sequence"] == saved["owner_sequence"]
                    and row["remaining"] == saved["remaining"]
                    and all(row[key] == intent[key] for key in ("identity", "view", "budget")),
                    "actual final SQLite state, owner counters and current admission policy")
        return len(terminal)
    finally:
        database.close()


def series(directory, prefix):
    expected = {f"{prefix}-{start:04d}.jsonl" for start in range(0, 512, 16)}
    require({path.name for path in directory.glob(prefix + "-*.jsonl")} == expected,
            "complete bounded trace shards: " + str(directory / prefix))
    result = []
    for start in range(0, 512, 16):
        path = directory / f"{prefix}-{start:04d}.jsonl"
        raw = regular(path)
        require(0 < len(raw) <= 500 * 1024 and raw.endswith(b"\n"), "complete bounded JSONL file")
        records = [json.loads(line) for line in raw.splitlines()]
        require(all(start <= item["event_index"] < start + 16 for item in records),
                "trace belongs to its fixed original step interval")
        result.extend(records)
    return result


def verify_heads(directory, family, scientific, axes, weights, bias, parameters):
    records = series(directory, "head")
    require(len(records) == 1024, "512 complete native head before/after pairs")
    verified = []
    for index in range(512):
        before, after = records[2 * index:2 * index + 2]
        identity, phase = f"s0:{family}:e0:t{index}", "warm" if index < 32 else "cold"
        require(before["event"] == "before" and after["event"] == "after"
                and all(row["id"] == identity and row["event_index"] == index and row["family"] == family
                        and row["phase"] == phase for row in (before, after)), "exact fixed head call coordinates")
        require(all(before[key] == after[key] for key in before if key != "event"), "head return preserves its attempt identity")
        features = [int(value) for value in scientific["obs_q24"][index]]
        scores, choices, gap = head_math(features, weights, bias)
        workspace = struct.pack("<QQQq4i", 1, 4, 3, 0, *features)
        output = struct.pack("<5qQ", *scores, 0)
        prefix, suffix = b"\xa7" * 16, b"\x7a" * 16
        require(before["source_hex"] == parameters.hex() and before["workspace_hex"] == workspace.hex()
                and before["output_before_hex"] == (b"\x6d" * 48).hex()
                and before["prefix_hex"] == prefix.hex() and before["suffix_hex"] == suffix.hex(),
                "only original parameters and four observations enter the head ABI")
        before_buffers = [prefix + parameters + suffix, prefix + b"\x6d" * 48 + suffix, prefix + workspace + suffix]
        after_buffers = [prefix + parameters + suffix, prefix + output + suffix, prefix + workspace + suffix]
        require(before["buffers_before_hex"] == [raw.hex() for raw in before_buffers]
                and after["buffers_after_hex"] == [raw.hex() for raw in after_buffers]
                and after["status"] == 48 and after["scores"] == scores and after["aux"] == 0,
                "byte-exact five-row result, immutable inputs and every guard byte")
        actions = dict(zip(POLICIES, choices, strict=True))
        require(after["actions"] == actions and after["gap"] == gap == int(scientific["head_q24_gap"][index])
                and all(actions[policy] == int(scientific["actions"][index, axes[policy]]) for policy in POLICIES),
                "original stable argmax and unchanged margin threshold decisions")
        require(bounded_integer(after["native_ns"]) and bounded_integer(after["calls_before"])
                and after["calls_after"] == after["calls_before"] + 1, "single observed native head call")
        verified.append(after)
    return verified


def verify_cold(path, last_warm):
    replay = read_json(path)
    require(all(replay[key] == last_warm[key] for key in ("request_id", "payload", "receipt"))
            and replay["before_retained"] == replay["retained"] == last_warm["retained"],
            "cold process replay preserves the exact original request, receipt and checkpoint")
    require(replay["head_calls_before"] == replay["head_calls_after"]
            and replay["mem_calls_before"] == replay["mem_calls_after"]
            and bounded_integer(replay["owner_roundtrip_ns"]), "cold replay performs zero head or memory native calls")
    return replay


def verify_journals(directory, macros):
    preludes, native = series(directory, "owner"), series(directory, "native")
    require(len(preludes) == 512, "one durable owner intent observation per original event")
    cursor = 0
    for index, (prelude, item) in enumerate(zip(preludes, macros, strict=True)):
        require(set(prelude) == {"phase", "family", "policy", "event_index", "head_id", "action", "request_id", "payload", "before_retained"}
                and prelude["event_index"] == index and all(prelude[key] == item[key] for key in prelude),
                "fsynced owner prelude binds the eventual macro")
        require(item["runtime_calls_after"] - item["runtime_calls_before"] == item["native_calls"],
                "actual runtime counter delta")
        for native_index, operation in enumerate(item["native_trace"]):
            require(cursor + 2 <= len(native), "no missing native return")
            before, after = native[cursor:cursor + 2]
            cursor += 2
            require(before["event"] == "before" and after["event"] == "after", "paired native attempt/return records")
            for row in (before, after):
                require(row["event_index"] == index and row["native_index"] == native_index
                        and row["phase"] == item["phase"] and all(row[key] == operation[key] for key in
                        ("slot", "operation", "stage", "source_checkpoint_hex", "command_hex")),
                        "actual native call observation binds macro proposal")
            require(after["status"] == operation["native_status"] and after["output_hex"] == operation["output_hex"],
                    "actual native return observation binds settled proposal")
    require(cursor == len(native), "no unaccounted or unresolved native attempts")


def verify_freeze(source, run):
    freeze = read_json(run / "SOURCE_FREEZE.json")
    require(freeze["source_commit"] == SOURCE_COMMIT and freeze["seed_index"] == freeze["episode_index"] == 0
            and freeze["events"] == 512 and freeze["cold_boundary"] == 32
            and freeze["families"] == list(FAMILIES) and freeze["policies"] == list(POLICIES)
            and freeze["head_calls"] == 3072 and freeze["owner_macros"] == 6144
            and freeze["decision_inputs"] == ["obs_q24"] and freeze["payload_to_memory_only"] is True
            and freeze["new_fits"] == freeze["new_hia_builds"] == 0 and freeze["production_owner"] is False,
            "unchanged preregistered one-seed protocol")
    for root, rows in ((source, freeze["source_files"]), (Path(__file__).resolve().parent, freeze["driver_files"])):
        for name, row in rows.items():
            path = Path(name)
            require(not path.is_absolute() and ".." not in path.parts, "bounded freeze-relative source path")
            raw = pinned(root / path, row["sha256"], row["bytes"])
            if "git_blob" in row:
                require(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == row["git_blob"],
                        "materialized original Git blob identity")
    require({"driver.py", "run.py", "verify.py"} <= set(freeze["driver_files"]), "all execution and verification source frozen")
    pinned(source / QUALIFICATION / "next_pair_plan_v1/PROTOCOL_ZH.md",
           "97e42b6bebdc684bd613fe011a73c481b9f309b0c10190899fd7db2029ee2b87")
    pinned(source / "scripts/hepta_cells/native_persistent_pair.py",
           "1f34021537893034518f90ec0d6312616c16892994ae15c411d03fd7a2e75c0d")
    pinned(source / "scripts/hepta_cells/native_persistent_runtime.py",
           "b1e3b400fb569b6270b3dddf59545332d4125fa12a202879da5246519893806d")
    pinned(source / QUALIFICATION / "run/build/libcell_head_affine_q24.so", HEAD_LIBRARY)
    pinned(source / QUALIFICATION / "run/build/BUILD_RESULT.json",
           "9940ddb08394fc9f93ac0940c81468f67ea1bf9ea078af37ec2aaa611fa1d06e")
    artifact = source / QUALIFICATION.parent.parent / "persistent_memory/original_artifact"
    pinned(artifact / "build/libcell_persistent_register_q24.so", MEM_LIBRARY)
    numeric = read_json(artifact / "qualification/QUALIFICATION.json")
    require(numeric["status"] == "PASS" and numeric["native_calls"] == 173
            and numeric["zero_write_rejections"] == 34 and numeric["library_sha256"] == MEM_LIBRARY,
            "original separately qualified memory artifact")
    return freeze


def verify_run(source, run):
    verify_freeze(source, run)
    scientific, axes, weights, bias, parameters = originals(source)
    totals = {phase: Counter() for phase in ("warm", "cold")}
    head_counters, mem_counters = {phase: [] for phase in totals}, {phase: [] for phase in totals}
    trials = []
    for family in FAMILIES:
        directory = run / "evidence" / family
        heads = verify_heads(directory, family, scientific[family], axes, weights, bias, parameters)
        for head in heads:
            phase = head["phase"]
            totals[phase].update(head_calls=1, head_native_ns=head["native_ns"])
            head_counters[phase].append(head["calls_before"])
        for policy in POLICIES:
            dest = directory / policy
            macros = series(dest, "macro")
            require(len(macros) == 512, "complete policy trajectory, including failed initial WRITE recognition")
            actions = [item["action"] for item in macros]
            counts = Counter()
            for index, item in enumerate(macros):
                phase = "warm" if index < 32 else "cold"
                require(item["family"] == family and item["policy"] == policy and item["event_index"] == index
                        and item["phase"] == phase and item["head_id"] == heads[index]["id"], "full macro coordinate coverage")
                if index:
                    require(item["before_retained"] == macros[index - 1]["retained"], "unbroken durable pair trajectory across cold boundary")
                else:
                    require(item["before_retained"]["remaining"] == 100000, "unchanged original initial work budget")
                    identity = dict(implementation="hepta.native-persistent-pair.v1", effectful=False,
                                    bundle_digest=json_digest(dict(abi="hepta.hia.persistent-register-q24.v1", widths=[1, 1],
                                        generations=[7, 7], slots=list(SLOTS),
                                        schedule="global-reset-both; first-write-once; latest-reset-write; optional-reads.v1")),
                                    configuration_digest=json_digest(dict(library_sha256=MEM_LIBRARY,
                                        state_schema="hepta.cell.persistent-pair-state.v1", value_encoding="signed-i32-q24-exact")))
                    initial = dict(schema="hepta.cell.persistent-pair-state.v1", identity=json_digest(identity),
                                   execution_binding=dict(schema="hepta.cell.persistent-pair-execution.v1", cell_id="mem", episode_id="main"),
                                   macro_revision=0, macro_sequence=0)
                    initial.update({slot + "_checkpoint_hex": struct.pack("<8Qi", 1, 1, 7, 1, 0, 0, 0, 0, 0).hex() for slot in SLOTS})
                    require(item["before_retained"]["state"] == initial and item["receipt"]["bundle_digest"] == identity["bundle_digest"],
                            "unchanged original pair fixture, empty checkpoints and admitted library identity")
                result = verify_macro(item, index, heads[index]["actions"][policy], actions, scientific[family], axes[policy])
                counts.update(result)
                totals[phase].update(mem_calls=result["native_calls"], mem_native_ns=result["native_ns"], owner_macros=1,
                                     owner_work_units=result["work_units"], owner_roundtrip_ns=item["owner_roundtrip_ns"],
                                     sql_inspection_ns=item["inspection_ns"])
                mem_counters[phase].append((item["runtime_calls_before"], item["runtime_calls_after"]))
            require(counts["native_calls"] == 2 * counts["reset"] + counts["first_write"] + 2 * counts["write"] + 1024
                    and counts["work_units"] == 512 + 2 * counts["native_calls"], "whole trajectory closed-form native/work ledger")
            verify_journals(dest, macros)
            verify_cold(dest / "COLD_REPLAY.json", macros[31])
            require(verify_database(dest / "owner.sqlite", macros) == 1, "one independently settled pair per policy database")
            trials.append(dict(family=family, policy=policy, events=512, **dict(counts)))
    phases = []
    for phase, head_count in (("warm", 192), ("cold", 2880)):
        require(sorted(head_counters[phase]) == list(range(head_count)), "exact phase-wide head invocation ledger")
        cursor = 0
        for before, after in sorted(mem_counters[phase]):
            require(before == cursor and after > before, "no skipped, repeated or unaccounted memory call")
            cursor = after
        require(cursor == totals[phase]["mem_calls"], "phase-wide memory invocation ledger")
        saved = read_json(run / f"PHASE_{phase}.json")
        require(saved["status"] == "COMPLETED" and saved["phase"] == phase and bounded_integer(saved["pid"], 1)
                and (saved["first_event"], saved["end_event_exclusive"]) == ((0, 32) if phase == "warm" else (32, 512))
                and saved["new_fits"] == saved["new_hia_builds"] == 0
                and saved["cold_replays"] == (12 if phase == "cold" else 0), "completed fixed process phase")
        require(all(saved[key] == value for key, value in totals[phase].items()), "producer phase costs match independent per-call ledger")
        require(all(bounded_integer(saved[key]) for key in ("wall_ns", "cpu_ns", "maxrss_kib", "log_ns"))
                and saved["log_time_nested_in_owner_and_component"] is True, "process resource measurements and nested log timer")
        phases.append(saved)
    summary = read_json(run / "RUN.json")
    require(phases[0]["pid"] != phases[1]["pid"] and summary["status"] == "COMPLETED_PENDING_INDEPENDENT_VERIFICATION"
            and summary["source_commit"] == SOURCE_COMMIT
            and summary["source_freeze_sha256"] == digest(regular(run / "SOURCE_FREEZE.json"))
            and [(row["phase"], row["exit_code"]) for row in summary["children"]] == [("warm", 0), ("cold", 0)],
            "two separate successful processes and source freeze binding")
    combined = totals["warm"] + totals["cold"]
    require(all(summary[key] == value for key, value in combined.items())
            and combined["head_calls"] == 3072 and combined["owner_macros"] == 6144
            and summary["total_native_calls"] == combined["head_calls"] + combined["mem_calls"]
            and summary["cold_replays"] == 12 and summary["new_fits"] == summary["new_hia_builds"] == summary["new_scientific_seeds"] == 0,
            "full actual call and work accounting without refits, retries or new scientific seeds")
    require(summary["log_ns"] == sum(phase["log_ns"] for phase in phases)
            and summary["cpu_ns"] == sum(phase["cpu_ns"] for phase in phases)
            and summary["maxrss_kib"] == max(phase["maxrss_kib"] for phase in phases),
            "process CPU, peak RSS and explicitly nested log cost summaries")
    return dict(totals=dict(combined), trajectories=trials, cold_replays=12, cold_replay_native_calls=0,
                scientific_manifest_sha256=SCIENTIFIC_MANIFEST, source_freeze_sha256=summary["source_freeze_sha256"],
                original_seed_indices=[0], original_episode_indices=[0], fixed_observation_sequences=6,
                policy_trajectories=12, independent_scientific_seed_units=1, saved_original_action_checks=6144,
                slot_provenance_checks=12288, native_head_rows_checked=15360,
                head_dot_multiplications=3072 * 40, head_bias_scale_multiplications=3072 * 10,
                separate_deployment_head_calls_per_policy=3072,
                resource_measurements=[{key: phase[key] for key in ("phase", "pid", "wall_ns", "cpu_ns", "maxrss_kib", "log_ns")}
                                       for phase in phases], log_time_is_nested_not_additive=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), "create-only independent verification report")
    started = time.perf_counter_ns()
    report = dict(status="FAILED_INDEPENDENT_VERIFICATION", actual_native_calls_by_verifier=0, new_fits=0,
                  generated_scientific_data=False, verifier_sha256=digest(regular(Path(__file__).resolve())),
                  scope="one original seed/episode, six families, two policies; functional qualification only; "
                        "trusted host observations, not production gate admission, new generalization evidence or RSI")
    try:
        report.update(verify_run(args.source_root.resolve(), args.run_root.resolve()))
        report["status"] = "PASS_INDEPENDENT_NATIVE_GATE_PAIR_QUALIFICATION"
    except Exception as error:
        report["error"] = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
    report["wall_ns"] = time.perf_counter_ns() - started
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(report, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: report[key] for key in ("status", "error", "totals") if key in report}, sort_keys=True))
    if "error" in report:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
