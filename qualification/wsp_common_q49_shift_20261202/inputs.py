"""Pinned parent input preparation; no solver or model evaluation on import."""
from fractions import Fraction as F
from io import BytesIO
from pathlib import Path
import copy
import gzip
import hashlib
import json
import math
import os
import zipfile
import numpy as np

def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, value):
    raw = (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def checked(path, expected):
    raw = Path(path).read_bytes()
    assert sha(raw) == expected, str(path)
    return raw


def outward(value, upper):
    x = float(value)
    assert math.isfinite(x)
    if (F(x) < value) if upper else (F(x) > value):
        x = math.nextafter(x, math.inf if upper else -math.inf)
    assert (F(x) >= value) if upper else (F(x) <= value)
    return x


def acts(mask):
    return [a for a in range(6) if int(mask) & (1 << a)]


def words(model):
    n = model["network"]
    return np.r_[np.asarray(n["w1"]).ravel(), n["b1"],
                 np.asarray(n["w2"]).ravel(), n["b2"]].astype("<f8")


def head_rows(model):
    n = model["network"]
    return np.c_[np.asarray(n["w2"], dtype=np.float64),
                 np.asarray(n["b2"], dtype=np.float64)]



def prepare_inputs(root, out, protocol, budget):
    parent = root.parent
    p = protocol["inputs"]
    structural = parent / "safe_union_diagnostic_v2" / "result"
    manifest = json.loads(checked(structural / "MANIFEST.json", p["structural_manifest_sha256"]))
    checked(structural / "RESULT.json", p["structural_result_sha256"])
    provenance = json.loads(checked(parent / "INPUT_PROVENANCE.private.json", p["original_provenance_sha256"]))
    archive_path = Path(provenance["archive_path"])
    assert archive_path.stat().st_size == p["old_archive_bytes"]
    with archive_path.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == p["old_archive_sha256"]
    packet_path = parent / "confidence_gauge_evidence_v1/bundle_v1/Hepta_Confidence_Gauge_Four_Arm_Actual_Words_20261201.zip"
    with packet_path.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == p["gauge_packet_sha256"]
    fixed_raw = checked(parent / "result/ALL_CORRECT_TERMINAL/PROPOSED_B49.MODEL.json.gz", p["fixed_B_gzip_sha256"])
    fixed = json.loads(gzip.decompress(fixed_raw))
    hidden, old_scores, new_terminal, legal, safe, effective, contexts, source_rows = [], [], [], [], [], [], [], []
    offset = 0
    with zipfile.ZipFile(archive_path) as archive, zipfile.ZipFile(packet_path) as packet:
        packed = archive.read("repair/candidates/KEEP.MODEL.json.gz")
        assert sha(packed) == p["KEEP_gzip_sha256"]
        original_raw = gzip.decompress(packed)
        assert sha(original_raw) == p["KEEP_raw_sha256"]
        original = json.loads(original_raw)
        restored = copy.deepcopy(fixed)
        restored["network"]["w2"][3] = original["network"]["w2"][3]
        restored["network"]["b2"][3] = original["network"]["b2"][3]
        assert restored == original
        original_words = words(original)
        fixed_words = words(fixed)
        b_indices = np.r_[np.arange(4272, 4320), 4323]
        keep_indices = np.setdiff1d(np.arange(4324), b_indices)
        assert original_words[keep_indices].tobytes() == fixed_words[keep_indices].tobytes()
        observations = [json.loads(line) for line in archive.read("repair/confirmation/OBSERVATIONS.jsonl").decode().splitlines()]
        assert len(observations) == 128
        for ordinal, observation in enumerate(observations):
            budget()
            prefix = f"repair/confirmation/world_{ordinal:03}/"
            graph_raw = gzip.decompress(archive.read(prefix + "graph.private.json.gz"))
            assert sha(graph_raw) == observation["graph_sha256"]
            graph = json.loads(graph_raw)
            array_raw = archive.read(prefix + "arrays.private.npz")
            with np.load(BytesIO(array_raw), allow_pickle=False) as arrays:
                h = arrays["hidden"].copy()
                scores = arrays["KEEP_scores"].copy()
                old_actions = arrays["KEEP_actions"].copy()
            composition_raw = packet.read(f"experiment/result/worlds/world_{ordinal:03}/COMPOSITION.private.npz")
            with np.load(BytesIO(composition_raw), allow_pickle=False) as arrays:
                assert arrays["KEEP_scores"].tobytes() == scores.tobytes()
                terminals = arrays["B_ONLY_scores"][:, 4:].copy()
            mask_name = f"worlds/world_{ordinal:03}.MASKS.private.npz"
            mask_raw = checked(structural / mask_name, manifest[mask_name]["sha256"])
            with np.load(BytesIO(mask_raw), allow_pickle=False) as arrays:
                s = arrays["safe"].copy()
                e = arrays["effective"].copy()
            n = len(graph["states"])
            masks = np.asarray([sum(1 << a for a, yes in enumerate(row) if yes) for row in graph["masks"]], dtype=np.uint8)
            assert np.all((masks & 49) == 49), "All fixed STOP/terminal actions must be legal"
            fixed_choice = np.asarray([max((0, 4, 5), key=lambda a: (0. if a == 0 else row[a - 4], -a)) for row in terminals])
            expect_effective = (masks & 14) | np.left_shift(np.uint8(1), fixed_choice.astype(np.uint8))
            assert np.array_equal(e, expect_effective)
            assert np.all(s & np.left_shift(np.uint8(1), old_actions.astype(np.uint8)))
            assert np.all(s & e) and np.all((s & masks) == s)
            assert h.shape == (n, 49) and h.dtype == np.dtype("float64")
            assert scores.shape == (n, 6) and terminals.shape == (n, 2)
            assert np.isfinite(h).all() and (np.abs(h) <= 1).all() and np.all(h[:, -1] == 1)
            assert np.isfinite(scores).all() and np.isfinite(terminals).all()
            hidden.append(h); old_scores.append(scores); new_terminal.append(terminals)
            legal.append(masks); safe.append(s); effective.append(e)
            contexts.append({"ordinal": ordinal, "domain": observation["domain"], "start": offset,
                             "end": offset + n, "initial": graph["initial"]})
            source_rows.append({"ordinal": ordinal, "graph_sha256": sha(graph_raw),
                                "arrays_sha256": sha(array_raw), "mask_sha256": sha(mask_raw),
                                "composition_sha256": sha(composition_raw), "states": n})
            offset += n
    assert offset == 59256
    rows0, rowsB = head_rows(original), head_rows(fixed)
    total2 = sum((F(float(q))**2 for q in rows0[:3].flat), F(0)) / 4
    bdelta2 = sum(((F(float(x)) - F(float(y)))**2 for x, y in zip(rowsB[3], rows0[3])), F(0))
    remaining2 = total2 - bdelta2
    assert remaining2 > 0
    radius = math.sqrt(float(remaining2))
    while F(radius)**2 < remaining2:
        radius = math.nextafter(radius, math.inf)
    q0 = rows0[:3].ravel()
    lower = np.asarray([outward(F(float(q)) - F(radius), False) for q in q0])
    upper = np.asarray([outward(F(float(q)) + F(radius), True) for q in q0])
    cap = max(max(F(float(q)) - F(float(lo)), F(float(hi)) - F(float(q)))
              for q, lo, hi in zip(q0, lower, upper))
    write(out / "INPUT_LINEAGE.private.json", {"pins": p, "worlds": source_rows,
          "original_provenance": provenance, "total_radius2_exact": str(total2),
          "fixed_B_delta2_exact": str(bdelta2), "remaining_Q_radius2_exact": str(remaining2),
          "remaining_radius_outward_hex": radius.hex(), "box_max_displacement_exact": str(cap),
          "no_grouping_assumption": True, "new_worlds": 0, "fresh512_accessed": False})
    return {"original": original, "fixed": fixed, "original_raw": original_raw,
            "fixed_raw": gzip.decompress(fixed_raw), "archive_path": archive_path,
            "packet_path": packet_path, "structural": structural, "manifest": manifest,
            "provenance": provenance, "H": np.concatenate(hidden),
            "old_scores": np.concatenate(old_scores), "new_terminal": np.concatenate(new_terminal),
            "legal": np.concatenate(legal), "safe": np.concatenate(safe),
            "effective": np.concatenate(effective), "contexts": contexts,
            "q0": q0, "lower": lower, "upper": upper, "box_cap": cap,
            "total2": total2, "bdelta2": bdelta2, "remaining2": remaining2}

