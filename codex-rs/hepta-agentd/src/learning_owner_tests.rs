//! In-process interruption tests using the learning-artifacts iteration fixture
//! adapted here so its private constructors stay out of the production API.
use super::AgentdLearningActionV1 as Action;
use super::AgentdLearningBindingV1 as Binding;
use super::AgentdLearningErrorV1 as Error;
use super::AgentdLearningOwnerV1 as Owner;
use super::codec;
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::read;
use std::fs::write;
use std::path::Path;
fn id(value: &str) -> StableId {
    StableId::new(value).expect("id")
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn request() -> LearningIterationRequestV1 {
    LearningIterationRequestV1 {
        operation_id: id("iteration:one"),
        principal_id: id("principal:one"),
        agent_id: id("agent:one"),
        cell_id: id("cell:one"),
        source_run_id: id("run:source"),
        completed_task_receipt: digest("task-receipt"),
        selected_artifact_digest: digest("base"),
        evaluation_profile: digest("evaluation-profile"),
        selected_bundle: CellCompatibilityBundleV1 {
            artifact_id: id("artifact:base"),
            generation: Generation::new(1).expect("generation"),
            components: CellBundleComponentsV1 {
                base: digest("base"),
                organ_adapter: Some(digest("adapter")),
                cell_adapter: None,
                heads: digest("heads"),
                composition: digest("composition"),
                encoder: digest("encoder"),
                tokenizer: digest("tokenizer"),
                normalizer: digest("normalizer"),
                calibration: digest("calibration"),
                numeric_profile: digest("numeric"),
                output_schema: digest("output"),
                state_schema: digest("state"),
                state_semantics: digest("semantics"),
            },
            training_lineage: None,
            rollback_predecessor: None,
        },
        envelope: IterationEnvelopeV1 {
            envelope_id: id("window:one"),
            base_commit: digest("commit"),
            base_tree: digest("tree"),
            objective_digest: digest("objective"),
            grammar_digest: digest("grammar"),
            maximum_files: 1,
            maximum_diff_bytes: 128,
            maximum_candidates: 1,
            maximum_parallel_sandboxes: 1,
            expiry_unix_seconds: 100,
        },
        budget: LearningIterationBudgetV1 {
            maximum_dataset_rows: 10,
            maximum_dataset_bytes: 128,
            maximum_training_steps: 10,
            maximum_training_milliseconds: 100,
            maximum_artifact_bytes: 128,
        },
    }
}

fn owners() -> LearningIterationOwnersV1 {
    LearningIterationOwnersV1 {
        evidence_trust_digest: digest("trust"),
        experience: id("owner:experience"),
        dataset: id("owner:dataset"),
        trainer: id("owner:trainer"),
        evaluator: id("owner:evaluator"),
        proposal: id("owner:proposal"),
        selector: id("owner:selector"),
        next_use_observer: id("owner:observer"),
    }
}

fn receipt(coordinator: &LearningIterationCoordinatorV1) -> LearningIterationReceiptV1 {
    let snapshot = coordinator.snapshot();
    let stage = coordinator.next_stage().expect("stage");
    let mut candidate = snapshot.request.selected_bundle.clone();
    candidate.artifact_id = id(&"x".repeat(128));
    candidate.generation = candidate.generation.next().expect("generation");
    candidate.components.cell_adapter = Some(digest("trained-adapter"));
    let source_bundle = snapshot.request.selected_bundle.digest().expect("source");
    candidate.training_lineage = Some(CellTrainingLineageV1 {
        source_bundle,
        dataset: digest("dataset"),
        update_rule: digest("rule"),
        evaluation_profile: digest("evaluation-profile"),
    });
    candidate.rollback_predecessor = Some(source_bundle);
    let candidate_bundle = candidate.digest().expect("candidate");
    let observation = match stage {
        LearningIterationStageV1::Experience => LearningIterationObservationV1::Experience {
            episode_digest: digest("episode"),
            completed_task_receipt: snapshot.request.completed_task_receipt,
        },
        LearningIterationStageV1::Dataset => LearningIterationObservationV1::Dataset {
            snapshot_digest: digest("dataset"),
            episode_digest: digest("episode"),
            withdrawal_frontier: digest("withdrawals"),
            rows: 2,
            bytes: 64,
        },
        LearningIterationStageV1::Training => LearningIterationObservationV1::Training {
            candidate: Box::new(candidate),
            steps: 2,
            milliseconds: 10,
            artifact_bytes: 64,
        },
        LearningIterationStageV1::Evaluation => LearningIterationObservationV1::Evaluation {
            candidate_bundle,
            evaluation_profile: digest("evaluation-profile"),
            disposition: LearningEvaluationDispositionV1::Qualified,
        },
        LearningIterationStageV1::Proposal => LearningIterationObservationV1::Proposal {
            candidate_bundle,
            proposal_id: snapshot.request.operation_id.clone(),
            composition_digest: digest("proposal"),
            disposition: LearningProposalDispositionV1::UpdateCandidates,
        },
        LearningIterationStageV1::Selection => LearningIterationObservationV1::Selection {
            candidate_bundle: coordinator
                .next_task_bundle()
                .expect("decision")
                .digest()
                .expect("bundle"),
            selection_digest: digest("selection"),
        },
        LearningIterationStageV1::NextUse
            if coordinator.next_task_bundle() == Some(&snapshot.request.selected_bundle) =>
        {
            LearningIterationObservationV1::RetainedModelNextUse {
                retained_bundle: snapshot.request.selected_bundle.digest().expect("baseline"),
                state_partition: CellStatePartitionV1 {
                    principal_id: snapshot.request.principal_id.clone(),
                    agent_id: snapshot.request.agent_id.clone(),
                    cell_id: snapshot.request.cell_id.clone(),
                    run_id: id(&"y".repeat(128)),
                },
                checkpoint_digest: digest("checkpoint"),
                selection_digest: digest("selection"),
                committed_step_receipt: digest("step"),
                task_owner_publication: digest("published-same-model-task"),
            }
        }
        LearningIterationStageV1::NextUse => LearningIterationObservationV1::NextUse {
            candidate_bundle: coordinator
                .next_task_bundle()
                .expect("decision")
                .digest()
                .expect("bundle"),
            state_partition: CellStatePartitionV1 {
                principal_id: snapshot.request.principal_id.clone(),
                agent_id: snapshot.request.agent_id.clone(),
                cell_id: snapshot.request.cell_id.clone(),
                run_id: id(&"y".repeat(128)),
            },
            checkpoint_digest: digest("checkpoint"),
            selection_digest: digest("selection"),
            committed_step_receipt: digest("step"),
            state_cutover_receipt: digest("state-cutover"),
        },
    };
    LearningIterationReceiptV1 {
        operation_id: snapshot.request.operation_id.clone(),
        predecessor: snapshot.head_digest,
        actor_id: snapshot.owners.owner(stage).clone(),
        evidence_digest: digest(&format!("{stage:?}")),
        observed_unix_seconds: 10 + snapshot.receipts.len() as u64,
        observation,
    }
}

const DATA: &str = "receipts";
const LOG: &str = "commits";

fn binding() -> Binding {
    let request = request();
    let owners = owners();
    let scope = FrozenLearningScopeV2::freeze(
        &request,
        &owners,
        LearningUpdateScopeV2::Cell,
        digest("rule"),
    )
    .expect("scope");
    Binding {
        request,
        owners,
        scope,
    }
}

fn rw(dir: &Path, name: &str) -> File {
    OpenOptions::new()
        .read(true)
        .write(true)
        .open(dir.join(name))
        .expect("rw")
}

fn recover(dir: &Path) -> Owner {
    Owner::recover(rw(dir, DATA), rw(dir, LOG), binding()).expect("anchored")
}

fn start(dir: &Path) -> Owner {
    for name in [DATA, LOG] {
        File::create_new(dir.join(name)).expect("create");
    }
    Owner::initialize(rw(dir, DATA), rw(dir, LOG), binding()).expect("origin")
}

#[test]
fn learning_owner_restarts_both_sides_of_every_stage() {
    for stop in [
        None,
        Some(LearningIterationStageV1::Evaluation),
        Some(LearningIterationStageV1::Proposal),
    ] {
        let tmp = tempfile::tempdir().expect("storage");
        let dir = tmp.path();
        let mut expected = LearningIterationCoordinatorV1::new(request(), owners())
            .expect("reference")
            .with_frozen_scope(binding().scope)
            .expect("scope");
        let mut owner = start(dir);
        while let Some(stage) = expected.next_stage() {
            let mut item = receipt(&expected);
            if Some(stage) == stop {
                match &mut item.observation {
                    LearningIterationObservationV1::Evaluation { disposition, .. } => {
                        *disposition = LearningEvaluationDispositionV1::NoUpdate;
                    }
                    LearningIterationObservationV1::Proposal { disposition, .. } => {
                        *disposition = LearningProposalDispositionV1::NoAdmissibleUpdate;
                    }
                    _ => panic!("unexpected stop"),
                }
            }
            assert_eq!(owner.snapshot(), Ok(expected.snapshot()));
            let selected = if stage == LearningIterationStageV1::NextUse {
                expected.next_task_bundle()
            } else {
                None
            };
            assert_eq!(owner.selected(), Ok(selected));
            let now = item.observed_unix_seconds;
            assert_eq!(owner.acknowledge(item.clone(), now), Err(Error::Unreserved));
            assert_eq!(owner.reserve(now), Ok(Action::Start(stage)));
            let pending = read(dir.join(LOG)).expect("witness");
            assert_eq!(owner.reserve(now), Ok(Action::ReadBack(stage)));
            drop(owner);
            let mut restored = recover(dir);
            assert_eq!(restored.reserve(now), Ok(Action::ReadBack(stage)));
            if let Some(last) = expected.snapshot().receipts.last() {
                assert_eq!(restored.acknowledge(last.clone(), now), Ok(false));
                assert_eq!(restored.reserve(now), Ok(Action::ReadBack(stage)));
            }
            assert_eq!(read(dir.join(LOG)).expect("readback"), pending);
            let mut bad = item.clone();
            bad.actor_id = id("wrong:owner");
            assert_eq!(
                restored.acknowledge(bad, now),
                Err(Error::Rejected(LearningIterationError::WrongOwner))
            );
            expected.record(item.clone(), now).expect("step");
            assert_eq!(restored.acknowledge(item.clone(), now), Ok(true));
            drop(restored);
            owner = recover(dir);
            assert_eq!(owner.acknowledge(item, now), Ok(false));
            assert_eq!(owner.snapshot(), Ok(expected.snapshot()));
        }
        assert_eq!(owner.reserve(u64::MAX), Ok(Action::Complete));
        assert_eq!(owner.selected(), Ok(expected.next_task_bundle()));
        assert_eq!(
            owner.selected().expect("state") == Some(&request().selected_bundle),
            stop.is_some()
        );
    }
}

#[test]
fn learning_owner_reconciles_only_the_same_partial_delivery() {
    let tmp = tempfile::tempdir().expect("dir");
    let dir = tmp.path();
    let mut owner = start(dir);
    let stage = LearningIterationStageV1::Experience;
    let first = receipt(&owner.state);
    let bytes = codec::encode(&first).expect("record");
    assert_eq!(owner.reserve(9), Ok(Action::Start(stage)));
    drop(owner);
    write(dir.join(DATA), &bytes[..97]).expect("unacknowledged prefix");
    let mut resumed = recover(dir);
    let mut different = first.clone();
    different.evidence_digest = digest("replacement");
    assert_eq!(resumed.reserve(10), Ok(Action::ReadBack(stage)));
    assert_eq!(
        resumed.acknowledge(different, 10),
        Err(Error::ConflictingTail)
    );
    assert_eq!(resumed.acknowledge(first, 10), Ok(true));
    drop(resumed);
    assert_eq!(read(dir.join(DATA)).expect("finished"), bytes);
    let mut again = recover(dir);
    assert_eq!(
        again.reserve(10),
        Ok(Action::Start(LearningIterationStageV1::Dataset))
    );
    let second = receipt(&again.state);
    drop(again);
    let mut full = bytes.to_vec();
    full.extend_from_slice(&codec::encode(&second).expect("second"));
    write(dir.join(DATA), &full).expect("lost ack");
    let mut recovered = recover(dir);
    assert_eq!(recovered.snapshot().expect("pending").receipts.len(), 1);
    assert_eq!(recovered.acknowledge(second, 11), Ok(true));
    assert_eq!(read(dir.join(DATA)).expect("same bytes"), full);
}

#[test]
fn learning_owner_keeps_expired_pending_and_checks_frozen_scope() {
    let tmp = tempfile::tempdir().expect("dir");
    let dir = tmp.path();
    let mut owner = start(dir);
    let stage = LearningIterationStageV1::Experience;
    let first = receipt(&owner.state);
    let expired = Error::Rejected(LearningIterationError::DeadlineExceeded);
    assert_eq!(owner.reserve(100), Err(expired.clone()));
    assert_eq!(owner.reserve(9), Ok(Action::Start(stage)));
    drop(owner);
    let mut b = binding();
    b.scope = FrozenLearningScopeV2::freeze(
        &b.request,
        &b.owners,
        LearningUpdateScopeV2::Organ,
        digest("rule"),
    )
    .expect("organ");
    assert!(Owner::recover(rw(dir, DATA), rw(dir, LOG), b).is_err());
    let mut resumed = recover(dir);
    assert_eq!(resumed.reserve(100), Ok(Action::ReadBack(stage)));
    assert_eq!(resumed.acknowledge(first, 100), Err(expired));
    assert_eq!(resumed.reserve(111), Ok(Action::ReadBack(stage)));
    assert!(read(dir.join(DATA)).expect("no commit").is_empty());
}

#[test]
fn learning_owner_requires_complete_acknowledged_prefix_and_single_writer() {
    let tmp = tempfile::tempdir().expect("dir");
    let dir = tmp.path();
    let mut owner = start(dir);
    assert!(Owner::recover(rw(dir, DATA), rw(dir, LOG), binding()).is_err());
    owner.reserve(9).expect("start");
    owner
        .acknowledge(receipt(&owner.state), 10)
        .expect("receipt");
    drop(owner);
    assert!(Owner::initialize(rw(dir, DATA), rw(dir, LOG), binding()).is_err());
    let original = read(dir.join(DATA)).expect("read");
    for n in [0, 1, codec::SIZE - 1] {
        write(dir.join(DATA), &original[..n]).expect("truncation");
        assert!(Owner::recover(rw(dir, DATA), rw(dir, LOG), binding()).is_err());
    }
    let mut padded = original.clone();
    padded[codec::SIZE - 1] = 1;
    write(dir.join(DATA), padded).expect("padding");
    assert!(Owner::recover(rw(dir, DATA), rw(dir, LOG), binding()).is_err());
    write(dir.join(DATA), original).expect("restore");
    assert_eq!(recover(dir).snapshot().expect("stage").receipts.len(), 1);
}

/// Exercise the real file locks and pending witness across OS processes. The
/// receipts are controlled coordinator fixtures, not model training evidence.
#[test]
fn learning_owner_process_handoff() {
    const CHILD: &str = "HEPTA_TEST_LEARNING_OWNER_RECONCILE";
    if let Some(mode) = std::env::var_os(CHILD) {
        let mut owner = recover(Path::new("."));
        let stage = owner.state.next_stage().expect("pending stage");
        let mut item = receipt(&owner.state);
        if mode == "retain"
            && let LearningIterationObservationV1::Evaluation { disposition, .. } =
                &mut item.observation
        {
            *disposition = LearningEvaluationDispositionV1::NoUpdate;
        }
        let now = item.observed_unix_seconds;
        assert_eq!(owner.reserve(now), Ok(Action::ReadBack(stage)));
        assert_eq!(owner.acknowledge(item.clone(), now), Ok(true));
        assert_eq!(owner.acknowledge(item, now), Ok(false));
        return;
    }

    for mode in ["adopt", "retain"] {
        let tmp = tempfile::tempdir().expect("handoff directory");
        let dir = tmp.path();
        let mut owner = start(dir);
        let mut count = 0;
        while let Some(stage) = owner.state.next_stage() {
            let mut expected = owner.state.clone();
            let mut item = receipt(&expected);
            if mode == "retain"
                && let LearningIterationObservationV1::Evaluation { disposition, .. } =
                    &mut item.observation
            {
                *disposition = LearningEvaluationDispositionV1::NoUpdate;
            }
            let now = item.observed_unix_seconds;
            assert_eq!(owner.reserve(now), Ok(Action::Start(stage)));
            drop(owner);
            let child = std::process::Command::new(std::env::current_exe().expect("test harness"))
                .current_dir(dir)
                .env(CHILD, mode)
                .args([
                    "--exact",
                    "learning_owner::tests::learning_owner_process_handoff",
                ])
                .output()
                .expect("spawn receipt consumer");
            assert!(child.status.success(), "{child:?}");
            expected.record(item.clone(), now).expect("reference");
            owner = recover(dir);
            assert_eq!(owner.snapshot(), Ok(expected.snapshot()));
            assert_eq!(owner.acknowledge(item, now), Ok(false));
            count += 1;
        }
        assert_eq!(count, if mode == "retain" { 6 } else { 7 });
        assert_eq!(owner.reserve(u64::MAX), Ok(Action::Complete));
        let bundle = owner.selected().expect("read selection").expect("selected");
        assert_eq!(bundle == &request().selected_bundle, mode == "retain");
    }
}
