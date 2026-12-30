"""Read source identities and prepared data relationships; never call audit."""

import copy
import gzip
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path("/workspace/scratch/27970ba03330")
PARENT = ROOT / "hepta-private-ci/research/pft_boundary_solver_20261214"
SOURCE = PARENT / "moment_identity_audit"
OUTPUT = Path(__file__).resolve().parent


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def main():
    checks = {}
    compressed = (SOURCE / "fixed_inputs.json.gz").read_bytes()
    raw = gzip.decompress(compressed)
    frozen = json.loads(raw)
    checks["prepared_uncompressed_identity"] = hashlib.sha256(raw).hexdigest() == \
        "5ec2c85d14efb92b781c379f73e17918acc742e05d7f6f35d2a64b6f877c8159"
    originals = {}
    for name, size, sha, relative in [
        ("row_witness", 162125, "0447f369153a3111f84a60a5c28a3e2b56a282e859e0e5e98b1beb6debd01307",
         "peer_native_compile/fixture/native_input.json"),
        ("stats_only", 57164, "a45fa6d51359b4646752fec185693385e1511bcb1a2f4d302487d90c79216ead",
         "stats_only_import/fixture/native_input.json"),
    ]:
        data = (PARENT / relative).read_bytes()
        checks["original_" + name] = identity(data) == {"bytes": size, "sha256": sha}
        checks["metadata_" + name] = frozen["sources"][name] == \
            {"relative_path": relative, "bytes": size, "sha256": sha}
        originals[name] = json.loads(data)
    witness, stats = originals["row_witness"], originals["stats_only"]
    checks["contracts_and_provenance_equal"] = all(witness[k] == stats[k] for k in ["contract", "provenance"])
    rows = {row["sample_id"]: row for row in witness["canonical_rows"]}
    cases = frozen["cases"]
    checks["six_predeclared_cases"] = [case["name"] for case in cases] == [
        "actual_shard_0", "actual_shard_1", "actual_merged",
        "gram_diagonal_plus_q48", "rhs_plus_one", "row_word_plus_one"]
    checks["challenge_profile"] = frozen["rounds"] == 3 and frozen["challenge_bits"] == 48
    checks["challenge_not_yet_generated"] = frozen["challenge_generated"] is False
    n, d, q = 768, 9, 3
    for index in range(3):
        if index < 2:
            shard = stats["shards"][index]
            declared = shard
            expected_rows = [rows[value] for value in shard["sample_ids"]]
        else:
            declared = witness["expected_statistics"]
            expected_rows = witness["canonical_rows"]
        item = cases[index]["data"]
        expected_g = [[int(declared["gram_q48_decimal"][i * d + j]) for j in range(d)] for i in range(d)]
        expected_b = [[int(declared["rhs_q48_decimal"][a * d + i]) for a in range(q)] for i in range(d)]
        checks[f"case_{index}_actual_rows"] = item["rows"] == expected_rows
        checks[f"case_{index}_declared_gram"] = item["gram"] == expected_g
        checks[f"case_{index}_action_major_rhs_transposed"] = item["rhs"] == expected_b
        checks[f"case_{index}_shape_and_expected"] = \
            item["feature_width"] == d - 1 and item["action_width"] == q and cases[index]["expected_accept"] is True
    baseline = cases[2]["data"]
    for index, label in enumerate(["gram", "rhs", "row"], 3):
        changed = copy.deepcopy(baseline)
        if label == "gram":
            changed["gram"][0][0] += 1 << 48
        elif label == "rhs":
            changed["rhs"][0][0] += 1
        else:
            changed["rows"][0]["features_q24"][0] += 1
        checks[label + "_only_predeclared_mutation"] = cases[index]["data"] == changed \
            and cases[index]["expected_accept"] is False
    checks["no_rows_regenerated"] = len(baseline["rows"]) == n and len(rows) == n
    revision = SOURCE / "preparation_revision1"
    record = json.loads((revision / "PREPARATION_RECORD.json").read_text())
    archive_metadata = json.loads((revision / "ARCHIVE.json").read_text())
    archive = (revision / archive_metadata["archive"]).read_bytes()
    checks["old_preparation_archive_identity"] = identity(archive) == \
        {key: archive_metadata[key] for key in ["bytes", "sha256"]}
    with zipfile.ZipFile(revision / archive_metadata["archive"]) as zipped:
        checks["old_preparation_members_retained"] = all(
            identity(zipped.read(name)) == metadata for name, metadata in record["files"].items())
    source_names = ["THEORY.zh-CN.md", "PROTOCOL.zh-CN.md", "identity_audit.py",
                    "prepare_inputs.py", "qualify_identity_audit.py", "fixed_inputs.json.gz"]
    result = {"snapshot": "Independent static review and prepared-data readback; no audit execution",
              "checks": checks, "passed": all(checks.values()),
              "source_at_review": {name: identity((SOURCE / name).read_bytes()) for name in source_names},
              "prepared_raw": identity(raw), "audit_function_called": False,
              "qualifier_called": False, "gram_reconstructed_from_rows": False,
              "weights_solved": False,
              "source_manifest_present_at_readback": (SOURCE / "SOURCE_MANIFEST.json").exists(),
              "challenges_present_at_readback": (SOURCE / "CHALLENGES.json").exists()}
    with (OUTPUT / "INPUT_READBACK.first.json").open("x") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps(result, ensure_ascii=False))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
