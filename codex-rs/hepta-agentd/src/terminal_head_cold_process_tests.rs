use super::*;
use codex_hepta_learning_ledger::LedgerAnchor;
use std::assert_eq;
use std::io::Write;
use std::path::Path;
use std::process::Command;
#[path = "terminal_head_cold_process_support.rs"]
mod source_owner;
fn durable_write(path: &Path, bytes: &[u8]) {
    let mut file = std::fs::OpenOptions::new()
        .create_new(true)
        .write(true)
        .open(path)
        .expect("new host retention file");
    file.write_all(bytes).expect("write retained bytes");
    file.sync_all().expect("sync retained bytes");
}
fn writer(root: &Path, mode: &str) {
    let mut pair = Pair::new();
    if mode == "corrected" {
        warm::correct_source(&mut pair.fixture, owners::now_ms().expect("clock"));
    }
    let pin_bytes = pair.pin.canonical_bytes().expect("actual retained pin");
    let pin_digest = pair.pin.digest().expect("independent pin commitment");
    let source_time = pair.fixture.signing.now;
    let artifact_time = pair.config.now;
    let anchor = pair
        .fixture
        .ledger
        .witness_frontier()
        .expect("original acknowledged frontier")
        .anchor;
    durable_write(&root.join("pin.bin"), &pin_bytes);
    durable_write(
        &root.join("host-pins"),
        format!(
            "{pin_digest}\n{source_time}\n{artifact_time}\n{}\n{}\n",
            anchor.sequence, anchor.chain_digest
        )
        .as_bytes(),
    );
    durable_write(
        &root.join("writer-pid"),
        std::process::id().to_string().as_bytes(),
    );
    drop(pair.owner);
    drop(pair.fixture.ledger);
    // Move the actual closed stores, not a regenerated model or ledger.
    std::fs::rename(&pair.config.root, root.join("artifacts"))
        .expect("retain actual artifact owner store");
    std::fs::rename(pair.fixture.root.path().join("ledger"), root.join("ledger"))
        .expect("retain actual source owner store");
    owners::open_directory(root)
        .expect("retention directory")
        .sync_all()
        .expect("sync retained paths");
}
fn reader(root: &Path, mode: &str) {
    let host_pins =
        std::env::var("HEPTA_COLD_HOST_PINS").expect("independent parent-retained pins");
    let lines: Vec<_> = host_pins.lines().collect();
    assert_eq!(lines.len(), 5);
    let pin_digest: Digest32 = lines[0].parse().expect("pin digest");
    let source_time: u64 = lines[1].parse().expect("source trust time");
    let artifact_time: u64 = lines[2].parse().expect("artifact trust time");
    let anchor = LedgerAnchor {
        sequence: lines[3].parse().expect("acknowledged sequence"),
        chain_digest: lines[4].parse().expect("acknowledged digest"),
    };
    let pin = RetainedTerminalHeadColdPinV1::decode(
        &std::fs::read(root.join("pin.bin")).expect("retained envelope"),
        pin_digest,
    )
    .expect("caller-pinned envelope");
    let now = owners::now_ms().expect("actual current clock");
    let ledger = source_owner::reopen_source(&root.join("ledger"), source_time, anchor, now);
    let mut config = warm::configuration(&root.join("artifacts"), artifact_time);
    config.now = now;
    config.required_current_head = Some(pin.descriptor.signed_current_head.clone());
    let owner =
        LearningArtifactOwnerService::open(config).expect("actual original artifact owner reopen");
    let descriptor_manifest = &pin.descriptor.admission.validated_manifest;
    let descriptor = codec::decode_descriptor(
        &std::fs::read(payload_path(&root.join("artifacts"), descriptor_manifest))
            .expect("durable descriptor"),
        descriptor_manifest.manifest.bytes_digest,
        now,
    )
    .expect("full head/source metadata");
    let files = open_files(
        &root.join("artifacts"),
        &owner,
        &descriptor.head.admission.validated_manifest,
        descriptor_manifest,
    );
    let result = load_terminal_head_cold_v1(pin, &owner, &ledger, files, now);
    if mode == "corrected" {
        assert!(matches!(
            result,
            Err(TerminalHeadColdErrorV1::Publication(
                TerminalHeadPublicationErrorV1::Source(_)
            ))
        ));
        durable_write(&root.join("reader-result"), b"source-correction-rejected");
    } else {
        let mut loaded = result.expect("cold read-only consumer from two actual ACKs");
        let manifest = loaded.head_manifest();
        let bytes = std::fs::read(payload_path(&root.join("artifacts"), manifest))
            .expect("actual head bytes");
        let head = decode_cell_head_canonical_v1(&bytes, manifest.manifest.bytes_digest)
            .expect("strict head identity for encoder");
        let output = loaded
            .evaluate(
                &owner,
                &ledger,
                &warm::batch(&head),
                owners::now_ms().expect("clock"),
            )
            .expect("fresh-owner numerical use");
        assert_eq!(output.action_logits_q24.as_ref(), &[8, 1 << 24]);
        // Preserve the original head's abstention rule: uncertainty 145 exceeds threshold 0.
        assert_eq!(
            (output.value_q24, output.uncertainty_q24, output.abstain),
            (20, 145, true)
        );
        durable_write(
            &root.join("reader-result"),
            b"two-ack-cold-readout-verified",
        );
    }
    durable_write(
        &root.join("reader-pid"),
        std::process::id().to_string().as_bytes(),
    );
}
#[test]
fn separate_process_recovery_uses_only_durable_files_and_retained_host_pins() {
    if let Ok(role) = std::env::var("HEPTA_COLD_PROCESS_ROLE") {
        let root = std::env::var_os("HEPTA_COLD_PROCESS_ROOT").expect("retained root");
        let mode = std::env::var("HEPTA_COLD_PROCESS_MODE").expect("fault mode");
        match role.as_str() {
            "writer" => writer(Path::new(&root), &mode),
            "reader" => reader(Path::new(&root), &mode),
            _ => panic!("unknown child role"),
        }
        return;
    }
    let executable = std::env::current_exe().expect("current test executable");
    let module = module_path!()
        .split_once("::")
        .expect("crate/module path")
        .1;
    let exact = format!(
        "{module}::separate_process_recovery_uses_only_durable_files_and_retained_host_pins"
    );
    for mode in ["fresh", "corrected"] {
        let directory = tempfile::tempdir().expect("retained process fixture");
        for role in ["writer", "reader"] {
            let mut command = Command::new(&executable);
            command
                .arg("--exact")
                .arg(&exact)
                .arg("--nocapture")
                .env("HEPTA_COLD_PROCESS_ROLE", role)
                .env("HEPTA_COLD_PROCESS_ROOT", directory.path())
                .env("HEPTA_COLD_PROCESS_MODE", mode);
            if role == "reader" {
                command.env(
                    "HEPTA_COLD_HOST_PINS",
                    std::fs::read_to_string(directory.path().join("host-pins"))
                        .expect("independently retained writer commitments"),
                );
            }
            let output = command.output().expect("launch independent process");
            assert!(
                output.status.success(),
                "{role}/{mode}: stdout={} stderr={}",
                String::from_utf8_lossy(&output.stdout),
                String::from_utf8_lossy(&output.stderr)
            );
            assert!(
                String::from_utf8_lossy(&output.stdout).contains("running 1 test"),
                "child must actually execute its selected test"
            );
        }
        let writer_pid =
            std::fs::read_to_string(directory.path().join("writer-pid")).expect("writer identity");
        let reader_pid =
            std::fs::read_to_string(directory.path().join("reader-pid")).expect("reader identity");
        assert_ne!(writer_pid, reader_pid);
        assert_ne!(reader_pid, std::process::id().to_string());
        assert_eq!(
            std::fs::read_to_string(directory.path().join("reader-result"))
                .expect("actual reader result"),
            if mode == "fresh" {
                "two-ack-cold-readout-verified"
            } else {
                "source-correction-rejected"
            }
        );
    }
}
