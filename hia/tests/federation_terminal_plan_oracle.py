"""Execute the byte-exact pre-migration federation terminal expressions."""
import json
from pathlib import Path

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/federation_terminal_plan/manifest.json"
REVISION = "bf2a4dcaccf34248cd1da43606d7b14b2b3bf6d4"
ORIGINAL_BLOB = "69cd87406922c03a67aa51ae29ab8ac1ee2ccd5f"
ORIGINAL_SHA256 = "2c4d51ce952e2a213190c713c2e43e252eff512cf24b34ed091292871a4df8d5"


def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.federation-terminal-plan-original.v1"
    assert manifest["revision"] == REVISION
    assert manifest["tree"] == "17bea794b8fe9e3c3551036877563f9312558910"
    assert manifest["source"]["git_blob"] == ORIGINAL_BLOB
    assert manifest["source"]["sha256"] == ORIGINAL_SHA256
    for path_key, row_key in [
            ("fixture_path", "source"), ("section_path", "section"),
            ("expression_path", "expression"), ("expiry_path", "expiry"),
            ("declarations_path", "declarations")]:
        actual = identity(ROOT / manifest[path_key])
        assert all(actual[key] == manifest[row_key][key]
                   for key in ("bytes", "sha256", "git_blob"))
    tests = manifest["original_tests"]
    actual_tests = identity(ROOT / tests["path"])
    assert all(actual_tests[key] == tests[key] for key in ("bytes", "sha256", "git_blob"))
    full = (ROOT / manifest["fixture_path"]).read_text()
    start = full.index(manifest["extraction"]["start"])
    end = full.index(manifest["extraction"]["end"], start)
    section = full[start:end]
    assert section == (ROOT / manifest["section_path"]).read_text()
    expiry = (ROOT / manifest["expiry_path"]).read_text().removesuffix("\n")
    assert full.count(expiry) == 1
    expression = ("{\n" + section
                  + "    (items, truncated_items, completeness, validity, " + expiry + ")\n}\n")
    assert expression == (ROOT / manifest["expression_path"]).read_text()
    constant = "pub const MAX_FEDERATED_RESULTS_V2: usize = 512;"
    assert constant in full
    enums = []
    for name in manifest["extraction"]["enum_names"]:
        pos = full.index("pub enum " + name + " {")
        begin = full.rfind("#[derive(", 0, pos)
        finish = full.index("\n}", pos) + 2
        enums.append(full[begin:finish] + "\n")
    declarations = constant + "\n\n" + "\n".join(enums)
    for name in manifest["extraction"]["encoding_functions"]:
        begin = full.index("const fn " + name + "(")
        finish = full.index("\n}", begin) + 2
        declarations += "\n" + full[begin:finish] + "\n"
    assert declarations == (ROOT / manifest["declarations_path"]).read_text()
    driver = (HERE / "federation_terminal_plan_oracle_driver.rs").read_text()
    assert driver.count("original_terminal_expression!()") == 1
    assert driver.count("// ORIGINAL_ENUM_DECLARATIONS") == 1
    return driver.replace("original_terminal_expression!()", expression).replace(
        "// ORIGINAL_ENUM_DECLARATIONS", declarations), manifest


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
        command([rustc, "--edition=2024", "--crate-name", "federation_terminal_original",
                 "-C", f"opt-level={opt}", "-C", f"overflow-checks={checks}", path, "-o", binary],
                work, f"compile-{name}", report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries
