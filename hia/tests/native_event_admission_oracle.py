"""Compile five frozen original admission predicates and exact data definitions."""
import json
from pathlib import Path
from automation_interval_math_oracle import command, identity
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/native_event_admission/manifest.json"
SIGNATURES = {
    "started": "record: &NativeRunRecord, turn_id: &str",
    "reject_before_start": "record: &NativeRunRecord, rejection: &NativeDispatchRejection",
    "cancel": "record: &NativeRunRecord",
    "stop": "record: &NativeRunRecord, reason: &str",
    "abort_before_effect": "record: &NativeRunRecord, reason: &str",
}
TYPES = ["NativeRequest", "NativeRunStatus", "NativeBoundaryStatus", "NativeOwnerAuthority",
         "NativeRunOutput", "NativeReservationState", "NativeDispatch",
         "NativeDispatchRejectionStatus", "NativeDispatchRejection", "NativeRunRecord"]

def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.native-event-admission-original.v1"
    assert manifest["revision"] == "a33deef4920516731fd06d3256148daf31046211"
    assert manifest["tree"] == "c4818e5b48fd276b2247cc5c36f662e44551a1ff"
    assert manifest["derived_validator"]["signatures"] == SIGNATURES
    assert set(manifest["blocks"]) == set(SIGNATURES) | set(TYPES) | {"helpers", "error"}
    blocks = {}
    for name, row in manifest["blocks"].items():
        path = ROOT / row["path"]
        actual = identity(path)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
        assert row["byte_end"] - row["byte_start"] == row["bytes"]
        assert row["source_path"] in manifest["sources"]
        blocks[name] = path.read_text()
    derived = {}
    for name in ("validator", "types"):
        row = manifest["derived_" + name]
        path = ROOT / row["path"]
        assert all(identity(path)[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
        derived[name] = path.read_text()
    validators = []
    for name, signature in SIGNATURES.items():
        body = "".join(line[12:] if line.startswith(" " * 12) else line
                       for line in blocks[name].splitlines(keepends=True))
        validators.append("pub fn " + name + "(" + signature + ") -> Result<(), Error> {\n"
                          + body + "    Ok(())\n}\n")
    expected = "\n".join(validators)
    assert derived["validator"] == expected, "original predicate wrapper differs"
    types = []
    for name in TYPES:
        text = "".join(line for line in blocks[name].splitlines(keepends=True)
                       if line not in ("    #[serde(default)]\n", "    #[default]\n"))
        assert "#[" not in text
        types.append("#[derive(Clone, Debug, Eq, PartialEq)]\n" + text)
    expected_types = "\n".join(types)
    assert derived["types"] == expected_types, "standalone data definitions differ"
    original = ("use std::io::{self, Read, Write};\n" + expected_types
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
    report["original_scaffolding"] = "Five exact original event admission prefixes are dedented and wrapped without changing predicate tokens or error order. Exact original data definitions lose only serializer/default attributes; original helpers and Error variants remain exact. The driver supplies full UTF-8 strings, typed enums, and actual Option presences. ABI prefixes are not an input to the Rust oracle."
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
        command([rustc, "--edition=2024", "--crate-name", "native_event_admission_original",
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
fn flag(input: &[u8], at: &mut usize) -> bool {
    let value = word(input, at);
    assert!(value <= 1);
    value == 1
}
fn text(input: &[u8], at: &mut usize) -> String {
    let length: usize = word(input, at).try_into().unwrap();
    assert!(length <= 65_536);
    let result = String::from_utf8(input[*at..*at + length].to_vec()).unwrap();
    *at += length;
    result
}
fn main() {
    let mut input = Vec::new();
    io::stdin().lock().read_to_end(&mut input).unwrap();
    let mut at = 0_usize;
    let mut output = io::BufWriter::new(io::stdout().lock());
    while at < input.len() {
        let event = word(&input, &mut at);
        let state = match word(&input, &mut at) {
            0 => NativeReservationState::Reserved,
            1 => NativeReservationState::Dispatching,
            2 => NativeReservationState::Running,
            3 => NativeReservationState::Cancelling,
            4 => NativeReservationState::Indeterminate,
            5 => NativeReservationState::Released,
            _ => panic!("invalid original state tag"),
        };
        let has_rejection = flag(&input, &mut at);
        let has_turn = flag(&input, &mut at);
        let has_observation = flag(&input, &mut at);
        let cancel_requested = flag(&input, &mut at);
        let retry_safe_before_admission = flag(&input, &mut at);
        let status = match word(&input, &mut at) {
            0 => NativeDispatchRejectionStatus::Rejected,
            1 => NativeDispatchRejectionStatus::Overloaded,
            2 => NativeDispatchRejectionStatus::Unavailable,
            _ => panic!("invalid original rejection tag"),
        };
        let reason = text(&input, &mut at);
        let turn_id = text(&input, &mut at);
        let response_digest = text(&input, &mut at);
        let rejection = NativeDispatchRejection {
            status, reason: reason.clone(), response_digest, retry_safe_before_admission,
        };
        let record = NativeRunRecord {
            request: NativeRequest {
                request_id: String::new(), principal_id: String::new(),
                worker_generation: 0, model: String::new(), payload_digest: String::new(),
            },
            revision: 0,
            state,
            dispatch: None,
            turn_id: has_turn.then(String::new),
            cancel_requested,
            pre_dispatch_stop: None,
            dispatch_rejection: has_rejection.then(|| rejection.clone()),
            observation: has_observation.then(|| NativeRunOutput {
                thread_id: String::new(), turn_id: String::new(), model: String::new(),
                model_provider: String::new(), status: NativeRunStatus::Indeterminate,
                boundary_status: NativeBoundaryStatus::Indeterminate,
                output: String::new(), observed_output_tokens: None,
                terminal_observed: false, stop_reason: None,
                owner_authority: NativeOwnerAuthority::Unverified,
                codex_terminal_correlation_digest: None,
            }),
        };
        let result = match event {
            0 => started(&record, &turn_id),
            1 => reject_before_start(&record, &rejection),
            2 => cancel(&record),
            3 => stop(&record, &reason),
            4 => abort_before_effect(&record, &reason),
            _ => panic!("invalid original event tag"),
        };
        let status = match result {
            Ok(()) => 0_u64,
            Err(Error::InvalidTransition) => 1,
            Err(Error::InvalidIdentity("native turn")) => 2,
            Err(Error::InvalidDigest("native dispatch rejection")) => 3,
            Err(error) => panic!("unexpected original error: {error:?}"),
        };
        output.write_all(&status.to_le_bytes()).unwrap();
    }
    assert_eq!(at, input.len());
}

"""
