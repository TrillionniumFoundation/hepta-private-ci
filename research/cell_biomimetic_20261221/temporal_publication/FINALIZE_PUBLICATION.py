#!/usr/bin/env python3
"""Finalize the already-tested, isolated A5b workspace; never rerun tests."""
import base64
import difflib
import gzip
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile
import time


def digest(data):
    return hashlib.sha256(data).hexdigest()


def relative(name):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ValueError("Unsafe relative path")
    return path


def main():
    inputs = json.load(sys.stdin)
    root = Path(inputs["workspace"]).resolve(strict=True)
    tested = root / "handoff_evidence/publication_round2"
    result = json.loads((tested / "RESULT.json").read_text())
    assert result["exit_code"] == 0 and result["all_gates_executed"]
    assert result["source_files_unchanged"]
    assert len(result["commands"]) == 2
    assert all(c["exit_code"] == 0 for c in result["commands"])
    assert result["commands"][1]["retained_bytes_unchanged"]
    manifest = json.loads((tested / "SOURCE_MANIFEST.json").read_text())
    before = {}
    for name, pin in manifest.items():
        data = (root / relative(name)).read_bytes()
        assert {"bytes": len(data), "sha256": digest(data)} == pin, name
        before[name] = data
    # A prior ambiguous launch was reconciled read-only: no finalization tree,
    # no Git directory, no archive, and no matching live process were present.
    final = root / "handoff_evidence/finalization"
    final.mkdir(exist_ok=False)
    (final / "FINALIZER_INPUTS.json").write_text(json.dumps(inputs, indent=2) + "\n")
    support_gzip = base64.b64decode(inputs["formatter_support_gzip_base64"])
    assert digest(support_gzip) == inputs["formatter_support_sha256"]
    support_bytes = gzip.decompress(support_gzip)
    support = json.loads(support_bytes)
    for name, content in support.items():
        path = root / relative(name)
        if path.exists():
            assert path.read_bytes() == content.encode(), name
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content.encode())
    assert not (root / ".git").exists(), "Use the original isolated workspace only"
    env = dict(os.environ)
    env["PATH"] = inputs["cargo_bin"] + os.pathsep + env["PATH"]
    env["RUSTUP_TOOLCHAIN"] = "1.96.0"
    env["CARGO_TARGET_DIR"] = str(root / "target")

    def git(*args):
        return subprocess.run(["git", *args], cwd=root, env=env,
                              check=True, capture_output=True)

    git("init", "-q")
    (root / ".git/info/exclude").write_text("/target/\n/handoff_evidence/\n")
    library = root / "codex-rs/temporal/lib.rs"
    actual_library = library.read_bytes()
    library.write_text(inputs["baseline_library"])
    added = {"codex-rs/temporal/" + name for name in (
        "handoff.rs", "handoff_tests.rs", "publication.rs",
        "publication_lineage.rs", "publication_fixture.rs", "publication_tests.rs")}
    tracked = sorted((set(manifest) | set(support)) - added)
    git("add", "--", *tracked)
    git("-c", "user.name=Hepta Qualification", "-c",
        "user.email=qualification@localhost", "-c", "commit.gpgsign=false",
        "commit", "-q", "-m", "Ephemeral formatting baseline; not published")
    library.write_bytes(actual_library)
    commands = []
    for label, argv in [
        ("fix", ["just", "fix", "-p", "codex-hepta-temporal-durable-research",
                 "--locked", "--offline"]),
        ("fmt", ["just", "fmt"]),
    ]:
        started = time.perf_counter()
        with (final / (label + ".stdout.txt")).open("wb") as stdout, \
                (final / (label + ".stderr.txt")).open("wb") as stderr:
            completed = subprocess.run(argv, cwd=root, env=env,
                                       stdout=stdout, stderr=stderr)
        commands.append({"argv": argv, "exit_code": completed.returncode,
                         "wall_seconds": time.perf_counter() - started})
        print(json.dumps(commands[-1]), flush=True)
        if completed.returncode:
            break
    after = {name: (root / name).read_bytes() for name in before}
    changed = sorted(name for name in before if before[name] != after[name])
    diff = "".join("".join(difflib.unified_diff(
        before[name].decode().splitlines(keepends=True),
        after[name].decode().splitlines(keepends=True),
        fromfile="as-tested/" + name, tofile="final/" + name)) for name in changed)
    (final / "FINALIZATION_DIFF.patch").write_text(diff)
    sources = {str(p.relative_to(root)): p.read_text()
               for p in sorted((root / "codex-rs/temporal").glob("*.rs"))}
    (final / "FINAL_SOURCE_FILES.json").write_text(json.dumps(sources, indent=2) + "\n")
    receipt = {"schema": "hepta.a5b.finalization.v1", "test_gate": "publication_round2",
               "tests_rerun_after_fix_fmt": False, "commands": commands,
               "changed_from_tested_snapshot": changed,
               "formatter_support_sha256": inputs["formatter_support_sha256"],
               "final_sources": {name: {"sha256": digest(text.encode()),
                                         "lines": len(text.splitlines())}
                                 for name, text in sources.items()}}
    (final / "RESULT.json").write_text(json.dumps(receipt, indent=2) + "\n")
    evidence = root / "handoff_evidence"
    archive_manifest = {str(p.relative_to(evidence)): {
        "bytes": p.stat().st_size, "sha256": digest(p.read_bytes())}
        for p in sorted(evidence.rglob("*")) if p.is_file()
        and p.name != "ARCHIVE_MANIFEST.json"}
    (evidence / "ARCHIVE_MANIFEST.json").write_text(
        json.dumps(archive_manifest, indent=2) + "\n")
    archive = root.parent / "A5B_PUBLICATION_EVIDENCE.tar.xz"
    with tarfile.open(archive, "x:xz") as tar:
        for path in sorted(evidence.rglob("*")):
            if path.is_file():
                tar.add(path, arcname=str(path.relative_to(evidence)), recursive=False)
    print(json.dumps({"archive": str(archive), "bytes": archive.stat().st_size,
                      "sha256": digest(archive.read_bytes()),
                      "changed": changed, "commands": commands,
                      "archived_files": len(archive_manifest)}), flush=True)
    if len(commands) != 2 or any(c["exit_code"] for c in commands):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
