"""Independent stdlib-only readback; imports no scientific implementation."""
import hashlib
import io
import json
import math
from pathlib import Path
import re
import resource
import struct
import sys
import time
import zipfile
import zlib


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def readback(root):
    begin = time.monotonic()
    root = Path(root)
    owner = root / "owner"
    read_pins = {}

    def read(path, label):
        assert path.is_file() and not path.is_symlink()
        raw = path.read_bytes()
        read_pins[label] = pin(raw)
        return raw

    outer = json.loads(read(root / "OUTER_EXIT.json", "external_exit"))
    request_raw = read(root / "REQUEST.json", "request")
    request = json.loads(request_raw)
    final = json.loads(read(owner / "OWNED_FINAL.json", "owner_final"))
    process = json.loads(read(owner / "PROCESS_RESULT.json", "owner_process"))
    assert final["process"] == process
    assert outer["exit_code"] == 0 and outer["child_reaped"] is True
    assert outer["request_sha256"] == pin(request_raw)["sha256"] == final["request_sha256"]
    assert outer["waited_cpu_seconds"] <= 120 and outer["wall_seconds"] <= 150
    assert final["terminal"] == "SUCCEEDED" and final["scientific_complete"] is True
    assert final["readback_error"] is None
    assert process["child_exit_code"] == 0 and process["child_signal"] is None
    for key in ("child_reaped", "all_children_absent_echild", "cleanup_certain", "scientific_cost_complete"):
        assert process[key] is True
    for key in ("timed_out", "unexpected_descendants", "live_child_observed"):
        assert process[key] is False
    assert not process["errors"]
    protocol_raw = read(Path(request["source_root"]) / "PROTOCOL.json", "protocol")
    protocol = json.loads(protocol_raw)
    assert pin(protocol_raw)["sha256"] == request["protocol_sha256"] == final["protocol_sha256"]
    assert protocol["status"] == "FROZEN_FOR_ONE_LOCAL_STUDY"
    raw_zip = read(owner / "RESULTS.zip", "science_archive")
    assert pin(raw_zip) == {key: final["archive"][key] for key in ("bytes", "sha256")}
    with zipfile.ZipFile(io.BytesIO(raw_zip)) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)) == final["archive"]["members"] == 39
        assert all(not n.startswith("/") and ".." not in Path(n).parts for n in names)
        manifest_raw = archive.read("ARTIFACT_MEMBERS.json")
        members = json.loads(manifest_raw)
        assert set(names) == set(members) | {"ARTIFACT_MEMBERS.json"}
        data = {}
        for name, expected in members.items():
            raw = archive.read(name)  # zipfile verifies each complete member CRC.
            assert pin(raw) == expected
            assert raw == (owner / "science" / name).read_bytes()
            data[name] = raw
    capacity = json.loads(data["CAPACITY.json"])
    result = json.loads(data["RESULT.json"])
    assert result["status"] == "COMPLETE" and result["protocol_sha256"] == pin(protocol_raw)["sha256"]
    assert result["capacity"] == pin(data["CAPACITY.json"])
    assert result["numeric_before"] == result["numeric_after"]
    assert data["NUMERIC_BEFORE.json"] == data["NUMERIC_AFTER.json"]
    assert capacity["graph_rebuilt_byte_equal"] is True and capacity["hidden_rebuilt_word_equal"] is True
    assert capacity["states"] == 306 and capacity["world_index"] == 48 and capacity["fit"] == 53
    assert capacity["fresh_entropy_calls"] == result["fresh_entropy_calls"] == 0
    assert capacity["retained_groups_complete"] is result["retained_groups_complete"] is False
    group_manifest = json.loads(data["retained/MANIFEST.json"])
    assert group_manifest["complete"] is False and len(group_manifest["worlds"]) == 1
    item = group_manifest["worlds"][0]
    assert item == capacity["committed_world"] and item["index"] == 0
    magic = b"HEPTA-GROUP-FRAME-1\n"
    assert len(group_manifest["groups"]) == 29
    for i, group in enumerate(group_manifest["groups"]):
        assert group["name"] == f"GROUP_{i:02}.frames"
        raw = data["retained/" + group["name"]]
        assert len(raw) == group["committed_end"] and raw.startswith(magic)
        assert pin(raw)["sha256"] == group["sha256"]
        if i:
            assert raw == magic
    group = data["retained/GROUP_00.frames"]
    assert item["start"] == len(magic) and item["end"] == len(group)
    frame = group[item["start"]:item["end"]]
    assert pin(frame)["sha256"] == item["frame_sha256"]
    header = struct.Struct("<4sIQQB7x32s32s")
    tag, index, raw_len, stored_len, codec, raw_sha, stored_sha = header.unpack(frame[:header.size])
    assert tag == b"WF01" and index == 0 and codec in (0, 1)
    assert max(raw_len, stored_len) <= 32 << 20 and len(frame) == header.size + stored_len + 32
    stored = frame[header.size:-32]
    assert hashlib.sha256(stored).digest() == stored_sha
    assert hashlib.sha256(frame[:-32]).digest() == frame[-32:]
    if codec:
        decoder = zlib.decompressobj()
        world = decoder.decompress(stored, raw_len + 1)
        assert decoder.eof and not decoder.unconsumed_tail and not decoder.unused_data
    else:
        world = stored
    assert len(world) == raw_len and hashlib.sha256(world).digest() == raw_sha
    assert pin(world) == capacity["current"] == {k: item[k] for k in ("bytes", "sha256")}
    assert world == data["WORLD_BEFORE_GROUP.bin"] and not data["retained/CURRENT_WORLD.bin"]
    world_magic = b"HEPTA-RENEWAL-WORLD-1\n"
    assert world.startswith(world_magic)
    position, blobs, checkpoints, frame_count = len(world_magic), {}, [], 0
    journal_header = struct.Struct("<cQ")
    while position < len(world):
        raw_header = world[position:position + journal_header.size]
        kind, size = journal_header.unpack(raw_header)
        assert kind in (b"B", b"C") and size <= 32 << 20
        start = position + journal_header.size + 32
        end = start + size
        assert end <= len(world)
        payload = world[start:end]
        assert hashlib.sha256(raw_header + payload).digest() == world[position + journal_header.size:start]
        if kind == b"B":
            key = pin(payload)["sha256"]
            assert key not in blobs
            blobs[key] = payload
        else:
            checkpoint = json.loads(payload)
            assert checkpoint["schema"] == "hepta-world-checkpoint-v1" and checkpoint["index"] == 0
            assert checkpoint["sequence"] == len(checkpoints) + 1
            checkpoints.append(checkpoint)
        frame_count += 1
        position = end
    assert position == len(world) and kind == b"C"
    assert len(checkpoints) == 36 and len(blobs) == 47 and frame_count == 83
    arrays = set()

    def unpack(value, depth=0):
        assert depth <= 64
        if type(value) is list:
            return [unpack(v, depth + 1) for v in value]
        if type(value) is not dict:
            return value
        if set(value) == {"$json"}:
            return unpack(json.loads(blobs[value["$json"]]), depth + 1)
        if set(value) == {"$f64"}:
            raw = bytes.fromhex(value["$f64"])
            assert len(raw) == 8
            return struct.unpack("<d", raw)[0]
        if set(value) == {"$tuple"}:
            return tuple(unpack(v, depth + 1) for v in value["$tuple"])
        if set(value) == {"$array"}:
            spec = value["$array"]
            dtype, shape, sha = spec["dtype"], spec["shape"], spec["sha256"]
            assert re.fullmatch(r"[<>=|][biuf][1248]", dtype)
            assert type(shape) is list and all(type(n) is int and n >= 0 for n in shape)
            assert len(blobs[sha]) == math.prod(shape) * int(dtype[-1])
            arrays.add((dtype, tuple(shape), sha))
            return {"$array": dict(spec)}
        return {k: unpack(v, depth + 1) for k, v in value.items()}

    for checkpoint in checkpoints:
        unpack(checkpoint)
    last = unpack(checkpoints[-1])
    assert last["stage"] == "WORLD_COMPLETED"
    paired = last["prefix"]["result"]
    assert paired == capacity["paired"]
    expected_arms = ("KEEP", "EDIT", "GD128_FULL", "GD128_EIGHTH")
    assert tuple(paired["arms"]) == expected_arms
    raw = last["prefix"]["raw"]
    assert set(raw) == set(expected_arms)
    expected_shapes = {"scores": (306, 6), "logits": (306, 4), "belief": (306,),
                       "actions": (306,), "values": (306,), "occupancy": (306,), "raw_gap": (306,)}
    final_raw = {}
    for arm in expected_arms:
        assert set(raw[arm]) == set(expected_shapes)
        final_raw[arm] = {}
        for name, shape in expected_shapes.items():
            descriptor = raw[arm][name]["$array"]
            assert tuple(descriptor["shape"]) == shape
            assert descriptor["dtype"] == ("<i8" if name == "actions" else "<f8")
            assert descriptor["sha256"] == paired["raw_array_pins"][arm][name]
            final_raw[arm][name] = dict(descriptor, bytes=len(blobs[descriptor["sha256"]]))
        values = blobs[raw[arm]["values"]["$array"]["sha256"]]
        assert struct.unpack("<d", values[:8])[0] == paired["reports"][arm]["utility"]
    for name, shape in (("features", (306, 85)), ("hidden", (306, 49))):
        descriptor = last["construction"][name]["$array"]
        assert descriptor["dtype"] == "<f8" and tuple(descriptor["shape"]) == shape
    assert last["construction"]["hidden"]["$array"]["sha256"] == paired["hidden_f64_sha256"]
    ledger = [json.loads(line) for line in data["retained/LEDGER.jsonl"].splitlines()]
    assert [x["event"] for x in ledger] == ["GROUPS_INITIALIZED", "MODEL_CONTEXT_STARTED",
                                          "MODEL_CONTEXT_COMPLETED", "WORLD_APPEND_STARTED", "WORLD_GROUPED"]
    assert ledger[1]["head_sha256"] == paired["head_sha256"]
    assert ledger[-1]["member"] == item
    assert "numpy" not in sys.modules
    return {"schema": "hepta-four-arm-seen-independent-readback-v1", "status": "PASS",
            "input_files": read_pins, "archive_data_members_verified": len(members),
            "archive_manifest": pin(manifest_raw), "all_standalone_bytes_equal": True,
            "complete_member_crc_sha_size_verified": True, "exact_outer_success_verified": True,
            "frame": pin(frame), "current_world": pin(world), "journal_frames_verified": frame_count,
            "checkpoints_verified": len(checkpoints), "distinct_blobs_verified": len(blobs),
            "distinct_array_descriptors_verified": len(arrays), "final_raw_array_descriptors": final_raw,
            "final_result_equals_capacity": True, "manifest_complete_original": False,
            "groups_finish_called": False, "complete_worlds": 1, "states": 306,
            "fresh_entropy_calls": 0, "numpy_imports": 0, "new_model_calls": 0,
            "new_head_calls": 0, "new_DPs": 0, "new_solver_calls": 0,
            "cost": {"self_cpu_cumulative_seconds": resource.getrusage(resource.RUSAGE_SELF).ru_utime
                     + resource.getrusage(resource.RUSAGE_SELF).ru_stime,
                     "post_import_wall_seconds": time.monotonic() - begin},
            "scope": "Original bytes only. One seen-world readback does not establish fresh authorization or all64 CPU/capacity."}


if __name__ == "__main__":
    output = readback(sys.argv[1])
    output["readback_source"] = pin(Path(__file__).read_bytes())
    path = Path(sys.argv[1]) / "INDEPENDENT_READBACK.json"
    with path.open("xb") as handle:
        handle.write((json.dumps(output, sort_keys=True, separators=(",", ":")) + "\n").encode())
    print(json.dumps({"result": pin(path.read_bytes()), "status": output["status"],
                      "arrays": output["distinct_array_descriptors_verified"], "cost": output["cost"]}))
