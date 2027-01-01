"""Execute the frozen production tick methods, never a Python state-machine oracle."""
import json
from pathlib import Path
from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/supervisor_lifecycle/manifest.json"
REVISION = "8005ef6c0433a18e2977fb4e70a38b16fa60e3c1"
PINS = {
    "tick": ("22172d21a28075bb8cc2b7274687e60b51b0be18", "66e5d5387d32e4666c1a87a7cab4c138adebd4543cebcd793fc55ef484fdfa75"),
    "runtime": ("041be7a8c0606a826ea8b633975b9fa9a25993c5", "671b3bb123ac3278279bc892a75c99051b510ba21284ad0de6ba5277d9c6601f"),
}

def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.supervisor-lifecycle-original.v1"
    assert manifest["revision"] == REVISION
    assert manifest["tree"] == "44407084879bc60ff32aafb9b4dc6d1a5d9146f6"
    for name, row in manifest["sources"].items():
        actual = identity(ROOT / row["fixture_path"])
        assert (row["git_blob"], row["sha256"]) == PINS[name]
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
    tick = (ROOT / manifest["sources"]["tick"]["fixture_path"]).read_text()
    runtime = (ROOT / manifest["sources"]["runtime"]["fixture_path"]).read_text()
    sections = {
        "tick_runtime": tick[tick.index("    fn tick_runtime("):tick.index("    fn finalize_exit(")].rstrip() + "\n",
        "finalize_exit": tick[tick.index("    fn finalize_exit("):tick.index("    fn push_logs(")].rstrip() + "\n",
        "restart_ready": tick[tick.index("        if slot.runtime.is_none()") + 11:tick.index("\n        {\n", tick.index("        if slot.runtime.is_none()"))].rstrip() + "\n",
        "deadline": runtime[runtime.index("pub(crate) fn deadline("):runtime.index("\npub(crate) fn bounded_message(")].rstrip() + "\n",
    }
    driver = (HERE / "supervisor_lifecycle_oracle_driver.rs").read_text()
    for name, text in sections.items():
        row = manifest["sections"][name]
        path = ROOT / row["fixture_path"]
        actual = identity(path)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
        assert path.read_text() == text
        marker = "// ORIGINAL_" + name.upper()
        assert driver.count(marker) == 1
        driver = driver.replace(marker, text)
    return driver, manifest

def compile_originals(work, rustc, report):
    rustc = Path(rustc)
    assert rustc.is_absolute() and rustc.is_file()
    generated, manifest = source()
    path = work / "original_oracle.rs"
    path.write_text(generated)
    report["original_source_authority"] = manifest
    report["original_scaffolding"] = (
        "Unedited complete tick_runtime/finalize_exit methods, exact pending-restart expression "
        "and Instant deadline helper. Recording effect owners return successful typed receipts; "
        "the driver projects action codes from actual effect calls and returned outcomes. "
        "It does not implement lifecycle decisions. Per-stage input projection supplies only "
        "owner observations available at that continuation. Driver/CAS/journal failure semantics "
        "remain qualified by the unchanged real consumer tests, not these recording effects."
    )
    report["original_source"] = identity(path)
    report["inputs"][str(path)] = identity(path)["sha256"]
    version = command([rustc, "--version", "--verbose"], work, "rustc-version", report).read_text()
    assert version.splitlines()[0].split()[1] == "1.96.0", version
    sysroot = Path(command([rustc, "--print", "sysroot"], work, "rustc-sysroot", report).read_text().strip())
    tools = {rustc.resolve(strict=True), (sysroot / "bin/rustc").resolve(strict=True)}
    tools.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*rustc_driver*"))
    tools.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*LLVM*"))
    assert any("rustc_driver" in str(p) for p in tools)
    report["original_tool_inputs"] = {str(p): identity(p) for p in sorted(tools)}
    report["inputs"].update({str(p): identity(p)["sha256"] for p in tools})
    binaries = {}
    for name, opt, checks in (("checked", "0", "yes"), ("optimized", "2", "no")):
        binary = work / f"original-{name}"
        command([rustc, "--edition=2024", "--crate-name", "supervisor_lifecycle_original",
                 "-C", f"opt-level={opt}", "-C", f"overflow-checks={checks}", path, "-o", binary],
                work, "compile-" + name, report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries
