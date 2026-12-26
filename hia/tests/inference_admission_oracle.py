"""Compile the exact original validator with opaque identity/digest scaffolding."""
import json
from pathlib import Path

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/inference_admission/manifest.json"


def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.inference-admission-original.v1"
    assert manifest["revision"] == "818aee4efeea5acbdf187454897d24e2577e218b"
    blocks = {}
    for name, row in manifest["blocks"].items():
        path = ROOT / row["path"]
        actual = identity(path)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob")), path
        assert row["byte_end"] - row["byte_start"] == row["bytes"]
        blocks[name] = path.read_text()
    original = "\n".join(blocks[name] for name in
                         ("maximum_tokens", "request", "lease", "reservation", "error", "validator"))
    return PREFIX + original + MAIN, manifest


def compile_originals(work, rustc, report):
    rustc = Path(rustc)
    assert rustc.is_absolute() and rustc.is_file(), "explicit Rust compiler required"
    generated, manifest = source()
    source_path = work / "original_oracle.rs"
    source_path.write_text(generated, encoding="utf-8")
    report["original_source"] = identity(source_path)
    report["original_source_authority"] = manifest
    report["original_scaffolding"] = (
        "The original validator, three structs, Error and MAX_TOKENS are byte-exact. "
        "Only opaque StableId storage and Digest32 zero/equality are represented by tags. "
        "Typed tests use real StableId, Digest32 hashing and the unchanged execute/receipt path."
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
        command([rustc, "--edition=2024", "--crate-name", "inference_admission_original",
                 "-C", f"opt-level={opt}", "-C", f"overflow-checks={checks}",
                 source_path, "-o", binary], work, f"compile-{name}", report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries


PREFIX = r"""
use std::io::{self, Read, Write};
type StableId = String;
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Digest32(u8);
impl Digest32 { fn is_zero(self) -> bool { self.0 == 0 } }
"""


MAIN = r"""
fn main() {
    let mut input = Vec::new();
    io::stdin().lock().read_to_end(&mut input).unwrap();
    assert_eq!(input.len() % 136, 0);
    let mut output = io::BufWriter::new(io::stdout().lock());
    for frame in input.chunks_exact(136) {
        let mut v = [0_u64; 17];
        for (word, bytes) in v.iter_mut().zip(frame.chunks_exact(8)) {
            *word = u64::from_le_bytes(bytes.try_into().unwrap());
        }
        assert_eq!(v[0], 1);
        for index in [1, 2, 6, 8, 10, 11, 12, 13, 14, 16] { assert!(v[index] <= 1); }
        let zero = |flag| Digest32(if flag == 1 { 0 } else { 1 });
        let request = InferenceRequest {
            request_id: "request.original".into(), reservation_id: "reservation.original".into(),
            model_digest: zero(v[1]), prompt_digest: zero(v[2]),
            maximum_tokens: v[3].try_into().unwrap(), deadline_ms: v[5],
        };
        let lease = AuthorityLease {
            lease_id: "lease.original".into(),
            request_id: if v[10] == 1 { request.request_id.clone() } else { "request.other".into() },
            model_digest: if v[13] == 1 { request.model_digest } else { Digest32(2) },
            payload_digest: zero(v[16]), expires_at_ms: v[7], revoked: v[6] == 1,
        };
        let reservation = Reservation {
            reservation_id: if v[12] == 1 { request.reservation_id.clone() } else { "reservation.other".into() },
            request_id: if v[11] == 1 { request.request_id.clone() } else { "request.other".into() },
            model_digest: if v[14] == 1 { request.model_digest } else { Digest32(2) },
            maximum_tokens: v[15].try_into().unwrap(), valid_until_ms: v[9], cancelled: v[8] == 1,
        };
        let status = match validate(v[4], &request, &lease, &reservation) {
            Ok(()) => 0_u64,
            Err(Error::EmptyDigest("model")) => 1,
            Err(Error::EmptyDigest("prompt")) => 2,
            Err(Error::InvalidMaximumTokens) => 3,
            Err(Error::RequestExpired) => 4,
            Err(Error::LeaseRevoked) => 5,
            Err(Error::LeaseExpired) => 6,
            Err(Error::ReservationCancelled) => 7,
            Err(Error::ReservationExpired) => 8,
            Err(Error::IdentityMismatch("lease request")) => 9,
            Err(Error::IdentityMismatch("reservation request")) => 10,
            Err(Error::IdentityMismatch("reservation")) => 11,
            Err(Error::ModelMismatch("lease")) => 12,
            Err(Error::ModelMismatch("reservation")) => 13,
            Err(Error::ReservationTooSmall) => 14,
            Err(Error::EmptyDigest("lease payload")) => 15,
            Err(error) => panic!("unexpected original validator error: {error:?}"),
        };
        let mut reply = [0_u64; 20];
        reply[0] = 1;
        reply[1] = status;
        reply[2..18].copy_from_slice(&v[1..]);
        for word in reply { output.write_all(&word.to_le_bytes()).unwrap(); }
    }
}
"""
