"""Execute the complete Git-blob-bound original IndexedSnapshot implementation."""
import json
from pathlib import Path

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/memory_engram_expansion/manifest.json"
REVISION = "aa76d309903ba14918963855d06795622dceeb3d"
TREE = "9a58ec5ea74241a344ed69bfdf6b00328b11d722"
ORIGINAL_BLOB = "b67fe99f6437b2091be77511166496b25fddd8ac"
ORIGINAL_SHA256 = "047843b50f06595f195eb409ac05eaf3be03afe9d3d25962ed5d62311d48ab76"
TESTS_BLOB = "ddaa38caab02c57fa2ed0d67e651a6a041e486e7"
TESTS_SHA256 = "455bd2b3affc9bebf3c0b5b3d13f938f1588ef4341c98f5fad66fa1073ab182f"


def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.memory-engram-expansion-original.v1"
    assert (manifest["revision"], manifest["tree"]) == (REVISION, TREE)
    rows = manifest["retained_files"]
    assert [(row["original_path"], row["bytes"], row["git_blob"], row["sha256"]) for row in rows] == [
        ("codex-rs/hepta-memory-retrieval/src/engram.rs", 65794, ORIGINAL_BLOB, ORIGINAL_SHA256),
        ("codex-rs/hepta-memory-retrieval/src/engram_tests.rs", 92794, TESTS_BLOB, TESTS_SHA256),
    ]
    for row in rows:
        actual = identity(ROOT / row["fixture_path"])
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
    section = manifest["section"]
    assert (section["bytes"], section["git_blob"], section["sha256"]) == (
        1406, "9a04dc807ed90602b2861ed929881c0bc66145ce",
        "c19c0685389e39f665be02863ecb7d4d3ad7ee63a51f379115a2089aa07a81d8")
    actual = identity(ROOT / section["path"])
    assert all(actual[key] == section[key] for key in ("bytes", "sha256", "git_blob"))
    full = (ROOT / rows[0]["fixture_path"]).read_text()
    start = full.index(manifest["extraction"]["start"])
    end = full.index(manifest["extraction"]["end"], start)
    original = full[start:end].rstrip() + "\n"
    assert original == (ROOT / section["path"]).read_text()
    driver = (HERE / "memory_engram_expansion_oracle_driver.rs").read_text()
    assert driver.count("// ORIGINAL_INDEXED_SNAPSHOT") == 1
    return driver.replace("// ORIGINAL_INDEXED_SNAPSHOT", original), manifest


def compile_originals(work, rustc, report):
    rustc = Path(rustc)
    assert rustc.is_absolute() and rustc.is_file()
    generated, manifest = source()
    path = work / "original_oracle.rs"
    path.write_text(generated)
    report["original_source_authority"] = manifest
    report["original_scaffolding"] = manifest["scaffolding"]
    report["original_source"] = identity(path)
    report["inputs"][str(path)] = identity(path)["sha256"]
    tree = command(["git", "-C", ROOT, "rev-parse", REVISION + "^{tree}"],
                   work, "original-git-tree", report).read_text().strip()
    assert tree == TREE
    command(["git", "-C", ROOT, "merge-base", "--is-ancestor", REVISION, "HEAD"],
            work, "original-git-ancestor", report)
    report["original_git_sources"] = []
    for index, row in enumerate(manifest["retained_files"]):
        recorded = command(["git", "-C", ROOT, "cat-file", "blob",
                            REVISION + ":" + row["original_path"]],
                           work, f"original-git-source-{index}", report)
        actual = identity(recorded)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
        assert recorded.read_bytes() == (ROOT / row["fixture_path"]).read_bytes()
        report["original_git_sources"].append(actual)
        report["inputs"][str(recorded)] = actual["sha256"]
    version = command([rustc, "--version", "--verbose"], work, "rustc-version", report).read_text()
    assert version.splitlines()[0].split()[1] == "1.96.0", version
    sysroot = Path(command([rustc, "--print", "sysroot"], work, "rustc-sysroot", report).read_text().strip())
    paths = {rustc.resolve(strict=True), (sysroot / "bin/rustc").resolve(strict=True)}
    paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*rustc_driver*"))
    paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*LLVM*"))
    assert any("rustc_driver" in str(p) for p in paths)
    report["original_tool_inputs"] = {str(p): identity(p) for p in sorted(paths)}
    report["inputs"].update({str(p): identity(p)["sha256"] for p in paths})
    binaries = {}
    for name, opt, checks in (("checked", "0", "yes"), ("optimized", "2", "no")):
        binary = work / f"original-{name}"
        command([rustc, "--edition=2024", "--crate-name", "memory_engram_expansion_original",
                 "-C", f"opt-level={opt}", "-C", f"overflow-checks={checks}", path, "-o", binary],
                work, f"compile-{name}", report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries
