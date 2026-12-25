"""Read-only source/log admission; writes only a new, exclusive receipt path."""

import argparse
import hashlib
import json
from pathlib import Path
import re


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    directory = Path(__file__).resolve().parent
    repo = directory.parents[2]
    validation = directory / "validation"
    summary = json.loads((directory / "VALIDATION_SUMMARY.json").read_text())
    manifest = json.loads((validation / "FINAL_SOURCE_IDENTITIES.json").read_text())
    tested = json.loads((validation / "SOURCE_V2_FULL.json").read_text())
    for record in manifest["files"]:
        data = (repo / record["path"]).read_bytes()
        assert len(data) == record["bytes"]
        assert hashlib.sha256(data).hexdigest() == record["sha256"]
    for record in tested["files"]:
        data = record["text"].encode()
        assert len(data) == record["bytes"]
        assert hashlib.sha256(data).hexdigest() == record["sha256"]
    for record in summary["log_identities"]:
        data = (validation / record["path"]).read_bytes()
        assert len(data) == record["bytes"]
        assert hashlib.sha256(data).hexdigest() == record["sha256"]
    log = (validation / "TEST_V2.stderr.log").read_text()
    assert "281 passed" in log and "3 failed" in log and "1 timed out" in log
    for record in summary["new_candidate_tests"]:
        rows = [line for line in log.splitlines() if record["test"] in line]
        assert len(rows) == 1 and "PASS" in rows[0], rows
    for name in ["CLIPPY_FIX_STATUS.json", "FMT_STATUS.json"]:
        assert json.loads((validation / name).read_text())["exit_code"] == 0
    audit = json.loads((validation / "FINAL_SOURCE_AUDIT.stdout.json").read_text())
    assert audit["head"]["stdout"].strip() == summary["baseline_commit"]
    assert audit["diff_check"]["exit_code"] == 0
    changes, locks = [], []
    for line in audit["status"]["stdout"].splitlines():
        path = line[3:]
        (locks if "/.hepta-lock-" in path else changes).append(path)
    assert sorted(changes) == sorted(record["path"] for record in manifest["files"])
    assert len(locks) == 4
    patterns = [rb"gh[pousr]_[A-Za-z0-9]{30,}", rb"github_pat_[A-Za-z0-9_]{30,}",
                rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"]
    paths = [repo / record["path"] for record in manifest["files"]]
    paths += [path for path in directory.rglob("*") if path.is_file()
              and path.name != "ROOT_PUBLICATION_INDEX.json" and path != args.output]
    hits = [str(path.relative_to(repo)) for path in paths
            if any(re.search(pattern, path.read_bytes()) for pattern in patterns)]
    assert not hits, hits
    result = {"schema": "hepta.candidate-seal.evidence-admission.v1",
              "product_files_verified": len(manifest["files"]),
              "tested_source_files_verified": len(tested["files"]),
              "complete_logs_verified": len(summary["log_identities"]),
              "new_candidate_passes_verified": len(summary["new_candidate_tests"]),
              "unexpected_source_changes": 0, "excluded_lock_files": len(locks),
              "credential_marker_hits": hits,
              "scope": "Artifact consistency and limited credential-marker scan; no Rust test execution or proof that arbitrary secrets are absent.",
              "checker_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    with args.output.open("x") as output:
        json.dump(result, output, ensure_ascii=False, indent=2)
        output.write("\n")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
