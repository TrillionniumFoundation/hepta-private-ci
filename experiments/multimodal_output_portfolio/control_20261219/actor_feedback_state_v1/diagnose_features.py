"""Retrospective public-feature diagnosis from pinned saved media; no model execution."""

from collections import Counter, defaultdict
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import struct
import time
import traceback
import zlib


ROOT = Path(__file__).resolve().parent
ASSETS = Path("/workspace/scratch/3179aefbacba/recovered_evidence/actor_budget_boundary_v1_assets")
CONTRACT = ROOT.parent / "actor_budget_boundary_v1/INPUT_CONTRACT.json"
CONTRACT_SHA = "34aa0d820be9c6f8ba677e422ab4e13e241c6f5e7cce3cb621ed00f82d28be97"
MODES = ("text", "image", "audio", "video")


def need(value, message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def riff_parts(raw):
    result, at = [], 0
    while at < len(raw):
        need(at + 8 <= len(raw), "complete RIFF field")
        length = struct.unpack_from("<I", raw, at + 4)[0]
        end = at + 8 + length
        need(end <= len(raw), "bounded RIFF chunk")
        result.append((raw[at:at + 4], raw[at + 8:end]))
        at = end + (length & 1)
    need(at == len(raw), "complete RIFF byte consumption")
    return result


def decoded_values(mode, raw):
    need(len(raw) <= 1 << 20, "bounded saved payload")
    if mode == 0:
        need(len(raw) <= 63, "complete saved text")
        raw.decode("utf-8", "strict")
        return tuple(raw)
    if mode == 1:
        need(raw[:8] == b"\x89PNG\r\n\x1a\n", "PNG format")
        parts, at = [], 8
        while at < len(raw):
            need(at + 12 <= len(raw), "PNG field")
            size = struct.unpack_from(">I", raw, at)[0]
            tag, body = raw[at + 4:at + 8], raw[at + 8:at + 8 + size]
            need(at + size + 12 <= len(raw)
                 and zlib.crc32(tag + body) == struct.unpack_from(">I", raw, at + size + 8)[0], "PNG CRC")
            parts.append((tag, body))
            at += size + 12
        need([tag for tag, _ in parts] == [b"IHDR", b"IDAT", b"IEND"]
             and parts[0][1] == struct.pack(">IIBBBBB", 32, 32, 8, 2, 0, 0, 0), "fixed RGB image")
        decoder = zlib.decompressobj()
        rows = decoder.decompress(parts[1][1], 3105)
        need(len(rows) == 3104 and decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
             and all(rows[97 * y] == 0 for y in range(32)), "bounded unfiltered PNG scanlines")
        return tuple(v for y in range(32) for v in rows[97 * y + 1:97 * y + 97])
    need(raw[:4] == b"RIFF" and struct.unpack_from("<I", raw, 4)[0] + 8 == len(raw), "RIFF outer")
    parts = riff_parts(raw[12:])
    if mode == 2:
        need(raw[8:12] == b"WAVE" and [tag for tag, _ in parts] == [b"fmt ", b"data"]
             and parts[0][1] == struct.pack("<HHIIHH", 1, 1, 16000, 32000, 2, 16)
             and len(parts[1][1]) == 32000, "fixed PCM audio")
        return struct.unpack("<16000h", parts[1][1])
    need(mode == 3 and raw[8:12] == b"AVI " and [tag for tag, _ in parts] == [b"LIST", b"LIST", b"idx1"]
         and parts[1][1][:4] == b"movi", "fixed AVI outer")
    frames = riff_parts(parts[1][1][4:])
    need(len(frames) == 4 and all(tag == b"00db" and len(body) == 3072 for tag, body in frames), "four RGB frames")
    return tuple(body[(31 - y) * 96 + x * 3 + channel] for _, body in frames
                 for y in range(32) for x in range(32) for channel in (2, 1, 0))


def feedback(mode, values):
    if not values:
        return [0.0] * 15 + [1.0]
    scale, shift = (32768.0, 0.0) if mode == 2 else (127.5, -1.0)
    result = []
    for k in range(15):
        part = values[len(values) * k // 15:len(values) * (k + 1) // 15]
        result.append(sum(value / scale + shift for value in part) / len(part) if part else 0.0)
    return result + [1.0]


def public_digest(key):
    hasher = hashlib.sha256()
    for piece in key:
        body = bytes([piece]) if type(piece) is int else piece
        hasher.update(len(body).to_bytes(8, "big"))
        hasher.update(body)
    return hasher.hexdigest()


def diagnose(report):
    need(sha(CONTRACT.read_bytes()) == CONTRACT_SHA, "fixed input contract")
    contract, reads = json.loads(CONTRACT.read_bytes()), {}
    def asset(name):
        raw, pin = (ASSETS / name).read_bytes(), contract["assets"][name]
        need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "pinned original input")
        reads[name] = {"bytes": len(raw), "sha256": sha(raw)}
        return raw
    for name in ("codec", "tree", "legacy_model"):
        asset("sources/" + name + ".py")
    checkpoint = asset("checkpoint/current.f32le")
    layout = json.loads(asset("checkpoint/current.layout.json"))
    layer = next(row for row in layout["layout"] if row["name"] == "flow1_w")
    need(layer["shape"] == [32, 44], "current flow shape")
    block = checkpoint[layer["offset"]:layer["offset"] + layer["bytes"]]
    weights = [struct.unpack_from("<f", block, (44 * row + column) * 4)[0]
               for row in range(32) for column in range(21, 37)]
    groups, augmented_c, augmented_feedback, public = (defaultdict(list) for _ in range(4))
    records, decoded = [], 0
    for context in range(8):
        tree = json.loads(asset(f"train/current/tree_{context:02d}.json"))
        bundle = asset(f"train/current/tree_{context:02d}.payloads.bin")
        c = bytes.fromhex(tree["encoder_memory"]["f32_hex"])
        need(c == bytes.fromhex(tree["policy_nodes"][0]["state_f32_hex"])
             and sha(c) == tree["encoder_memory"]["sha256"], "actual read-only encoder c")
        mask = struct.pack("<4f", *map(float, tree["requested_modalities"]))
        root_key = (c, mask)
        for node_index, node in enumerate(tree["policy_nodes"]):
            need(node["legal_actions"] == [0, 1, 2, 3, 4]
                 and node["encoder_memory_f32_sha256"] == sha(c), "fixed legal menu and memory")
            h = bytes.fromhex(node["state_f32_hex"])
            remaining = node["remaining_refines"]
            x = h + struct.pack("<2f", remaining / 2, (2 - remaining) / 2) + mask
            if node_index == 0:
                key, raw, f32, action, payload_id = root_key, b"", bytes(64), None, None
            else:
                branch = tree["first_branches"][node_index - 1]
                action = branch["first_action"]
                payload_id = tree["leaves"][branch["stop_leaf"]]["payload_ids"][action]
                payload = tree["payloads"][payload_id]
                offset = tree["payload_storage"]["offsets"][payload_id]
                raw = bundle[offset:offset + payload["bytes"]]
                need(sha(raw) == payload["sha256"] and payload["mode"] == MODES[action], "actual already-emitted payload")
                values = decoded_values(action, raw)
                features = feedback(action, values)
                need(struct.pack("<16d", *features).hex() == payload["feedback_f64_hex"], "feedback from output alone equals saved F64")
                f32 = struct.pack("<16f", *features)
                need(all(math.isfinite(v) for v in struct.unpack("<16f", f32)), "finite binary32 public features")
                key = root_key + (action, raw)
                decoded += 1
            need(public_digest(key) == node["public_history_sha256"], "public history from c/mask/action/output bytes only")
            index = len(records)
            records.append({"context": tree["video_id"], "node": node_index, "last_action": action,
                "payload_id": payload_id, "payload_sha256": sha(raw) if node_index else None,
                "public_history_sha256": node["public_history_sha256"], "actor_input_f32_hex": x.hex(),
                "c_f32_hex": c.hex(), "last_feedback_f32_hex": f32.hex()})
            groups[x].append(index)
            augmented_c[(x, c)].append(index)
            augmented_feedback[(x, f32)].append(index)
            public[key].append(index)
    same_public, distinct_public = [], []
    for indices in groups.values():
        if len(indices) > 1:
            rows = [records[i] for i in indices]
            need(len({r["context"] for r in rows}) == len({r["c_f32_hex"] for r in rows}) == 1,
                 "all actual-input aliases share context and c")
            target = same_public if len({r["public_history_sha256"] for r in rows}) == 1 else distinct_public
            target.append({"record_indices": indices, "context": rows[0]["context"],
                           "nodes": [r["node"] for r in rows], "last_action": rows[0]["last_action"],
                           "payload_bytes_distinct": len({r["payload_sha256"] for r in rows}) > 1,
                           "feedback_F32_distinct": len({r["last_feedback_f32_hex"] for r in rows}) > 1})
    need(all(r["payload_bytes_distinct"] and r["feedback_F32_distinct"] for r in distinct_public),
         "each distinct-public-history alias is separated by output feedback")
    report.update(complete=True, input_reads=reads, training_contexts=8, records=72,
        group_counts={"public_history_exact_bytes": len(public), "old_actor_F32_input": len(groups),
                      "old_input_plus_c": len(augmented_c), "old_input_plus_feedback_F32": len(augmented_feedback)},
        old_input_group_sizes=dict(Counter(map(len, groups.values()))),
        same_public_history_alias_groups=same_public, distinct_public_history_alias_groups=distinct_public,
        stored_media_decode_occurrences=decoded, model_forwards=0, candidate_searches=0, training_steps=0,
        target_quality_fields_used=False, private_chance_labels_used_as_features=False,
        lookup_ids_used_as_features=False, original_modules_executed=False,
        actual_Torch_residual_forward_or_F32_initialization_verified=False,
        feedback_feature_is_existing_codec_formula=True,
        flow1_feedback_weights={"count": len(weights), "nonzero": sum(v != 0 for v in weights),
            "maximum_absolute_value": max(map(abs, weights)),
            "maximum_absolute_first_15_channels": max(abs(v) for i, v in enumerate(weights) if i % 16 < 15)},
        scope="retrospective train-only distinction diagnosis, not new policy improvement or general Markov sufficiency")
    with (ROOT / "FEATURE_RECORDS.json").open("x") as stream:
        stream.write(json.dumps({"schema": "hepta.actor-public-feedback-feature-records.v1", "rows": records},
                                sort_keys=True, indent=2) + "\n")


def main():
    start = time.monotonic()
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 61))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    report = {"schema": "hepta.actor-public-feedback-feature-diagnosis.v1", "complete": False,
              "checkpoint_sha256": "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8",
              "diagnostic_source_sha256": sha(Path(__file__).read_bytes())}
    code = 1
    try:
        diagnose(report)
        code = 0
    except BaseException as error:
        report["error"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
    finally:
        report.update(exit_code=code, wall_seconds=time.monotonic() - start,
                      peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        with (ROOT / "DIAGNOSIS.json").open("x") as stream:
            stream.write(json.dumps(report, sort_keys=True, indent=2) + "\n")
        print(json.dumps({key: value for key, value in report.items()
                          if key not in ("input_reads", "same_public_history_alias_groups", "distinct_public_history_alias_groups")}, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
