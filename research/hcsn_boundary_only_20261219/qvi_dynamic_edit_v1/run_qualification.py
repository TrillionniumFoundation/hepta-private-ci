"""Fresh synthetic-family qualification only after a matched publication receipt."""

import argparse
import json
import re
import secrets

from run_development import HERE, hashes, run


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--publication-receipt", required=True)
    args = parser.parse_args()
    with open(args.publication_receipt, encoding="utf-8") as handle:
        receipt = json.load(handle)
    if receipt.get("authorization") != "root explicitly authorizes this fresh qualification":
        raise ValueError("A parent authorization attestation is required")
    if not re.fullmatch("[0-9a-f]{40}", receipt.get("published_commit", "")):
        raise ValueError("A complete published commit identifier is required")
    if receipt.get("source_sha256") != hashes():
        raise ValueError("Local source does not match the publication receipt")
    protocol = json.loads((HERE / "QUALIFICATION_PROTOCOL.json").read_text())
    seeds = []
    excluded = set(protocol["excluded_seeds"])
    while len(seeds) < protocol["fresh_seed_count"]:
        seed = secrets.randbits(32)
        if seed not in excluded:
            seeds.append(seed)
            excluded.add(seed)
    result = run(args.out, "fresh synthetic-family qualification", seeds, receipt)
    raise SystemExit(0 if result["all_passed"] else 1)
