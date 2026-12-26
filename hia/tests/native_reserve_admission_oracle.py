"""Compile the original inline Reserve prefix and exact shared helpers."""
import json
from pathlib import Path

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/native_reserve_admission/manifest.json"


def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.native-reserve-admission-original.v1"
    assert manifest["revision"] == "900844e7d4873149ca658c6e90bf9ebdf608511e"
    assert manifest["tree"] == "b5b520122b9d717818b57b59cefa256d7b500836"
    blocks = {}
    for name, row in manifest["blocks"].items():
        path = ROOT / row["path"]
        actual = identity(path)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob")), path
        assert row["byte_end"] - row["byte_start"] == row["bytes"]
        assert row["source_path"] in manifest["sources"]
        blocks[name] = path.read_text()
    derived = manifest["derived_validator"]
    path = ROOT / derived["path"]
    assert all(identity(path)[key] == derived[key] for key in ("bytes", "sha256", "git_blob"))
    predicate = "".join(line[8:] if line.startswith("        ") else line
                        for line in blocks["predicate"].splitlines(keepends=True))
    expected = ("pub fn validate(request: &NativeRequest, maximum_in_flight: usize) -> Result<(), Error> {\n"
                + predicate + "    Ok(())\n}\n")
    assert path.read_text() == expected, "original predicate wrapper differs"
    original = ("use std::io::{self, Read, Write};\n" + blocks["request"]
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
        "The exact original inline predicate is only dedented and wrapped in validate; "
        "the original two helpers, NativeRequest fields and Error variants are byte-exact. "
        "The driver supplies full original UTF-8 strings, not truncated ABI prefixes. "
        "The generated oracle adds only Debug on Error and binary stdin/stdout plumbing."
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
        command([rustc, "--edition=2024", "--crate-name", "native_reserve_admission_original",
                 "-C", f"opt-level={opt}", "-C", f"overflow-checks={checks}",
                 source_path, "-o", binary], work, f"compile-{name}", report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries


MAIN = r"""
fn main() {
    let mut input = Vec::new();
    io::stdin().lock().read_to_end(&mut input).unwrap();
    let mut at = 0_usize;
    let mut output = io::BufWriter::new(io::stdout().lock());
    while at < input.len() {
        let mut words = [0_u64; 8];
        let header = &input[at..at + 64];
        at += 64;
        for (word, bytes) in words.iter_mut().zip(header.chunks_exact(8)) {
            *word = u64::from_le_bytes(bytes.try_into().unwrap());
        }
        assert_eq!(words[0], 1);
        assert_eq!(words[7], 0);
        let mut strings = Vec::new();
        for length in &words[1..5] {
            let length: usize = (*length).try_into().unwrap();
            assert!(length <= 65_536);
            strings.push(String::from_utf8(input[at..at + length].to_vec()).unwrap());
            at += length;
        }
        let mut strings = strings.into_iter();
        let request = NativeRequest {
            request_id: strings.next().unwrap(),
            principal_id: strings.next().unwrap(),
            payload_digest: strings.next().unwrap(),
            model: strings.next().unwrap(),
            worker_generation: words[5],
        };
        let status = match validate(&request, words[6].try_into().unwrap()) {
            Ok(()) => 0_u64,
            Err(Error::InvalidIdentity("native request")) => 1,
            Err(Error::InvalidIdentity("native principal")) => 2,
            Err(Error::InvalidDigest("native payload")) => 3,
            Err(Error::InvalidIdentity("native worker/model")) => 4,
            Err(Error::CapacityExceeded) => 5,
            Err(error) => panic!("unexpected original error: {error:?}"),
        };
        output.write_all(&status.to_le_bytes()).unwrap();
    }
    assert_eq!(at, input.len());
}
"""
