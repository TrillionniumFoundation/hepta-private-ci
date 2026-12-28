"""Build exact frozen Memory claim decision statements without SQL or candidate code."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[2]
REVISION = "4333c769158e26eda1ceb34878e1c6b45758e59d"
TREE = "0ad3af6803814ab93581ad316c7ae0a0c62a2e5f"
SOURCE_PATH = "codex-rs/hepta-memory/src/operation_claims.rs"
FIXTURE = "hia/tests/fixtures/memory_claim_transition_original.rs"
SOURCE_SHA = "bfd74ed21dcf3276d5eb4327ff7e0d9b37f87256764df356b3625b36afbff556"
SOURCE_BLOB = "c5c6f0aa8ee3a630857e1232b5b054817dd715f7"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def file_digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def frozen_source():
    path = ROOT / FIXTURE
    manifest_path = ROOT / "hia/tests/fixtures/memory_claim_transition_original.manifest.json"
    raw = path.read_bytes()
    manifest = json.loads(manifest_path.read_bytes())
    require(manifest["schema"] == "codex.hia.memory-claim-original.v1"
            and manifest["revision"] == REVISION and manifest["tree"] == TREE,
            "original Memory claim authority changed")
    require(manifest["files"] == [{
        "path": SOURCE_PATH, "fixture": FIXTURE, "git_blob": SOURCE_BLOB,
        "sha256": SOURCE_SHA, "bytes": 21430,
    }], "original Memory claim inventory changed")
    require(len(raw) == 21430 and digest(raw) == SOURCE_SHA
            and hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == SOURCE_BLOB,
            "original Memory claim bytes changed")
    return raw.decode(), manifest, {
        str(path): SOURCE_SHA, str(manifest_path): file_digest(manifest_path),
    }


def selected_blocks(source):
    """Return byte-identical complete decision regions, with verifiable offsets."""
    blocks, receipts = {}, {}

    def select(name, start, end, within=None):
        region = source if within is None else blocks[within]
        require(region.count(start) == 1, "ambiguous original start: " + name)
        begin = region.index(start)
        finish = region.index(end, begin)
        block = region[begin:finish]
        require(block and source.count(block) == 1, "ambiguous original block: " + name)
        absolute = source.index(block)
        blocks[name] = block
        receipts[name] = dict(
            start_byte=len(source[:absolute].encode()),
            bytes=len(block.encode()), sha256=digest(block.encode()),
            first_line=source[:absolute].count("\n") + 1,
        )

    select("types", "pub(crate) const MAX_DURABLE_DISPATCH_ATTEMPTS",
           "pub(crate) async fn claim(")
    select("claim_function", "pub(crate) async fn claim(", "pub(crate) async fn renew(")
    select("renew_function", "pub(crate) async fn renew(", "pub(crate) async fn mark_entered(")
    select("transition_function", "async fn transition_claim(", "async fn verify_operation_fence(")
    for name in ("claim", "renew", "transition"):
        select(name, "    let previous = latest_claim(", "    let row = append_claim(",
               name + "_function")
    select("backoff", "fn retry_backoff_ms(", "fn read_u64(")
    names = ("types", "claim", "renew", "transition", "backoff")
    return {name: blocks[name] for name in names}, {name: receipts[name] for name in names}


PRELUDE = r"""
use std::future::Future;
use std::io::{Read, Write};
use std::sync::Arc;
use std::task::{Context, Poll, Wake, Waker};

// Identity equality only: construction, validation and hashing are host responsibilities.
type Sha256Digest = String;
#[derive(Debug)]
enum LocalLeaseOutboxError {
    Corrupt(String), Invalid(String), StaleFence(String), IllegalTransition(String),
    CapacityExceeded { resource: &'static str, maximum: usize }, Unexpected,
}
#[derive(Debug)]
enum Decision {
    ReusePrevious,
    Append { attempt: u32, expiry: u64, eligible: u64 },
}
struct FakeTransaction { previous: Option<ClaimRow> }
impl FakeTransaction {
    async fn commit(self) -> Result<(), ()> { Ok(()) }
}
async fn latest_claim(transaction: &mut FakeTransaction, _: &str)
    -> Result<Option<ClaimRow>, LocalLeaseOutboxError>
{
    Ok(transaction.previous.clone())
}
fn to_receipt(_: &str, _: &ClaimRow) -> Decision { Decision::ReusePrevious }
mod cognitive_store {
    pub fn unavailable(_: ()) -> super::LocalLeaseOutboxError {
        super::LocalLeaseOutboxError::Unexpected
    }
}
fn ready<F: Future>(future: F) -> F::Output {
    struct Immediate;
    impl Wake for Immediate { fn wake(self: Arc<Self>) {} }
    let waker = Waker::from(Arc::new(Immediate));
    let mut context = Context::from_waker(&waker);
    match Box::pin(future).as_mut().poll(&mut context) {
        Poll::Ready(value) => value,
        Poll::Pending => panic!("the frozen pure-decision harness must not perform I/O"),
    }
}
"""

EPILOGUE = r"""
fn error_code(error: LocalLeaseOutboxError, words: &[u64; 14]) -> u64 {
    match error {
        LocalLeaseOutboxError::StaleFence(message) => match message.as_str() {
            "durable dispatch claim is held by a live owner" => 1,
            "expired durable dispatch claim requires a strictly newer owner generation" => 2,
            "dispatch claim is missing" => 9,
            "dispatch claim renewal does not match the current claim head" => 10,
            "dispatch claim lease already expired" => 11,
            "dispatch claim transition does not match the current claim head" => 13,
            "dispatch claim expired before effect entry" => 14,
            _ => panic!("unexpected original stale-fence message: {message:?}"),
        },
        LocalLeaseOutboxError::IllegalTransition(message) => {
            if message == format!("durable dispatch retry is not eligible until {}", words[7]) {
                3
            } else {
                match message.as_str() {
                    "durable dispatch already entered the effect boundary; reconcile instead of retry" => 4,
                    "durable dispatch claim is already terminal" => 5,
                    _ => panic!("unexpected original transition message: {message:?}"),
                }
            }
        }
        LocalLeaseOutboxError::CapacityExceeded { resource, maximum } => {
            assert_eq!(resource, "durable dispatch attempts");
            assert_eq!(maximum, 64);
            6
        }
        LocalLeaseOutboxError::Invalid(message) => match message.as_str() {
            "dispatch claim lease overflow" => 7,
            "dispatch retry deadline overflow" => 8,
            "dispatch claim renewal must extend the lease" => 12,
            _ => panic!("unexpected original invalid message: {message:?}"),
        },
        other => panic!("unexpected original error: {other:?}"),
    }
}
fn observe(raw: &[u8]) -> Vec<u8> {
    assert_eq!(raw.len(), 112);
    let words: [u64; 14] = std::array::from_fn(|index| {
        u64::from_le_bytes(raw[index * 8..index * 8 + 8].try_into().unwrap())
    });
    assert!(words[0] == 1 && words[1] <= 5 && words[2] <= 1 && words[3] <= 3
            && words[4] <= u32::MAX as u64 && words[8] <= u32::MAX as u64
            && words[10] <= 1 && words[11] <= 1);
    let state = |value| match value {
        0 => ClaimState::Claimed, 1 => ClaimState::Renewed,
        2 => ClaimState::Entered, 3 => ClaimState::Settled, _ => unreachable!(),
    };
    let previous = (words[2] == 1).then(|| ClaimRow {
        claim_sequence: 7, attempt: words[4] as u32, owner_generation: words[5],
        fencing_token: "fence-a".into(), state: state(words[3]),
        lease_expires_at_unix_ms: words[6], next_eligible_at_unix_ms: words[7],
        claim_sha256: "digest-a".into(),
    });
    let claim = DurableDispatchClaim {
        operation_id: "operation".into(), claim_sequence: 99,
        attempt: words[8] as u32, owner_generation: words[9],
        fencing_token: if words[10] == 1 { "fence-a" } else { "fence-b" }.into(),
        lease_expires_at_unix_ms: 123, next_eligible_at_unix_ms: 456,
        claim_sha256: if words[11] == 1 { "digest-a" } else { "digest-b" }.into(),
    };
    let transaction = FakeTransaction { previous };
    let result = match words[1] {
        0 => ready(original_claim(transaction, &claim.operation_id, claim.owner_generation,
                                  &claim.fencing_token, words[12], words[13])),
        1 => ready(original_renew(transaction, &claim, words[12], words[13])),
        action => ready(original_transition(transaction, &claim, words[12],
            match action {
                2 => ClaimState::Entered, 3 => ClaimState::Settled,
                4 => ClaimState::Claimed, 5 => ClaimState::Renewed, _ => unreachable!(),
            })),
    };
    let result = match result {
        Ok(Decision::Append { attempt, expiry, eligible }) => [1, 0, 0, attempt as u64, expiry, eligible],
        Ok(Decision::ReusePrevious) => [1, 1, 0, 0, 0, 0],
        Err(error) => [1, 2, error_code(error, &words), 0, 0, 0],
    };
    let mut output = Vec::with_capacity(160);
    for word in result { output.extend_from_slice(&word.to_le_bytes()); }
    output.extend_from_slice(raw);
    output
}
fn main() {
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    assert!(!input.is_empty() && input.len() % 112 == 0);
    let stdout = std::io::stdout();
    let mut output = std::io::BufWriter::new(stdout.lock());
    for raw in input.chunks_exact(112) { output.write_all(&observe(raw)).unwrap(); }
    output.flush().unwrap();
}
"""


def generated_source(source):
    blocks, receipts = selected_blocks(source)
    claim = (
        "async fn original_claim(mut transaction: FakeTransaction, operation_id: &str, "
        "owner_generation: u64, fencing_token: &str, now_unix_ms: u64, lease_duration_ms: u64)"
        " -> Result<Decision, LocalLeaseOutboxError> {\n" + blocks["claim"]
        + "    Ok(Decision::Append { attempt, expiry: lease_expires_at_unix_ms, "
        "eligible: next_eligible_at_unix_ms })\n}\n"
    )
    renew = (
        "async fn original_renew(mut transaction: FakeTransaction, claim: &DurableDispatchClaim, "
        "now_unix_ms: u64, lease_duration_ms: u64) -> Result<Decision, LocalLeaseOutboxError> {\n"
        + blocks["renew"]
        + "    Ok(Decision::Append { attempt: previous.attempt, expiry: lease_expires_at_unix_ms, "
        "eligible: next_eligible_at_unix_ms })\n}\n"
    )
    transition = (
        "async fn original_transition(mut transaction: FakeTransaction, claim: &DurableDispatchClaim, "
        "now_unix_ms: u64, target: ClaimState) -> Result<Decision, LocalLeaseOutboxError> {\n"
        + blocks["transition"]
        + "    Ok(Decision::Append { attempt: previous.attempt, expiry: previous.lease_expires_at_unix_ms, "
        "eligible: previous.next_eligible_at_unix_ms })\n}\n"
    )
    text = PRELUDE + blocks["types"] + blocks["backoff"] + claim + renew + transition + EPILOGUE
    require(all(block in text for block in blocks.values()), "original statements changed")
    return text, receipts


def build_original(work, report):
    source, manifest, bindings = frozen_source()
    rustc_name = os.environ.get("RUSTC") or shutil.which("rustc")
    require(rustc_name is not None, "rustc is required; no Python decision oracle is accepted")
    rustc = Path(rustc_name).resolve(strict=True)
    version = subprocess.check_output([str(rustc), "-vV"], text=True)
    sysroot = Path(subprocess.check_output([str(rustc), "--print", "sysroot"], text=True).strip())
    libdir = Path(subprocess.check_output([str(rustc), "--print", "target-libdir"], text=True).strip())
    compiler_paths = [rustc, *sorted(libdir.glob("*.rlib")),
                      *sorted(libdir.glob("*.so")), *sorted((sysroot / "lib").glob("librustc_driver*"))]
    require(len(compiler_paths) > 2, "Rust compiler and standard-library identity unavailable")
    compiler_inputs = {str(path): file_digest(path) for path in compiler_paths}
    text, receipts = generated_source(source)
    main = work / "original.rs"
    main.write_text(text)
    binary = work / "original"
    command = [str(rustc), "--edition=2024", "-Awarnings", "-C", "overflow-checks=yes",
               str(main), "-o", str(binary)]
    result = subprocess.run(command, capture_output=True, timeout=180)
    (work / "rustc.stdout").write_bytes(result.stdout)
    (work / "rustc.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "frozen original decision compilation failed: " + result.stderr.decode())
    bindings.update(compiler_inputs)
    bindings[str(main)] = file_digest(main)
    bindings[str(binary)] = file_digest(binary)
    require(all(file_digest(path) == sha for path, sha in bindings.items()),
            "original source, compiler or binary changed during compilation")
    report["original_compilation"] = dict(
        authority=manifest, selected_blocks=receipts, rustc=str(rustc), rustc_version=version,
        command=command, generated_source_sha256=digest(text.encode()), binary_sha256=file_digest(binary),
        inputs=bindings,
        scope="Unchanged post-read decision statements, original state/row declarations and original "
              "backoff. The immediate fake transaction only supplies one read and accepts reuse commits. "
              "String identity equality represents the already validated fence/digest flags. Authority "
              "admission, identifier validation, SQL, real digest construction and persistence are "
              "outside this raw kernel oracle and require the actual owner qualification.",
    )
    return binary


def evaluate(binary, requests, work, report):
    unique = dict.fromkeys(requests)
    require(bool(unique), "empty original Memory claim corpus")
    inputs = b"".join(unique)
    require(all(len(raw) == 112 for raw in unique), "invalid original request extent")
    (work / "original-inputs.bin").write_bytes(inputs)
    result = subprocess.run([str(binary)], input=inputs, capture_output=True, timeout=180)
    (work / "original.stdout").write_bytes(result.stdout)
    (work / "original.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "original Memory claim execution failed: " + result.stderr.decode())
    require(len(result.stdout) == 160 * len(unique), "incomplete original Memory claim observations")
    outputs, counts = {}, {}
    for index, raw in enumerate(unique):
        value = result.stdout[index * 160:(index + 1) * 160]
        words = struct.unpack("<20Q", value)
        require(value[48:] == raw and words[0] == 1 and words[1] <= 2,
                "original observation identity differs")
        require((words[1] == 0 and words[2] == 0)
                or (words[1] == 1 and words[2:6] == (0, 0, 0, 0))
                or (words[1] == 2 and 1 <= words[2] <= 14 and words[3:6] == (0, 0, 0)),
                "original observation envelope differs")
        outputs[raw] = value
        action = struct.unpack_from("<Q", raw, 8)[0]
        key = f"{action}:{words[1]}:{words[2]}"
        counts[key] = counts.get(key, 0) + 1
    report["original_execution"] = dict(
        cases=len(unique), decisions=counts,
        input_sha256=digest(inputs), output_sha256=digest(result.stdout),
    )
    return outputs


def recheck_original(report):
    require(all(file_digest(path) == sha
                for path, sha in report["original_compilation"]["inputs"].items()),
            "original source, harness, compiler or executable changed during qualification")
