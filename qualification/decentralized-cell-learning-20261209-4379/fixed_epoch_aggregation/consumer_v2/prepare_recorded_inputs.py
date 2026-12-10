"""Map retained actual V2 outputs to a distinct shadow-only consumer contract.

No features, targets, proposals, or model runs are generated here. Pins are
sealed in an external manifest before the native load/forward execution.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(value):
    return hashlib.sha256(value).hexdigest()


def write(path, value):
    raw = canonical(value) + b"\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as out:
        out.write(raw)
    return {"path": path.name, "bytes": len(raw), "sha256": sha(raw)}


def main(source, repo, destination):
    epoch = json.loads((source / "outputs/EPOCH.json").read_bytes())
    if sha((source / "outputs/EPOCH.json").read_bytes()) != "2ff4af666d70c30c3853f9088fe23976e6ab48d237fc51393117b12d4b5da0d4":
        raise ValueError("unexpected retained epoch")
    body = {k: v for k, v in epoch.items() if k != "digest"}
    assert sha(canonical(body)) == epoch["digest"]
    assert epoch["learning_rule_digest"] == sha(b"hepta.hcsn.learning-rule.closed-form-readout.v2.ordered-rank-one")
    manifest = json.loads((source / "INPUT_MANIFEST.json").read_bytes())
    assert sha(canonical(manifest)) == epoch["source_manifest_sha256"]
    sources = {}
    for item in manifest["files"]:
        raw = (source / item["path"]).read_bytes()
        assert len(raw) == item["bytes"] and sha(raw) == item["sha256"]
        if item["path"].startswith("source/qualification/") and item["path"].endswith(".py") and not item["path"].endswith("backend_tests.py"):
            sources[item["path"].removeprefix("source/")] = item["sha256"]
    assert len(sources) == 8
    destination.mkdir(exist_ok=False)
    fixtures, records = [], []
    source_names = {"baseline_propose": "baseline/CASE.json", "episode-0_local_propose": "episode-0/CASE.json",
                    "episode-1_local_propose": "episode-1/CASE.json", "merged_normal_solve": "MERGED.json"}
    feature_domains = [("baseline-batch-2", "FLOAT64_CASES.json", "0d99143d951524f207a5a8afacdf78493eba19afc4066cc2e7f4c6cad1c69fa7"),
                       ("reset-episodes-batch-1", "FLOAT64_PARTITION_CASES.json", "07f832710ef0b64318336ed4e8aa8aa15ab54acfd99198ee18259522e4a27093")]
    for feature_label, filename, expected in feature_domains:
        feature_raw = (source / "outputs" / filename).read_bytes()
        assert sha(feature_raw) == expected
        features = json.loads(feature_raw)
        assert len(features["rows"]) == 4 and len(features["proposals"]) == 4
        for name, source_path in source_names.items():
            candidate_raw = (source / "outputs" / source_path).read_bytes()
            candidate = json.loads(candidate_raw)["candidate"]
            assert candidate == features["proposals"][name]
            head = {"weight": {"shape": [1, 7], "bits": [int(x, 16) for x in candidate["weights_bits_hex"][0]]},
                    "bias": {"shape": [1], "bits": [int(x, 16) for x in candidate["bias_bits_hex"]]}}
            artifact = canonical({"flow": epoch["frozen_parameters"]["flow"], "readout": head}) + b"\n"
            contract = {"schema": "hepta.hcsn.ordered-rank-one-shadow-contract.v2", "source_sha256": sources,
                        "learning_rule_digest": epoch["learning_rule_digest"], "epoch": epoch,
                        "candidate_name": name, "candidate_source_utf8": candidate_raw.decode(),
                        "feature_source_utf8": feature_raw.decode(), "feature_execution_profile": feature_label}
            contract_raw = canonical(contract) + b"\n"
            scope = {"kind": "rank_one_v2", "artifact": sha(artifact), "contract": sha(contract_raw),
                     "candidate_source": sha(candidate_raw), "epoch": epoch["digest"],
                     "source_manifest": epoch["source_manifest_sha256"], "base_checkpoint": sha(canonical(epoch["frozen_parameters"])),
                     "support": epoch["dataset_sha256"], "feature_source": sha(feature_raw), "feature_profile": feature_label}
            request = {"artifact_utf8": artifact.decode(), "contract_utf8": contract_raw.decode(), "scope": scope}
            label = name + "__" + feature_label
            item = write(destination / (label + ".json"), request)
            records.append({**item, "expected_accept": True, "expected_forward_evaluations": 4, "candidate": name, "feature_domain": feature_label,
                            "candidate_source_path": source_path, "candidate_source_sha256": sha(candidate_raw),
                            "feature_source_path": filename, "feature_source_sha256": sha(feature_raw)})
            fixtures.append({"name": label, "request": request, "expected_accept": True})

    legacy_artifact = (repo / "codex-rs/hepta-neuron/tests/fixtures/hcsn-readout-artifact.json").read_bytes()
    legacy_contract = (repo / "codex-rs/hepta-neuron/tests/fixtures/hcsn-readout-contract.json").read_bytes()
    assert sha(legacy_artifact) == "ab080b25cb96962c175cb94c99458024fdaa42b594510c63f046d38d83b153f4"
    assert sha(legacy_contract) == "3938e14184cc480039927eaaf8f33254b66b54a172be9230da23dfee7119a0da"
    old = json.loads(legacy_contract)
    wrong_new = copy.deepcopy(fixtures[0]["request"])
    wrong_new.update(artifact_utf8=legacy_artifact.decode(), contract_utf8=legacy_contract.decode())
    wrong_new["scope"].update(artifact=sha(legacy_artifact), contract=sha(legacy_contract))
    wrong_old = copy.deepcopy(fixtures[0]["request"])
    wrong_old["scope"] = {"kind": "legacy_v1", "artifact": sha(wrong_old["artifact_utf8"].encode()),
                          "contract": sha(wrong_old["contract_utf8"].encode()), "graph": old["graph_digest"],
                          "base_checkpoint": old["binding"]["base_checkpoint_digest"],
                          "support": old["support"], "request": old["binding"]["request_digest"]}
    for name, request, error in [("v2_rejects_legacy_profile", wrong_new, "Schema"), ("legacy_rejects_v2_profile", wrong_old, "Identity")]:
        item = write(destination / (name + ".json"), request)
        records.append({**item, "expected_accept": False, "expected_error": error, "expected_forward_evaluations": 0})
        fixtures.append({"name": name, "request": request, "expected_accept": False})
    fixture_path = destination / "hcsn_rankone_v2_cases.json"
    write(fixture_path, fixtures)
    protocol = {"schema": "hepta.hcsn-recorded-consumer-execution.v2", "frozen_before_native_execution": True,
                "requests": records, "source_cloud_archive_sha256": "d84e85217fc4332332991633b0fa546546c7767e9c252d6f29fb29910fabbe27",
                "producer_equivalence_gate": "FAILED; this separate consumer gate does not reclassify it",
                "planned_cold_processes": 10, "planned_cold_forward_evaluations": 32,
                "new_features": 0, "new_proposals": 0, "new_flow_forward_examples": 0, "new_task_episodes": 0,
                "source_authentication_claimed": False, "production_adoption_claimed": False,
                "fixture": {"bytes": fixture_path.stat().st_size, "sha256": sha(fixture_path.read_bytes())}}
    write(destination / "PROTOCOL.json", protocol)
    print(json.dumps({"destination": str(destination), "requests": len(records), "fixture": protocol["fixture"]}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    main(args.source, args.repo, args.destination)
