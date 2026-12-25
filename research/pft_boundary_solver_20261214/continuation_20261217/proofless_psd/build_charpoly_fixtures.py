"""Derive a separately pinned proofless profile from the archived exact-PSD inputs."""

import argparse
import copy
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile


SOURCE_MANIFEST_SHA256 = "2804fae32da5db685e13fd815d251558051445adf5ed5c40a8fd1181cb03010b"
PROFILE = "hepta.head-charpoly-psd.row-oracle.research.v1"
PRIME_COUNTS = {1: 4, 4: 10, 16: 34, 32: 67, 64: 132}


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def bind_packets(request):
    request["provenance"]["packet_sha256"] = [digest(canonical(shard)) for shard in request["shards"]]


def build(source, output):
    source_manifest_raw = (source / "INPUT_MANIFEST.json").read_bytes()
    if digest(source_manifest_raw) != SOURCE_MANIFEST_SHA256:
        raise ValueError("source input manifest differs")
    old = json.loads(source_manifest_raw)
    output.mkdir(parents=True, exist_ok=False)
    records, base, original_witness = [], None, None
    for item in old["inputs"]:
        if item["expected_exit"] != 0:
            continue
        raw = (source / item["file"]).read_bytes()
        if digest(raw) != item["sha256"]:
            raise ValueError("original positive request changed")
        request = json.loads(raw)
        width = request["contract"]["feature_width"]
        if len(request["shards"]) != 1 or width not in PRIME_COUNTS:
            raise ValueError("unexpected frozen positive input shape")
        witness = request["shards"][0].pop("exact_psd")
        request["profile"] = PROFILE
        bind_packets(request)
        candidate_name = item["expected_candidate"]
        candidate_raw = (source / candidate_name).read_bytes()
        if digest(candidate_raw) != item["expected_candidate_sha256"]:
            raise ValueError("original independently derived candidate changed")
        (output / candidate_name).write_bytes(candidate_raw)
        fresh = canonical(request)
        (output / item["file"]).write_bytes(fresh)
        record = {k: item[k] for k in ("file", "expected_candidate", "expected_candidate_sha256",
                                       "contract_digest", "objective_digest", "prior_digest")}
        record.update(sha256=digest(fresh), expected_exit=0, expected_rank=width + 1,
                      expected_verification_primes=PRIME_COUNTS[width],
                      source_request_sha256=item["sha256"], witness_bytes_transmitted=0,
                      numerical_moments_bytes=item["communication_costs"]["moments_i128_numeric_bytes"],
                      source_witness_bytes=item["communication_costs"]["canonical_witness_bytes"],
                      actual_request_bytes=len(fresh),
                      actual_shard_json_bytes=len(canonical(request["shards"][0])),
                      central_rows_json_bytes=item["communication_costs"]["central_rows_json_bytes"])
        records.append(record)
        if width == 1:
            base, original_witness = request, witness
    if len(records) != 5 or base is None:
        raise ValueError("need exactly five fixed source positives")

    cases = []
    request = copy.deepcopy(base)
    request["shards"][0]["gram_q48_decimal"][0] = "-1"
    cases.append(("negative_gram", request, "NegativeCoefficient"))
    request = copy.deepcopy(base)
    request["shards"][0]["source_head_digest"] = digest(b"charpoly stale source head")
    cases.append(("stale_source_head", request, "shard contract or base head differs"))
    request = copy.deepcopy(base)
    request["shards"][0]["sample_ids"].append(request["shards"][0]["sample_ids"][0])
    cases.append(("duplicate_sample", request, "DuplicateSample"))
    request = copy.deepcopy(base)
    request["central_rows"][0]["features_q24"][0] += 1
    cases.append(("different_row_oracle", request, "central row oracle differs"))
    request = copy.deepcopy(base)
    request["profile"] = "hepta.head-charpoly-psd.row-oracle.research.v0"
    cases.append(("unknown_profile", request, "unsupported profile"))
    request = copy.deepcopy(base)
    request["shards"][0]["exact_psd"] = original_witness
    cases.append(("forbidden_exact_witness", request, None))
    request = copy.deepcopy(base)
    request["shards"][0]["transform"] = None
    cases.append(("forbidden_null_transform", request, None))
    request = copy.deepcopy(base)
    request["shards"][0]["gram_q48_decimal"][0] = "+" + request["shards"][0]["gram_q48_decimal"][0]
    cases.append(("noncanonical_decimal", request, "noncanonical moment decimal"))
    for name, request, stderr_contains in cases:
        bind_packets(request)
        raw = canonical(request)
        name = "reject_" + name + ".json"
        (output / name).write_bytes(raw)
        record = {"file": name, "sha256": digest(raw), "expected_exit": 1,
                  "purpose": name[7:-5]}
        if stderr_contains:
            record["stderr_contains"] = stderr_contains
        records.append(record)
    manifest = {"schema": "hepta.pft.charpoly-native-inputs.v1", "request_profile": PROFILE,
                "source_exact_psd_manifest_sha256": SOURCE_MANIFEST_SHA256,
                "source_npz_sha256": old["source_npz_sha256"],
                "native_execution_observed": False, "new_model_forward": False,
                "positive_inputs_keep_original_gram_rhs_prior_objective": True,
                "source_claims_are_authentication": False,
                "builder_sha256": digest(Path(__file__).read_bytes()), "inputs": records}
    (output / "INPUT_MANIFEST.json").write_bytes(canonical(manifest))
    return manifest


def bundle(inputs, output):
    output.mkdir(parents=True, exist_ok=False)
    names = sorted(path.name for path in inputs.iterdir() if path.is_file())
    uncompressed = io.BytesIO()
    with tarfile.open(fileobj=uncompressed, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for name in names:
            raw = (inputs / name).read_bytes()
            info = tarfile.TarInfo("native_inputs/" + name)
            info.size, info.mode, info.mtime = len(raw), 0o644, 0
            info.uid = info.gid = 0
            archive.addfile(info, io.BytesIO(raw))
    raw = gzip.compress(uncompressed.getvalue(), compresslevel=9, mtime=0)
    if len(raw) >= 1024 * 1024:
        raise ValueError("native input bundle exceeds the transport limit")
    name = "charpoly_inputs.tar.gz"
    (output / name).write_bytes(raw)
    entry = {"file": name, "bytes": len(raw), "sha256": digest(raw), "contains": names,
             "git_blob_sha": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}
    manifest = {"schema": "hepta.pft.charpoly-input-bundles.v1",
                "input_manifest_sha256": digest((inputs / "INPUT_MANIFEST.json").read_bytes()),
                "archives": [entry],
                "restore": "Validate archive bytes and regular member inventory before extraction; then verify every input and expected candidate against INPUT_MANIFEST.json."}
    (output / "BUNDLE_MANIFEST.json").write_bytes(canonical(manifest))
    (output / "INPUT_MANIFEST.json").write_bytes((inputs / "INPUT_MANIFEST.json").read_bytes())
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source_inputs", type=Path)
    parser.add_argument("new_inputs", type=Path)
    parser.add_argument("new_bundle", type=Path)
    args = parser.parse_args()
    manifest = build(args.source_inputs, args.new_inputs)
    archive = bundle(args.new_inputs, args.new_bundle)
    print(json.dumps({"inputs": len(manifest["inputs"]), "positives": 5, "negatives": 8,
                      "input_manifest_sha256": archive["input_manifest_sha256"],
                      "archive": archive["archives"][0]}))
