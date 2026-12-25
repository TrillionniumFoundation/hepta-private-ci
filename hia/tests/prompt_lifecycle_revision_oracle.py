"""Compile unchanged prompt lifecycle preflight and Revision::next from frozen Rust."""

import hashlib
import json
from pathlib import Path
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[2]
REVISION = "a9858fa6b02fef35553b98f3fa9eda5cd0aa4dd9"
EXPECTED = (
    ("codex-rs/hepta-prompt-registry/src/lib.rs",
     "hia/tests/fixtures/prompt_registry_original.rs.txt", 36250,
     "0fb1d27852e5cb88514bfb2d814098b19d69dd1efd9497fe00281bbef6b15e9c"),
    ("codex-rs/hepta-types/src/identity.rs",
     "hia/tests/fixtures/prompt_revision_identity_original.rs.txt", 14230,
     "54ff6e702ba06745586ca54b04cf7464e03e6b1b3fe59335daae8d00f9b9a559"),
)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def file_digest(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def frozen_source():
    path = ROOT / "hia/tests/fixtures/prompt_lifecycle_revision_original.manifest.json"
    manifest = json.loads(path.read_bytes())
    require(manifest["schema"] == "codex.hia.prompt-lifecycle-original.v1"
            and manifest["revision"] == REVISION, "original authority changed")
    sources, inventory, bindings = {}, [], {str(path): file_digest(path)}
    for source_path, fixture, size, sha in EXPECTED:
        raw = (ROOT / fixture).read_bytes()
        require(len(raw) == size and digest(raw) == sha, "frozen Rust bytes changed")
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        inventory.append(dict(path=source_path, fixture=fixture, bytes=size,
                              sha256=sha, git_blob=blob))
        sources[source_path] = raw.decode()
        bindings[str(ROOT / fixture)] = sha
    require(manifest["files"] == inventory, "original inventory changed")
    return sources, manifest, bindings


def selected_blocks(sources):
    blocks, receipts = {}, {}
    registry, identity = (sources[row[0]] for row in EXPECTED)

    def select(name, source, source_path, start, end, within=None):
        region = source if within is None else within
        require(region.count(start) == 1, "ambiguous original start: " + name)
        begin = region.index(start)
        block = region[begin:region.index(end, begin)]
        require(block and source.count(block) == 1, "ambiguous original block: " + name)
        offset = source.index(block)
        blocks[name] = block
        receipts[name] = dict(path=source_path, start_byte=len(source[:offset].encode()),
                              bytes=len(block.encode()), sha256=digest(block.encode()),
                              first_line=source[:offset].count("\n") + 1)

    select("lifecycle", registry, EXPECTED[0][0],
           "#[derive(Clone, Copy, Debug, Eq, PartialEq)]\npub enum Lifecycle {",
           "\n#[derive(Clone, Copy, Debug, Eq, Ord")
    for name, next_name in (("retire", "revoke_factor_governed"), ("revoke", "factor")):
        start = registry.index("    pub(crate) fn " + name + "_factor_governed(")
        end = registry.index("\n    pub", start + 10)
        select(name, registry, EXPECTED[0][0], "        if reason_digest.is_zero()",
               "        let Some(factor) = self.factors.get_mut(factor_id)",
               registry[start:end])
    select("next_revision", registry, EXPECTED[0][0],
           "    fn next_revision(&self)", "    fn commit_revision(")
    select("revision_type", identity, EXPECTED[1][0],
           "macro_rules! monotonic_identity {", "monotonic_identity!(Generation);")
    return blocks, receipts


PRELUDE = r"""
use std::collections::BTreeMap;
use std::io::{Read, Write};
type StableId = String;
#[derive(Clone, Copy)]
struct Digest32(bool);
impl Digest32 { fn is_zero(self) -> bool { !self.0 } }
#[derive(Debug)]
enum IdentityError { Zero, Overflow }
#[derive(Debug)]
enum Error {
    EmptyDigest(&'static str), FactorNotFound(String), InvalidTransition, RevisionOverflow
}
struct Factor { lifecycle: Lifecycle, content_digest: Digest32 }
struct Oracle { factors: BTreeMap<StableId, Factor>, revision: Revision }
"""

EPILOGUE = r"""
fn observe(raw: &[u8]) -> Vec<u8> {
    let words: [u64; 7] = std::array::from_fn(|i| {
        u64::from_le_bytes(raw[i * 8..i * 8 + 8].try_into().unwrap())
    });
    assert!(words[0] == 1 && words[1] <= 2 && words[2] <= 1
            && words[3] <= 3 && words[4] != 0 && words[5] <= 1);
    assert!(words[2] != 0 || words[3] == 0);
    assert!(words[1] != 0 || words[6] == 0);
    assert!(words[1] != 2 || (words[2] == 0 && words[3] == 0
                            && words[5] == 0 && words[6] == 0));
    let factor_id = String::from("factor");
    let mut factors = BTreeMap::new();
    if words[2] == 1 {
        let lifecycle = match words[3] {
            0 => Lifecycle::Draft, 1 => Lifecycle::Admitted,
            2 => Lifecycle::Retired, 3 => Lifecycle::Revoked, _ => unreachable!()
        };
        factors.insert(factor_id.clone(), Factor {
            lifecycle, content_digest: Digest32(true)
        });
    }
    let oracle = Oracle { factors, revision: Revision::new(words[4]).unwrap() };
    let result = match words[1] {
        0 => oracle.retire(&factor_id, Digest32(words[5] == 1)),
        1 => oracle.revoke(&factor_id, Digest32(words[5] == 1), words[6]),
        2 => oracle.next_revision(),
        _ => unreachable!(),
    };
    let (status, next) = match result {
        Ok(revision) => (0_u64, revision.get()),
        Err(Error::EmptyDigest(label)) => {
            assert_eq!(label, if words[1] == 0 { "retirement reason" }
                             else { "revocation reason" });
            (1, 0)
        }
        Err(Error::FactorNotFound(id)) => { assert_eq!(id, factor_id); (2, 0) }
        Err(Error::InvalidTransition) => (3, 0),
        Err(Error::RevisionOverflow) => (4, 0),
    };
    let mut output = Vec::with_capacity(72);
    output.extend_from_slice(&status.to_le_bytes());
    output.extend_from_slice(&next.to_le_bytes());
    output.extend_from_slice(raw);
    output
}
fn main() {
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    assert!(!input.is_empty() && input.len() % 56 == 0);
    let stdout = std::io::stdout();
    let mut output = std::io::BufWriter::new(stdout.lock());
    for raw in input.chunks_exact(56) { output.write_all(&observe(raw)).unwrap(); }
    output.flush().unwrap();
}
"""


def generated_source(sources):
    blocks, receipts = selected_blocks(sources)
    retire = ("    fn retire(&self, factor_id: &StableId, reason_digest: Digest32)"
              " -> Result<Revision, Error> {\n" + blocks["retire"]
              + "        Ok(next_revision)\n    }\n")
    revoke = ("    fn revoke(&self, factor_id: &StableId, reason_digest: Digest32,"
              " cutoff_unix_ms: u64) -> Result<Revision, Error> {\n" + blocks["revoke"]
              + "        Ok(next_revision)\n    }\n")
    text = (PRELUDE + blocks["lifecycle"] + blocks["revision_type"]
            + "monotonic_identity!(Revision);\nimpl Oracle {\n"
            + blocks["next_revision"] + retire + revoke + "}\n" + EPILOGUE)
    require(all(block in text for block in blocks.values()), "original statements changed")
    return text, receipts


def build_original(work, report, rustc_name):
    sources, manifest, bindings = frozen_source()
    rustc = Path(rustc_name).resolve(strict=True)
    version = subprocess.check_output([str(rustc), "-vV"], text=True)
    sysroot = Path(subprocess.check_output([str(rustc), "--print", "sysroot"], text=True).strip())
    libdir = Path(subprocess.check_output([str(rustc), "--print", "target-libdir"], text=True).strip())
    compiler_paths = [rustc, *sorted(libdir.glob("*.rlib")), *sorted(libdir.glob("*.so")),
                      *sorted((sysroot / "lib").glob("librustc_driver*"))]
    require(len(compiler_paths) > 2, "Rust compiler and standard library identity unavailable")
    compiler_inputs = {str(path): file_digest(path) for path in compiler_paths}
    text, receipts = generated_source(sources)
    main, binary = work / "original.rs", work / "original"
    main.write_text(text)
    command = [str(rustc), "--edition=2024", "-Awarnings", "-C", "overflow-checks=yes",
               str(main), "-o", str(binary)]
    result = subprocess.run(command, capture_output=True, timeout=180)
    (work / "rustc.stdout").write_bytes(result.stdout)
    (work / "rustc.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "frozen Rust compilation failed: " + result.stderr.decode())
    bindings.update(compiler_inputs)
    bindings.update({str(main): file_digest(main), str(binary): file_digest(binary)})
    report["original_compilation"] = dict(
        authority=manifest, selected_blocks=receipts, rustc=str(rustc), rustc_version=version,
        command=command, generated_source_sha256=digest(text.encode()),
        binary_sha256=file_digest(binary), inputs=bindings,
        scope="Unchanged governed preflight statements, original Lifecycle, original next_revision "
              "and original monotonic_identity macro. Harness supplies one already-read factor. "
              "Permission admission, identifiers, mutation, locks, and durable I/O remain outside "
              "this pure oracle and are tested through the unchanged typed owner.",
    )
    recheck_original(report)
    return binary


def evaluate(binary, requests, work, report):
    unique = dict.fromkeys(requests)
    require(bool(unique) and all(len(raw) == 56 for raw in unique), "invalid oracle corpus")
    inputs = b"".join(unique)
    (work / "original-inputs.bin").write_bytes(inputs)
    result = subprocess.run([str(binary)], input=inputs, capture_output=True, timeout=180)
    (work / "original.stdout").write_bytes(result.stdout)
    (work / "original.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "frozen Rust execution failed: " + result.stderr.decode())
    require(len(result.stdout) == 72 * len(unique), "incomplete original observations")
    outputs, counts = {}, {}
    for index, raw in enumerate(unique):
        value = result.stdout[index * 72:(index + 1) * 72]
        status, next_revision = struct.unpack_from("<2Q", value)
        require(value[16:] == raw and status <= 4
                and ((status == 0 and next_revision != 0) or (status != 0 and next_revision == 0)),
                "original observation envelope differs")
        outputs[raw] = value
        key = f"{struct.unpack_from('<Q', raw, 8)[0]}:{status}"
        counts[key] = counts.get(key, 0) + 1
    report["original_execution"] = dict(
        cases=len(unique), decisions=counts, input_sha256=digest(inputs),
        output_sha256=digest(result.stdout))
    return outputs


def recheck_original(report):
    require(all(file_digest(path) == sha
                for path, sha in report["original_compilation"]["inputs"].items()),
            "original source, harness, compiler or executable changed during qualification")
