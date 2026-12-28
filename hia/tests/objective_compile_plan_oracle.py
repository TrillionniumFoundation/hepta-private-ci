"""Compile exact original Objective sorting and intrinsic-action statements."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/objective_compile_plan/manifest.json"
REVISION = "63c4a1cfb1d61daec1148fe003751e87c4a91ca7"
TREE = "da60658f59295809615bf4cb63e7f2f3aa141353"
MANIFEST_SHA256 = "10460ba0da556ae9903945453047eee287af4c5cdb6baa57f27e4210febc703e"


def source():
    assert hashlib.sha256(MANIFEST.read_bytes()).hexdigest() == MANIFEST_SHA256
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.objective-compile-plan-original.v1"
    assert (manifest["revision"], manifest["tree"]) == (REVISION, TREE)
    original = {}
    env = {**os.environ, "GIT_NO_LAZY_FETCH": "1"}
    tree = subprocess.run(["git", "--no-replace-objects", "rev-parse", REVISION + "^{tree}"],
                          cwd=ROOT, env=env, check=True, capture_output=True).stdout.decode().strip()
    assert tree == TREE
    for row in manifest["sources"]:
        path = ROOT / row["fixture_path"]
        observed = identity(path)
        assert all(observed[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
        actual = subprocess.run(
            ["git", "--no-replace-objects", "cat-file", "blob", REVISION + ":" + row["source_path"]],
            cwd=ROOT, env=env, check=True, capture_output=True).stdout
        assert actual == path.read_bytes(), row["source_path"]
        original[row["source_path"]] = actual
    sections = {}
    for row in manifest["extractions"]:
        path = ROOT / row["path"]
        observed = identity(path)
        assert all(observed[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
        assert path.read_bytes() == original[row["source_path"]][row["start_byte"]:row["end_byte"]]
        sections[path.name] = path.read_text()
    driver = (HERE / "objective_compile_plan_oracle_driver.rs").read_text()
    for marker, name in [
            ("ORDERING_HELPERS", "ordering_helpers.rs.inc"),
            ("COUNT_HELPER", "count_helper.rs.inc"),
            ("ABSTAIN_HELPER", "abstain_helper.rs.inc"),
            ("CANONICAL_SORT", "canonical_sort.rs.inc"),
            ("ACTION_OVERLAPS", "action_overlaps.rs.inc"),
            ("LEGAL_ACTIONS", "legal_actions.rs.inc")]:
        marker = "// ORIGINAL_" + marker
        assert driver.count(marker) == 1
        driver = driver.replace(marker, sections[name])
    return driver, manifest


def compile_originals(work, rustc, report):
    rustc = Path(rustc)
    assert rustc.is_absolute() and rustc.is_file()
    generated, manifest = source()
    path = work / "original_oracle.rs"
    path.write_text(generated)
    report["original_source_authority"] = manifest
    report["original_scaffolding"] = (
        "Byte-exact original sort/dedup statements, overlap iterator, intrinsic-action "
        "statements and ordering/count/abstain helpers. The standalone driver projects "
        "the validated ASCII StableId keys and class tags they read. It only encodes "
        "original result positions and ABI membership witnesses; no source validation, "
        "scalar feasibility, digest or whole-owner qualification is transferred. Owner "
        "tests separately include the full original compiler with complete production types."
    )
    report["inputs"][str(path)] = identity(path)["sha256"]
    report["original_source"] = identity(path)
    version = command([rustc, "--version", "--verbose"], work, "rustc-version", report).read_text()
    assert version.splitlines()[0].split()[1] == "1.96.0", version
    sysroot = Path(command([rustc, "--print", "sysroot"], work, "rustc-sysroot", report).read_text().strip())
    tool_inputs = {rustc.resolve(strict=True), (sysroot / "bin/rustc").resolve(strict=True)}
    tool_inputs.update(path.resolve(strict=True) for path in (sysroot / "lib").glob("*rustc_driver*"))
    tool_inputs.update(path.resolve(strict=True) for path in (sysroot / "lib").glob("*LLVM*"))
    assert any("rustc_driver" in str(path) for path in tool_inputs)
    report["original_tool_inputs"] = {str(path): identity(path) for path in sorted(tool_inputs)}
    report["inputs"].update({str(path): identity(path)["sha256"] for path in tool_inputs})
    binaries = {}
    for name, opt, checks in (("checked", "0", "yes"), ("optimized", "2", "no")):
        binary = work / ("original-" + name)
        command([rustc, "--edition=2024", "--crate-name", "objective_compile_plan_original",
                 "-C", "opt-level=" + opt, "-C", "overflow-checks=" + checks,
                 path, "-o", binary], work, "compile-" + name, report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries
