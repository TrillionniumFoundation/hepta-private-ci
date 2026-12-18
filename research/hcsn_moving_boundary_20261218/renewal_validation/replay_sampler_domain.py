"""Verify domain guards preserve the already published finite sampling panel."""

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from renewal_event_sampler import simulate_renewal


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("use a new output path")
    if len(args.source_commit) != 40 or any(
        c not in "0123456789abcdef" for c in args.source_commit
    ):
        raise ValueError("full source identity required")
    protocol_path = ROOT / "renewal_validation/sampler_domain_protocol.json"
    protocol = json.loads(protocol_path.read_text())
    previous = ROOT / protocol["previous_result"]
    if (
        hashlib.sha256(previous.read_bytes()).hexdigest()
        != protocol["previous_result_sha256"]
    ):
        raise ValueError("frozen reference changed")
    reference = json.loads(previous.read_text())
    p = reference["protocol"]
    source_paths = [
        "renewal_event_sampler.py",
        "renewal_validation/replay_sampler_domain.py",
        "renewal_validation/sampler_domain_protocol.json",
    ]
    source_hashes = {
        f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in source_paths
    }
    report = {
        "source_commit": args.source_commit,
        "started_utc": datetime.now(UTC).isoformat(),
        "protocol": protocol,
        "source_sha256": source_hashes,
        "cases": [],
        "new_independent_paths": 0,
        "passed": False,
    }
    for case in reference["cases"]:
        current = simulate_renewal(
            p["times"],
            case["case"]["boundary"],
            p["initial_margin"],
            p["reset_margin"],
            p["drift"],
            p["sigma"],
            p["refractory"],
            paths=p["monte_carlo_paths_per_case"],
            seed=case["case"]["seed"],
        )
        report["cases"].append(
            {
                "name": case["case"]["name"],
                "sample": current,
                "all_retained_fields_equal": current == case["event_monte_carlo"],
            }
        )
        args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    report["source_sha256_end"] = {
        f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in source_paths
    }
    report["source_unchanged"] = report["source_sha256_end"] == source_hashes
    report["passed"] = report["source_unchanged"] and all(
        c["all_retained_fields_equal"] for c in report["cases"]
    )
    report["finished_utc"] = datetime.now(UTC).isoformat()
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(
        json.dumps(
            {
                "passed": report["passed"],
                "cases": len(report["cases"]),
                "new_independent_paths": 0,
            }
        )
    )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
