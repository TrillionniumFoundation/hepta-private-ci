"""Compile the frozen original Dispatch predicate, type and shared helpers."""
import json
from pathlib import Path

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/native_dispatch_admission/manifest.json"


def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.native-dispatch-admission-original.v1"
    assert manifest["revision"] == "a33deef4920516731fd06d3256148daf31046211"
    assert manifest["tree"] == "c4818e5b48fd276b2247cc5c36f662e44551a1ff"
    blocks = {}
    for name, row in manifest["blocks"].items():
        path = ROOT / row["path"]
        actual = identity(path)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob")), path
        assert row["byte_end"] - row["byte_start"] == row["bytes"]
        assert row["source_path"] in manifest["sources"]
        blocks[name] = path.read_text()
    derived = {}
    for name in ("validator", "dispatch"):
        row = manifest["derived_" + name]
        path = ROOT / row["path"]
        assert all(identity(path)[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
        derived[name] = path.read_text()
    predicate = "".join(line[12:] if line.startswith(" " * 12) else line
                        for line in blocks["predicate"].splitlines(keepends=True))
    expected = ("pub fn validate(dispatch: &NativeDispatch) -> Result<(), Error> {\n"
                + predicate + "    Ok(())\n}\n")
    assert derived["validator"] == expected, "original predicate wrapper differs"
    assert blocks["dispatch"].count("    #[serde(default)]\n") == 14
    expected_type = "".join(line for line in blocks["dispatch"].splitlines(keepends=True)
                            if line != "    #[serde(default)]\n")
    assert derived["dispatch"] == expected_type, "standalone type differs"
    original = ("use std::io::{self, Read, Write};\n" + expected_type
                + "\n#[derive(Debug)]\n" + blocks["error"]
                + "\n" + blocks["helpers"] + "\n" + expected)
    return original + MAIN, manifest


def compile_originals(work, rustc, report):
    rustc = Path(rustc)
    assert rustc.is_absolute() and rustc.is_file(), "explicit Rust compiler required"
    generated, manifest = source()
    source_path = work / "original_oracle.rs"
    source_path.write_text(generated, encoding="utf-8")
    report["original_source"] = identity(source_path)
    report["original_source_authority"] = manifest
    report["original_scaffolding"] = (
        "The exact original Dispatch predicate is only dedented and wrapped in validate. "
        "Shared helpers and Error variants are exact. The NativeDispatch type only loses "
        "fourteen serde(default) attributes for standalone rustc; fields/types/order remain exact. "
        "The driver passes complete original UTF-8 strings and all Option values, not ABI prefixes. "
        "Only Error Debug and binary input/output plumbing are added."
    )
    version = command([rustc, "--version", "--verbose"], work, "rustc-version", report).read_text()
    assert version.splitlines()[0].split()[1] == "1.96.0", version
    sysroot_path = command([rustc, "--print", "sysroot"], work, "rustc-sysroot", report)
    sysroot = Path(sysroot_path.read_text().strip()).resolve(strict=True)
    paths = {rustc.resolve(strict=True), (sysroot / "bin/rustc").resolve(strict=True)}
    paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*rustc_driver*"))
    paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*LLVM*"))
    assert any("rustc_driver" in str(p) for p in paths)
    report["original_tool_inputs"] = {str(p): identity(p) for p in sorted(paths)}
    report["inputs"].update({str(p): identity(p)["sha256"] for p in paths})
    binaries = {}
    for name, opt, checks in (("checked", "0", "yes"), ("optimized", "2", "no")):
        binary = work / f"original-{name}"
        command([rustc, "--edition=2024", "--crate-name", "native_dispatch_admission_original",
                 "-C", f"opt-level={opt}", "-C", f"overflow-checks={checks}",
                 source_path, "-o", binary], work, f"compile-{name}", report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries


MAIN = r"""
fn word(input: &[u8], at: &mut usize) -> u64 {
    let value = u64::from_le_bytes(input[*at..*at + 8].try_into().unwrap());
    *at += 8;
    value
}

fn main() {
    let mut input = Vec::new();
    io::stdin().lock().read_to_end(&mut input).unwrap();
    let mut at = 0_usize;
    let mut output = io::BufWriter::new(io::stdout().lock());
    while at < input.len() {
        assert_eq!(word(&input, &mut at), 1);
        assert_eq!(word(&input, &mut at), 0);
        let mut strings = Vec::new();
        for index in 0..13 {
            let present = word(&input, &mut at);
            let length: usize = word(&input, &mut at).try_into().unwrap();
            assert!(present <= 1 && length <= 65_536);
            if present == 0 {
                assert!(index >= 3 && length == 0);
                strings.push(None);
            } else {
                strings.push(Some(String::from_utf8(input[at..at + length].to_vec()).unwrap()));
                at += length;
            }
        }
        let mut numbers = Vec::new();
        for _ in 0..4 {
            let present = word(&input, &mut at);
            let value = word(&input, &mut at);
            assert!(present <= 1);
            if present == 0 {
                assert_eq!(value, 0);
                numbers.push(None);
            } else {
                numbers.push(Some(value));
            }
        }
        let mut strings = strings.into_iter();
        let mut numbers = numbers.into_iter();
        let dispatch = NativeDispatch {
            thread_id: strings.next().unwrap().unwrap(),
            model_provider: strings.next().unwrap().unwrap(),
            context_digest: strings.next().unwrap().unwrap(),
            owner_context_digest: strings.next().unwrap(),
            codex_payload_digest: strings.next().unwrap(),
            codex_request_digest: strings.next().unwrap(),
            app_server_version: strings.next().unwrap(),
            protocol_id: strings.next().unwrap(),
            codex_source_admission_digest: strings.next().unwrap(),
            codex_home_digest: strings.next().unwrap(),
            codex_session_id: strings.next().unwrap(),
            codex_revocation_head_sha256: strings.next().unwrap(),
            codex_authority_witness_sha256: strings.next().unwrap(),
            codex_connection_id: numbers.next().unwrap(),
            codex_deadline_ms: numbers.next().unwrap(),
            codex_authority_epoch: numbers.next().unwrap(),
            codex_revocation_revision: numbers.next().unwrap(),
        };
        let status = match validate(&dispatch) {
            Ok(()) => 0_u64,
            Err(Error::InvalidIdentity("native thread")) => 1,
            Err(Error::InvalidIdentity("native provider")) => 2,
            Err(Error::InvalidDigest("native context")) => 3,
            Err(Error::InvalidDigest("native owner context")) => 4,
            Err(Error::InvalidIdentity("native codex dispatch binding")) => 5,
            Err(Error::InvalidIdentity("native codex extended dispatch binding")) => 6,
            Err(Error::InvalidIdentity("native codex authority frontier binding")) => 7,
            Err(Error::InvalidDigest("native codex payload")) => 8,
            Err(Error::InvalidDigest("native codex request")) => 9,
            Err(Error::InvalidIdentity("native app server version")) => 10,
            Err(Error::InvalidIdentity("native app server protocol")) => 11,
            Err(Error::InvalidDigest("native codex source admission")) => 12,
            Err(Error::InvalidDigest("native codex home")) => 13,
            Err(Error::InvalidIdentity("native codex connection")) => 14,
            Err(Error::InvalidIdentity("native codex session")) => 15,
            Err(Error::InvalidIdentity("native codex deadline")) => 16,
            Err(Error::InvalidIdentity("native codex authority epoch")) => 17,
            Err(Error::InvalidIdentity("native codex revocation revision")) => 18,
            Err(Error::InvalidDigest("native codex revocation head")) => 19,
            Err(Error::InvalidDigest("native codex authority witness")) => 20,
            Err(error) => panic!("unexpected original error: {error:?}"),
        };
        output.write_all(&status.to_le_bytes()).unwrap();
    }
    assert_eq!(at, input.len());
}
"""
