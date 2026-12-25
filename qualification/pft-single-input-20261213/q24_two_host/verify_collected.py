"""Offline verification of collected receipts against existing frozen fixtures."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import qualify


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).parent
    data = {}
    for name in qualify.NAMES:
        raw = (args.fixtures / (name + ".json")).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == qualify.FILES[name]
        data[name] = json.loads(raw)
    receipts = [json.loads((root / ("receipt_" + side + ".json")).read_bytes())
                for side in ["left", "right"]]
    expected = json.loads((root / "aggregate.json").read_bytes())
    source_sha = hashlib.sha256((root / "qualify.py").read_bytes()).hexdigest()
    got = qualify.aggregate_values(receipts, data, source_sha)
    assert got == expected["arithmetic"]
    for name, digest in expected["receipt_file_sha256"].items():
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == digest
    publisher_sha = hashlib.sha256((root / "export_receipt_stdout.py").read_bytes()).hexdigest()
    assert receipts[1]["body"]["artifact_publication"]["publisher_source_sha256"] == publisher_sha
    print(json.dumps({"collected_cases": got["cases"], "action_scores": got["action_scores"],
                      "auxiliary_scores": got["auxiliary_scores"],
                      "distinct_os_identities": len(set(expected["machine_id_sha256"])) == 2,
                      "fresh_host_execution": False, "verification_scope": "collected artifacts"}))


if __name__ == "__main__":
    main()
