"""Inventory the completed research package without publishing duplicate raw files."""
import hashlib
import json
from pathlib import Path
import subprocess

from evidence_pack import STAGES, verify


def main():
    root = Path(__file__).resolve().parent
    repository = root.parents[2]
    pack = root / "evidence_pack_v2"
    records = verify(pack, source=root)
    results = json.loads((root / "reusable_group_followup_attempt_01/RESULTS.json").read_text())
    assert results["all_rows_match_primary_integer_verified_prefixes"]
    assert results["all_journals_match_primary_prefix_bytes"]
    paths = sorted(path for path in root.rglob("*") if path.is_file()
                   and "__pycache__" not in path.parts and path != root / "PUBLICATION_MANIFEST.json")
    relative = [str(path.relative_to(repository)) for path in paths]
    check = subprocess.run(["git", "check-ignore", "--stdin", "-z"], cwd=repository,
                           input="\0".join(relative).encode() + b"\0", capture_output=True)
    if check.returncode not in (0, 1):
        raise RuntimeError(check.stderr.decode())
    ignored = set(check.stdout.decode().strip("\0").split("\0"))
    publication, retained = [], []
    for path, name in zip(paths, relative):
        record = {"path": name, "bytes": path.stat().st_size,
                  "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        (retained if name in ignored else publication).append(record)
    invocations = sum(len(list((root / stage).glob("*.receipt.json"))) for stage in STAGES)
    assert invocations == 276 and records == 728
    value = {"profile": "hepta.native-circuit.publication.v2", "publication_files": publication,
        "publication_bytes": sum(row["bytes"] for row in publication),
        "retained_local_files": retained, "retained_local_bytes": sum(row["bytes"] for row in retained),
        "raw_native_evidence_pack": str((pack / "manifest.json").relative_to(repository)),
        "prior_stage_manifest": str((root / "reusable_group/PRIOR_PUBLICATION_MANIFEST.json").relative_to(repository)),
        "native_process_invocations": invocations, "all_original_local_artifacts_retained": True,
        "raw_records_source_verified": records,
        "new_study_results_sha256": hashlib.sha256((root / "reusable_group_followup_attempt_01/RESULTS.json").read_bytes()).hexdigest()}
    (root / "PUBLICATION_MANIFEST.json").write_text(json.dumps(value, indent=2) + "\n")
    print(json.dumps({"publication_files": len(publication), "publication_bytes": value["publication_bytes"],
                      "retained_files": len(retained), "driver_invocations": invocations,
                      "exact_raw_records": records}))


if __name__ == "__main__":
    main()
