//! Read back the parent test's actual Cell commit in the same test binary
//! with a new process and no issuer, worker, authorizer or passed handles.
//! This controlled fixture cannot establish a principal mapping or publication.
use super::*;

// Same-binary test comparison only. Debug output is never serialized as a
// protocol receipt or used to replace an independently witnessed checkpoint.
fn readback_comparison(
    receipt: &codex_hepta_neuron::CellDecisionReceiptV1,
    checkpoint: &codex_hepta_neuron::SparseCheckpoint,
) -> String {
    let receipt_comparison =
        codex_hepta_types::Digest32::of_bytes(format!("{receipt:?}").as_bytes());
    format!(
        "HEPTA_CELL_COMPARE {receipt_comparison} {}",
        checkpoint.digest()
    )
}

pub(super) fn compare_fresh_process(
    host: &Host,
    receipt: &codex_hepta_neuron::CellDecisionReceiptV1,
    checkpoint: &codex_hepta_neuron::SparseCheckpoint,
) -> issuer::Result<()> {
    let journal = host.root.path().join("cell-journal");
    let witness = host.root.path().join("cell-witness");
    let before = (fs::read(&journal)?, fs::read(&witness)?);
    let acquire = fs::read(host.root.path().join("acquire"))?;
    let (_, module) = module_path!()
        .split_once("::")
        .ok_or("missing test module")?;
    let output = std::process::Command::new(std::env::current_exe()?)
        .env_clear()
        .env("PATH", "/usr/bin:/bin")
        .current_dir(host.root.path())
        .args(["--ignored", "--exact", "--nocapture"])
        .arg(format!("{module}::child_reads_existing_cell_checkpoint"))
        .env(
            "HEPTA_CELL_READBACK_EXPIRY",
            host.context.deadline_unix_ms.to_string(),
        )
        .env(
            "HEPTA_CELL_REQUEST_DIGEST",
            receipt.semantic_request_digest.to_string(),
        )
        .output()?;
    assert!((fs::read(journal)?, fs::read(witness)?) == before);
    assert!(fs::read(host.root.path().join("acquire"))? == acquire);
    assert!(
        output.status.success(),
        "independent readback process failed: {}\nstdout:\n{}\nstderr:\n{}",
        output.status,
        String::from_utf8_lossy(&output.stdout),
        String::from_utf8_lossy(&output.stderr),
    );
    let stderr = std::str::from_utf8(&output.stderr)?;
    let mut markers = stderr
        .lines()
        .filter(|line| line.starts_with("HEPTA_CELL_COMPARE "));
    let expected = readback_comparison(receipt, checkpoint);
    assert_eq!(markers.next(), Some(expected.as_str()));
    assert_eq!(markers.next(), None);
    Ok(())
}

#[test]
#[ignore = "child only, invoked by the existing recovery test with a private fixture"]
fn child_reads_existing_cell_checkpoint() -> issuer::Result<()> {
    use codex_hepta_neuron::CellOwnerJournalReadbackV1;
    use std::fs::File;

    let expiry = std::env::var("HEPTA_CELL_READBACK_EXPIRY")?.parse()?;
    let lookup_key = std::env::var("HEPTA_CELL_REQUEST_DIGEST")?
        .parse::<codex_hepta_types::Digest32>()
        .map_err(|_| "invalid lookup key")?;
    let base = reader(expiry);
    let reader = CellSequenceReaderV1::bind(
        &base,
        CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
        d("source-frontier"),
    )?;
    let specs = table(&reader);
    let input = input(&reader, &specs);
    let bundle = specs[0].definition.bundle_digest;
    let file = File::open("cell-witness")?;
    assert_ne!(file.metadata()?.len(), 0);
    let witness = FileAnchorWitnessStore::open(
        file,
        JournalScope {
            scope_digest: d("fixture complete population"),
            objective_digest: d("fixture population owner"),
        },
        Generation::new(/*value*/ 1)?,
        /*max_records*/ 128,
    )?;
    let view = CellOwnerJournalReadbackV1::open(
        File::open("cell-journal")?,
        witness,
        specs,
        /*max_records*/ 128,
    )?;
    assert_eq!(view.pending_inference(&input.scope)?, None);
    let receipt = view
        .lookup(&input.scope, &input.operation_id, lookup_key)?
        .ok_or("missing original commit")?;
    let snapshot = view.snapshot(&input.scope)?;
    assert_eq!(snapshot.scope, input.scope);
    assert_eq!(snapshot.revision, 1);
    let checkpoint = snapshot.checkpoint.ok_or("missing numerical state")?;
    assert_eq!(checkpoint.sequence(), 1);
    assert_eq!(receipt.operation_id, input.operation_id);
    assert_eq!(receipt.semantic_request_digest, lookup_key);
    assert_eq!(receipt.scope, snapshot.scope);
    assert_eq!(receipt.bundle_digest, bundle);
    assert_eq!(receipt.source_frontier, snapshot.source_frontier);
    assert_eq!(receipt.checkpoint_after, checkpoint.digest());
    assert!(!receipt.authority.grants_any());
    eprintln!("{}", readback_comparison(&receipt, &checkpoint));
    Ok(())
}
