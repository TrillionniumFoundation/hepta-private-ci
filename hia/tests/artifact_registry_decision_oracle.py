"""Execute the unchanged ArtifactRegistry Rust decisions from frozen source."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[2]
REVISION = "669d503e4e398e62c90b3e594e25d625134ffbc5"
EXPECTED = (
    ("codex-rs/hepta-learning-artifacts/src/registry.rs", "registry.rs.txt", 14433,
     "1bea1060d9435171d47f6a3536d40feb016b1ab56f3ef2b7509f9a7498bdb5aa"),
    ("codex-rs/hepta-learning-artifacts/src/model.rs", "model.rs.txt", 3213,
     "5e914dadd307d0c22f73caa72606018e9885309451270adca073e57f003e35e8"),
    ("codex-rs/hepta-learning-artifacts/src/error.rs", "error.rs.txt", 4601,
     "9850bd8a67014eec1aa9688dbafc07a025ffba0a970a4fe38228c854e8dad270"),
    ("codex-rs/hepta-types/src/identity.rs", "identity.rs.txt", 14230,
     "54ff6e702ba06745586ca54b04cf7464e03e6b1b3fe59335daae8d00f9b9a559"),
    ("codex-rs/hepta-types/src/digest.rs", "digest.rs.txt", 4681,
     "76de22474c4c4c9838bd185c23bad28e7889fa25f918deee6468e946a883abc1"),
)

def require(condition, message):
    if not condition:
        raise AssertionError(message)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def file_digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(part)
    return value.hexdigest()

def frozen_source():
    prefix = "hia/tests/fixtures/artifact_registry_decision/"
    path = ROOT / prefix / "original.manifest.json"
    manifest = json.loads(path.read_bytes())
    require(manifest["schema"] == "codex.hia.artifact-registry-original.v1"
            and manifest["revision"] == REVISION, "original authority changed")
    sources, inventory, bindings = {}, [], {str(path): file_digest(path)}
    for source, name, size, sha in EXPECTED:
        fixture = prefix + name
        raw = (ROOT / fixture).read_bytes()
        require(len(raw) == size and digest(raw) == sha, "frozen Rust bytes changed")
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        inventory.append(dict(path=source, fixture=fixture, bytes=size, sha256=sha, git_blob=blob))
        sources[source] = raw.decode()
        bindings[str(ROOT / fixture)] = sha
    require(manifest["files"] == inventory, "original inventory differs")
    return sources, manifest, bindings

def selected_blocks(sources):
    blocks, receipts = {}, {}
    registry, model, error, identity, digest_source = (sources[row[0]] for row in EXPECTED)
    def select(name, source, path, start, end):
        require(source.count(start) == 1, "ambiguous original start: " + name)
        begin = source.index(start)
        block = source[begin:source.index(end, begin)]
        require(block and source.count(block) == 1, "ambiguous original block: " + name)
        blocks[name] = block
        receipts[name] = dict(path=path, start_byte=len(source[:begin].encode()),
                             bytes=len(block.encode()), sha256=digest(block.encode()),
                             first_line=source[:begin].count("\n") + 1)
    select("model", model, EXPECTED[1][0],
           "#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]",
           "#[derive(Clone, Debug, Eq, PartialEq)]\npub enum ArtifactEvent")
    select("errors", error, EXPECTED[2][0], "#[derive(Clone, Debug, Eq, PartialEq)]",
           "\nimpl ArtifactRegistryError")
    select("generation", identity, EXPECTED[3][0], "macro_rules! monotonic_identity {",
           "monotonic_identity!(Revision);")
    select("digest_zero", digest_source, EXPECTED[4][0], "    pub fn is_zero(self)", "\n}\n")
    select("entry", registry, EXPECTED[0][0], "#[derive(Clone, Debug)]\nstruct ArtifactEntry",
           "/// Immutable lineage registry.")
    select("manifest", registry, EXPECTED[0][0], "    fn validate_manifest(", "    fn validate_state_change(")
    select("state_change", registry, EXPECTED[0][0], "    fn validate_state_change(", "    fn lineage_is_eligible(")
    select("lineage", registry, EXPECTED[0][0], "    fn lineage_is_eligible(", "    fn index_record(")
    select("candidates", registry, EXPECTED[0][0], "    pub fn eligible_candidates(",
           "    #[must_use]\n    pub fn records(")
    select("digests", registry, EXPECTED[0][0], "fn validate_manifest_digests(", "fn receipt(")
    return blocks, receipts

PRELUDE = r"""
use std::collections::{BTreeMap, BTreeSet};
use std::io::{Read, Write};
type StableId = String;
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct Digest32([u8; 32]);
#[derive(Debug)]
enum IdentityError { Zero, Overflow }
const MAX_ARTIFACT_BYTES: u64 = 64 * 1024 * 1024;
struct ArtifactRegistry { artifacts: BTreeMap<StableId, ArtifactEntry> }
"""

EPILOGUE = r"""
fn word(raw: &[u8], offset: usize) -> u64 {
    u64::from_le_bytes(raw[offset..offset + 8].try_into().unwrap())
}
fn digest_at(raw: &[u8], offset: usize) -> Digest32 {
    Digest32(raw[offset..offset + 32].try_into().unwrap())
}
fn artifact(index: u64) -> String { format!("artifact-{index:04}") }
fn producer(index: u64) -> String { format!("producer-{index:04}") }
fn predecessor(index: u64) -> Option<String> {
    if index == 0 { None } else { Some(artifact(index)) }
}
fn kind(value: u64) -> ArtifactKind {
    match value {
        0 => ArtifactKind::Prompt, 1 => ArtifactKind::Policy, 2 => ArtifactKind::Model,
        3 => ArtifactKind::Workflow, 4 => ArtifactKind::Skill, 5 => ArtifactKind::Parameters,
        6 => ArtifactKind::Topology, 7 => ArtifactKind::Code,
        8 => ArtifactKind::ExternalAdapter, 9 => ArtifactKind::SensorCore,
        _ => unreachable!(),
    }
}
fn state(value: u64) -> ArtifactState {
    match value { 0 => ArtifactState::Candidate, 1 => ArtifactState::Quarantined,
                  2 => ArtifactState::Revoked, _ => unreachable!() }
}
fn observe(raw: &[u8]) -> Vec<u8> {
    let count = usize::try_from(word(raw, 16)).unwrap();
    assert!(word(raw, 0) == 1 && count <= 4096 && raw.len() == 256 + count * 72);
    let mut registry = ArtifactRegistry { artifacts: BTreeMap::new() };
    for ordinal in 1..=count {
        let row = 256 + (ordinal - 1) * 72;
        let id = artifact(ordinal as u64);
        registry.artifacts.insert(id.clone(), ArtifactEntry {
            state: state(word(raw, row)),
            manifest: ArtifactManifest {
                artifact_id: id,
                kind: kind(word(raw, row + 24)),
                generation: Generation::new(word(raw, row + 16)).unwrap(),
                predecessor_id: predecessor(word(raw, row + 8)),
                content_digest: Digest32([1; 32]), objective_digest: digest_at(raw, row + 32),
                support_digest: Digest32([1; 32]), producer_id: producer(word(raw, row + 64)),
                compatibility_digest: Digest32([1; 32]), encoded_size_bytes: 1,
            },
        });
    }
    let id = artifact(word(raw, 24));
    let mut value = 0_u64;
    let mut indices = Vec::<u64>::new();
    let result = match word(raw, 8) {
        0 => registry.validate_manifest(&ArtifactManifest {
            artifact_id: id.clone(), kind: kind(word(raw, 48)),
            generation: Generation::new(word(raw, 40)).unwrap(),
            predecessor_id: predecessor(word(raw, 32)),
            content_digest: digest_at(raw, 80), objective_digest: digest_at(raw, 112),
            support_digest: digest_at(raw, 144), producer_id: String::from("unused"),
            compatibility_digest: digest_at(raw, 176), encoded_size_bytes: word(raw, 56),
        }),
        1 => registry.validate_state_change(&StateChange {
            event_id: String::from("observation"), artifact_id: id.clone(),
            evaluator_id: producer(word(raw, 64)), reason_digest: digest_at(raw, 208),
        }, state(word(raw, 72))),
        2 => { value = u64::from(registry.lineage_is_eligible(&id)); Ok(()) },
        3 => {
            for manifest in registry.eligible_candidates(kind(word(raw, 48)), digest_at(raw, 112)) {
                indices.push(manifest.artifact_id.strip_prefix("artifact-").unwrap().parse().unwrap());
            }
            value = indices.len() as u64; Ok(())
        },
        _ => unreachable!(),
    };
    let status = match result {
        Ok(()) => 0_u64,
        Err(ArtifactRegistryError::EmptyDigest(label)) => match label {
            "content" => 1, "objective" => 2, "support" => 3, "compatibility" => 4,
            "state-change reason" => 13, _ => unreachable!(),
        },
        Err(ArtifactRegistryError::ZeroEncodedSize) => 5,
        Err(ArtifactRegistryError::ArtifactTooLarge {actual, maximum}) => {
            assert_eq!((actual, maximum), (word(raw, 56), MAX_ARTIFACT_BYTES)); 6
        },
        Err(ArtifactRegistryError::ArtifactAlreadyExists(found)) => { assert_eq!(found, id); 7 },
        Err(ArtifactRegistryError::PredecessorNotFound(found)) => {
            assert_eq!(found, artifact(word(raw, 32))); 8
        },
        Err(ArtifactRegistryError::PredecessorUnavailable(found)) => {
            assert_eq!(found, artifact(word(raw, 32))); 9
        },
        Err(ArtifactRegistryError::GenerationNotAdvanced) => 10,
        Err(ArtifactRegistryError::ObjectiveLineageMismatch) => 11,
        Err(ArtifactRegistryError::ArtifactKindLineageMismatch) => 12,
        Err(ArtifactRegistryError::ArtifactNotFound(found)) => { assert_eq!(found, id); 14 },
        Err(ArtifactRegistryError::ProducerSelfEvaluates(found)) => { assert_eq!(found, id); 15 },
        Err(ArtifactRegistryError::RevokedArtifactCannotTransition(found)) => { assert_eq!(found, id); 16 },
        Err(ArtifactRegistryError::StateAlreadyApplied(found)) => { assert_eq!(found, id); 17 },
        Err(other) => panic!("unexpected original decision: {other:?}"),
    };
    let mut output = Vec::new();
    output.extend_from_slice(&status.to_le_bytes());
    output.extend_from_slice(&value.to_le_bytes());
    output.extend_from_slice(raw);
    for index in indices { output.extend_from_slice(&index.to_le_bytes()); }
    output
}
fn main() {
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    assert!(!input.is_empty());
    let mut cursor = 0;
    let stdout = std::io::stdout();
    let mut output = std::io::BufWriter::new(stdout.lock());
    while cursor < input.len() {
        let length = usize::try_from(word(&input, cursor)).unwrap();
        assert!(length <= 295168);
        cursor += 8;
        let result = observe(&input[cursor..cursor + length]);
        cursor += length;
        output.write_all(&(result.len() as u64).to_le_bytes()).unwrap();
        output.write_all(&result).unwrap();
    }
    assert_eq!(cursor, input.len());
    output.flush().unwrap();
}
"""

def generated_source(sources):
    blocks, receipts = selected_blocks(sources)
    text = (PRELUDE + blocks["model"] + blocks["errors"] + blocks["generation"]
            + "impl Digest32 { const ZERO: Self = Self([0; 32]);\n" + blocks["digest_zero"] + "}\n"
            + blocks["entry"] + "impl ArtifactRegistry {\n" + blocks["manifest"]
            + blocks["state_change"] + blocks["lineage"] + blocks["candidates"] + "}\n"
            + blocks["digests"] + EPILOGUE)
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
    require(len(compiler_paths) > 2, "compiler standard-library identities unavailable")
    compiler_inputs = {str(path): file_digest(path) for path in compiler_paths}
    text, receipts = generated_source(sources)
    main, binary = work / "original.rs", work / "original"
    main.write_text(text)
    command = [str(rustc), "--edition=2024", "-Awarnings", "-C", "overflow-checks=yes",
               "-C", "opt-level=2", str(main), "-o", str(binary)]
    result = subprocess.run(command, capture_output=True, timeout=180)
    (work / "rustc.stdout").write_bytes(result.stdout)
    (work / "rustc.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "frozen Rust compilation failed: " + result.stderr.decode())
    bindings.update(compiler_inputs)
    bindings.update({str(main): file_digest(main), str(binary): file_digest(binary)})
    report["original_compilation"] = dict(
        authority=manifest, selected_blocks=receipts, rustc=str(rustc), rustc_version=version,
        command=command, generated_source_sha256=digest(text.encode()), binary_sha256=file_digest(binary),
        inputs=bindings, scope="Unchanged original manifest/state validators, four-digest order, "
        "BTreeSet lineage traversal, BTreeMap candidate filter, model tags and monotonic Generation. "
        "The harness maps stable ordinal identities and transports exact raw digest bytes. "
        "Original persistent owner and append mutation are covered separately through typed callers.")
    recheck_original(report)
    return binary

def evaluate(binary, requests, work, report):
    unique = dict.fromkeys(requests)
    require(bool(unique), "empty original corpus")
    inputs = b"".join(struct.pack("<Q", len(raw)) + raw for raw in unique)
    (work / "original-inputs.bin").write_bytes(inputs)
    result = subprocess.run([str(binary)], input=inputs, capture_output=True, timeout=240)
    (work / "original.stdout").write_bytes(result.stdout)
    (work / "original.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "frozen Rust execution failed: " + result.stderr.decode())
    outputs, counts, cursor = {}, {}, 0
    for raw in unique:
        require(cursor + 8 <= len(result.stdout), "incomplete original observations")
        length = struct.unpack_from("<Q", result.stdout, cursor)[0]
        cursor += 8
        value = result.stdout[cursor:cursor + length]
        cursor += length
        require(len(value) == length and value[16:16 + len(raw)] == raw, "original envelope differs")
        status, count = struct.unpack_from("<2Q", value)
        action = struct.unpack_from("<Q", raw, 8)[0]
        require(status <= 17 and (action in (2, 3) or count == 0), "unexpected original result")
        outputs[raw] = value
        key = f"{action}:{status}:{count if action == 2 else '*'}"
        counts[key] = counts.get(key, 0) + 1
    require(cursor == len(result.stdout), "extra original observations")
    report["original_execution"] = dict(cases=len(unique), decisions=counts,
                                       input_sha256=digest(inputs), output_sha256=digest(result.stdout))
    return outputs

def recheck_original(report):
    require(all(file_digest(path) == sha for path, sha in report["original_compilation"]["inputs"].items()),
            "original source, harness, compiler or executable changed")
