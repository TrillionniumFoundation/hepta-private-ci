#!/usr/bin/env python3
"""Independent read-only numerical review of already completed physical receipts.
No worker is rerun; no optimizer or language model is loaded.
"""
import os
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"
import argparse
import base64
import hashlib
import json
import math
import platform
import time
import urllib.request
from pathlib import Path
import numpy as np

COMMIT = "94f42b0d6554b92ff62f146056430a0e2b75586c"
SOURCE_COMMIT = "ed5cd3e09d6ea5e4ff672bb84ff7cfc8358c7b29"
INPUT_SHA = "200f628fda3a9de5726c4510946817bac447176246220535aecff3d50868a97c"
WORKER_SHA = "4e58dc8af740e8989ed47d2db2d3b7d2e09595c1b73804df54e6ec42b9f1da15"
INPUT_SHAS = ["63c154cef3f28c4c5c09f4191e5c5b9c0a5d63d9c5689b0010ed3da3168ae54b",
              "49fdf8acb52fe837b27627aab9a9bd83cabe8803938ec728f140b6d1c1df0c9b"]
RUN_ID = "pft-physical-case03-20261220-4864-v1"
BASE = ("https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"
        + COMMIT + "/research/pft_boundary_solver_20261214/continuation_20261220/"
        "physical_target_gram/actual_two_hosts_v3/")

def sha(data):
    return hashlib.sha256(data).hexdigest()

def decode(packet):
    raw = base64.b64decode(packet["data_base64"], validate=True)
    assert sha(raw) == packet["sha256"], "encoded matrix digest"
    assert packet["dtype"] == "<f8", "binary64 packet required"
    out = np.frombuffer(raw, dtype="<f8").reshape(packet["shape"]).copy()
    assert np.isfinite(out).all()
    return out

def fsum_mm(a, b):
    return np.array([[math.fsum(float(x)*float(y) for x, y in zip(row, col))
                      for col in b.T] for row in a], dtype=np.float64)

def maximum(x):
    return float(np.max(np.abs(x))) if x.size else 0.0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    started = time.perf_counter()
    dest = Path(args.output)
    dest.mkdir(parents=True, exist_ok=False)
    identities = []
    cache = {}
    def fetch(rel, expected=None):
        with urllib.request.urlopen(BASE + rel, timeout=30) as response:
            data = response.read(2_000_001)
        assert len(data) <= 2_000_000
        if expected is not None:
            assert sha(data) == expected, "file digest: " + rel
        path = dest/"source_receipts"/rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
        identities.append({"path": rel, "bytes": len(data), "sha256": sha(data)})
        cache[rel] = data
        return json.loads(data)
    index = fetch("RECOVERED_FILE_IDENTITIES.json")
    files = index if isinstance(index, list) else index["files"]
    for identity in files:
        fetch(identity["path"], identity["sha256"])
    terminals = fetch("RECOVERED_EXECUTION_STATUS.json")["terminals"]
    assert len(terminals) == 6
    assert len({item["job_id"] for item in terminals}) == 6
    assert {(item["owner"], item["phase"]) for item in terminals} == {
        ("owner_"+str(owner), phase) for owner in range(2) for phase in (1, 2, 3)}
    for item in terminals:
        assert item["state"] == "succeeded" and item["exit_code"] == 0
        assert item["timed_out"] is False and item["output_complete"] is True
        assert not item["stderr"]
    owners = []
    for number in range(2):
        owner = "owner_"+str(number)
        packet = fetch(owner+"/INPUT.json", INPUT_SHAS[number])
        fetch(owner+"/phase_1_request.json")
        assert packet["run_id"] == RUN_ID and packet["source_commit"] == SOURCE_COMMIT
        assert packet["worker_sha256"] == WORKER_SHA
        assert packet["feature_columns"] == [64*number, 64*(number+1)]
        results = []
        for phase in (1, 2, 3):
            request_raw = cache[owner+"/phase_"+str(phase)+"_request.json"]
            request = json.loads(request_raw)
            result = json.loads(cache[owner+"/phase_"+str(phase)+"_result.json"])
            predecessor = None if phase == 1 else sha(cache[owner+"/phase_"+str(phase-1)+"_result.json"])
            for item in (request, result):
                assert item["owner_id"] == owner and item["run_id"] == RUN_ID
                assert item["phase"] == phase and item["worker_sha256"] == WORKER_SHA
                assert item["input_sha256"] == INPUT_SHAS[number]
                assert item["previous_receipt_sha256"] == predecessor
            assert result["complete"] is True and result["integrity_errors"] == []
            assert result["request_sha256"] == sha(request_raw)
            assert result["source_commit"] == SOURCE_COMMIT
            assert result["parent_candidate_sha256"] == packet["parent_candidate_sha256"]
            assert all(result[key] == 0 for key in ("model_loads", "model_forwards", "network_calls_by_worker"))
            limit = result["limits"]
            assert not limit.get("synthetic_test_only", False)
            assert limit["address_space_bytes"] <= 268435456
            assert len(limit["cpu_affinity"]) == 1 and limit["cpu_hard_seconds"] <= 55
            assert limit["wall_alarm_seconds"] <= 55
            results.append(result)
        h, p = decode(packet["H"]), decode(packet["P"])
        b = decode(json.loads(cache[owner+"/phase_2_request.json"])["B"])
        c = decode(json.loads(cache[owner+"/phase_3_request.json"])["C"])
        rraw = cache[owner+"/phase_2_residual.json"]
        assert sha(rraw) == results[1]["residual_sha256"]
        r = decode(json.loads(rraw))
        assert np.array_equal(r, h-fsum_mm(b, p)), "exact stored worker residual"
        u = decode(results[2]["outputs"]["U"])
        assert np.array_equal(u, fsum_mm(r.T, c)), "exact worker pullback"
        expected = [(results[0], "PP", fsum_mm(p, p.T)),
                    (results[0], "HP", fsum_mm(h, p.T)),
                    (results[1], "K", fsum_mm(r, r.T)),
                    (results[1], "P_cross", fsum_mm(p, r.T)),
                    (results[2], "HU", fsum_mm(h, u)),
                    (results[2], "PU", fsum_mm(p, u))]
        for result, name, value in expected:
            assert np.array_equal(decode(result["outputs"][name]), value), "exact owner statistic "+name
        owner_energy = math.fsum(float(x)*float(x) for x in u.ravel())/2
        assert owner_energy == results[2]["outputs"]["energy"]
        owners.append({"h": h, "p": p, "b": b, "c": c, "r": r, "u": u, "results": results})
    assert np.array_equal(owners[0]["b"], owners[1]["b"])
    assert np.array_equal(owners[0]["c"], owners[1]["c"])
    raw_input = Path(args.input).read_bytes()
    assert sha(raw_input) == INPUT_SHA
    with np.load(args.input, allow_pickle=False) as original:
        data = {name: original[name].copy() for name in original.files}
    h = np.hstack([owner["h"] for owner in owners])
    p = np.hstack([owner["p"] for owner in owners])
    u = np.vstack([owner["u"] for owner in owners])
    assert h.shape == (33,128) and p.shape == (16,128) and u.shape == (128,28)
    assert np.array_equal(h, data["hidden"]) and np.array_equal(p, data["protection"])
    def aggregate(phase, name):
        return sum(decode(owner["results"][phase-1]["outputs"][name]) for owner in owners)
    pp, hp, k = aggregate(1,"PP"), aggregate(1,"HP"), aggregate(2,"K")
    b, c = owners[0]["b"], owners[0]["c"]
    spectra = {}
    for name, gram in (("P_Gram", pp), ("target_Gram", k)):
        size = len(gram)
        assert maximum(gram-gram.T) <= 64*np.finfo(float).eps*size*max(1.,maximum(gram))
        eig = np.linalg.eigvalsh((gram+gram.T)/2)
        scale = max(1., maximum(eig))
        cutoff = max(1e-12*scale, 256*np.finfo(float).eps*size*scale)
        assert eig[0] > cutoff
        spectra[name] = {"rank": size, "minimum_eigenvalue": float(eig[0]),
                         "maximum_eigenvalue": float(eig[-1]), "rank_cutoff": cutoff}
    hu, pu = h@u, p@u
    z = np.asarray(data["logits"], dtype=np.float64).copy()
    targets, writable = data["targets"], data["writable"]
    assert z.shape == (33,50304) and targets.shape == (33,) and writable.shape == (28,)
    z[:,writable] += hu
    chosen = z[np.arange(33),targets].copy()
    shifted = z-np.max(z,axis=1,keepdims=True)
    path_nll = float(np.sum(np.log(np.exp(shifted).sum(axis=1))+np.max(z,axis=1)-chosen))
    z[np.arange(33),targets] = -np.inf
    margins = chosen-z.max(axis=1)
    energy = float(np.sum(u*u)/2)
    reduced_delta = k@c
    reduced_energy = float(np.sum(c*reduced_delta)/2)
    owner_energy = sum(owner["results"][2]["outputs"]["energy"] for owner in owners)
    offline = data["offline_update"]
    parent = np.asarray(data["parent_rows"], dtype=np.float64)
    installed = (parent+u.T).astype(np.float32)
    offline_installed = (parent+offline.T).astype(np.float32)
    values = {
        "original_full_vocabulary_margins": margins.tolist(),
        "minimum_margin": float(margins.min()),
        "original_protection_max": maximum(pu), "energy": energy,
        "owner_HU_vs_central_error": float(np.linalg.norm(hu-aggregate(3,"HU"))),
        "owner_PU_vs_central_error": float(np.linalg.norm(pu-aggregate(3,"PU"))),
        "owner_energy_vs_central_error": abs(energy-owner_energy),
        "energy_identity_error": abs(energy-reduced_energy),
        "range_identity_error": float(np.linalg.norm(hu-reduced_delta)),
        "projection_equation_error": float(np.linalg.norm(hp-b@pp)),
        "P_cross_norm": float(np.linalg.norm(aggregate(2,"P_cross"))),
        "offline_proposal_difference": float(np.linalg.norm(u-offline)),
        "offline_energy_difference": energy-float(np.sum(offline*offline)/2),
        "F32_word_differences_from_offline": int(np.count_nonzero(installed.view(np.uint32)!=offline_installed.view(np.uint32))),
        "F32_word_count": int(installed.size),
        "F32_proposal_finite": bool(np.isfinite(installed).all()),
        "F64_teacher_forced_path_NLL": path_nll,
        "F64_teacher_forced_path_probability": math.exp(-path_nll)
    }
    checks = {
        "full_vocabulary_margin": values["minimum_margin"] >= 1.-1e-7,
        "original_protection": values["original_protection_max"] <= 1e-8,
        "owner_HU": values["owner_HU_vs_central_error"] <= 1e-10*max(1.,float(np.linalg.norm(hu))),
        "owner_PU": values["owner_PU_vs_central_error"] <= 1e-10*max(1.,float(np.linalg.norm(pu))),
        "owner_energy": values["owner_energy_vs_central_error"] <= 1e-10*max(1.,energy),
        "energy_identity": values["energy_identity_error"] <= 1e-7*max(1.,energy,reduced_energy),
        "range_identity": values["range_identity_error"] <= 1e-8*max(1.,float(np.linalg.norm(reduced_delta))),
        "projection": values["projection_equation_error"] <= 1e-10*max(1.,float(np.linalg.norm(hp))),
        "P_cross": values["P_cross_norm"] <= 1e-10*max(1.,float(np.linalg.norm(hp))),
        "offline_update": values["offline_proposal_difference"] <= 1e-6*max(1.,float(np.linalg.norm(offline))),
        "offline_energy": abs(values["offline_energy_difference"]) <= 1e-6*max(1.,energy,float(np.sum(offline*offline)/2)),
        "F32_finite": values["F32_proposal_finite"],
        "F32_words_identical": values["F32_word_differences_from_offline"] == 0
    }
    report = {
        "schema": "pft.physical.independent-actual-review.v1",
        "reviewer_source_sha256": sha(Path(__file__).read_bytes()),
        "source_receipt_commit": COMMIT, "coordinator_input_sha256": INPUT_SHA,
        "checks": checks, "accepted": all(checks.values()), "values": values,
        "rank_diagnostics": spectra, "raw_file_identities": identities,
        "terminal_jobs": [{"owner": x["owner"], "phase": x["phase"], "job_id": x["job_id"]} for x in terminals],
        "new_worker_runs": 0, "new_optimizer_calls": 0, "new_model_forwards": 0,
        "arithmetic": "ordinary binary64; independent NumPy operations plus exact math.fsum worker receipt checks",
        "not_interval_validated": True, "new_actual_F32_model_acceptance": False,
        "environment": {"python": platform.python_version(), "numpy": np.__version__},
        "wall_seconds": time.perf_counter()-started
    }
    with (dest/"INDEPENDENT_ACTUAL_REVIEW.json").open("x") as stream:
        json.dump(report,stream,indent=2,sort_keys=True,allow_nan=False)
        stream.write("\n")
    print(json.dumps({"accepted": report["accepted"], "checks": checks, "values": values,
                      "wall_seconds": report["wall_seconds"]},allow_nan=False))
    if not report["accepted"]:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
