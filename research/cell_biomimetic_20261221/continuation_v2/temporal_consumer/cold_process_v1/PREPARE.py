#!/usr/bin/env python3
"""Prepare only: exact test overlay in a new isolated full repository checkout.

No Rust, shell, subprocess, installer, network or lockfile resolver is called.
The canonical source inputs remain byte-identical; only the disposable workspace
gets the three existing dev-only research crates and private fixture test mount.
"""
import argparse
import difflib
import hashlib
import json
from pathlib import Path, PurePosixPath
import tomllib

BASE = "research/cell_biomimetic_20261221/continuation_v2/temporal_consumer"
COLD = BASE + "/cold_process_v1/"
RESEARCH = "research/seven_cell_audit_20261220_continuation/"
CRATES = {
    "candidate": RESEARCH + "rust_cell_head_candidate/",
    "admission": RESEARCH + "rust_cell_source_admission/",
    "temporal": RESEARCH + "rust_temporal_credit_durable/temporal/",
}
PACKAGES = ["codex-hepta-head-candidate-research", "codex-hepta-source-admission-research",
            "codex-hepta-temporal-durable-research"]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path, bound=8 * 1024 * 1024):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > bound:
        raise ValueError(f"bounded regular source required: {path}")
    return path.read_bytes()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"original fixture has drifted: {old[:100]!r}")
    return text.replace(old, new, 1)


def inputs(root, expected):
    here = Path(__file__).resolve().parent
    raw = read(here / "SOURCE_FREEZE.json")
    if digest(raw) != expected:
        raise ValueError("explicit source-freeze SHA differs")
    frozen = json.loads(raw)
    if frozen["schema"] != "hepta.temporal-cold.source-freeze.v1":
        raise ValueError("unknown frozen source profile")
    result = {}
    for relative, pin in frozen["files"].items():
        name = PurePosixPath(relative)
        if name.is_absolute() or str(name) != relative or any(x in (".", "..") for x in name.parts):
            raise ValueError("non-canonical input path")
        path = here / relative[len(COLD):] if relative.startswith(COLD) else root / relative
        data = read(path)
        if {"bytes": len(data), "sha256": digest(data)} != pin:
            raise ValueError(f"frozen source identity differs: {relative}")
        result[relative] = data
    return raw, result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--source-freeze-sha256", required=True)
    args = parser.parse_args()
    root = args.workspace.resolve(strict=True)
    evidence = args.evidence.absolute()
    if (evidence.exists() or evidence.is_symlink() or evidence == root or evidence in root.parents
            or evidence.parent.resolve(strict=True) != evidence.parent):
        raise ValueError("new isolated evidence directory required")
    raw_freeze, original = inputs(root, args.source_freeze_sha256)
    patch_paths = ["codex-rs/Cargo.toml", "codex-rs/hepta-agentd/Cargo.toml",
                   "codex-rs/hepta-agentd/src/predecision_input_tests.rs"]
    if any((root / "codex-rs" / key).exists() for key in CRATES):
        raise ValueError("isolated research crate projection already exists")
    workspace, agentd, mount = [original[p].decode() for p in patch_paths]
    if "mod temporal_consumer;" in mount:
        raise ValueError("old qualification mount is already present")
    workspace = replace(workspace, "members = [", 'members = [\n    "candidate",\n    "admission",\n    "temporal",')
    additions = "\n".join(f'{name} = {{ path = "../{directory}" }}'
                          for name, directory in zip(PACKAGES, CRATES, strict=True))
    agentd = replace(agentd, "[dev-dependencies]", "[dev-dependencies]\n" + additions)
    tomllib.loads(workspace)
    tomllib.loads(agentd)
    harness = evidence / "harness"
    harness_inputs = {Path(path).name: data for path, data in original.items()
                      if path.startswith(BASE + "/") and path.endswith(".rs")}
    if len(harness_inputs) != sum(path.startswith(BASE + "/") and path.endswith(".rs") for path in original):
        raise ValueError("harness basename collision")
    transformed = dict(harness_inputs)
    temporal = harness_inputs["temporal_fixture.rs"].decode()
    needle = "        let prepared = journal.prepare_action_publication(&handoff, &samples, pins.clone())?;"
    transformed["temporal_fixture.rs"] = replace(temporal, needle,
        "        super::cold_process::capture_original_inputs(root, &owners, &handoff, &samples, &pins)?;\n" + needle).encode()
    selector = harness_inputs["selection.rs"].decode()
    selector = replace(selector, "        let verifier = Arc::new(ArtifactSelectionVerifierV1::new(\n            ArtifactSelectionTrustV1 {",
                       "        let selection_trust = ArtifactSelectionTrustV1 {")
    selector = replace(selector, "            },\n            trust,\n        )?);",
        "            };\n        let verifier = Arc::new(ArtifactSelectionVerifierV1::new(selection_trust.clone(), trust)?);\n"
        "        super::cold_process::capture_selector_public(&case.root, &selection_trust, verifier.trust_digest())?;")
    transformed["selection.rs"] = selector.encode()
    transformed["source_fixture.rs"] = replace(harness_inputs["source_fixture.rs"].decode(),
        "        fs::remove_dir_all(&self.directory).unwrap();",
        "        // Qualification retention only: preserve the original owner, even on failure.\n"
        '        println!("retained_original_artifact_owner={}", self.directory.display());').encode()
    transformed["agentd_tests.rs"] += b'\n#[path = "cold_tests.rs"]\nmod cold_process;\n'
    mount += ("\n// Isolated independent-process qualification, full real Agentd.\n"
              f"#[path = {json.dumps(str(harness / 'agentd_tests.rs'), ensure_ascii=False)}]\nmod temporal_consumer;\n")
    patches = dict(zip(patch_paths, [workspace.encode(), agentd.encode(), mount.encode()], strict=True))
    evidence.mkdir(parents=True, exist_ok=False)
    write(evidence / "SOURCE_FREEZE.json", raw_freeze)
    output = {}
    for name, data in transformed.items():
        path = harness / name
        write(path, data)
        output[str(path)] = {"bytes":len(data), "sha256":digest(data)}
        if data != harness_inputs[name]:
            diff = "".join(difflib.unified_diff(harness_inputs[name].decode().splitlines(True), data.decode().splitlines(True),
                                              fromfile="original/" + name, tofile="overlay/" + name))
            write(evidence / "diffs" / (name + ".diff"), diff.encode())
    for directory, prefix in CRATES.items():
        for relative, data in original.items():
            if relative.startswith(prefix) and "/" not in relative[len(prefix):] and (relative.endswith(".rs") or relative.endswith("Cargo.toml")):
                path = root / "codex-rs" / directory / relative[len(prefix):]
                write(path, data)
                output[str(path)] = {"bytes":len(data), "sha256":digest(data)}
    for relative, data in patches.items():
        path = root / relative
        write(evidence / "originals" / relative, original[relative])
        if read(path) != original[relative]:
            raise ValueError("workspace source changed while preparing")
        path.write_bytes(data)
        output[str(path)] = {"bytes":len(data), "sha256":digest(data)}
        diff = "".join(difflib.unified_diff(original[relative].decode().splitlines(True), data.decode().splitlines(True),
                                          fromfile="original/" + relative, tofile="overlay/" + relative))
        write(evidence / "diffs" / (Path(relative).name + "." + digest(relative.encode())[:8] + ".diff"), diff.encode())
    write(evidence / "originals/codex-rs/Cargo.lock", original["codex-rs/Cargo.lock"])
    for relative, data in original.items():
        if relative in patches or relative == "codex-rs/Cargo.lock":
            continue
        source_path = Path(__file__).resolve().parent / relative[len(COLD):] if relative.startswith(COLD) else root / relative
        output[str(source_path)] = {"bytes":len(data), "sha256":digest(data)}
    result = dict(schema="hepta.temporal-cold.prepared-overlay.v1", workspace=str(root), evidence=str(evidence),
                  freeze_sha256=digest(raw_freeze), files=output, rust_executed=False, no_stubs=True,
                  production_dependency_change=False, original_three_local_dev_projections=PACKAGES)
    write(evidence / "PREPARED.json", (json.dumps(result, indent=2) + "\n").encode())
    print(json.dumps({"prepared":str(evidence),"files":len(output),"rust_executed":False}))


if __name__ == "__main__":
    main()
