//! Normal process exit/restart; file damage is covered by separate fault cases.

use super::*;
use pretty_assertions::assert_eq;
use serde_json::json;
use std::fs::OpenOptions;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;

const PHASE_ENV: &str = "HEPTA_PARENT_FENCE_PROCESS_PHASE";
const ROOT_ENV: &str = "HEPTA_PARENT_FENCE_PROCESS_ROOT";

fn cohort() -> Vec<TraceSpec> {
    vec![
        spec("parent", /*width*/ 4, /*generation*/ 1),
        spec("sibling", /*width*/ 2, /*generation*/ 1),
    ]
}

fn open(root: &Path) -> TraceJournal {
    let retained = |name: &str| {
        checked(
            OpenOptions::new()
                .read(true)
                .write(true)
                .open(root.join(name)),
        )
    };
    let witness = checked(FileAnchorWitnessStore::open(
        retained("witness"),
        JournalScope {
            scope_digest: d("cell-owner-journal"),
            objective_digest: d("journal-owner"),
        },
        checked(Generation::new(/*value*/ 1)),
        /*max_records*/ 64,
    ));
    checked(TraceJournal::open(
        retained("source"),
        witness,
        cohort(),
        /*max_records*/ 64,
    ))
}

fn last_input(parent: &TraceSpec) -> CellStepInputV1 {
    raw_input(parent, "low-two", /*time*/ 12, &[1, -1, 3, -3])
}

fn request(parent: &TraceSpec, identity: Digest32) -> CellTemporalSplitFenceRequestV1 {
    let input = last_input(parent);
    CellTemporalSplitFenceRequestV1 {
        scope: parent.scope.clone(),
        source_operation_id: input.operation_id.clone(),
        source_request_digest: checked(canonical_cell_step_request_digest_v1(
            &parent.definition,
            &input,
        )),
        migration_operation_id: id("process-freeze"),
        children: children(),
        expected_genesis_digest: identity,
    }
}

fn perform(
    journal: &mut TraceJournal,
    spec: &TraceSpec,
    encoder: &RawEncoder,
    model: &mut Echo,
    input: CellStepInputV1,
) {
    let time = input.monotonic_micros;
    let token = checked(prepare_cell_step(
        &spec.definition,
        journal,
        encoder,
        input,
        time,
    ));
    let inferred = checked(infer_cell(token, journal, model, time));
    checked(commit_cell_step(
        journal,
        checked(decide_cell(inferred, time)),
        time,
    ));
}

fn observe(journal: &mut TraceJournal, parent: &TraceSpec) -> serde_json::Value {
    let snapshot = checked(journal.snapshot(&parent.scope));
    let checkpoint = snapshot
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing parent"));
    json!({
        "snapshot": format!("{snapshot:?}"),
        "q61": checkpoint.trace_q61().iter().map(ToString::to_string).collect::<Vec<_>>(),
        "fence": format!("{:?}", checked(journal.parent_fence_receipt(&parent.scope))),
        "head": format!("{:?}", journal.head),
        "journal_digest": Digest32::of_bytes(&checked(crate::journal_lock::snapshot_bytes(&mut journal.file))).as_array(),
        "witness_digest": Digest32::of_bytes(&checked(journal.witness.snapshot_bytes())).as_array(),
    })
}

fn producer(root: &Path) {
    let specs = cohort();
    let mut journal = open(root);
    let encoder = RawEncoder::default();
    let mut model = Echo::default();
    for (operation, time, drive) in [
        ("initial", 10, [0; 4]),
        ("low-one", 11, [1, -1, 3, -3]),
        ("low-two", 12, [1, -1, 3, -3]),
    ] {
        perform(
            &mut journal,
            &specs[0],
            &encoder,
            &mut model,
            raw_input(&specs[0], operation, time, &drive),
        );
    }
    let input = last_input(&specs[0]);
    let chosen = checked(journal.prepare_split_genesis(
        &specs[0].scope,
        &input.operation_id,
        checked(canonical_cell_step_request_digest_v1(
            &specs[0].definition,
            &input,
        )),
        id("process-freeze"),
        children(),
    ));
    let selection = request(&specs[0], chosen.identity());
    let frozen = checked(journal.fence_split_genesis(selection.clone()));
    perform(
        &mut journal,
        &specs[1],
        &encoder,
        &mut model,
        raw_input(&specs[1], "sibling-producer", /*time*/ 20, &[1; 2]),
    );
    assert_ne!(journal.head, Some(frozen.1.fence_frame_anchor));
    assert_eq!(checked(journal.fence_split_genesis(selection)), frozen);
    let result = json!({ "phase": "producer", "pid": std::process::id(),
        "observation": observe(&mut journal, &specs[0]), "model_calls": model.0 });
    assert_eq!(result["observation"]["q61"], json!(["2", "-2", "8", "-8"]));
    drop(journal);
    checked(fs::write(
        root.join("identity"),
        chosen.identity().as_array(),
    ));
    checked(fs::write(
        root.join("producer.json"),
        checked(serde_json::to_vec(&result)),
    ));
}

fn consumer(root: &Path) {
    let specs = cohort();
    // This open uses only retained journal/witness and original definitions.
    let mut journal = open(root);
    let before = observe(&mut journal, &specs[0]);
    let identity: [u8; 32] = checked(checked(fs::read(root.join("identity"))).try_into());
    let selection = request(&specs[0], Digest32::from_array(identity));
    let frozen = checked(journal.fence_split_genesis(selection.clone()));
    assert_eq!(observe(&mut journal, &specs[0]), before);
    let encoder = RawEncoder::default();
    let mut model = Echo::default();
    let mut learner = Learner::default();
    assert!(matches!(
        prepare_cell_step(
            &specs[0].definition,
            &journal,
            &encoder,
            raw_input(&specs[0], "blocked-consumer", /*time*/ 30, &[1; 4]),
            /*now_micros*/ 30
        ),
        Err(CellExecutionError::PartitionFenced)
    ));
    assert_eq!(
        propose_cell_update(
            &specs[0].definition,
            &journal,
            &mut learner,
            &update_request(&specs[0])
        ),
        Err(CellExecutionError::PartitionFenced)
    );
    assert_eq!(
        journal.reset_at_frontier(&specs[0].scope, d("new-frontier"), /*writer_epoch*/ 99),
        Err(CellExecutionError::PartitionFenced)
    );
    assert_eq!((encoder.0.borrow().len(), model.0, learner.0), (0, 0, 0));
    assert_eq!(observe(&mut journal, &specs[0]), before);
    perform(
        &mut journal,
        &specs[1],
        &encoder,
        &mut model,
        raw_input(&specs[1], "sibling-consumer", /*time*/ 30, &[2; 2]),
    );
    assert_eq!(checked(journal.fence_split_genesis(selection)), frozen);
    let after = observe(&mut journal, &specs[0]);
    assert_eq!(before["snapshot"], after["snapshot"]);
    assert_eq!(before["fence"], after["fence"]);
    assert_ne!(before["head"], after["head"]);
    let previous: serde_json::Value = checked(serde_json::from_slice(&checked(fs::read(
        root.join("producer.json"),
    ))));
    assert_eq!(before, previous["observation"]);
    let result = json!({ "phase": "consumer", "pid": std::process::id(),
        "before": before, "after": after, "model_calls": model.0, "learner_calls": learner.0 });
    drop(journal);
    checked(fs::write(
        root.join("consumer.json"),
        checked(serde_json::to_vec(&result)),
    ));
}

#[test]
fn parent_fence_is_recovered_before_any_new_work_in_a_fresh_os_process() {
    if let Some(phase) = std::env::var_os(PHASE_ENV) {
        let root = PathBuf::from(
            std::env::var_os(ROOT_ENV).unwrap_or_else(|| panic!("worker root missing")),
        );
        match phase.to_str() {
            Some("producer") => producer(&root),
            Some("consumer") => consumer(&root),
            _ => panic!("unknown worker phase"),
        }
        return;
    }
    let fixture = Fixture::new();
    drop(fixture.file("source"));
    drop(fixture.witness());
    let executable = checked(std::env::current_exe());
    let qualified = concat!(
        module_path!(),
        "::parent_fence_is_recovered_before_any_new_work_in_a_fresh_os_process"
    );
    let (_, test_name) = qualified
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
        let result: serde_json::Value = checked(serde_json::from_slice(&checked(fs::read(
            fixture.0.join(format!("{phase}.json")),
        ))));
        assert_eq!(result["phase"], phase);
        assert_eq!(result["pid"], pid);
        assert_ne!(pid, std::process::id());
        results.push(result);
    }
    assert_ne!(results[0]["pid"], results[1]["pid"]);
    assert_eq!(results[0]["model_calls"], 4);
    assert_eq!(results[1]["model_calls"], 1);
    assert_eq!(results[1]["learner_calls"], 0);
    println!(
        "PARENT_FENCE_PROCESS_EVIDENCE={}",
        checked(serde_json::to_string(&results))
    );
}
