#!/usr/bin/env python3
"""Prepare a test-only overlay in an existing isolated full repository checkout.

No compiler, shell, install, network, or lockfile resolver is invoked. Canonical
production manifests stay untouched in the authoring checkout. Run only on a
disposable qualification worktree; originals and exact overlay hashes survive.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tomllib


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    args = parser.parse_args()
    root = args.workspace.resolve(strict=True)
    evidence = args.evidence.absolute()
    if evidence.exists() or evidence.is_symlink():
        raise ValueError("evidence destination must not already exist")
    codex = root / "codex-rs"
    research = root / "research/seven_cell_audit_20261220_continuation"
    harness = root / "research/cell_biomimetic_20261221/continuation_v2/temporal_consumer"
    copies = {
        "candidate": research / "rust_cell_head_candidate",
        "admission": research / "rust_cell_source_admission",
        "temporal": research / "rust_temporal_credit_durable/temporal",
    }
    for name, source in copies.items():
        if not source.is_dir() or not (source / "Cargo.toml").is_file():
            raise ValueError(f"complete canonical research crate is absent: {name}")
        for path in source.iterdir():
            if path.name == "Cargo.toml" or path.suffix == ".rs":
                if path.is_symlink() or not path.is_file():
                    raise ValueError(f"projection must use regular source files: {path}")
    files = [codex / "Cargo.toml", codex / "hepta-agentd/Cargo.toml",
             codex / "hepta-agentd/src/predecision_input_tests.rs"]
    original = {path: path.read_bytes() for path in files}
    if any((codex / name).exists() for name in copies):
        raise ValueError("qualification research projection already exists")
    if not (harness / "agentd_tests.rs").is_file():
        raise ValueError("canonical research integration test is absent")
    workspace = original[files[0]].decode()
    agentd = original[files[1]].decode()
    mount = original[files[2]].decode()
    if "mod temporal_consumer;" in mount:
        raise ValueError("qualification module already mounted")
    workspace = workspace.replace("members = [", 'members = [\n    "candidate",\n    "admission",\n    "temporal",', 1)
    additions = "\n".join(
        f'{name} = {{ path = "../{directory}" }}'
        for name, directory in [
            ("codex-hepta-head-candidate-research", "candidate"),
            ("codex-hepta-source-admission-research", "admission"),
            ("codex-hepta-temporal-durable-research", "temporal"),
        ]
    )
    if "[dev-dependencies]" not in agentd:
        raise ValueError("actual Agentd dev dependency section is absent")
    agentd = agentd.replace("[dev-dependencies]", "[dev-dependencies]\n" + additions, 1)
    for text in [workspace, agentd]:
        tomllib.loads(text)
    mount += ("\n// Isolated A5c qualification overlay; not a production dependency.\n"
              f"#[path = {json.dumps(str(harness / 'agentd_tests.rs'))}]\n"
              "mod temporal_consumer;\n")
    evidence.mkdir(parents=True, exist_ok=False)
    originals = evidence / "originals"
    originals.mkdir()
    for path, data in original.items():
        output = originals / path.relative_to(root)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)
    lock = codex / "Cargo.lock"
    if lock.exists():
        shutil.copyfile(lock, originals / "codex-rs/Cargo.lock")
    projected = []
    for name, source in copies.items():
        target = codex / name
        target.mkdir()
        for path in sorted(source.iterdir()):
            if path.name == "Cargo.toml" or path.suffix == ".rs":
                if path.is_symlink() or not path.is_file():
                    raise ValueError(f"projection must use regular source files: {path}")
                output = target / path.name
                shutil.copyfile(path, output)
                projected.append(output)
    for path, data in zip(files, [workspace, agentd, mount], strict=True):
        path.write_text(data)
    observed = projected + files + sorted(harness.glob("*.rs"))
    observed += [codex / "hepta-agentd/src" / name for name in [
        "cell_learning_source_policy.rs", "cell_learning_source_score.rs", "lib.rs",
    ]]
    manifest = {str(path.relative_to(root)): {"bytes": len(path.read_bytes()),
        "sha256": sha(path.read_bytes())} for path in observed}
    result = {
        "scope": "full-agentd-test-only-overlay-no-stubs",
        "workspace": str(root), "files": manifest,
        "canonical_manifests_changed_in_authoring_checkout": False,
        "lockfile_resolved": False, "rust_executed": False,
        "nextest_expression": "test(temporal_consumer_real_source_hold_and_next_task_policy)",
        "dependencies_added": "three existing local research crates, dev-only",
    }
    (evidence / "PREPARED_OVERLAY.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"prepared": str(evidence), "files": len(manifest),
                      "rust_executed": False}))


if __name__ == "__main__":
    main()
