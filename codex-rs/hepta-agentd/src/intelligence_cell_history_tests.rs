//! Consumer regression tests use the existing explicit model/scorer fixtures.
//! They stop before the separate authenticated product host qualification gate.
use super::*;

fn population(
    path: &Path,
    value: &Fixture,
) -> (
    CellPopulationRunV1<FileAnchorWitnessStore>,
    CellStepInputV1,
    CellStepInputV1,
) {
    let (first, definition, file, witness) =
        components(path, value, /*observation*/ 3, "agent.product");
    let mut peer_definition = definition.clone();
    peer_definition.cell_id = id("cell.peer");
    let mut peer = first.clone();
    peer.scope.cell_id = peer_definition.cell_id.clone();
    peer.operation_id = canonical_agentd_cell_operation_id_v1(
        &neural_input(value),
        &peer.scope,
        peer.source_frontier,
    )
    .expect("peer operation");
    peer.observation = vec![1];
    let run = CellPopulationRunV1::open(
        file,
        witness,
        vec![
            CellJournalPartitionV1 {
                scope: first.scope.clone(),
                definition,
                source_frontier: first.source_frontier,
                writer_epoch: 1,
            },
            CellJournalPartitionV1 {
                scope: peer.scope.clone(),
                definition: peer_definition,
                source_frontier: peer.source_frontier,
                writer_epoch: 1,
            },
        ],
        /*max_records*/ 32,
    )
    .expect("original frozen two-partition population");
    (run, first, peer)
}

fn complete(
    run: &mut CellPopulationRunV1<FileAnchorWitnessStore>,
    value: &Fixture,
    step: &CellStepInputV1,
    control: &Arc<Mutex<ControlState>>,
    scorer: &mut Scorer,
) -> Result<AgentdCellStageCompletionV1, CanonicalPortFailureV1> {
    let mut binding = AgentdCellStepBindingV1::new(
        run,
        &neural_input(value),
        step,
        value.inputs.intuition_request.clone(),
        /*now_micros*/ 11,
    )?;
    let receipt = binding
        .population()
        .step(
            &Encoder,
            &mut Control(Arc::clone(control)),
            step.clone(),
            || 11,
        )
        .expect("original Cell step or exact replay");
    binding.finish(receipt, /*now_micros*/ 13, scorer)
}

#[test]
fn shared_partition_advance_keeps_original_scoring_identity_after_cold_replay() {
    let directory = tempfile::tempdir().expect("directory");
    let value = fixture();
    let control = Arc::new(Mutex::new(ControlState::default()));
    let capture = Arc::new(Mutex::new(Vec::new()));
    let mut scorer = Scorer(Arc::clone(&capture), CanonicalRiskRuleV1::HighOnlySlowPath);
    let (mut run, first, peer) = population(directory.path(), &value);
    let original = complete(&mut run, &value, &first, &control, &mut scorer)
        .expect("first actual consumer completion");
    let original_shared_head = original.features.checkpoint().shared_frame_anchor;
    let expected = (
        original.policy.request,
        original.policy.product.scoring.feature_snapshot_digest,
    );
    run.step(&Encoder, &mut Control(Arc::clone(&control)), peer, || 13)
        .expect("peer advances the same journal");
    let replay = complete(&mut run, &value, &first, &control, &mut scorer)
        .expect("same operation after peer commit");
    assert_ne!(
        replay.features.checkpoint().shared_frame_anchor,
        original_shared_head,
        "current shared head must still report the peer commit"
    );
    assert_eq!(
        (
            replay.policy.request,
            replay.policy.product.scoring.feature_snapshot_digest,
        ),
        expected,
        "an unrelated partition cannot change this operation's scoring identity"
    );
    drop(run);
    let (mut reopened, first, _) = population(directory.path(), &value);
    let cold = complete(&mut reopened, &value, &first, &control, &mut scorer)
        .expect("cold same-operation consumer replay");
    assert_eq!(
        (
            cold.policy.request,
            cold.policy.product.scoring.feature_snapshot_digest,
        ),
        expected
    );
    assert_eq!(
        {
            let state = control.lock().expect("control");
            (state.executions, state.reads)
        },
        (2, 0),
        "history and cold replay do not dispatch or read a replacement model result"
    );

    let mut successor = first.clone();
    successor.operation_id = id("later-operation-in-the-same-cell");
    successor.monotonic_micros = 20;
    successor.observation = vec![1];
    reopened
        .step(
            &Encoder,
            &mut Control(Arc::clone(&control)),
            successor,
            || 21,
        )
        .expect("actual successor replaces this partition's current state");
    let before = (
        std::fs::read(directory.path().join("journal")).expect("journal bytes"),
        std::fs::read(directory.path().join("witness")).expect("witness bytes"),
        capture.lock().expect("capture").len(),
    );
    assert!(complete(&mut reopened, &value, &first, &control, &mut scorer).is_err());
    assert_eq!(
        (
            std::fs::read(directory.path().join("journal")).expect("journal bytes"),
            std::fs::read(directory.path().join("witness")).expect("witness bytes"),
            capture.lock().expect("capture").len(),
        ),
        before,
        "original history never bypasses the current-state gate or repairs files"
    );
    assert_eq!(control.lock().expect("control").executions, 3);
}

#[test]
fn consumer_rejects_corrupt_shared_suffix_before_scoring_without_repair() {
    use std::io::Read;
    use std::io::Seek;
    use std::io::SeekFrom;
    use std::io::Write;

    let directory = tempfile::tempdir().expect("directory");
    let value = fixture();
    let control = Arc::new(Mutex::new(ControlState::default()));
    let capture = Arc::new(Mutex::new(Vec::new()));
    let mut scorer = Scorer(Arc::clone(&capture), CanonicalRiskRuleV1::HighOnlySlowPath);
    let (mut run, first, peer) = population(directory.path(), &value);
    complete(&mut run, &value, &first, &control, &mut scorer).expect("first consumer");
    run.step(&Encoder, &mut Control(Arc::clone(&control)), peer, || 13)
        .expect("peer commit suffix");
    let mut file = OpenOptions::new()
        .read(true)
        .write(true)
        .open(directory.path().join("journal"))
        .expect("explicit corruption handle");
    file.seek(SeekFrom::End(-1)).expect("last byte");
    let mut byte = [0];
    file.read_exact(&mut byte).expect("original byte");
    byte[0] ^= 1;
    file.seek(SeekFrom::End(-1)).expect("last byte");
    file.write_all(&byte).expect("corrupt suffix");
    file.sync_all().expect("persist injected corruption");
    let before = (
        std::fs::read(directory.path().join("journal")).expect("journal bytes"),
        std::fs::read(directory.path().join("witness")).expect("witness bytes"),
    );
    assert!(complete(&mut run, &value, &first, &control, &mut scorer).is_err());
    assert_eq!(capture.lock().expect("capture").len(), 1);
    assert_eq!(control.lock().expect("control").executions, 2);
    assert_eq!(
        (
            std::fs::read(directory.path().join("journal")).expect("journal bytes"),
            std::fs::read(directory.path().join("witness")).expect("witness bytes"),
        ),
        before
    );
}
