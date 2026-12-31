"""Execute the exact Git-blob-bound durable compaction retention loop."""
import json
from pathlib import Path

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/compact_retention/manifest.json"
REVISION = "47663e70cf1763a0d4e6d70abdaf4b3bbcac2637"
ORIGINAL_BLOB = "9b316ad9e10807819544411a41ae54f67d9fc0ac"
ORIGINAL_SHA256 = "672020db8368789b59c1a3b0c070240b9643a9ba22b8bcf8802dc4e40fb15ace"


def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.compact-retention-original.v1"
    assert manifest["revision"] == REVISION
    assert manifest["tree"] == "57d81a53d18407b4567e4a28c2564ce8be18eee9"
    assert manifest["source"]["git_blob"] == ORIGINAL_BLOB
    assert manifest["source"]["sha256"] == ORIGINAL_SHA256
    for path_key, row_key in [("fixture_path", "source"), ("section_path", "section"),
                              ("expression_path", "expression"), ("helper_path", "helper")]:
        actual = identity(ROOT / manifest[path_key])
        assert all(actual[key] == manifest[row_key][key] for key in ("bytes", "sha256", "git_blob"))
    full = (ROOT / manifest["fixture_path"]).read_text()
    start = full.index(manifest["extraction"]["start"])
    end = full.index(manifest["extraction"]["end"], start)
    section = full[start:end].rstrip() + "\n"
    assert section == (ROOT / manifest["section_path"]).read_text()
    fields = ["retained_inputs", "omitted_inputs", "retained_bytes", "retained_tokens",
              "live_source_bytes", "live_source_tokens"]
    expression = "{\n" + section + "    (" + ", ".join(fields) + ")\n}\n"
    assert expression == (ROOT / manifest["expression_path"]).read_text()
    helper_start = full.index("fn checked_add(left: u64, right: u64)")
    helper_end = full.index("\n}\n", helper_start) + 3
    helper = full[helper_start:helper_end]
    assert helper == (ROOT / manifest["helper_path"]).read_text()
    driver = (HERE / "compact_retention_oracle_driver.rs").read_text()
    assert driver.count("// ORIGINAL_LOOP_EXPRESSION") == 1
    assert driver.count("// ORIGINAL_CHECKED_ADD") == 1
    return driver.replace("// ORIGINAL_LOOP_EXPRESSION", expression).replace(
        "// ORIGINAL_CHECKED_ADD", helper), manifest


def compile_originals(work, rustc, report):
    rustc = Path(rustc)
    assert rustc.is_absolute() and rustc.is_file()
    generated, manifest = source()
    path = work / "original_oracle.rs"
    path.write_text(generated)
    report["original_source_authority"] = manifest
    report["original_scaffolding"] = (
        "Byte-exact original retention loop and checked_add helper. The standalone driver "
        "projects only input record IDs and byte/token fields read by that loop, with unique "
        "transport IDs and the exact protected membership supplied by the typed adapter. "
        "No fit/overflow/selection logic is implemented by the driver. Crate tests also execute "
        "the frozen expression with the actual production input, policy, StableId and error types."
    )
    report["original_source"] = identity(path)
    report["inputs"][str(path)] = identity(path)["sha256"]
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
        command([rustc, "--edition=2024", "--crate-name", "compact_retention_original",
                 "-C", f"opt-level={opt}", "-C", f"overflow-checks={checks}", path, "-o", binary],
                work, f"compile-{name}", report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries
