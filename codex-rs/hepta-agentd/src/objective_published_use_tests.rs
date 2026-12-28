//! The fixture makes a dated next forecast a concrete output. The policy
//! action is chosen independently. No production selection authority is added.
use std::fs::File;
use std::io::Write;
use std::path::Path;

use super::super::Case;
use super::digest;
use super::id;
use crate::AgentdForecastInputV1;
use crate::AgentdForecastPayloadV1;
use crate::AgentdForecastReadV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1 as Profile;
use codex_hepta_learning_artifacts::CellStatePartitionV1;
use codex_hepta_learning_artifacts::LearningIterationCoordinatorV1 as Coordinator;
use codex_hepta_learning_artifacts::LearningIterationObservationV1 as Obs;
use codex_hepta_learning_artifacts::LearningIterationSnapshotV1 as Snapshot;
use codex_hepta_learning_artifacts::LearningIterationStageV1 as Stage;
use codex_hepta_learning_artifacts::LearningProposalDispositionV1;
use codex_hepta_learning_ledger::LedgerAnchor;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

pub(super) fn persist(root: &Path, key: &str, value: &[u8]) -> Digest32 {
    let path = root.join(key);
    let mut f = File::create_new(&path).unwrap();
    f.write_all(value).unwrap();
    f.sync_all().unwrap();
    File::open(root).unwrap().sync_all().unwrap();
    assert_eq!(std::fs::read(path).unwrap(), value);
    Digest32::of_bytes(value)
}

pub(super) fn propose(frozen: &Snapshot) -> (Obs, Digest32) {
    let coordinator = Coordinator::from_snapshot(frozen.clone()).unwrap();
    assert_eq!(coordinator.next_stage(), Some(Stage::Proposal));
    let candidate = coordinator.candidate().unwrap().digest().unwrap();
    let key = Digest32::of_parts(&[
        b"fixture.proposal",
        candidate.as_array(),
        frozen.head_digest.as_array(),
    ]);
    (
        Obs::Proposal {
            candidate_bundle: candidate,
            proposal_id: frozen.request.operation_id.clone(),
            composition_digest: key,
            disposition: LearningProposalDispositionV1::UpdateCandidates,
        },
        key,
    )
}

pub(super) fn select(root: &Path, frozen: &Snapshot) -> (Obs, Digest32) {
    let coordinator = Coordinator::from_snapshot(frozen.clone()).unwrap();
    assert_eq!(coordinator.next_stage(), Some(Stage::Selection));
    let bundle = coordinator.next_task_bundle().unwrap().digest().unwrap();
    let key = persist(root, "chosen", bundle.as_array());
    (
        Obs::Selection {
            candidate_bundle: bundle,
            selection_digest: key,
        },
        key,
    )
}

pub(super) async fn consume(
    root: &Path,
    frozen: &Snapshot,
    case: Case,
    profile: &Profile,
    training: Digest32,
) -> (Obs, Digest32) {
    let run = crate::selected_forecast_use_v1(frozen).unwrap();
    let super::super::Active {
        fixture,
        sink,
        retained,
        status,
        event,
        client,
        owner,
        cancellation,
        server,
    } = super::super::begin(case, Some(&run)).await.unwrap();
    let selection = std::fs::read(root.join("chosen")).unwrap();
    let selection_digest = Digest32::of_bytes(&selection);
    let input = || AgentdForecastInputV1 {
        prepared: &retained.prepared,
        predecessor: retained.predecessor,
        signature: &retained.evidence,
        sink: &sink,
    };
    let predict = |bytes: Option<&[u8]>, pin| {
        AgentdForecastReadV1::read(
            frozen,
            profile,
            input(),
            bytes.map(|v| AgentdForecastPayloadV1 {
                bytes: v,
                training_profile_digest: pin,
            }),
        )
    };
    let parent = frozen.request.selected_bundle.digest().unwrap();
    let take_parent = selection == parent.as_array();
    if !matches!(case, Case::Sample(_)) {
        assert_eq!(take_parent, case == Case::UseParent);
    }
    let estimate = if take_parent {
        assert_eq!(selection, parent.as_array());
        assert!(predict(Some(b"unexpected"), training).is_err());
        predict(None, training).unwrap()
    } else {
        let bytes = std::fs::read(root.join("candidate")).unwrap();
        assert_ne!(selection, parent.as_array());
        assert!(predict(None, training).is_err());
        assert!(predict(Some(&bytes[1..]), training).is_err());
        assert!(predict(Some(&bytes), digest("other.training")).is_err());
        let a = predict(Some(&bytes), training).unwrap();
        assert_eq!(predict(Some(&bytes), training).unwrap(), a);
        a
    };
    let prior = retained.prepared.selected_forecast_reference().unwrap().1;
    assert_eq!(estimate.run_id, run);
    assert_eq!(estimate.action_id, id("action.read"));
    assert_eq!(estimate.retained, take_parent);
    assert_eq!(estimate.bundle.as_array().as_slice(), selection);
    assert!(prior > 0 && prior < 1u64 << 32);
    assert_eq!(
        estimate.prediction_q32,
        if estimate.retained {
            prior
        } else {
            u64::try_from(case.training_value().raw()).unwrap()
        }
    );
    let mut altered = input();
    altered.predecessor = digest("wrong.predecessor");
    assert!(AgentdForecastReadV1::read(frozen, profile, altered, None).is_err());
    // Durable consumer packet contains the actual answer, before the label.
    let mut checkpoint = selection.clone();
    checkpoint.extend_from_slice(estimate.input_digest.as_array());
    checkpoint.extend_from_slice(&estimate.prediction_q32.to_be_bytes());
    checkpoint.extend_from_slice(&prior.to_be_bytes());
    if matches!(case, Case::Sample(sample) if sample.replica.is_some()) {
        checkpoint.extend_from_slice(super::bank::shadow(root).as_array());
    }
    let checkpoint_digest = persist(root, "answer", &checkpoint);
    let handoff = if !estimate.retained {
        let mut pair = parent.as_array().to_vec();
        pair.extend_from_slice(&selection);
        Some(persist(root, "handoff", &pair))
    } else {
        None
    };
    let label = if let Case::Sample(sample) = case {
        sample.outcome(
            "C",
            run.as_str(),
            checkpoint_digest,
            estimate.prediction_q32,
            prior,
            take_parent,
        )
    } else {
        FixedQ32::ONE
    };
    let result = super::observe(
        &fixture.state,
        &sink,
        retained,
        status,
        event,
        case,
        (label, Some(checkpoint_digest)),
    )
    .await;
    assert_eq!(
        result.capture.binding.observation.output_digest,
        checkpoint_digest
    );
    assert_eq!(result.capture.binding.observation.run_id, run);
    assert_eq!(fixture.state.active_run_count().unwrap(), 0);
    let committed_step_receipt = result.capture.append.event_digest;
    let chain = result.head;
    result.cancellation.cancel();
    result.actor.await.unwrap().unwrap();
    cancellation.cancel();
    server.await.unwrap().unwrap();
    drop((client, owner));
    let ledger = fixture
        .state
        .identity()
        .home_root
        .join("committed-decision/ledger");
    persist(root, "use-ledger", &std::fs::read(ledger).unwrap());
    let state_partition = CellStatePartitionV1 {
        principal_id: frozen.request.principal_id.clone(),
        agent_id: frozen.request.agent_id.clone(),
        cell_id: frozen.request.cell_id.clone(),
        run_id: run,
    };
    let answer = if let Some(state_cutover_receipt) = handoff {
        Obs::NextUse {
            candidate_bundle: estimate.bundle,
            state_partition,
            checkpoint_digest,
            selection_digest,
            committed_step_receipt,
            state_cutover_receipt,
        }
    } else {
        Obs::RetainedModelNextUse {
            retained_bundle: estimate.bundle,
            state_partition,
            checkpoint_digest,
            selection_digest,
            committed_step_receipt,
            task_owner_publication: chain,
        }
    };
    (answer, chain)
}

pub(super) fn recover(
    root: &Path,
    finished: &Snapshot,
    keep: bool,
    sample: bool,
    source: FixedQ32,
) {
    let state = Coordinator::from_snapshot(finished.clone()).unwrap();
    assert_eq!(state.next_stage(), None);
    let selected = state.next_task_bundle().unwrap().digest().unwrap();
    let parent = finished.request.selected_bundle.digest().unwrap();
    assert_eq!(selected == parent, keep);
    let choice = std::fs::read(root.join("chosen")).unwrap();
    assert_eq!(choice, selected.as_array());
    let raw = std::fs::read(root.join("answer")).unwrap();
    let paired = root.join("bank-plan").try_exists().unwrap();
    assert_eq!(raw.len(), if paired { 112 } else { 80 });
    assert_eq!(&raw[..32], choice.as_slice());
    assert_ne!(&raw[32..64], [0; 32].as_slice());
    let predicted = u64::from_be_bytes(raw[64..72].try_into().unwrap());
    let reference = u64::from_be_bytes(raw[72..80].try_into().unwrap());
    assert!(reference > 0 && reference < 1u64 << 32);
    assert_eq!(
        predicted,
        if keep {
            reference
        } else {
            u64::try_from(source.raw()).unwrap()
        }
    );
    let last = finished.receipts.last().unwrap();
    let (partition, checkpoint, selection, receipt) = match &last.observation {
        Obs::NextUse {
            candidate_bundle,
            state_cutover_receipt,
            state_partition,
            checkpoint_digest,
            selection_digest,
            committed_step_receipt,
        } => {
            assert!(!keep);
            assert_eq!(*candidate_bundle, selected);
            let mut expected = parent.as_array().to_vec();
            expected.extend_from_slice(&choice);
            assert_eq!(std::fs::read(root.join("handoff")).unwrap(), expected);
            assert_eq!(*state_cutover_receipt, Digest32::of_bytes(&expected));
            (
                state_partition,
                checkpoint_digest,
                selection_digest,
                committed_step_receipt,
            )
        }
        Obs::RetainedModelNextUse {
            retained_bundle,
            task_owner_publication,
            state_partition,
            checkpoint_digest,
            selection_digest,
            committed_step_receipt,
        } => {
            assert!(keep);
            assert!(!root.join("handoff").try_exists().unwrap());
            assert_eq!(*retained_bundle, parent);
            assert_eq!(*task_owner_publication, last.evidence_digest);
            (
                state_partition,
                checkpoint_digest,
                selection_digest,
                committed_step_receipt,
            )
        }
        _ => panic!("incomplete use"),
    };
    assert_eq!(*selection, Digest32::of_bytes(&choice));
    assert_eq!(*checkpoint, Digest32::of_bytes(&raw));
    if paired {
        assert!(sample);
        super::bank::recover(root, source, reference, &raw[80..]);
    }
    let mut prefix = finished.clone();
    prefix.receipts.pop();
    prefix.head_digest = last.predecessor;
    assert_eq!(
        crate::selected_forecast_use_v1(&prefix).unwrap(),
        partition.run_id
    );
    let audit = |chain_digest| {
        codex_hepta_learning_ledger::inspect_ledger(
            File::open(root.join("use-ledger")).unwrap(),
            digest("binding:state-admission-lock"),
            64,
            LedgerAnchor {
                sequence: 2,
                chain_digest,
            },
        )
    };
    assert!(audit(digest("other.task.frontier")).is_err());
    let snapshot = audit(last.evidence_digest).unwrap();
    let [d, o] = snapshot.records() else {
        panic!("missing next observation")
    };
    assert_eq!(*receipt, o.event_digest);
    let LedgerEvent::AuthenticatedDecisionV2(decision) = &d.event else {
        panic!("missing C")
    };
    let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &o.event else {
        panic!("no result")
    };
    assert_eq!(decision.selected_candidate_id, id("action.read"));
    assert_eq!(decision.episode_id, partition.run_id);
    assert_eq!(outcome.episode_id, partition.run_id);
    assert_ne!(partition.run_id, finished.request.source_run_id);
    if sample {
        let actual = outcome.value.unwrap();
        assert!(actual == FixedQ32::ONE || actual == FixedQ32::ZERO);
        println!(
            "FROZEN {} {} {} {checkpoint} {predicted} {reference} {} {keep}",
            finished.request.source_run_id.as_str(),
            source.raw(),
            partition.run_id.as_str(),
            actual.raw()
        );
    } else {
        assert_eq!(outcome.value, Some(FixedQ32::ONE));
    }
}
