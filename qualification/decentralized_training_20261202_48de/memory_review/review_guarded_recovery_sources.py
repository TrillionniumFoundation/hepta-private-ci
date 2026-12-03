#!/usr/bin/env python3
"""Check changed caller boundaries over the full Git tree plus worktree edits.

This is a targeted source proof, not a Rust build/test receipt. A broad token
prefilter is complete for the eight checked boundary patterns: every possible
matching Rust call must contain at least one of these identifier substrings.
The repository's unchanged lexical scanner performs the actual classification.
"""

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.source.resolve()

    def git(*command):
        return subprocess.check_output(["git", *command], cwd=root)

    sys.path.insert(0, str(root / "scripts"))
    import verify_hepta_callers as verify

    data = verify._load_manifest(root / "CALLERS.toml")
    boundaries = verify._boundary_rows(data)
    inventory = verify._verify_privileged_inventory(data, boundaries)
    identifiers = {
        "memory_production_writer_open",
        "cognitive_store_recovery_open",
        "cognitive_store_recovery_guarded_open",
        "cognitive_production_mutation_capability",
        "agentd_production_writer_host",
        "agentd_production_writer_guarded_recovery",
        "final_use_claim",
        "final_use_guarded_effect",
    }
    selected = [row for row in boundaries if row.identifier in identifiers]
    assert len(selected) == len(identifiers)
    tokens = (
        "open_with_recovery|open_with_live_verifier|cognitive_mutation_capability|"
        "claim_final_use|with_verified_effect|AgentdProductionWriterHost"
    )
    prefixed = git("grep", "-l", "-E", tokens, "HEAD", "--", "codex-rs").decode().splitlines()
    paths = {line.removeprefix("HEAD:") for line in prefixed if line.endswith(".rs")}
    for command in [
        ("diff", "--name-only", "HEAD", "--", "codex-rs"),
        ("ls-files", "--others", "--exclude-standard", "--", "codex-rs"),
    ]:
        paths.update(path for path in git(*command).decode().splitlines() if path.endswith(".rs"))
    for row in selected:
        paths.add(row.definition_path)
        paths.update(row.product_callers)
    evidence = {}
    source_index = {}
    with tempfile.TemporaryDirectory(prefix="hepta-caller-sources-") as directory:
        projection = Path(directory)
        for relative in sorted(paths):
            local = root / relative
            raw = local.read_bytes() if local.is_file() else git("show", f"HEAD:{relative}")
            destination = projection / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw)
            source = raw.decode()
            code = verify._strip_rust_non_code(source)
            source_index[relative] = verify._strip_cfg_test_items(code)
            evidence[relative] = hashlib.sha256(raw).hexdigest()
        results = [
            verify._verify_boundary(
                projection, row, source_index, tuple(data["ignored_path_fragments"])
            )
            for row in selected
        ]
    report = {
        "status": "PASS_TARGETED_SOURCE_CALLER_PROOF",
        "head": git("rev-parse", "HEAD").decode().strip(),
        "inventory_count": len(inventory),
        "boundary_count": len(results),
        "coverage": "full Git tree identifier prefilter plus all modified/untracked Rust sources",
        "not_run": ["Rust compilation", "Rust tests", "rustfmt", "unmodified caller boundaries"],
        "authority_granted": False,
        "results": results,
        "source_sha256": evidence,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in ["status", "head", "inventory_count", "boundary_count"]}))


if __name__ == "__main__":
    main()
