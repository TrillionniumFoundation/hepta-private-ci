"""Compile exact original prompt request validation with real Vec inputs."""
import hashlib
import json
from pathlib import Path

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/prompt_request_admission/manifest.json"
BLOCKS = ("constants", "candidate_type", "request_type", "error_type", "validator",
          "digest_type", "digest_zero", "digest_from_array", "digest_is_zero",
          "digest_debug", "digest_display")

SCAFFOLD = r"""
use std::fmt;
// Only uninspected candidate identifiers/gain use storage-only scaffolding.
// The original request and candidate declarations, real Vec and every executed
// comparison are retained. Typed crate tests separately use all real types.
type StableId = String;
type FixedQ32 = i64;
"""

EVALUATE = r"""
pub fn evaluate(words: [u64; 16]) -> u64 {
    assert_eq!(words[0], 1);
    assert_eq!(words[1], 1);
    assert_eq!([words[5], words[14], words[15]], [0; 3]);
    let digest = |start: usize| {
        let mut raw = [0; 32];
        for (index, word) in words[start..start + 4].iter().enumerate() {
            raw[index * 8..index * 8 + 8].copy_from_slice(&word.to_le_bytes());
        }
        Digest32::from_array(raw)
    };
    let count = usize::try_from(words[2]).expect("original Vec length");
    assert!(count <= 4097, "bounded real-Vec corpus only");
    let candidate = PromptCandidate {
        candidate_id: "oracle.candidate".to_owned(),
        factor_id: "oracle.factor".to_owned(),
        realization_id: "oracle.realization".to_owned(),
        admitted: true,
        legal: true,
        expected_gain: 1_i64 << 32,
        cost: 1,
        registry_digest: digest(10),
        support_digest: Digest32::from_array([1; 32]),
    };
    let request = OptimizationRequest {
        decision_id: "oracle.decision".to_owned(),
        objective_digest: digest(6),
        registry_snapshot_digest: digest(10),
        budget: words[4],
        maximum_selected: usize::try_from(words[3]).expect("original usize selection"),
        candidates: vec![candidate; count],
    };
    assert_eq!(request.candidates.len(), count);
    match validate_request(&request) {
        Ok(()) => 0,
        Err(Error::CandidateLimitExceeded) => 1,
        Err(Error::SelectionLimitExceeded) => 2,
        Err(Error::BudgetLimitExceeded) => 3,
        Err(Error::EmptyDigest("objective")) => 4,
        Err(Error::EmptyDigest("registry snapshot")) => 5,
        other => panic!("unexpected original validator result: {other:?}"),
    }
}
"""


def derive(blocks):
    assert set(blocks) == set(BLOCKS)
    digest = (blocks["digest_type"] + "\nimpl Digest32 {\n"
              + blocks["digest_zero"] + blocks["digest_from_array"]
              + blocks["digest_is_zero"] + "}\n"
              + blocks["digest_debug"] + blocks["digest_display"])
    return (SCAFFOLD + digest
            + "\n".join(blocks[name] for name in
                        ("constants", "candidate_type", "request_type", "error_type", "validator"))
            + EVALUATE)


def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.prompt-request-admission-original.v1"
    assert manifest["revision"] == "feea324da4e46b22af16614e10872a248b11800a"
    assert manifest["tree"] == "bef9c475d7cd8b5412109e5d3779c7e67c0e12fc"
    originals = {}
    for name, row in manifest["files"].items():
        path = ROOT / row["path"]
        assert all(identity(path)[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
        originals[name] = path.read_bytes()
    blocks = {}
    for name, row in manifest["blocks"].items():
        raw = originals[row["file"]][row["byte_start"]:row["byte_end"]]
        assert len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"]
        assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == row["git_blob"]
        blocks[name] = raw.decode("utf-8")
    for row in manifest["typed_fixtures"]:
        path = ROOT / row["path"]
        raw = path.read_bytes()
        expected = originals[row["file"]][row["byte_start"]:row["byte_end"]]
        assert raw == expected, "typed fixture is not the original source slice"
        assert all(identity(path)[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
    original = derive(blocks)
    for key in ("derived_original", "oracle_main"):
        row = manifest[key]
        assert all(identity(ROOT / row["path"])[name] == row[name] for name in ("bytes", "sha256", "git_blob"))
    assert (ROOT / manifest["derived_original"]["path"]).read_text() == original
    main = (ROOT / manifest["oracle_main"]["path"]).read_text()
    return "#[allow(dead_code)]\nmod original {\n" + original + "\n}\n" + main, manifest


def compile_originals(work, rustc, report):
    rustc = Path(rustc)
    assert rustc.is_absolute() and rustc.is_file(), "explicit Rust compiler required"
    generated, manifest = source()
    source_path = work / "original_oracle.rs"
    source_path.write_text(generated, encoding="utf-8")
    report["original_source"] = identity(source_path)
    report["original_source_authority"] = manifest
    report["original_scaffolding"] = manifest["scaffolding"]
    version = command([rustc, "--version", "--verbose"], work, "rustc-version", report).read_text()
    assert version.splitlines()[0].split()[1] == "1.96.0", version
    sysroot_path = command([rustc, "--print", "sysroot"], work, "rustc-sysroot", report)
    sysroot = Path(sysroot_path.read_text().strip()).resolve(strict=True)
    paths = {rustc.resolve(strict=True), (sysroot / "bin/rustc").resolve(strict=True)}
    paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*rustc_driver*"))
    paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*LLVM*"))
    assert any("rustc_driver" in str(path) for path in paths)
    report["original_tool_inputs"] = {str(path): identity(path) for path in sorted(paths)}
    report["inputs"].update({str(path): identity(path)["sha256"] for path in paths})
    binaries = {}
    for name, opt, checks in (("checked", "0", "yes"), ("optimized", "2", "no")):
        binary = work / f"original-{name}"
        command([rustc, "--edition=2024", "--crate-name", "prompt_request_admission_original",
                 "-C", f"opt-level={opt}", "-C", f"overflow-checks={checks}",
                 source_path, "-o", binary], work, f"compile-{name}", report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries
