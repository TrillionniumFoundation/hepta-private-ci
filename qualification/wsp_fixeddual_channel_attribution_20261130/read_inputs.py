"""Authenticate saved finite words; no matrix reconstruction or NumPy import."""
import ast
import hashlib
import io
import json
import math
from pathlib import Path
import struct
import zipfile

CAP = 2 << 20


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def checked(path, expected):
    path = Path(path)
    if path.is_symlink():
        raise ValueError("regular original file")
    with path.open("rb") as stream:
        raw = stream.read(CAP + 1)
    if len(raw) > CAP or pin(raw) != expected:
        raise ValueError("complete original file identity")
    return raw


def npy(raw, expected):
    if raw[:8] != b"\x93NUMPY\x01\x00" or len(raw) < 10:
        raise ValueError("original NPY v1")
    length = int.from_bytes(raw[8:10], "little")
    if length > 1024 or len(raw) < 10+length:
        raise ValueError("bounded complete original header")
    header = ast.literal_eval(raw[10:10+length].decode("latin1"))
    shape = tuple(expected["shape"])
    payload = raw[10+length:]
    if (header != {"descr": "<f8", "fortran_order": False, "shape": shape}
            or len(payload) != 8*math.prod(shape)
            or hashlib.sha256(payload).hexdigest() != expected["sha256"]):
        raise ValueError("exact original array extent and words")
    return payload


def arrays(raw, specs):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if (len(entries) != len(specs) or
                set(x.filename for x in entries) != {key+".npy" for key in specs} or
                sum(x.file_size for x in entries) > CAP or
                any(x.file_size > CAP or x.flag_bits & 1 for x in entries)):
            raise ValueError("complete bounded original array container")
        return {key: npy(archive.read(key+".npy"), spec) for key, spec in specs.items()}


def read(paths, p):
    if set(paths) != set(p["input_files"]):
        raise ValueError("exact six original input files")
    blobs = {name: checked(paths[name], spec) for name, spec in p["input_files"].items()}
    system = json.loads(blobs["identities"])
    necessary = json.loads(blobs["necessary_summary"])["parents"]["53"]
    old = json.loads(blobs["original_result"])
    filtration = json.loads(blobs["filtration"])
    binding = necessary["binding"]
    expected = p["binding"]
    if any(binding[k] != v for k, v in expected.items()):
        raise ValueError("old necessary certificate input binding")
    if (system["fit"] != 53 or system["rows"] != 657 or system["dimensions"] != 147 or
            system["matrix_sha256"] != expected["matrix_sha256"] or
            system["inner_rhs_sha256"] != p["matrix_arrays"]["inner"]["sha256"] or
            system["method_sha256"] != p["original_cell_protocol_sha256"] or
            system["outer_rhs_sha256"] != expected["outer_rhs_sha256"] or
            len(system["identities"]) != 657 or
            hashlib.sha256(canonical(system["identities"])).hexdigest() != expected["row_identity_sha256"]):
        raise ValueError("original complete semantic row identities")
    if (necessary["status"] != "JOINT_ALL_GRAPH_UPPER_EXCLUDED" or
            necessary["retained_constraint_count"] != 48 or
            necessary["discarded_constraint_indices"] != [] or
            necessary["classification"]["necessary_nodes"] != 45 or
            necessary["classification"]["optimal_tie_nodes"] != 0 or
            necessary["classification"]["unique_but_avoidable_nodes"] != 0 or
            necessary["filtered"] != necessary["original"] or
            necessary["original_complete_multiplier_sha256"] != expected["multiplier_sha256"] or
            necessary["retained_multiplier_sha256"] != expected["multiplier_sha256"]):
        raise ValueError("same original complete positive necessary support")
    if (old["status"] != "EXACT_OUTER_CELL_EXCLUDED" or old["candidate_created"] is not False or
            old["certificate"]["lower_bound"] != necessary["original"]["lower_bound"] or
            old["certificate"]["original_ball_objective_bound"] != necessary["original"]["original_ball_objective_bound"]):
        raise ValueError("original full certificate")
    if any(filtration[k] is not True for k in ("owned_source_closure_authenticated",
            "original_owned_source_and_necessity_receipts_authenticated",
            "numerical_capsule_authenticated", "original_first_unscaled_dual_reverified")):
        raise ValueError("old authenticated final chain")
    prior = filtration["original_fixed_ray"]
    ray = prior["ray"]
    word_pins = ray["input_word_sha256"]
    if (prior["retained_rows"] != p["positive_rows"] or
            prior["reused_necessity_result"] != necessary["original_result"] or
            ray["fixed_lower_bound"] != necessary["original"]["lower_bound"] or
            any(word_pins[k] != expected[j] for k, j in (
                ("matrix_sha256", "matrix_sha256"), ("rhs_sha256", "outer_rhs_sha256"),
                ("multiplier_sha256", "multiplier_sha256"))) or
            word_pins["parent_q_sha256"] != p["matrix_arrays"]["parent_q"]["sha256"]):
        raise ValueError("same previously authenticated exact dual ray")
    saved = arrays(blobs["matrix"], p["matrix_arrays"])
    vectors = arrays(blobs["multipliers"], p["vector_arrays"])
    matrix_words = struct.unpack("<96579d", saved["matrix"])
    matrix = [list(matrix_words[i*147:(i+1)*147]) for i in range(657)]
    rhs = list(struct.unpack("<657d", saved["outer"]))
    lam = list(struct.unpack("<657d", vectors["multipliers"]))
    if [i for i, value in enumerate(lam) if value != 0.0] != p["positive_rows"]:
        raise ValueError("original positive support words")
    return matrix, rhs, lam, system["identities"], ray, necessary
