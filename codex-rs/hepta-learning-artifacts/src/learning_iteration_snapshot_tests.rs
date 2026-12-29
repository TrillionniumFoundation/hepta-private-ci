//! Repository qualification metadata only. No model training, external owner,
//! FinalUse, task publication or application of a candidate is performed.
use pretty_assertions::assert_eq;

use super::*;
use crate::LearningEvaluationDispositionV1;
use crate::LearningIterationDispositionV1;
use crate::LearningIterationObservationV1;
use crate::LearningIterationStageV1;
use crate::LearningProposalDispositionV1;
use crate::LearningUpdateScopeV2;
use crate::RetainedUseInputsV1;
use crate::RetainedUseWaitV1;
use crate::learning_iteration_test_support::digest;
use crate::learning_iteration_test_support::owners;
use crate::learning_iteration_test_support::receipt;
use crate::learning_iteration_test_support::request;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;

fn scope() -> FrozenLearningScopeV2 {
    FrozenLearningScopeV2::freeze(
        &request(),
        &owners(),
        LearningUpdateScopeV2::Cell,
        digest("rule"),
    )
    .fixture("original scope")
}

fn through(stages: usize) -> LearningIterationCoordinatorV1 {
    let mut c = LearningIterationCoordinatorV1::new(request(), owners())
        .fixture("iteration")
        .with_frozen_scope(scope())
        .fixture("scope");
    for _ in 0..stages {
        c.record(receipt(&c), /*now_unix_seconds*/ 20)
            .fixture("stage");
    }
    c
}

fn retained(prior: usize) -> LearningIterationCoordinatorV1 {
    let mut c = through(prior);
    let mut decision = receipt(&c);
    match &mut decision.observation {
        LearningIterationObservationV1::Evaluation { disposition, .. } => {
            *disposition = LearningEvaluationDispositionV1::NoUpdate;
        }
        LearningIterationObservationV1::Proposal { disposition, .. } => {
            *disposition = LearningProposalDispositionV1::NoAdmissibleUpdate;
        }
        _ => panic!("decision fixture"),
    }
    c.record(decision, /*now_unix_seconds*/ 20)
        .fixture("retain");
    c
}

fn waiting(c: &LearningIterationCoordinatorV1) -> RetainedUseWaitV1 {
    RetainedUseInputsV1 {
        iteration: Some(c),
        progress: None,
    }
    .wait()
    .fixture("pending use")
}

#[test]
fn complete_snapshot_preserves_both_retention_paths_and_replays_selection() {
    for prior in [3, 4] {
        let dir = artifact_test_dir();
        let c = retained(prior);
        let original = c.snapshot().clone();
        let pin = write_learning_iteration_snapshot_beneath(dir.path(), "before", &c, &scope())
            .fixture("first create");
        drop(c);
        let open = |file| File::open(dir.path().join(file)).fixture("open read only");
        let mut restored = read_learning_iteration_snapshot(open("before"), pin, scope())
            .fixture("restore before selection");
        assert_eq!(restored.snapshot(), &original);
        assert_eq!(waiting(&restored), RetainedUseWaitV1::Selection);
        let selection = receipt(&restored);
        restored
            .record(selection.clone(), /*now_unix_seconds*/ 20)
            .fixture("select original");
        let selected = restored.snapshot().clone();
        let after =
            write_learning_iteration_snapshot_beneath(dir.path(), "selected", &restored, &scope())
                .fixture("new immutable checkpoint");
        drop(restored);
        let mut again = read_learning_iteration_snapshot(open("selected"), after, scope())
            .fixture("restore selected");
        assert_eq!(again.snapshot(), &selected);
        assert_eq!(
            again.record(selection, /*now_unix_seconds*/ 20),
            Ok(after.head_digest)
        );
        assert_eq!(again.snapshot(), &selected);
        assert_eq!(
            again.disposition(),
            LearningIterationDispositionV1::NoUpdate
        );
        assert_eq!(again.next_stage(), Some(LearningIterationStageV1::NextUse));
        assert_eq!(waiting(&again), RetainedUseWaitV1::NextTask);
        assert_eq!(
            read_learning_iteration_snapshot(open("before"), pin, scope())
                .fixture("first unchanged")
                .snapshot(),
            &original
        );
    }
}

#[test]
fn checkpoint_keeps_the_external_scope_and_head_binding() {
    let dir = artifact_test_dir();
    let c = through(/*stages*/ 3);
    let expected = write_learning_iteration_snapshot_beneath(dir.path(), "only", &c, &scope())
        .fixture("create");
    let open = || File::open(dir.path().join("only")).fixture("open");
    let other = FrozenLearningScopeV2::freeze(
        &request(),
        &owners(),
        LearningUpdateScopeV2::Cell,
        digest("other-rule"),
    )
    .fixture("different rule");
    assert_eq!(
        read_learning_iteration_snapshot(open(), expected, other).err(),
        Some(ArtifactStorageError::ScopeMismatch)
    );
    let stale = LearningIterationSnapshotReceiptV1 {
        head_digest: digest("other-head"),
        ..expected
    };
    assert_eq!(
        read_learning_iteration_snapshot(open(), stale, scope()).err(),
        Some(ArtifactStorageError::Corrupt)
    );
    assert_eq!(
        write_learning_iteration_snapshot_beneath(dir.path(), "only", &c, &scope()),
        Err(ArtifactStorageError::AlreadyExists)
    );
    assert_eq!(
        read_learning_iteration_snapshot(open(), expected, scope())
            .fixture("original")
            .snapshot(),
        c.snapshot()
    );
}

#[test]
fn file_codec_preserves_both_final_variant_layouts_without_recording_them() {
    let mut baseline = retained(/*prior*/ 3);
    baseline
        .record(receipt(&baseline), /*now_unix_seconds*/ 20)
        .fixture("selection");
    for c in [baseline, through(/*stages*/ 6)] {
        let original = c.snapshot().clone();
        // Exercise the two complete layouts strictly as fixture data.
        let mut layout = original.clone();
        layout.receipts.push(receipt(&c));
        let encoded = wire::encode(&layout, scope().binding()).fixture("encode fixture");
        let decoded = wire::decode(&encoded, scope().binding()).fixture("decode fixture");
        assert_eq!(decoded, layout);
        assert_eq!(c.snapshot(), &original);
        assert_eq!(c.next_stage(), Some(LearningIterationStageV1::NextUse));
    }
}

#[cfg(unix)]
#[test]
fn fresh_process_reads_the_original_checkpoint_and_waits_for_selection() {
    const CHILD: &str = "HEPTA_ITERATION_SNAPSHOT_TEST_READER";
    const CASE: &str = "learning_iteration_snapshot::tests::fresh_process_reads_the_original_checkpoint_and_waits_for_selection";
    const DONE: &str = "B04_CHECKPOINT reader=fresh original=true wait=selection";
    if let Ok(public_pin) = std::env::var(CHILD) {
        let mut fields = public_pin.split('/');
        let parent: u32 = fields.next().fixture("pid").parse().fixture("parent");
        assert_ne!(parent, std::process::id());
        let original_scope = scope();
        let pin = LearningIterationSnapshotReceiptV1 {
            scope_binding: original_scope.binding(),
            head_digest: fields.next().fixture("head").parse().fixture("head digest"),
            file_digest: fields.next().fixture("file").parse().fixture("file digest"),
            records: fields.next().fixture("rows").parse().fixture("count"),
            encoded_bytes: fields.next().fixture("size").parse().fixture("size"),
        };
        assert!(fields.next().is_none());
        let dir = std::env::current_dir().fixture("test root");
        assert!(
            dir.file_name()
                .is_some_and(|s| s.to_string_lossy().starts_with("hepta-a-"))
        );
        let file = File::open("original").fixture("open original");
        let restored =
            read_learning_iteration_snapshot(file, pin, original_scope).fixture("disk replay");
        assert_eq!(waiting(&restored), RetainedUseWaitV1::Selection);
        assert_eq!(
            restored.disposition(),
            LearningIterationDispositionV1::NoUpdate
        );
        assert_eq!(
            restored.next_task_bundle(),
            Some(&restored.snapshot().request.selected_bundle)
        );
        eprintln!("{DONE}");
        return;
    }
    let dir = artifact_test_dir();
    let c = retained(/*prior*/ 4);
    let receipt = write_learning_iteration_snapshot_beneath(dir.path(), "original", &c, &scope())
        .fixture("persist");
    drop(c);
    File::open(dir.path())
        .fixture("directory")
        .sync_all()
        .fixture("sync parent");
    let path = dir.path().join("original");
    let before = std::fs::read(&path).fixture("before");
    let head = receipt.head_digest;
    let digest = receipt.file_digest;
    let rows = receipt.records;
    let size = receipt.encoded_bytes;
    let pid = std::process::id();
    let output = std::process::Command::new(std::env::current_exe().fixture("libtest binary"))
        .args(["--exact", CASE, "--nocapture", "--test-threads", "1"])
        .env_clear()
        .env(CHILD, format!("{pid}/{head}/{digest}/{rows}/{size}"))
        .current_dir(dir.path())
        .output()
        .fixture("isolated reader");
    assert!(output.status.success(), "checkpoint reader failed");
    assert_eq!(
        String::from_utf8_lossy(&output.stderr)
            .lines()
            .filter(|s| *s == DONE)
            .count(),
        1
    );
    assert!(std::fs::read(&path).fixture("after") == before);
    eprintln!("{DONE} unchanged=true");
}
