//! Normal exit/restart of a Phase shadow clone in independent OS processes.
//! Uses the original journal/witness and fixture inference transport. It does
//! not qualify daemon admission, HIA execution, parent fencing or power loss.

use super::*;
use pretty_assertions::assert_eq;
use serde::Deserialize;
use serde::Serialize;
use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;

const PHASE_ENV: &str = "HEPTA_PHASE_CLONE_PROCESS_PHASE";
const ROOT_ENV: &str = "HEPTA_PHASE_CLONE_PROCESS_ROOT";
const START: u64 = (1_u64 << 63) + 17;

#[derive(Debug, Deserialize, Eq, PartialEq, Serialize)]
struct Identity {
    genesis: [u8; 32],
    parent_checkpoint: [u8; 32],
}

#[derive(Debug, Deserialize, Eq, PartialEq, Serialize)]
struct OwnerEvidence {
    complete: Vec<String>,
    probability_bits: Vec<[u64; 4]>,
    sequences: Vec<u64>,
    times: Vec<u64>,
    lineage: String,
    journal: [u8; 32],
    witness: [u8; 32],
}

#[derive(Debug, Deserialize, Eq, PartialEq, Serialize)]
struct ProcessEvidence {
    phase: String,
    pid: u32,
    before: OwnerEvidence,
    after: OwnerEvidence,
    receipt: String,
    calls: usize,
    encoder_calls: usize,
    rejected_reopens: usize,
}

fn retained_file(root: &Path, name: &str) -> File {
    // Workers must never recreate a missing retained journal or witness.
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

fn observe(root: &Path, owner: &Journal, targets: &[Spec]) -> OwnerEvidence {
    let snapshots: Vec<_> = targets
        .iter()
        .map(|target| checked(owner.snapshot(&target.scope)))
        .collect();
    let states: Vec<_> = snapshots
        .iter()
        .map(|snapshot| {
            snapshot
                .checkpoint
                .as_ref()
                .unwrap_or_else(|| panic!("missing Phase state"))
        })
        .collect();
    OwnerEvidence {
        complete: snapshots
            .iter()
            .map(|snapshot| format!("{snapshot:?}"))
            .collect(),
        probability_bits: states
            .iter()
            .map(|state| *state.probability_bits())
            .collect(),
        sequences: states.iter().map(|state| state.sequence()).collect(),
        times: states
            .iter()
            .map(|state| state.monotonic_micros())
            .collect(),
        lineage: format!("{:?}", checked(owner.phase_clone_genesis_receipt())),
        journal: *Digest32::of_bytes(&checked(fs::read(root.join(JOURNAL)))).as_array(),
        witness: *Digest32::of_bytes(&checked(fs::read(root.join("witness")))).as_array(),
    }
}

fn targets(identity: &Identity) -> Vec<Spec> {
    let parent = Digest32::from_array(identity.parent_checkpoint);
    ["left", "right"]
        .into_iter()
        .map(|name| child(name, 2, NUMERIC, d("clock-epoch"), parent))
        .collect()
}

fn reopen(
    root: &Path,
    identity: &Identity,
    source: Spec,
    targets: Vec<Spec>,
) -> Result<Journal, CellExecutionError> {
    Journal::reopen_with_phase_clone_genesis(
        retained_file(root, JOURNAL),
        retained_witness(root),
        source,
        targets,
        Digest32::from_array(identity.genesis),
        /*max_records*/ 64,
    )
}

fn produce(root: &Path) {
    let fixture = Fixture::new();
    let definition = phase_definition(NUMERIC);
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = Transport::default();
    let mut parent = checked(open(&fixture, definition.clone()));
    commit(
        &mut parent,
        &definition,
        &encoder,
        &mut transport,
        request("parent-one", START, [2, 1]),
    );
    let receipt = commit(
        &mut parent,
        &definition,
        &encoder,
        &mut transport,
        request("parent-two", START + 400_000, [1, 0]),
    );
    let snapshot = checked(parent.snapshot(&scope("run1")));
    let state = snapshot
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing parent"));
    let mut identity = Identity {
        genesis: [0; 32],
        parent_checkpoint: *state.digest().as_array(),
    };
    let targets = targets(&identity);
    let genesis = checked(parent.prepare_phase_clone_genesis(
        &scope("run1"),
        &receipt.operation_id,
        receipt.semantic_request_digest,
        id("process-clone"),
        targets.clone(),
    ));
    identity.genesis = *genesis.identity().as_array();
    assert_eq!((transport.calls, encoder.0.get()), (2, 2));
    let live_root = root.join("restart");
    let control_root = root.join("control");
    let mut live = checked(Journal::open_with_phase_clone_genesis(
        retained_file(&live_root, JOURNAL),
        retained_witness(&live_root),
        genesis.clone(),
        /*max_records*/ 64,
    ));
    let mut control = checked(Journal::open_with_phase_clone_genesis(
        retained_file(&control_root, JOURNAL),
        retained_witness(&control_root),
        genesis,
        /*max_records*/ 64,
    ));
    let before = observe(&live_root, &live, &targets);
    assert_eq!(before.probability_bits, vec![*state.probability_bits(); 2]);
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = Transport::default();
    let first = child_request(&targets[0], "left-one", START + 900_000, [2, 2]);
    let receipt = commit(
        &mut live,
        &targets[0].definition,
        &encoder,
        &mut transport,
        first.clone(),
    );
    let mut reference_transport = Transport::default();
    let reference_encoder = Encoder(Cell::new(/*value*/ 0));
    assert_eq!(
        commit(
            &mut control,
            &targets[0].definition,
            &reference_encoder,
            &mut reference_transport,
            first
        ),
        receipt
    );
    let after = observe(&live_root, &live, &targets);
    assert_eq!(after, observe(&control_root, &control, &targets));
    let final_receipt = commit(
        &mut control,
        &targets[1].definition,
        &reference_encoder,
        &mut reference_transport,
        child_request(&targets[1], "right-two", START + 1_300_000, [0, 0]),
    );
    let expected = observe(&control_root, &control, &targets);
    assert_eq!(
        (reference_transport.calls, reference_encoder.0.get()),
        (2, 2)
    );
    let result = ProcessEvidence {
        phase: "producer".to_owned(),
        pid: std::process::id(),
        before,
        after,
        receipt: format!("{receipt:?}"),
        calls: transport.calls,
        encoder_calls: encoder.0.get(),
        rejected_reopens: 0,
    };
    drop((live, control, parent));
    checked(fs::write(
        root.join("identity.json"),
        checked(serde_json::to_vec(&identity)),
    ));
    checked(fs::write(
        root.join("producer.json"),
        checked(serde_json::to_vec(&result)),
    ));
    checked(fs::write(
        root.join("expected.json"),
        checked(serde_json::to_vec(&(
            expected,
            format!("{final_receipt:?}"),
        ))),
    ));
}

fn consume(root: &Path) {
    let identity: Identity = checked(serde_json::from_slice(&checked(fs::read(
        root.join("identity.json"),
    ))));
    let targets = targets(&identity);
    let source = source_spec(&phase_definition(NUMERIC));
    let live_root = root.join("restart");
    // No live parent, genesis payload or checkpoint object crosses this boundary.
    let mut owner = checked(reopen(
        &live_root,
        &identity,
        source.clone(),
        targets.clone(),
    ));
    let before = observe(&live_root, &owner, &targets);
    // Expected observations are consulted only after recovery from retained files.
    let previous: ProcessEvidence = checked(serde_json::from_slice(&checked(fs::read(
        root.join("producer.json"),
    ))));
    assert_ne!(previous.pid, std::process::id());
    assert_eq!(before, previous.after);
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = Transport::default();
    let first = child_request(&targets[0], "left-one", START + 900_000, [2, 2]);
    let replay = checked(enter_cell_step(
        &targets[0].definition,
        &owner,
        &CellRoleEncoderV1(&encoder),
        first.clone(),
        START + 1_000_000,
    ));
    let CellStepEntryV1::Replayed(receipt) = replay else {
        panic!("recovered operation redispatched");
    };
    assert_eq!(format!("{receipt:?}"), previous.receipt);
    let mut conflict = first;
    conflict.observation[0] = 0;
    assert!(matches!(
        enter_cell_step(
            &targets[0].definition,
            &owner,
            &CellRoleEncoderV1(&encoder),
            conflict,
            START + 1_000_000
        ),
        Err(CellExecutionError::OperationConflict)
    ));
    assert_eq!((encoder.0.get(), transport.calls), (0, 0));
    assert_eq!(observe(&live_root, &owner, &targets), before);
    drop(owner);
    let mut numeric: serde_json::Value = checked(serde_json::from_slice(NUMERIC));
    numeric["rate_bits"] = serde_json::json!(2.0_f32.to_bits());
    let mut wrong_frontier = source.clone();
    wrong_frontier.source_frontier = d("wrong-source-frontier");
    let wrong_weights = source_spec(&phase_definition(&checked(serde_json::to_vec(&numeric))));
    for wrong in [wrong_frontier, wrong_weights] {
        assert!(matches!(
            reopen(&live_root, &identity, wrong, targets.clone()),
            Err(CellExecutionError::IncompatibleBundle)
        ));
    }
    let wrong_identity = Identity {
        genesis: *d("wrong-genesis").as_array(),
        parent_checkpoint: identity.parent_checkpoint,
    };
    assert!(matches!(
        reopen(&live_root, &wrong_identity, source.clone(), targets.clone()),
        Err(CellExecutionError::JournalCorrupt)
    ));
    owner = checked(reopen(&live_root, &identity, source, targets.clone()));
    assert_eq!(observe(&live_root, &owner, &targets), before);
    let receipt = commit(
        &mut owner,
        &targets[1].definition,
        &encoder,
        &mut transport,
        child_request(&targets[1], "right-two", START + 1_300_000, [0, 0]),
    );
    let after = observe(&live_root, &owner, &targets);
    let (expected, expected_receipt): (OwnerEvidence, String) = checked(serde_json::from_slice(
        &checked(fs::read(root.join("expected.json"))),
    ));
    assert_eq!(after, expected);
    assert_eq!(format!("{receipt:?}"), expected_receipt);
    assert_eq!(before.complete[0], after.complete[0]);
    assert_ne!(before.probability_bits[1], after.probability_bits[1]);
    let result = ProcessEvidence {
        phase: "consumer".to_owned(),
        pid: std::process::id(),
        before,
        after,
        receipt: format!("{receipt:?}"),
        calls: transport.calls,
        encoder_calls: encoder.0.get(),
        rejected_reopens: 3,
    };
    drop(owner);
    checked(fs::write(
        root.join("consumer.json"),
        checked(serde_json::to_vec(&result)),
    ));
}

#[test]
fn phase_clone_full_state_recovers_in_a_fresh_os_process() {
    if let Some(phase) = std::env::var_os(PHASE_ENV) {
        let root = PathBuf::from(
            std::env::var_os(ROOT_ENV).unwrap_or_else(|| panic!("worker root missing")),
        );
        match phase.to_str() {
            Some("producer") => produce(&root),
            Some("consumer") => consume(&root),
            _ => panic!("invalid worker phase"),
        }
        return;
    }
    let fixture = Fixture::new();
    for directory in ["restart", "control"] {
        let root = fixture.0.join(directory);
        checked(fs::create_dir(&root));
        for name in [JOURNAL, "witness"] {
            drop(checked(
                OpenOptions::new()
                    .write(true)
                    .create_new(true)
                    .open(root.join(name)),
            ));
        }
    }
    let executable = checked(std::env::current_exe());
    let qualified_name = concat!(
        module_path!(),
        "::phase_clone_full_state_recovers_in_a_fresh_os_process"
    );
    let (_, test_name) = qualified_name
        .split_once("::")
        .unwrap_or_else(|| panic!("missing crate prefix"));
    let mut results = Vec::new();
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
        let result: ProcessEvidence = checked(serde_json::from_slice(&checked(fs::read(
            fixture.0.join(format!("{phase}.json")),
        ))));
        assert_eq!((result.phase.as_str(), result.pid), (phase, pid));
        assert_ne!(pid, std::process::id());
        results.push(result);
    }
    let [producer, consumer] = results.as_slice() else {
        panic!("missing workers");
    };
    assert_ne!(producer.pid, consumer.pid);
    assert_eq!(producer.after, consumer.before);
    assert_eq!(producer.before.lineage, consumer.after.lineage);
    assert_eq!(
        (
            producer.calls,
            producer.encoder_calls,
            consumer.calls,
            consumer.encoder_calls
        ),
        (1, 1, 1, 1)
    );
    assert_eq!(consumer.rejected_reopens, 3);
    assert_eq!(producer.before.sequences, vec![2, 2]);
    assert_eq!(producer.after.sequences, vec![3, 2]);
    assert_eq!(consumer.after.sequences, vec![3, 3]);
    assert_eq!(
        consumer.after.times,
        vec![START + 900_000, START + 1_300_000]
    );
    assert!(
        consumer
            .after
            .probability_bits
            .iter()
            .flatten()
            .any(|&bits| (f64::from_bits(bits) * Q as f64).fract() != 0.0)
    );
    println!(
        "phase_clone_process_evidence={}",
        checked(serde_json::to_string(&results))
    );
}
