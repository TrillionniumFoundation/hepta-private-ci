//! Fresh OS process recovery from already-witnessed Phase genesis and journals.
//! The parent advances before restart; no checkpoint/capability is imported.
//! Normal exits, one executable/platform, and fixture transport only.

use super::*;
use crate::cell_journal::tests::journal_bytes;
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

const PHASE_ENV: &str = "HEPTA_PHASE_BELIEF_PROCESS_PHASE";
const ROOT_ENV: &str = "HEPTA_PHASE_BELIEF_PROCESS_ROOT";
const START: u64 = (1_u64 << 63) + 17;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
struct Binding {
    identity: [u8; 32],
    lineage: [u8; 32],
}

#[derive(Debug, Deserialize, Eq, PartialEq, Serialize)]
struct SnapshotEvidence {
    complete: String,
    probability_bits: [u64; 4],
    sequence: u64,
    monotonic_micros: u64,
}

#[derive(Debug, Deserialize, Eq, PartialEq, Serialize)]
struct OwnersEvidence {
    // Parent, left, right; both children share one two-partition journal.
    snapshots: Vec<SnapshotEvidence>,
    genesis_receipt: String,
    // Parent journal/witness, then children journal/witness.
    retained_digests: Vec<[u8; 32]>,
}

#[derive(Debug, Deserialize, Eq, PartialEq, Serialize)]
struct ProcessEvidence {
    phase: String,
    pid: u32,
    binding: Binding,
    before: OwnersEvidence,
    after: OwnersEvidence,
    receipts: Vec<String>,
    replayed: Vec<String>,
    encoder_calls: usize,
    model_calls: usize,
    stale_prepare_error: Option<String>,
}

fn retained_file(root: &Path, owner: &str, name: &str) -> File {
    // Both workers require the original files: no create, truncate or repair.
    checked(
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(root.join(owner).join(name)),
    )
}

fn retained_witness(root: &Path, owner: &str) -> FileAnchorWitnessStore {
    checked(FileAnchorWitnessStore::open(
        retained_file(root, owner, "witness"),
        JournalScope {
            scope_digest: d("cell-owner-journal"),
            objective_digest: d("journal-owner"),
        },
        checked(Generation::new(/*value*/ 1)),
        /*max_records*/ 64,
    ))
}

fn retained_digests(root: &Path) -> Vec<[u8; 32]> {
    ["parent", "children"]
        .into_iter()
        .flat_map(|owner| {
            [JOURNAL, "witness"].map(|name| {
                *Digest32::of_bytes(&checked(fs::read(root.join(owner).join(name)))).as_array()
            })
        })
        .collect()
}

fn held_digests(owner: &mut Journal) -> [[u8; 32]; 2] {
    [
        *Digest32::of_bytes(&journal_bytes(owner)).as_array(),
        *Digest32::of_bytes(&checked(owner.witness.snapshot_bytes())).as_array(),
    ]
}

fn open_parent(root: &Path, source: &Spec) -> Journal {
    checked(Journal::open(
        retained_file(root, "parent", JOURNAL),
        retained_witness(root, "parent"),
        vec![source.clone()],
        /*max_records*/ 64,
    ))
}

fn targets(lineage: Digest32) -> Vec<Spec> {
    ["left", "right"]
        .into_iter()
        .map(|name| child(name, 2, NUMERIC, d("clock-epoch"), lineage))
        .collect()
}

fn snapshot(owner: &Journal, spec: &Spec) -> SnapshotEvidence {
    let value = checked(owner.snapshot(&spec.scope));
    let state = value
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing state"));
    SnapshotEvidence {
        complete: format!("{value:?}"),
        probability_bits: *state.probability_bits(),
        sequence: state.sequence(),
        monotonic_micros: state.monotonic_micros(),
    }
}

fn inspect(
    parent: &mut Journal,
    children: &mut Journal,
    source: &Spec,
    targets: &[Spec],
) -> OwnersEvidence {
    OwnersEvidence {
        snapshots: vec![
            snapshot(parent, source),
            snapshot(children, &targets[0]),
            snapshot(children, &targets[1]),
        ],
        genesis_receipt: format!("{:?}", checked(children.phase_clone_genesis_receipt())),
        retained_digests: held_digests(parent)
            .into_iter()
            .chain(held_digests(children))
            .collect(),
    }
}

fn producer(root: &Path) {
    let source = source_spec(&phase_definition(NUMERIC));
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut model = Transport::default();
    let mut parent = open_parent(root, &source);
    commit(
        &mut parent,
        &source.definition,
        &encoder,
        &mut model,
        request("parent-one", START, [2, 1]),
    );
    let old = commit(
        &mut parent,
        &source.definition,
        &encoder,
        &mut model,
        request("parent-clone-point", START + 400_000, [1, 0]),
    );
    let source_snapshot = checked(parent.snapshot(&source.scope));
    let state = source_snapshot
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing source"));
    assert!(
        state
            .probabilities()
            .iter()
            .any(|p| (p * Q as f64).fract() != 0.0)
    );
    let targets = targets(state.digest());
    let genesis = checked(parent.prepare_phase_clone_genesis(
        &source.scope,
        &old.operation_id,
        old.semantic_request_digest,
        id("process-clone"),
        targets.clone(),
    ));
    let binding = Binding {
        identity: *genesis.identity().as_array(),
        lineage: *state.digest().as_array(),
    };
    let mut children = checked(Journal::open_with_phase_clone_genesis(
        retained_file(root, "children", JOURNAL),
        retained_witness(root, "children"),
        genesis,
        /*max_records*/ 64,
    ));
    let before = inspect(&mut parent, &mut children, &source, &targets);
    for child in &before.snapshots[1..] {
        assert_eq!(
            (
                child.probability_bits,
                child.sequence,
                child.monotonic_micros
            ),
            (
                *state.probability_bits(),
                state.sequence(),
                state.monotonic_micros()
            )
        );
    }
    let left = commit(
        &mut children,
        &targets[0].definition,
        &encoder,
        &mut model,
        child_request(&targets[0], "left-before-restart", START + 900_000, [2, 2]),
    );
    let right = commit(
        &mut children,
        &targets[1].definition,
        &encoder,
        &mut model,
        child_request(&targets[1], "right-before-restart", START + 900_000, [0, 0]),
    );
    // Parent is no longer at the clone checkpoint when the consumer starts.
    let current = commit(
        &mut parent,
        &source.definition,
        &encoder,
        &mut model,
        request("parent-advanced", START + 1_100_000, [1, 1]),
    );
    let after = inspect(&mut parent, &mut children, &source, &targets);
    assert_ne!(after.snapshots[0], before.snapshots[0]);
    assert_ne!(
        after.snapshots[1].probability_bits,
        after.snapshots[2].probability_bits
    );
    assert_eq!(before.genesis_receipt, after.genesis_receipt);
    let evidence = ProcessEvidence {
        phase: "producer".to_owned(),
        pid: std::process::id(),
        binding: binding.clone(),
        before,
        after,
        receipts: [old, current, left, right]
            .iter()
            .map(|r| format!("{r:?}"))
            .collect(),
        replayed: Vec::new(),
        encoder_calls: encoder.0.get(),
        model_calls: model.calls,
        stale_prepare_error: None,
    };
    drop(children);
    drop(parent);
    checked(fs::write(
        root.join("binding.json"),
        checked(serde_json::to_vec(&binding)),
    ));
    checked(fs::write(
        root.join("producer.json"),
        checked(serde_json::to_vec(&evidence)),
    ));
}

fn consumer(root: &Path) {
    // Only identity and role-lineage metadata precede the real reopen.
    // Neither an old checkpoint nor a serialized capability is an input.
    let binding: Binding = checked(serde_json::from_slice(&checked(fs::read(
        root.join("binding.json"),
    ))));
    let source = source_spec(&phase_definition(NUMERIC));
    let targets = targets(Digest32::from_array(binding.lineage));
    let saved_files = retained_digests(root);
    let mut parent = open_parent(root, &source);
    assert!(matches!(
        Journal::reopen_with_phase_clone_genesis(
            retained_file(root, "children", JOURNAL),
            retained_witness(root, "children"),
            source.clone(),
            targets.clone(),
            d("wrong-identity"),
            /*max_records*/ 64,
        ),
        Err(CellExecutionError::JournalCorrupt)
    ));
    let mut retained_after_rejection = held_digests(&mut parent).to_vec();
    retained_after_rejection.extend([JOURNAL, "witness"].map(|name| {
        *Digest32::of_bytes(&checked(fs::read(root.join("children").join(name)))).as_array()
    }));
    assert_eq!(retained_after_rejection, saved_files);
    let mut children = checked(Journal::reopen_with_phase_clone_genesis(
        retained_file(root, "children", JOURNAL),
        retained_witness(root, "children"),
        source.clone(),
        targets.clone(),
        Digest32::from_array(binding.identity),
        /*max_records*/ 64,
    ));
    let before = inspect(&mut parent, &mut children, &source, &targets);
    // Expected observations are read only after both production opens.
    let previous: ProcessEvidence = checked(serde_json::from_slice(&checked(fs::read(
        root.join("producer.json"),
    ))));
    assert_ne!(previous.pid, std::process::id());
    assert_eq!(binding, previous.binding);
    assert_eq!(before, previous.after);
    assert_eq!(before.retained_digests, saved_files);
    let old_input = request("parent-clone-point", START + 400_000, [1, 0]);
    let old_digest = checked(canonical_cell_step_request_digest_v1(
        &source.definition,
        &old_input,
    ));
    assert!(matches!(
        parent.witnessed_checkpoint(&source.scope, &old_input.operation_id, old_digest),
        Err(CellExecutionError::CommitConflict)
    ));
    let stale = parent
        .prepare_phase_clone_genesis(
            &source.scope,
            &old_input.operation_id,
            old_digest,
            id("process-clone"),
            targets.clone(),
        )
        .expect_err("advanced parent reissued an old source capability");
    assert_eq!(stale, CellExecutionError::CommitConflict);
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut model = Transport::default();
    let mut replayed = Vec::new();
    for (owner, spec, input) in [
        (&parent, &source, old_input),
        (
            &parent,
            &source,
            request("parent-advanced", START + 1_100_000, [1, 1]),
        ),
        (
            &children,
            &targets[0],
            child_request(&targets[0], "left-before-restart", START + 900_000, [2, 2]),
        ),
        (
            &children,
            &targets[1],
            child_request(&targets[1], "right-before-restart", START + 900_000, [0, 0]),
        ),
    ] {
        let entry = checked(enter_cell_step(
            &spec.definition,
            owner,
            &CellRoleEncoderV1(&encoder),
            input,
            START + 1_200_000,
        ));
        let CellStepEntryV1::Replayed(receipt) = entry else {
            panic!("committed operation redispatched")
        };
        replayed.push(format!("{receipt:?}"));
    }
    assert_eq!(replayed, previous.receipts);
    assert_eq!((encoder.0.get(), model.calls), (0, 0));
    assert_eq!(
        inspect(&mut parent, &mut children, &source, &targets),
        before
    );
    let left = commit(
        &mut children,
        &targets[0].definition,
        &encoder,
        &mut model,
        child_request(&targets[0], "left-after-restart", START + 1_300_000, [1, 2]),
    );
    assert_eq!(snapshot(&children, &targets[1]), before.snapshots[2]);
    assert_eq!(snapshot(&parent, &source), before.snapshots[0]);
    let left_after = checked(children.snapshot(&targets[0].scope));
    let right = commit(
        &mut children,
        &targets[1].definition,
        &encoder,
        &mut model,
        child_request(
            &targets[1],
            "right-after-restart",
            START + 1_400_000,
            [0, 1],
        ),
    );
    assert_eq!(checked(children.snapshot(&targets[0].scope)), left_after);
    assert_eq!(snapshot(&parent, &source), before.snapshots[0]);
    let children_after = targets
        .iter()
        .map(|t| checked(children.snapshot(&t.scope)))
        .collect::<Vec<_>>();
    let current = commit(
        &mut parent,
        &source.definition,
        &encoder,
        &mut model,
        request("parent-after-restart", START + 1_500_000, [2, 0]),
    );
    assert_eq!(
        targets
            .iter()
            .map(|t| checked(children.snapshot(&t.scope)))
            .collect::<Vec<_>>(),
        children_after
    );
    let after = inspect(&mut parent, &mut children, &source, &targets);
    assert_eq!(after.genesis_receipt, before.genesis_receipt);
    let evidence = ProcessEvidence {
        phase: "consumer".to_owned(),
        pid: std::process::id(),
        binding,
        before,
        after,
        receipts: [current, left, right]
            .iter()
            .map(|r| format!("{r:?}"))
            .collect(),
        replayed,
        encoder_calls: encoder.0.get(),
        model_calls: model.calls,
        stale_prepare_error: Some(format!("{stale:?}")),
    };
    drop(children);
    drop(parent);
    checked(fs::write(
        root.join("consumer.json"),
        checked(serde_json::to_vec(&evidence)),
    ));
}

#[test]
fn phase_parent_and_shadow_children_recover_in_fresh_os_processes() {
    if let Some(phase) = std::env::var_os(PHASE_ENV) {
        let root = PathBuf::from(
            std::env::var_os(ROOT_ENV).unwrap_or_else(|| panic!("worker root missing")),
        );
        match phase.to_str() {
            Some("producer") => producer(&root),
            Some("consumer") => consumer(&root),
            Some(other) => panic!("unknown phase {other}"),
            None => panic!("invalid phase"),
        }
        return;
    }
    let fixture = Fixture::new();
    for owner in ["parent", "children"] {
        checked(fs::create_dir(fixture.0.join(owner)));
        for name in [JOURNAL, "witness"] {
            drop(checked(
                OpenOptions::new()
                    .read(true)
                    .write(true)
                    .create_new(true)
                    .open(fixture.0.join(owner).join(name)),
            ));
        }
    }
    let executable = checked(std::env::current_exe());
    let qualified_name = concat!(
        module_path!(),
        "::phase_parent_and_shadow_children_recover_in_fresh_os_processes"
    );
    let (_, test_name) = qualified_name
        .split_once("::")
        .unwrap_or_else(|| panic!("missing crate prefix"));
    println!("PHASE_PROCESS_BINARY={}", executable.display());
    let mut results = Vec::new();
    let mut original_bytes = Vec::new();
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
        let io = serde_json::json!({
            "phase": phase, "pid": pid, "stdin": null,
            "argv": ["--exact", test_name, "--nocapture", "--test-threads=1"],
            "stdout": String::from_utf8_lossy(&output.stdout),
            "stderr": String::from_utf8_lossy(&output.stderr), "exit_code": output.status.code(),
        });
        println!("PHASE_WORKER_IO={io}");
        assert_eq!(output.status.code(), Some(0), "{io}");
        let bytes = checked(fs::read(fixture.0.join(format!("{phase}.json"))));
        let result: ProcessEvidence = checked(serde_json::from_slice(&bytes));
        assert_eq!((result.phase.as_str(), result.pid), (phase, pid));
        assert_ne!(pid, std::process::id());
        println!(
            "PHASE_PROCESS_EVIDENCE={}",
            checked(serde_json::to_string(&result))
        );
        results.push(result);
        original_bytes.push(bytes);
    }
    let [producer, consumer] = results.as_slice() else {
        panic!("missing results")
    };
    assert_ne!(producer.pid, consumer.pid);
    assert_eq!(producer.binding, consumer.binding);
    assert_eq!(producer.after, consumer.before);
    assert_eq!(producer.receipts, consumer.replayed);
    assert_eq!(
        producer.before.genesis_receipt,
        consumer.after.genesis_receipt
    );
    assert_eq!((producer.encoder_calls, producer.model_calls), (5, 5));
    assert_eq!((consumer.encoder_calls, consumer.model_calls), (3, 3));
    assert_eq!(
        consumer.stale_prepare_error.as_deref(),
        Some("CommitConflict")
    );
    assert_eq!(
        consumer
            .after
            .snapshots
            .iter()
            .map(|s| s.sequence)
            .collect::<Vec<_>>(),
        vec![4, 4, 4]
    );
    assert_eq!(
        consumer
            .after
            .snapshots
            .iter()
            .map(|s| s.monotonic_micros)
            .collect::<Vec<_>>(),
        vec![START + 1_500_000, START + 1_300_000, START + 1_400_000]
    );
    assert_eq!(
        retained_digests(&fixture.0),
        consumer.after.retained_digests
    );
    for (phase, bytes) in ["producer", "consumer"].into_iter().zip(original_bytes) {
        assert_eq!(
            checked(fs::read(fixture.0.join(format!("{phase}.json")))),
            bytes
        );
    }
    let retained_binding: Binding = checked(serde_json::from_slice(&checked(fs::read(
        fixture.0.join("binding.json"),
    ))));
    assert_eq!(retained_binding, producer.binding);
    // Fixture cleanup happens only after both independent worker exits.
}
