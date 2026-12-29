//! Normal process exit/restart, using one exact libtest case in both workers.
//! This does not simulate sudden power loss or authenticate a remote host.

use super::*;
use pretty_assertions::assert_eq;
use serde::Deserialize;
use serde::Serialize;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;

const PHASE_ENV: &str = "HEPTA_TEMPORAL_SPLIT_PROCESS_PHASE";
const ROOT_ENV: &str = "HEPTA_TEMPORAL_SPLIT_PROCESS_ROOT";

#[derive(Debug, Deserialize, Eq, PartialEq, Serialize)]
struct SnapshotEvidence {
    complete: String,
    q61: Vec<i128>,
    sequence: u64,
    monotonic_micros: u64,
}

#[derive(Debug, Deserialize, Eq, PartialEq, Serialize)]
struct OwnerEvidence {
    migration: String,
    snapshots: Vec<SnapshotEvidence>,
    complete_history: Option<String>,
    historical_checkpoints: Vec<String>,
    journal_digest: [u8; 32],
    witness_digest: [u8; 32],
}

#[derive(Debug, Deserialize, Eq, PartialEq, Serialize)]
struct ProcessEvidence {
    phase: String,
    pid: u32,
    identity: [u8; 32],
    source_q61: Vec<i128>,
    source_model_calls: usize,
    before: OwnerEvidence,
    after: OwnerEvidence,
    child_model_calls: usize,
    encoder_reads: Vec<Option<Vec<i128>>>,
    step_receipt: String,
}

fn retained_file(root: &Path, name: &str) -> File {
    // Neither worker may replace or create a missing retained journal/witness.
    checked(
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(root.join(name)),
    )
}

fn retained_witness(root: &Path) -> FileAnchorWitnessStore {
    checked(FileAnchorWitnessStore::open(
        retained_file(root, "witness"),
        JournalScope {
            scope_digest: d("cell-owner-journal"),
            objective_digest: d("journal-owner"),
        },
        checked(Generation::new(/*value*/ 1)),
        /*max_records*/ 64,
    ))
}

fn snapshot_evidence(snapshot: CellOwnerSnapshotV1<TemporalTraceConfigV2>) -> SnapshotEvidence {
    let checkpoint = snapshot
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing child checkpoint"));
    SnapshotEvidence {
        complete: format!("{snapshot:?}"),
        q61: checkpoint.trace_q61().to_vec(),
        sequence: checkpoint.sequence(),
        monotonic_micros: checkpoint.monotonic_micros(),
    }
}

fn observe_owner(
    owner: &mut TraceJournal,
    targets: &[TraceSpec],
    root: &Path,
    query: &CellHistoricalCheckpointQueryV1,
) -> OwnerEvidence {
    let history = checked(owner.witnessed_history(std::slice::from_ref(query)));
    OwnerEvidence {
        migration: format!("{:?}", checked(owner.split_genesis_receipt())),
        snapshots: targets
            .iter()
            .map(|target| snapshot_evidence(checked(owner.snapshot(&target.scope))))
            .collect(),
        complete_history: Some(format!("{history:?}")),
        historical_checkpoints: history
            .checkpoints
            .into_iter()
            .map(|checkpoint| format!("{checkpoint:?}"))
            .collect(),
        journal_digest: *Digest32::of_bytes(&held_journal_bytes(owner, &root.join("children")))
            .as_array(),
        witness_digest: *Digest32::of_bytes(&held_witness_bytes(
            &mut owner.witness,
            &root.join("witness"),
        ))
        .as_array(),
    }
}

fn producer(root: &Path) {
    let source = Source::new();
    let source_snapshot = checked(source.journal.snapshot(&source.spec.scope));
    let source_q61 = source_snapshot
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing source"))
        .trace_q61()
        .to_vec();
    assert_eq!(source_q61, vec![2, -2, 8, -8]);
    let genesis = checked(source.prepare(children()));
    let identity = genesis.identity();
    let targets = genesis.targets.clone();
    let mut run = checked(TraceRun::open_with_split_genesis(
        retained_file(root, "children"),
        retained_witness(root),
        genesis,
        /*max_records*/ 64,
    ));
    let before = OwnerEvidence {
        migration: format!("{:?}", checked(run.split_genesis_receipt())),
        snapshots: targets
            .iter()
            .map(|target| snapshot_evidence(checked(run.snapshot(&target.scope))))
            .collect(),
        complete_history: None,
        historical_checkpoints: Vec::new(),
        journal_digest: *Digest32::of_bytes(&held_journal_bytes(
            run.journal_for_split_tests(),
            &root.join("children"),
        ))
        .as_array(),
        witness_digest: *Digest32::of_bytes(&held_witness_bytes(
            &mut run.journal_for_split_tests().witness,
            &root.join("witness"),
        ))
        .as_array(),
    };
    let encoder = RawEncoder::default();
    let mut model = Echo::default();
    let receipt = checked(run.step(
        &encoder,
        &mut model,
        raw_input(&targets[0], "producer-child", /*time*/ 13, &[3, 1]),
        || 13,
    ));
    let observed = checked(run.witnessed_checkpoint(
        &targets[0].scope,
        &receipt.operation_id,
        receipt.semantic_request_digest,
    ));
    let query = CellHistoricalCheckpointQueryV1 {
        commit_frame_anchor: observed.shared_frame_anchor,
        scope: targets[0].scope.clone(),
        operation_id: receipt.operation_id.clone(),
        semantic_request_digest: receipt.semantic_request_digest,
    };
    drop(run);
    let mut owner = checked(TraceJournal::reopen_with_split_genesis(
        retained_file(root, "children"),
        retained_witness(root),
        source.spec.clone(),
        targets.clone(),
        identity,
        /*max_records*/ 64,
    ));
    let after = observe_owner(&mut owner, &targets, root, &query);
    assert_eq!(before.migration, after.migration);
    let result = ProcessEvidence {
        phase: "producer".to_owned(),
        pid: std::process::id(),
        identity: *identity.as_array(),
        source_q61,
        source_model_calls: source.model.0,
        before,
        after,
        child_model_calls: model.0,
        encoder_reads: encoder.0.into_inner(),
        step_receipt: format!("{receipt:?}"),
    };
    drop(owner);
    checked(fs::write(root.join("identity"), identity.as_array()));
    checked(fs::write(
        root.join("producer.json"),
        checked(serde_json::to_vec(&result)),
    ));
    // Only Source's own scratch fixture is dropped here. The parent owns root.
}

fn consumer(root: &Path) {
    let identity_bytes: [u8; 32] = checked(checked(fs::read(root.join("identity"))).try_into());
    let identity = Digest32::from_array(identity_bytes);
    let source_definition = spec("parent", /*width*/ 4, /*generation*/ 1);
    let targets: Vec<_> = children()
        .into_iter()
        .map(|child| child.partition)
        .collect();
    // No Source, payload or caller checkpoint is used to open this owner.
    let mut owner = checked(TraceJournal::reopen_with_split_genesis(
        retained_file(root, "children"),
        retained_witness(root),
        source_definition.clone(),
        targets.clone(),
        identity,
        /*max_records*/ 64,
    ));
    let input = raw_input(&targets[0], "producer-child", /*time*/ 13, &[3, 1]);
    let digest = checked(canonical_cell_step_request_digest_v1(
        &targets[0].definition,
        &input,
    ));
    let observed =
        checked(owner.witnessed_checkpoint(&targets[0].scope, &input.operation_id, digest));
    let query = CellHistoricalCheckpointQueryV1 {
        commit_frame_anchor: observed.shared_frame_anchor,
        scope: targets[0].scope.clone(),
        operation_id: input.operation_id,
        semantic_request_digest: digest,
    };
    let before = observe_owner(&mut owner, &targets, root, &query);
    // Expected observations are read only after reopening from retained storage.
    let previous: ProcessEvidence = checked(serde_json::from_slice(&checked(fs::read(
        root.join("producer.json"),
    ))));
    assert_ne!(previous.pid, std::process::id());
    assert_eq!(previous.identity, identity_bytes);
    assert_eq!(before, previous.after);
    assert_eq!(format!("{:?}", observed.receipt), previous.step_receipt);
    drop(owner);
    let mut run = checked(TraceRun::reopen_with_split_genesis(
        retained_file(root, "children"),
        retained_witness(root),
        source_definition.clone(),
        targets.clone(),
        identity,
        /*max_records*/ 64,
    ));
    let encoder = RawEncoder::default();
    let mut model = Echo::default();
    let receipt = checked(run.step(
        &encoder,
        &mut model,
        raw_input(&targets[0], "consumer-child", /*time*/ 17, &[2, 4]),
        || 17,
    ));
    drop(run);
    let mut owner = checked(TraceJournal::reopen_with_split_genesis(
        retained_file(root, "children"),
        retained_witness(root),
        source_definition,
        targets.clone(),
        identity,
        /*max_records*/ 64,
    ));
    let after = observe_owner(&mut owner, &targets, root, &query);
    assert_eq!(
        checked(owner.witnessed_checkpoint(
            &targets[0].scope,
            &receipt.operation_id,
            receipt.semantic_request_digest
        ))
        .receipt,
        receipt
    );
    assert_eq!(before.migration, after.migration);
    assert_eq!(before.historical_checkpoints, after.historical_checkpoints);
    assert_eq!(before.snapshots[1], after.snapshots[1]);
    let result = ProcessEvidence {
        phase: "consumer".to_owned(),
        pid: std::process::id(),
        identity: identity_bytes,
        source_q61: Vec::new(),
        source_model_calls: 0,
        before,
        after,
        child_model_calls: model.0,
        encoder_reads: encoder.0.into_inner(),
        step_receipt: format!("{receipt:?}"),
    };
    drop(owner);
    checked(fs::write(
        root.join("consumer.json"),
        checked(serde_json::to_vec(&result)),
    ));
}

#[test]
fn genesis_and_committed_child_recover_in_a_fresh_os_process() {
    if let Some(phase) = std::env::var_os(PHASE_ENV) {
        let root = PathBuf::from(
            std::env::var_os(ROOT_ENV).unwrap_or_else(|| panic!("worker root missing")),
        );
        match phase.to_str() {
            Some("producer") => producer(&root),
            Some("consumer") => consumer(&root),
            Some(other) => panic!("unknown worker phase {other}"),
            None => panic!("invalid worker phase"),
        }
        return;
    }
    let fixture = Fixture::new();
    drop(fixture.file("children"));
    drop(fixture.witness());
    let executable = checked(std::env::current_exe());
    let qualified_name = concat!(
        module_path!(),
        "::genesis_and_committed_child_recover_in_a_fresh_os_process"
    );
    let (_, test_name) = qualified_name
        .split_once("::")
        .unwrap_or_else(|| panic!("missing crate prefix"));
    let mut results = Vec::new();
    let mut result_bytes = Vec::new();
    for phase in ["producer", "consumer"] {
        let child = checked(
            Command::new(&executable)
                .args(["--exact", test_name, "--nocapture", "--test-threads=1"])
                .env(PHASE_ENV, phase)
                .env(ROOT_ENV, &fixture.0)
                .stdin(Stdio::null())
                .stdout(Stdio::piped())
                .stderr(Stdio::piped())
                .spawn(),
        );
        let pid = child.id();
        let output = checked(child.wait_with_output());
        assert_eq!(
            output.status.code(),
            Some(0),
            "{phase}: stdout={} stderr={}",
            String::from_utf8_lossy(&output.stdout),
            String::from_utf8_lossy(&output.stderr)
        );
        let bytes = checked(fs::read(fixture.0.join(format!("{phase}.json"))));
        let result: ProcessEvidence = checked(serde_json::from_slice(&bytes));
        assert_eq!((result.phase.as_str(), result.pid), (phase, pid));
        assert_ne!(pid, std::process::id());
        results.push(result);
        result_bytes.push(bytes);
    }
    let [producer, consumer] = results.as_slice() else {
        panic!("missing worker results")
    };
    assert_ne!(producer.pid, consumer.pid);
    assert_eq!(producer.identity, consumer.identity);
    assert_eq!(
        checked(fs::read(fixture.0.join("identity"))),
        producer.identity.to_vec()
    );
    assert_eq!(
        checked(fs::read(fixture.0.join("producer.json"))),
        result_bytes[0]
    );
    assert_eq!(
        (producer.source_model_calls, &producer.source_q61),
        (3, &vec![2, -2, 8, -8])
    );
    assert_eq!(
        (consumer.source_model_calls, &consumer.source_q61),
        (0, &Vec::<i128>::new())
    );
    assert_eq!(
        (producer.child_model_calls, consumer.child_model_calls),
        (1, 1)
    );
    assert_eq!(producer.encoder_reads, vec![Some(vec![8, 2])]);
    assert_eq!(consumer.encoder_reads, vec![Some(vec![12, 3])]);
    assert_eq!(producer.after, consumer.before);
    assert_eq!(producer.before.migration, consumer.after.migration);
    assert_eq!(
        producer.after.historical_checkpoints,
        consumer.after.historical_checkpoints
    );
    assert_eq!(producer.after.historical_checkpoints.len(), 1);
    assert_eq!(producer.before.snapshots[1], consumer.after.snapshots[1]);
    // Check full observations above, and independently expose the hidden Q61 units.
    for (state, expected) in [
        (
            &producer.before,
            vec![(vec![8, 2], 3, 12), (vec![-8, -2], 3, 12)],
        ),
        (
            &producer.after,
            vec![(vec![12, 3], 4, 13), (vec![-8, -2], 3, 12)],
        ),
        (
            &consumer.after,
            vec![(vec![24, 28], 5, 17), (vec![-8, -2], 3, 12)],
        ),
    ] {
        let observed: Vec<_> = state
            .snapshots
            .iter()
            .map(|snapshot| {
                (
                    snapshot.q61.clone(),
                    snapshot.sequence,
                    snapshot.monotonic_micros,
                )
            })
            .collect();
        assert_eq!(observed, expected);
        assert!(
            state
                .snapshots
                .iter()
                .flat_map(|snapshot| &snapshot.q61)
                .all(|&value| value != 0 && value / (1_i128 << 37) == 0)
        );
    }
    assert_ne!(
        producer.before.journal_digest,
        producer.after.journal_digest
    );
    assert_ne!(producer.after.journal_digest, consumer.after.journal_digest);
    assert_ne!(producer.after.witness_digest, consumer.after.witness_digest);
    assert_eq!(
        *Digest32::of_bytes(&checked(fs::read(fixture.0.join("children")))).as_array(),
        consumer.after.journal_digest
    );
    assert_eq!(
        *Digest32::of_bytes(&checked(fs::read(fixture.0.join("witness")))).as_array(),
        consumer.after.witness_digest
    );
    println!(
        "verified typed-genesis normal process restart: producer_pid={} consumer_pid={} final_q61={:?} journal_digest={:?}",
        producer.pid,
        consumer.pid,
        consumer
            .after
            .snapshots
            .iter()
            .map(|snapshot| &snapshot.q61)
            .collect::<Vec<_>>(),
        Digest32::from_array(consumer.after.journal_digest)
    );
    // Fixture cleanup occurs here, after both real worker processes have exited.
}
