"""Authenticated old-cohort inputs for the separately compiled 4373-word reader."""
from fractions import Fraction as F
from pathlib import Path
import copy
import gzip
import hashlib
import json
import math
import os
import struct
import zipfile
import numpy as np

PROFILE = "hepta.joint-renewal.confidence-gauge.normalized-policy-delta-guard.v1"
ARITHMETIC = "hepta.confidence-gauge.f64-nearest-even.v1"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_bytes(path, raw):
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def write_json(path, value):
    write_bytes(path, (json.dumps(value, indent=2, allow_nan=False) + "\n").encode())


def pin(path, digest):
    raw = Path(path).read_bytes()
    assert sha(raw) == digest, str(path)
    return raw


def network(model):
    n = model["network"]
    words = np.r_[np.asarray(n["w1"]).ravel(), n["b1"], np.asarray(n["w2"]).ravel(), n["b2"]].astype("<f8")
    assert words.shape == (4324,) and np.isfinite(words).all()
    return words


def public_literal(graph_text):
    """Return the actual archived top-level public JSON substring, not a re-encoding."""
    decoder = json.JSONDecoder()
    pos = 0
    def whitespace(i):
        while i < len(graph_text) and graph_text[i].isspace():
            i += 1
        return i
    pos = whitespace(pos)
    assert graph_text[pos] == "{"
    pos += 1
    found, names = [], set()
    while True:
        pos = whitespace(pos)
        if graph_text[pos] == "}":
            break
        key, pos = decoder.raw_decode(graph_text, pos)
        assert isinstance(key, str) and key not in names
        names.add(key)
        pos = whitespace(pos)
        assert graph_text[pos] == ":"
        pos = whitespace(pos + 1)
        start = pos
        _, pos = decoder.raw_decode(graph_text, pos)
        if key == "public":
            found.append(graph_text[start:pos])
        pos = whitespace(pos)
        if graph_text[pos] == "}":
            break
        assert graph_text[pos] == ","
        pos += 1
    assert len(found) == 1
    return found[0]


def container(tensor, values, metadata):
    assert all(isinstance(v, str) for v in metadata.values())
    header = {"__metadata__": metadata,
              tensor: {"data_offsets": [0, values.nbytes], "dtype": "F64", "shape": [len(values)]}}
    raw = json.dumps(header, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()
    raw += b" " * ((-len(raw)) % 8)
    return struct.pack("<Q", len(raw)) + raw + values.astype("<f8", copy=False).tobytes()


def prepare(root, out, protocol):
    parent, p = root.parent, protocol["inputs"]
    inputs = root / "inputs"
    inputs.mkdir(exist_ok=False)
    runtime = json.loads(pin(root / "bin/BINARY_RUNTIME_RECEIPT.json", protocol["runtime_receipt_sha256"]))
    assert runtime["binary_sha256"] == protocol["binary_sha256"]
    assert runtime["implementation_sha256"] == protocol["implementation_sha256"]
    binary = Path(runtime["binary"])
    with binary.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == protocol["binary_sha256"]
    for item in runtime["libraries"]:
        pin(item["path"], item["sha256"])
    provenance = json.loads(pin(parent / "INPUT_PROVENANCE.private.json", p["provenance_sha256"]))
    archive_path = Path(provenance["archive_path"])
    assert archive_path.stat().st_size == p["archive_bytes"]
    with archive_path.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == p["archive_sha256"]
    packet_path = parent / "confidence_gauge_evidence_v1/bundle_v1/Hepta_Confidence_Gauge_Four_Arm_Actual_Words_20261201.zip"
    with packet_path.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == p["gauge_packet_sha256"]
    B_manifest = json.loads(pin(parent / "result/MANIFEST.json", p["B_manifest_sha256"]))
    candidate_packed = pin(parent / "result/ALL_CORRECT_TERMINAL/PROPOSED_B49.MODEL.json.gz", p["B_gzip_sha256"])
    candidate_text = gzip.decompress(candidate_packed).decode()
    candidate = json.loads(candidate_text)
    worlds, lineage = [], []
    with zipfile.ZipFile(archive_path) as archive:
        original_packed = archive.read("repair/candidates/KEEP.MODEL.json.gz")
        assert sha(original_packed) == p["KEEP_gzip_sha256"]
        original_text = gzip.decompress(original_packed).decode()
        assert sha(original_text.encode()) == p["KEEP_raw_sha256"]
        original = json.loads(original_text)
        restored = copy.deepcopy(candidate)
        restored["network"]["w2"][3] = original["network"]["w2"][3]
        restored["network"]["b2"][3] = original["network"]["b2"][3]
        assert restored == original
        base = network(original)
        source_candidate = network(candidate)
        B_indices = np.r_[np.arange(4272, 4320), 4323]
        nonB = np.setdiff1d(np.arange(4324), B_indices)
        assert base[nonB].tobytes() == source_candidate[nonB].tobytes()
        tail0, tail1 = base[B_indices], source_candidate[B_indices]
        delta2 = sum(((F(float(x))-F(float(y)))**2 for x, y in zip(tail1, tail0)), F(0))
        assert delta2 <= F(protocol["maximum_update_l2_norm"])**2
        neutral_values = np.r_[base, tail0].astype("<f8")
        candidate_values = np.r_[base, tail1].astype("<f8")
        base_meta = {"schema": "hepta.fit53.lossless-network-overlay.v1",
                     "original_checkpoint_json": original_text,
                     "original_checkpoint_sha256": sha(original_text.encode())}
        base_raw = container("network.f64", base, base_meta)
        metadata = {"base_overlay_sha256": sha(base_raw), "control_arithmetic_profile": ARITHMETIC,
                    "layout_version": "immutable-base4324-appended-belief49.v1",
                    "original_checkpoint_json": original_text,
                    "original_checkpoint_sha256": sha(original_text.encode()),
                    "schema": "hepta.fit53.confidence-gauge-overlay.v1"}
        neutral_raw = container("network.gauge.f64", neutral_values, metadata)
        candidate_raw = container("network.gauge.f64", candidate_values, metadata)
        write_bytes(inputs / "base4324.safetensors", base_raw)
        write_bytes(inputs / "neutral4373.safetensors", neutral_raw)
        write_bytes(inputs / "original_checkpoint.json", original_text.encode())
        write_bytes(inputs / "B_candidate_checkpoint.json", candidate_text.encode())
        observations = [json.loads(line) for line in archive.read("repair/confirmation/OBSERVATIONS.jsonl").decode().splitlines()]
        assert len(observations) == 128
        for ordinal, observation in enumerate(observations):
            graph_raw = gzip.decompress(archive.read(f"repair/confirmation/world_{ordinal:03}/graph.private.json.gz"))
            assert sha(graph_raw) == observation["graph_sha256"]
            text = public_literal(graph_raw.decode())
            graph = json.loads(graph_raw)
            assert json.loads(text) == graph["public"]
            assert len(text.encode()) <= 16 * 1024
            path = inputs / f"world_{ordinal:03}.public.json"
            write_bytes(path, text.encode())
            worlds.append({"public_json": text, "expected_public_sha256": sha(text.encode())})
            lineage.append({"ordinal": ordinal, "domain": observation["domain"],
                            "states": len(graph["states"]), "graph_sha256": sha(graph_raw),
                            "public_sha256": sha(text.encode()), "archived_schedule_sha256": observation["schedule_sha256"]})
    assert sum(row["states"] for row in lineage) == 59256
    state_dir = out / "runtime_state"
    config = {"state_dir": str(state_dir),
              "controller_workspace_roots": [str(inputs)],
              "hosts": {"research_disabled": {"ssh_target": "unused", "remote_state_dir": "/tmp/hepta-gauge-unused",
                         "platform": "linux", "allow_execute": False, "allow_pty": False, "allow_write": False}}}
    write_json(inputs / "RUNTIME_CONFIG.json", config)
    params = {"operation": "plan", "profile": PROFILE,
              "expected_implementation_sha256": protocol["implementation_sha256"],
              "base_path": str(inputs / "base4324.safetensors"), "expected_base_sha256": sha(base_raw),
              "path": str(inputs / "neutral4373.safetensors"), "expected_sha256": sha(neutral_raw),
              "checkpoint_json": original_text, "expected_checkpoint_sha256": sha(original_text.encode()),
              "candidate_checkpoint_json": candidate_text, "expected_candidate_checkpoint_sha256": sha(candidate_text.encode()),
              "worlds": worlds, "maximum_update_l2_norm": protocol["maximum_update_l2_norm"],
              "declared_edit_cost": protocol["declared_edit_cost"], "minimum_net_gain": protocol["minimum_net_gain"]}
    for ordinal, world in enumerate(worlds):
        one = dict(params, worlds=[world])
        request = {"kind": "audit", "params": one}
        raw = (json.dumps(request, separators=(",", ":"), allow_nan=False) + "\n").encode()
        assert len(raw) <= 3 * 1024 * 1024
        write_bytes(inputs / f"world_{ordinal:03}.request.json", raw)
    write_json(inputs / "RAW_PLAN.request.json", {"kind": "raw_plan", "params": params})
    write_json(inputs / "ROUNDTRIP.request.json", {"kind": "guard", "params": dict(params, operation="roundtrip")})
    for name in ("RAW_PLAN.request.json", "ROUNDTRIP.request.json"):
        assert (inputs / name).stat().st_size <= 3 * 1024 * 1024
    manifest = {path.name: {"bytes": path.stat().st_size, "sha256": sha(path.read_bytes())}
                for path in sorted(inputs.iterdir()) if path.is_file()}
    write_json(out / "INPUT_MANIFEST.private.json", manifest)
    write_json(out / "INPUT_LINEAGE.private.json", {"worlds": lineage, "pins": p,
               "base_sha256": sha(base_raw), "neutral_sha256": sha(neutral_raw),
               "expected_candidate_container_sha256": sha(candidate_raw),
               "original_checkpoint_sha256": sha(original_text.encode()),
               "B_candidate_checkpoint_sha256": sha(candidate_text.encode()),
               "actual_changed_tail_words": int(np.count_nonzero(tail0.view("<u8") != tail1.view("<u8"))),
               "tail_displacement_squared_exact": str(delta2), "tail_radius_only": True,
               "native_neutral_file_creation_claimed": False, "new_worlds": 0, "fresh512_accessed": False})
    return {"inputs": inputs, "state_dir": state_dir, "binary": binary, "runtime": runtime,
            "params": params, "archive_path": archive_path, "packet_path": packet_path,
            "B_manifest": B_manifest, "lineage": lineage, "manifest": manifest,
            "neutral_raw": neutral_raw, "candidate_raw": candidate_raw, "base_raw": base_raw,
            "expected_changed_words": int(np.count_nonzero(tail0.view("<u8") != tail1.view("<u8")))}
