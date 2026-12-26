"""Compile exact retained Agentd lease decision blocks, with a lossless test clock."""
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixtures" / "cognitive_context_lease"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def item(text, marker):
    start = text.index(marker)
    opened = text.index("{", start)
    depth, end = 1, opened + 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end]


def source():
    manifest = json.loads((FIXTURE / "manifest.json").read_text())
    for name, expected in manifest["files"].items():
        raw = (FIXTURE / name).read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        assert (len(raw), digest(raw), blob) == (
            expected["bytes"], expected["sha256"], expected["git_blob"])
    original = (FIXTURE / "cognitive_context.rs.txt").read_text()
    register = item(original, "fn register_plan_lease(")
    validation = item(original, "fn validate_plan_lease(")
    cleanup = register[register.index("    let now = Instant::now();"):
                       register.index("    leases.insert(key, lease);")]
    check = validation[validation.index("    let now = Instant::now();"):-1]
    blocks = dict(registration=register, validation=validation,
                  cleanup_block=cleanup, validation_block=check)
    for name, block in blocks.items():
        assert {"bytes": len(block.encode()), "sha256": digest(block.encode())} == manifest["blocks"][name]
    cleanup_source = ("fn original_cleanup(context_plans: &ContextPlanningHostV1) "
                      "-> Result<(), CognitiveContextError> {\n"
                      + cleanup + "    Ok(())\n}\n")
    validate_source = ("fn original_validate(context_plans: &ContextPlanningHostV1, key: String, "
                       "plan: &CognitiveContextPlan, retrieval_context_digest: Option<Digest32>, "
                       "ranker_policy_digest: Option<Digest32>) -> Result<(), CognitiveContextError> {\n"
                       + check + "}\n")
    assert (FIXTURE / "original_cleanup.rs.txt").read_text() == cleanup_source
    assert (FIXTURE / "original_validate.rs.txt").read_text() == validate_source
    lease = item(original, "#[derive(Clone, Debug)]\nstruct ContextPlanLeaseV1")
    return SUPPORT + "\n" + lease + "\n" + cleanup_source + validate_source + MAIN, manifest


def compile_original(work, rustc, report):
    text, manifest = source()
    path = work / "context_plan_lease_original.rs"
    path.write_text(text)
    binary = work / "context_plan_lease_original"
    command = [str(rustc), "--edition=2024", "--crate-name", "context_plan_lease_original",
               "-C", "opt-level=2", "-C", "overflow-checks=yes", str(path), "-o", str(binary)]
    with (work / "compile.stdout").open("xb") as out, (work / "compile.stderr").open("xb") as err:
        result = subprocess.run(command, stdout=out, stderr=err, timeout=60)
    report["original_compilation"] = {
        "command": command, "returncode": result.returncode,
        "source_sha256": digest(path.read_bytes()), "source_authority": manifest,
        "clock_model": "exact signed i128 nanoseconds; every u64-seconds/nanoseconds timestamp fits"}
    assert result.returncode == 0, "exact original lease blocks did not compile"
    report["original_compilation"]["binary_sha256"] = digest(binary.read_bytes())
    return binary


SUPPORT = r'''
use std::cell::Cell;
use std::collections::BTreeMap;
use std::io::{self, BufRead};
use std::sync::Mutex;
thread_local! { static NOW: Cell<i128> = const { Cell::new(0) }; }
#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
struct Instant(i128);
impl Instant { fn now() -> Self { NOW.with(|now| Self(now.get())) } }
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct Digest32([u8; 32]);
impl Digest32 { fn is_zero(&self) -> bool { self.0 == [0; 32] } }
struct ContextPlanningHostV1 { leases: Mutex<BTreeMap<String, ContextPlanLeaseV1>> }
struct CognitiveContextPlan { plan_receipt_digest: String }
type CognitiveContextError = String;
const CONTEXT_PLAN_LEASE_CAPACITY: usize = 1024;
fn conflict(message: &str) -> CognitiveContextError { message.to_string() }
fn word(bytes: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(bytes[at..at + 8].try_into().unwrap())
}
fn timestamp(bytes: &[u8], at: usize) -> Instant {
    let magnitude = i128::from(word(bytes, at + 8)) * 1_000_000_000
        + i128::from(word(bytes, at + 16));
    Instant(if word(bytes, at) == 0 { -magnitude } else { magnitude })
}
fn optional(bytes: &[u8], at: usize) -> Option<Digest32> {
    (word(bytes, at) == 1).then(|| Digest32(bytes[at + 8..at + 40].try_into().unwrap()))
}
fn text(value: u64) -> String { format!("{value:016x}") }
'''
MAIN = r'''
fn main() {
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let bytes: Vec<u8> = line.as_bytes().chunks_exact(2)
            .map(|pair| u8::from_str_radix(std::str::from_utf8(pair).unwrap(), 16).unwrap())
            .collect();
        let count = usize::try_from(word(&bytes, 16)).unwrap();
        assert_eq!(bytes.len(), 160 + count * 192);
        NOW.with(|now| now.set(timestamp(&bytes, 40).0));
        let mut leases = BTreeMap::new();
        for index in 0..count {
            let row = 160 + index * 192;
            leases.insert(text(word(&bytes, row)), ContextPlanLeaseV1 {
                wire_receipt_digest: text(word(&bytes, row + 8)),
                authenticated_receipt_digest: Digest32(bytes[row + 40..row + 72].try_into().unwrap()),
                request_binding_digest: Digest32(bytes[row + 72..row + 104].try_into().unwrap()),
                retrieval_context_digest: optional(&bytes, row + 104),
                ranker_policy_digest: optional(&bytes, row + 144),
                expires_at: timestamp(&bytes, row + 16),
            });
        }
        let before: Vec<String> = leases.keys().cloned().collect();
        let owner = ContextPlanningHostV1 { leases: Mutex::new(leases) };
        let result = if word(&bytes, 8) == 0 {
            original_cleanup(&owner)
        } else {
            original_validate(&owner, text(word(&bytes, 24)),
                &CognitiveContextPlan { plan_receipt_digest: text(word(&bytes, 32)) },
                optional(&bytes, 64), optional(&bytes, 104))
        };
        let status = match result {
            Ok(()) => 0,
            Err(message) => match message.as_str() {
                "context plan is unknown to this Agent generation" => 1,
                "context plan monotonic lease expired" => 2,
                "context plan receipt changed before final use" => 3,
                "context retrieval profile changed before final use" => 4,
                "context ranker policy changed before final use" => 5,
                "context plan lease lost its authenticated binding" => 6,
                other => panic!("unexpected original error: {other:?}"),
            },
        };
        let after = owner.leases.lock().unwrap();
        let removed: Vec<String> = before.iter().enumerate()
            .filter_map(|(index, key)| (!after.contains_key(key)).then(|| index.to_string()))
            .collect();
        println!("{status} {}", removed.join(" "));
    }
}
'''
