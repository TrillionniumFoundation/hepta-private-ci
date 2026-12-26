"""Frozen Rust numerical recurrence; receipt/digest equivalence needs real typed tests."""
import json
from pathlib import Path

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/ndu_recursive/manifest.json"
ORIGINALS = {
    "recursive": "8f5b71cbbc217d4b07a0d4797944eedf5d3c3bd3884cd6fbcb304a48318102fb",
    "fixed": "007836841eef7c7ddc6bf2a5d0aff56648e5c617431aa2e04c40e708caaf3aa7",
    "types": "f779edacd5aea64356628e9bb23d51ae13b0f163f0e1b211044b3a37a20cb3bc",
    "error": "50a142b1ea19ff5edb0b2780ccec30c2f9231afc43a4cad09dc6480ebbdb4beb",
    "tests": "485d0ffd50141e69e656d584270a626a562c876e9e1d52e22f98be8a1df73187",
}


def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.ndu-recursive-original.v1"
    assert manifest["revision"] == "b58586d0a0902236ce92f7ef057b3f4f15a2dd63"
    assert manifest["tree"] == "76c3b956dfa9bd8e39963c2acf8c01ea7b18b49e"
    assert set(manifest["files"]) == set(ORIGINALS)
    originals = {}
    for name, row in manifest["files"].items():
        path = ROOT / row["path"]
        assert path.resolve().is_relative_to(MANIFEST.parent.resolve())
        actual = identity(path)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
        assert actual["sha256"] == ORIGINALS[name]
        originals[name] = path.read_bytes()
    blocks = {}
    assert set(manifest["blocks"]) == {"evaluate", "multiply", "backward", "error", "scale", "half_scale"}
    for name, row in manifest["blocks"].items():
        path = ROOT / row["path"]
        assert path.resolve().is_relative_to(MANIFEST.parent.resolve())
        actual = identity(path)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
        assert row["source_path"] == manifest["files"][row["file"]]["source_path"]
        block = originals[row["file"]][row["byte_start"]:row["byte_end"]]
        assert block == path.read_bytes() and len(block) == row["bytes"]
        blocks[name] = block.decode()
    generated = (
        "use std::io::{self, Read, Write};\n"
        "#[allow(dead_code)]\nmod original_types {\n" + originals["types"].decode() + "\n}\n"
        "#[allow(dead_code)]\nmod original_error {\n" + originals["error"].decode() + "\n}\n"
        "use original_types::FixedQ32;\nuse original_error::NduError;\n"
        + blocks["error"] + blocks["scale"] + blocks["half_scale"] + blocks["multiply"]
        + SCAFFOLD + blocks["backward"]
        + "    Ok((values, projection_count))\n}\n" + MAIN
    )
    assert "struct Digest32" not in generated and "evidence_digest:" not in generated
    return generated, manifest


def compile_originals(work, rustc, report):
    rustc = Path(rustc)
    assert rustc.is_absolute() and rustc.is_file(), "explicit Rust compiler required"
    generated, manifest = source()
    path = work / "original_oracle.rs"
    path.write_text(generated, encoding="utf-8")
    report["original_source"] = identity(path)
    report["inputs"][str(path)] = identity(path)["sha256"]
    report["original_source_authority"] = manifest
    report["original_scaffolding"] = (
        "Exact FixedQ32 and NduError modules, exact original multiply and backward block. "
        "NumericPath/NumericEvent carry only numeric fields read by the block; no Digest32 "
        "replacement, receipt digest, authority or provenance equivalence is claimed."
    )
    version = command([rustc, "--version", "--verbose"], work, "rustc-version", report).read_text()
    assert version.splitlines()[0].split()[1] == "1.96.0", version
    host = next(line.removeprefix("host: ") for line in version.splitlines() if line.startswith("host: "))
    resolved = command([rustc, "--print", "sysroot"], work, "rustc-sysroot", report)
    sysroot = Path(resolved.read_text().strip()).resolve(strict=True)
    tools = {rustc.resolve(strict=True), (sysroot / "bin/rustc").resolve(strict=True)}
    tools.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*rustc_driver*"))
    tools.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*LLVM*"))
    standard = list((sysroot / "lib/rustlib" / host / "lib").glob("*.rlib"))
    assert standard and any("rustc_driver" in str(p) for p in tools)
    tools.update(p.resolve(strict=True) for p in standard)
    report["original_tool_inputs"] = {str(p): identity(p) for p in sorted(tools)}
    report["inputs"].update({str(p): identity(p)["sha256"] for p in tools})
    binaries = {}
    for name, opt, checks in (("checked", "0", "yes"), ("optimized", "2", "no")):
        binary = work / f"original-{name}"
        command([rustc, "--edition=2024", "--crate-name", "ndu_recursive_original",
                 "-C", f"opt-level={opt}", "-C", f"overflow-checks={checks}",
                 path, "-o", binary], work, f"compile-{name}", report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries


SCAFFOLD = """
struct NumericEvent {
    instant: FixedQ32,
    discount: FixedQ32,
}
struct NumericPath {
    terminal: FixedQ32,
    lower: FixedQ32,
    upper: FixedQ32,
    events: Vec<NumericEvent>,
}
fn evaluate_numeric(path: &NumericPath) -> Result<(Vec<FixedQ32>, u32), RecursiveUtilityError> {
"""

MAIN = r"""
fn main() {
    let mut input = Vec::new();
    io::stdin().lock().read_to_end(&mut input).unwrap();
    let mut at = 0_usize;
    let mut output = io::BufWriter::new(io::stdout().lock());
    while at < input.len() {
        let mut words = [0_u64; 8];
        for (word, raw) in words.iter_mut().zip(input[at..at + 64].chunks_exact(8)) {
            *word = u64::from_le_bytes(raw.try_into().unwrap());
        }
        assert_eq!(words[0], 1);
        assert!((1..=512).contains(&words[1]));
        assert_eq!(&words[5..8], &[0, 0, 0]);
        let n: usize = words[1].try_into().unwrap();
        let end = at + 64 + n * 16;
        assert!(end <= input.len());
        let terminal = FixedQ32::from_raw(words[2] as i64);
        let lower = FixedQ32::from_raw(words[3] as i64);
        let upper = FixedQ32::from_raw(words[4] as i64);
        assert!(lower < upper && terminal >= lower && terminal <= upper);
        let mut events = Vec::with_capacity(n);
        for pair in input[at + 64..end].chunks_exact(16) {
            let instant = FixedQ32::from_raw(i64::from_le_bytes(pair[..8].try_into().unwrap()));
            let discount = FixedQ32::from_raw(i64::from_le_bytes(pair[8..].try_into().unwrap()));
            assert!(instant >= lower && instant <= upper);
            assert!(discount >= FixedQ32::ZERO && discount <= FixedQ32::ONE);
            events.push(NumericEvent { instant, discount });
        }
        let path = NumericPath { terminal, lower, upper, events };
        let (values, projections) = evaluate_numeric(&path)
            .expect("canonical bounded recurrence must not fail arithmetic");
        assert_eq!(values.len(), n + 1);
        for word in [words[1], u64::from(projections)] {
            output.write_all(&word.to_le_bytes()).unwrap();
        }
        for value in values {
            output.write_all(&value.raw().to_le_bytes()).unwrap();
        }
        at = end;
    }
    assert_eq!(at, input.len());
    output.flush().unwrap();
}
"""
