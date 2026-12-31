"""Exact saved-artifact reader; no model, optimization, or candidate selection."""
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import re
import zipfile

import numpy as np

R2_PIN = dict(bytes=1369222, sha256="7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9")
CANDIDATE_PIN = dict(bytes=320, sha256="13e9ebaa410d06a0bc81bf9d9558cafdc5f7780218312eef895832d1c2bafe30")
FIELDS_PIN = dict(bytes=5691, sha256="4c0ebc1168033f79994a5dafa733b144a79ce05af2444027c3cdfbc3073f0c06")
PRIOR_PIN = dict(bytes=320, sha256="70756244ceb55965415eee4bc9a27584b0f4c256f68e25edd34669f9c6c06645")
SPLITS = {
    "calibration": dict(seed_base=13010000, pairs=64, scenarios=3, rows=384,
        member="results/CALIBRATION_EPISODES.jsonl.gz", bytes=183522,
        sha256="ace9203f064abdf20521bfd06da642047a157dbaf1ef445aedfa33cd994c5dfb"),
    "heldout": dict(seed_base=14010000, pairs=128, scenarios=6, rows=1536,
        member="results/HELDOUT_EPISODES.jsonl.gz", bytes=955493,
        sha256="7ffee9fb8b6c34433463f349540976c58af7e8ed6c09539ea59fcdfd41ea0cf4"),
}
SCENARIOS = (
    ("static_iid", "static", 64),
    ("markov_iid", "markov", 64),
    ("forced_iid", "forced", 64),
    ("static_long_shift", "static", 128),
    ("markov_high_hazard", "markov", 64),
    ("double_switch", "forced", 96),
)
ARCHIVE_MEMBERS = (
    "CLOUD_WRAPPER_RECEIPT.json", "logs/PACKAGE_SETUP.log",
    "logs/SCIENCE_STDERR.log", "logs/SCIENCE_STDOUT.log",
    "results/CALIBRATION_EPISODES.jsonl.gz", "results/COLD_INPUTS.npy",
    "results/COLD_RESULT.json", "results/COLD_STDERR.log", "results/COLD_STDOUT.log",
    "results/EXECUTION.jsonl", "results/FIELDS.npz", "results/HELDOUT_EPISODES.jsonl.gz",
    "results/RESULTS.json", "results/SELECTION.json", "results/TRAINING.json",
    "results/TRAIN_EPISODES.jsonl.gz",
)
BINDING = {
    "protocol_commit": "cd00163976b05174ff207b935dad3917942df479",
    "feature_contract": "boundary-ready-fast-slow-odd-degree-one-and-three-v1",
    "vocabulary_order": [-1, 1],
    "reset": "both published initial states per episode",
    "target": "centered binary latent-terminal label score",
    "feature_source_sha256": "5271d78e737546038f73feb27693d1cd2df09102d45fa79e86ee27894ab2a599",
    "cells": {
        "fast": {"model_id": "b2e5bdf69d22b41e42096befbd30e651df3a7a994190ab19d62104f39ba90c25",
                 "core_id": "63d66a84c3724647b62e382c83ce8bc7ed467259c2f16c5d328505e33bf151f1",
                 "runtime": "2ac2d077c6faab3a94c1a9724e9db7ed2f0501d6200e196984524bbb378b5ed0"},
        "slow": {"model_id": "6129d400e269cbb75e6289c7be4d20db1777003d4fe2cf886b71164d842d49f6",
                 "core_id": "27ea00cc4cde9967e4d70606f488df66cc25a24dbfe1b415b754bd99640d1003",
                 "runtime": "2ac2d077c6faab3a94c1a9724e9db7ed2f0501d6200e196984524bbb378b5ed0"},
    },
}

def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def require(condition, message):
    if not condition:
        raise ValueError(message)

def pinned_bytes(path, expected):
    with Path(path).open("rb") as handle:
        raw = handle.read(expected["bytes"] + 1)
    require(pin(raw) == expected, "Exact input bytes differ: " + str(path))
    return raw

def unique_zip(raw):
    result = zipfile.ZipFile(io.BytesIO(raw))
    names = result.namelist()
    require(len(names) == len(set(names)), "Duplicate archive members")
    return result

def field(raw, expected):
    require(pin(raw) == expected, "Exact field NPY differs")
    value = np.load(io.BytesIO(raw), allow_pickle=False)
    require(isinstance(value, np.ndarray), "A standalone NPY field is required")
    require(value.shape == (2, 24) and value.dtype == np.dtype("<f4")
            and value.flags.c_contiguous, "Original centered F32 field shape/order required")
    require(bool(np.isfinite(value).all()) and bool(np.array_equal(value[0], -value[1])),
            "Finite exactly centered original field required")
    value.setflags(write=False)
    return value

def bind_inputs(r2_path, candidate_path):
    archive_raw = pinned_bytes(r2_path, R2_PIN)
    candidate_raw = pinned_bytes(candidate_path, CANDIDATE_PIN)
    with unique_zip(archive_raw) as archive:
        require(tuple(archive.namelist()) == ARCHIVE_MEMBERS, "Exact R2 member list changed")
        fields_raw = archive.read("results/FIELDS.npz")
        require(pin(fields_raw) == FIELDS_PIN, "Original field archive changed")
        with unique_zip(fields_raw) as fields:
            prior_raw = fields.read("ewma_prior.npy")
        with np.load(io.BytesIO(fields_raw), allow_pickle=False) as fields:
            metadata_array = fields["metadata"]
            require(metadata_array.dtype == np.dtype("u1") and metadata_array.ndim == 1,
                    "Original metadata representation required")
            metadata = json.loads(metadata_array.tobytes())
        require(metadata == dict(schema="hepta.hcsn.task-edit-f32-readout.v1",
                                 feature_contract=BINDING["feature_contract"], binding=BINDING),
                "Original feature/field binding changed")
        members = {}
        for name, spec in SPLITS.items():
            raw = archive.read(spec["member"])
            require(pin(raw) == {key:spec[key] for key in ("bytes", "sha256")},
                    "Frozen episode member changed")
            members[name] = raw
    fields = {"prior":field(prior_raw, PRIOR_PIN), "candidate":field(candidate_raw, CANDIDATE_PIN)}
    identity = dict(r2_archive=pin(archive_raw), candidate_npy=pin(candidate_raw),
        prior_npy=pin(prior_raw), fields_npz=pin(fields_raw), original_binding=metadata,
        candidate_source_commit="687d94368dc7e49eee058c616ee7b5d22574699c",
        candidate_result_commit="576f0fc6709891914a7a4b2e26c306393c1fe70d",
        episode_members={name:pin(raw) for name,raw in members.items()})
    return fields, members, identity

def exact_int(value):
    return isinstance(value, int) and not isinstance(value, bool)

def validate_pair(pair):
    require(len(pair) == 2, "Exactly two original mirror rows required")
    first, second = pair
    for key in ("split", "scenario", "kind", "scenario_index", "pair", "seed",
                "distractor_f64le_sha256"):
        require(first[key] == second[key], "Mirror source identity differs: " + key)
    require(first["mirror"] == 1 and second["mirror"] == -1, "Original mirror order required")
    require(second["row_id"] == first["row_id"] + 1 and second["label"] == -first["label"],
            "Mirror row and truth identity differ")
    for key in ("observations", "latent_evaluation_path"):
        require(second[key] == first[key].translate(str.maketrans("+-", "-+")),
                "Original mirror sequence differs")
    require(first["observation_input_f64le_sha256"] != second["observation_input_f64le_sha256"],
            "Distinct original observed input identities required")
    h1, h2 = first["features"]["ewma"], second["features"]["ewma"]
    require(all(x == -y for x,y in zip(h1,h2)), "Original EWMA feature mirror relation differs")

def decode_split(name, compressed):
    spec = SPLITS[name]
    require(pin(compressed) == {k:spec[k] for k in ("bytes", "sha256")}, "Member pin changed")
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as handle:
        raw = handle.read(32*1024*1024 + 1)
    require(len(raw) <= 32*1024*1024, "Episode decompression limit")
    lines = raw.splitlines()
    require(len(lines) == spec["rows"], "Complete original split required")
    rows, values = [], []
    for position,line in enumerate(lines):
        row = json.loads(line)
        scenario_index = position // (2*spec["pairs"])
        pair_index = (position // 2) % spec["pairs"]
        mirror = 1 if position % 2 == 0 else -1
        seed = spec["seed_base"] + 100000*scenario_index + pair_index
        scenario,kind,length = SCENARIOS[scenario_index]
        require(all(exact_int(row.get(k)) for k in ("scenario_index","pair","seed","mirror","row_id","label")),
                "Original integer identity fields required")
        expected = dict(split=name, scenario=scenario, kind=kind, scenario_index=scenario_index,
                        pair=pair_index, seed=seed, mirror=mirror,
                        row_id=2*seed+int(mirror==-1))
        require(all(row.get(k)==v for k,v in expected.items()), "Original episode identity/order changed")
        require(row["label"] in (-1,1), "Binary terminal truth required")
        for key in ("observations","latent_evaluation_path"):
            sequence = row.get(key)
            require(isinstance(sequence,str) and len(sequence)==length and set(sequence)<=set("+-"),
                    "Complete original public task sequence required")
        require(row["label"] == (1 if row["latent_evaluation_path"][-1]=="+" else -1),
                "Original terminal truth differs")
        for key in ("observation_input_f64le_sha256","distractor_f64le_sha256"):
            require(isinstance(row.get(key),str) and re.fullmatch("[0-9a-f]{64}",row[key]) is not None,
                    "Original source input identity required")
        h = row["features"]["ewma"]
        require(isinstance(h,list) and len(h)==24 and
                all(type(v) in (int,float) and math.isfinite(v) and abs(v)<=1+1e-11 for v in h),
                "Bounded finite original 24-feature row required")
        rows.append(row)
        values.append(h)
        if mirror == -1:
            validate_pair(rows[-2:])
    require(len({r["row_id"] for r in rows})==len(rows), "Duplicate row identity")
    matrix = np.asarray(values, dtype="<f8")
    require(matrix.shape==(spec["rows"],24) and bool(np.isfinite(matrix).all()), "Feature matrix contract")
    matrix.setflags(write=False)
    return rows, matrix, dict(compressed=pin(compressed), uncompressed=pin(raw),
        rows=len(rows), mirror_pairs=len(rows)//2, scenarios=spec["scenarios"],
        row_ids=[r["row_id"] for r in rows])
