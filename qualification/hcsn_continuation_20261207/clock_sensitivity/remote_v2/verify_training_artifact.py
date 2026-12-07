"""Verify and extract one original fixed-version shard, without encoder or fits."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile

import numpy as np


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(label, artifact, result_folder, work, training):
    expected_seeds = {"a":(860201,860203), "b":(860209,860213), "c":(860221,860239)}[label]
    entry = work/"qualification/hcsn_continuation_20261207/clock_sensitivity"
    sys.path.insert(0, str(entry))
    from evaluate_v2 import checked_fit
    from study_v2 import check_protocol, ARMS, PROFILES
    from robust_head import CONDITIONS
    protocol = entry/"fresh_v2/PROTOCOL.json"
    check_protocol(protocol)
    receipt = json.loads((artifact/"SUBSET_RECEIPT.json").read_text())
    assert receipt["status"] == "VERIFIED_DECLARED_SUBSET"
    assert receipt["source_identity_verified"] and receipt["exact_version_verified"]
    assert receipt["http_length_and_manifest_hash_verified"]
    assert digest(artifact/"hepta-execution-manifest.json") == receipt["manifest"]["sha256"]
    record = next(value for value in receipt["files"] if value["name"] == "evidence.tar.gz")
    body = (artifact/"evidence.tar.gz").read_bytes()
    assert len(body) == record["bytes"] and hashlib.sha256(body).hexdigest() == record["sha256"]
    result = json.loads((result_folder/"result.json").read_text())
    assert result["all_shards_succeeded"] and result["evidence_sha256"] == record["sha256"]
    assert tuple(result["model_seeds"]) == expected_seeds and not result["confirmation_accessed"]
    training.mkdir(parents=True, exist_ok=True)
    allowed = {f"seed_{seed}/{name}" for seed in expected_seeds
               for name in ("START.json", "FIT.json", "SEAL.json", "fit_arrays.npz", "candidates.npz")}
    with tarfile.open(fileobj=io.BytesIO(body), mode="r:gz") as archive:
        members = archive.getmembers()
        files = [m.name for m in members if m.isfile()]
        assert len(files) == len(allowed) and set(files) == allowed
        assert all(m.isfile() or (m.isdir() and m.name in {f"seed_{s}" for s in expected_seeds}) for m in members)
        assert all(not (training/name).exists() for name in allowed)
        archive.extractall(training, filter="data")
    reports = []
    for seed in expected_seeds:
        path = training/f"seed_{seed}"
        seal_sha = checked_fit(path, protocol, seed)
        wrapper = next(row for row in result["shards"] if row["model_seed"] == seed)
        assert digest(path/"FIT.json") == wrapper["fit_sha256"] and seal_sha == wrapper["seal_sha256"]
        fit = json.loads((path/"FIT.json").read_text())
        arrays = np.load(path/"fit_arrays.npz", allow_pickle=False)
        candidates = np.load(path/"candidates.npz", allow_pickle=False)
        target = np.asarray([arrays[f"validation__{condition}__y"] for condition in CONDITIONS])
        error, count = 0., 0
        for selection in fit["selection"]:
            prefix = f"{selection['profile']}__{selection['arm']}__"
            predictions = candidates[prefix+"grid_validation_predictions"]
            assert predictions.shape == (32, 6, 128)
            mse = np.mean((predictions-target[None])**2, axis=-1)
            declared = np.asarray([row["validation_mse"] for row in selection["grid"]])
            error = max(error, float(np.max(abs(mse-declared))))
            count += mse.size
        assert error <= 1e-14 and count == len(PROFILES)*len(ARMS)*32*6
        report = {"seed":seed, "seal_sha256":seal_sha, "fit_sha256":digest(path/"FIT.json"),
                  "encoder_calls":fit["encoder_calls"], "head_fits":fit["head_fits"],
                  "reconstructed_mse_count":count, "reconstruction_max_error":error,
                  "training_seconds":fit["seconds"], "confirmation_accessed":False,
                  "new_encoder_calls":0, "new_head_fits":0}
        reports.append(report)
    output = {"label":label, "provider_request_id":receipt["request"]["provider_request_id"],
              "source_sha256":receipt["request"]["source_sha256"], "kernel_id":receipt["request"]["kernel_id"],
              "protocol_sha256":digest(protocol), "evidence_sha256":record["sha256"],
              "subset_receipt_sha256":digest(artifact/"SUBSET_RECEIPT.json"), "reports":reports}
    output_path = training/f"VERIFIED_{label.upper()}.json"
    with output_path.open("x") as stream:
        json.dump(output, stream, indent=2)
        stream.write("\n")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", choices=("a","b","c"), required=True)
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--result-folder", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--training", type=Path, required=True)
    args = parser.parse_args()
    verify(args.label, args.artifact, args.result_folder, args.work, args.training)
