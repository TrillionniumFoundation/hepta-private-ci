//! Carry the witnessed Decision and Observer result to a real frozen dataset
//! and the two-action owner. One observed action is insufficient to fit a
//! complete table. No fabricated target or training acknowledgement.
use super::Reply;
use super::Request;
use super::TerminalRecord;
use super::digest;
use super::id;
use super::now_ms;
use crate::AgentdLearningBindingV1 as Binding;
use crate::AgentdLearningOwnerV1 as Owner;
use crate::AgentdLearningPortsV1;
use crate::AgentdLearningProgressV1 as Progress;
use crate::AgentdLearningRuntimeV1;
use crate::AgentdState;
use crate::AgentdTerminalDatasetV1;
use crate::DecisionReplayBindingV1;
use crate::NativeTerminalCaptureAcknowledgementV1 as Capture;
use crate::SharedTerminalCellError;
use crate::SharedTerminalRuntimeErrorV1;
use crate::SharedTerminalRuntimeHandleV1;
use crate::SignedDecisionReplayBindingV1;
use crate::decision_replay_binding_payload_v1;
use crate::terminal_fit_rule_v1;
use codex_hepta_bellman_operator::LearnedOperatorError;
use codex_hepta_bellman_operator::StrictLearnedOperatorError;
use codex_hepta_bellman_operator::TerminalCellError;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_artifacts::FrozenLearningScopeV2;
use codex_hepta_learning_artifacts::LearningIterationObservationV1 as Obs;
use codex_hepta_learning_artifacts::LearningIterationReceiptV1 as Receipt;
use codex_hepta_learning_artifacts::LearningIterationSnapshotV1 as Snapshot;
use codex_hepta_learning_artifacts::LearningIterationStageV1 as Stage;
use codex_hepta_learning_artifacts::LearningUpdateScopeV2;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::dataset_freeze_signing_payload_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::fs::File;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use tokio_util::sync::CancellationToken;

#[path = "learning_owner_fixture.rs"]
mod fixture;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

struct Training {
    handle: SharedTerminalRuntimeHandleV1,
    keys: TerminalRecord,
    policy: Sha256Digest,
    profile: TerminalCellProfileV1,
    capture: Capture,
    frozen: Option<AgentdTerminalDatasetV1>,
    storage: PathBuf,
    starts: Vec<Stage>,
    reads: usize,
    pending: Option<Digest32>,
}

impl Training {
    async fn freeze(&mut self, snapshot: &Snapshot) -> TestResult<Obs> {
        let Reply::Snapshot(ledger) = self.handle.call(Request::Snapshot).await? else {
            return Err("snapshot".into());
        };
        let plan = DatasetFreezePlanV2 {
            snapshot_id: fixture::id("terminal.training"),
            objective_digest: snapshot.request.envelope.objective_digest,
            inclusion_policy_digest: fixture::digest("all-scored-terminal-events"),
        };
        let signed = self.keys.sign_as(
            LearningEvidenceRoleV1::Evaluator,
            "published.freeze",
            &dataset_freeze_signing_payload_v2(&ledger, &plan)?,
        );
        let frozen = AgentdTerminalDatasetV1::freeze(&self.handle, snapshot, plan, signed).await?;
        assert_eq!(frozen.receipt().snapshot.source_record_digests.len(), 2);
        let output = frozen.observation().clone();
        self.frozen = Some(frozen);
        Ok(output)
    }

    async fn fit(&mut self, snapshot: &Snapshot) -> TestResult<()> {
        let frozen = self.frozen.take().ok_or("freeze missing")?;
        let source = &self.capture.binding;
        let binding = DecisionReplayBindingV1 {
            dataset_digest: frozen.receipt().snapshot.dataset_digest,
            decision_record_id: source.decision_record_id.clone(),
            decision_event_digest: source.decision_event_digest,
            decision_support_digest: source.decision_support_digest,
            source_owner: source.source_owner.clone(),
            source_policy_id: source.source_policy_id,
            source_policy_revision: source.source_policy_revision,
            source_support_digest: source.source_support_digest,
            consumer: source.consumer.clone(),
            consumer_workspace_digest: source.consumer_workspace_digest,
            parameter_scope: source.parameter_scope.clone(),
            artifact_consumer: source.artifact_consumer.clone(),
        };
        let evidence = self.keys.sign_as(
            LearningEvidenceRoleV1::Generator,
            "published.replay",
            &decision_replay_binding_payload_v1(&binding)?,
        );
        let signatures = vec![SignedDecisionReplayBindingV1 { binding, evidence }];
        let failure = frozen
            .fit(
                &self.handle,
                snapshot,
                self.policy.clone(),
                self.profile.clone(),
                signatures,
            )
            .await
            .err()
            .ok_or("candidate missing counterfactual support")?;
        let SharedTerminalRuntimeErrorV1::Cell(SharedTerminalCellError::Cell(
            TerminalCellError::Fit(StrictLearnedOperatorError::Learned(
                LearnedOperatorError::MissingCell { sensor, action },
            )),
        )) = failure
        else {
            return Err(failure.into());
        };
        assert_eq!(sensor, self.profile.sensor_id.as_str());
        assert_eq!(action, "abstain");
        Ok(())
    }
}

impl AgentdLearningPortsV1 for Training {
    async fn start(
        &mut self,
        stage: Stage,
        generation: u64,
        snapshot: &Snapshot,
    ) -> Option<Receipt> {
        assert_eq!(generation, self.capture.binding.run.generation);
        assert_eq!(
            snapshot.request.completed_task_receipt,
            self.capture.append.event_digest
        );
        assert!(!self.starts.contains(&stage));
        self.starts.push(stage);
        let (observation, evidence_digest) = match stage {
            Stage::Experience => (
                Obs::Experience {
                    episode_digest: self.capture.binding.outcome_support_digest().unwrap(),
                    completed_task_receipt: self.capture.append.event_digest,
                },
                self.capture.append.chain_digest,
            ),
            Stage::Dataset => {
                let data = self.freeze(snapshot).await.expect("signed freeze");
                (
                    data,
                    self.frozen
                        .as_ref()
                        .unwrap()
                        .receipt()
                        .snapshot
                        .dataset_digest,
                )
            }
            Stage::Training => {
                assert_eq!(snapshot.receipts.len(), 2);
                self.fit(snapshot)
                    .await
                    .expect("owner must reject absent abstain observations");
                assert!(!self.storage.join("candidate").exists());
                self.pending = Some(snapshot.head_digest);
                return None;
            }
            _ => panic!("no candidate cleared training"),
        };
        Some(Receipt {
            operation_id: snapshot.request.operation_id.clone(),
            predecessor: snapshot.head_digest,
            actor_id: snapshot.owners.owner(stage).clone(),
            evidence_digest,
            observed_unix_seconds: now_ms().unwrap() / 1000,
            observation,
        })
    }

    async fn read_back(
        &mut self,
        stage: Stage,
        generation: u64,
        snapshot: &Snapshot,
    ) -> Option<Receipt> {
        assert_eq!(generation, self.capture.binding.run.generation);
        assert_eq!(stage, Stage::Training);
        assert_eq!(self.pending, Some(snapshot.head_digest));
        self.reads += 1;
        None
    }
}

// Only the original host bindings and expected digests cross the process boundary.
struct Source {
    agent: StableId,
    run: StableId,
    completed: Digest32,
    objective: Digest32,
    trust: Digest32,
    snapshot: Digest32,
    expiry: u64,
}

impl Source {
    fn prepare(&self) -> (Binding, TerminalCellProfileV1) {
        let mut request = fixture::request();
        request.agent_id = self.agent.clone();
        request.source_run_id = self.run.clone();
        request.completed_task_receipt = self.completed;
        request.envelope.objective_digest = self.objective;
        request.envelope.expiry_unix_seconds = self.expiry;
        request.budget.maximum_dataset_bytes = 65_536;
        request.budget.maximum_artifact_bytes = 65_536;
        request.budget.maximum_training_milliseconds = 5_000;
        request.evaluation_profile = digest("published.independent.eval.required");
        request.selected_bundle.components.heads = digest("fixture:model");
        request.selected_artifact_digest = request.selected_bundle.components.heads;
        let mut owners = fixture::owners();
        owners.evidence_trust_digest = self.trust;
        let profile = TerminalCellProfileV1 {
            artifact_id: id("published.read.head"),
            producer_id: owners.trainer.clone(),
            generation: request.selected_bundle.generation.next().unwrap(),
            sensor_id: id("published.terminal"),
            objective_digest: self.objective,
            run_snapshot_digest: self.snapshot,
            unit_profile_digest: digest("published.utility"),
            action_ids: vec![id("action.read"), id("abstain")],
            minimum_samples_per_action: 1,
        };
        let scope = FrozenLearningScopeV2::freeze(
            &request,
            &owners,
            LearningUpdateScopeV2::Cell,
            terminal_fit_rule_v1(&profile).unwrap(),
        )
        .unwrap();
        (
            Binding {
                request,
                owners,
                scope,
            },
            profile,
        )
    }
}

pub(super) async fn exercise(
    state: &Arc<AgentdState>,
    handle: SharedTerminalRuntimeHandleV1,
    policy: Sha256Digest,
    keys: TerminalRecord,
    capture: Capture,
    verifier: Arc<LearningEvidenceVerifierV1>,
    censored: bool,
) -> String {
    let source = Source {
        agent: id(state.identity().agent_id.as_str()),
        run: capture.binding.observation.run_id.clone(),
        completed: capture.append.event_digest,
        objective: verifier.objective_digest(),
        trust: verifier.trust_digest(),
        snapshot: capture.binding.decision_snapshot_digest,
        expiry: now_ms().unwrap() / 1000 + 120,
    };
    let (binding, profile) = source.prepare();
    assert_eq!(
        capture.binding.observation.spawn_generation,
        state.identity().spawn_generation
    );
    assert_eq!(
        state.admitted_generation().unwrap(),
        Some(capture.binding.run.generation)
    );
    assert_eq!(
        profile.unit_profile_digest,
        capture.intent.outcome.unit_profile_digest
    );
    let storage = state.identity().home_root.join("committed-decision");
    let create = |name| File::create_new(storage.join(name)).unwrap();
    let owner = Owner::initialize(create("training"), create("training-witness"), binding).unwrap();
    let (runtime, mut lane) = AgentdLearningRuntimeV1::channel(handle.clone(), verifier);
    let cancel = CancellationToken::new();
    let worker = tokio::spawn(runtime.run(Arc::clone(state), cancel.clone()));
    // Compare a fresh strict bind with the unchanged legacy path, at the
    // same Decision and Outcome. Deferral must not even reserve Experience.
    let bound = if censored {
        lane.try_bind_terminal_v1(owner, capture.clone(), profile.clone())
            .await
            .map(|_| ())
    } else {
        let saved = || {
            ["training", "training-witness"].map(|name| std::fs::read(storage.join(name)).unwrap())
        };
        let before = saved();
        let preflight = lane
            .try_bind_terminal_v1(owner, capture.clone(), profile.clone())
            .await
            .unwrap();
        let crate::AgentdTerminalBindV1::Deferred {
            owner,
            ledger_head,
            shortfalls,
        } = preflight
        else {
            panic!("one observed action cannot cover two")
        };
        assert_eq!(ledger_head, capture.append.chain_digest);
        assert_eq!(
            shortfalls,
            [crate::AgentdTerminalShortfallV1 {
                action_id: id("abstain"),
                at_most: 0,
                required: 1,
            }]
        );
        assert!(owner.needs_first_dispatch().unwrap());
        assert!(owner.snapshot().unwrap().receipts.is_empty());
        assert_eq!(saved(), before);
        // A control run with the same owner must still be able to bind. The
        // unchanged trainer below independently reproduces the missing cell.
        lane.bind(*owner, capture.clone()).await
    };
    let mut ports = Training {
        handle,
        keys,
        policy,
        profile,
        capture,
        frozen: None,
        storage,
        starts: Vec::new(),
        reads: 0,
        pending: None,
    };
    if censored {
        assert_eq!(
            bound,
            Err(crate::AgentdLearningErrorV1::Rejected(
                codex_hepta_learning_artifacts::LearningIterationError::ContextMismatch
            ))
        );
        assert_eq!(
            lane.drive(&mut ports).await,
            Err(crate::AgentdLearningErrorV1::Unreserved)
        );
        assert!(ports.starts.is_empty());
        assert!(!ports.storage.join("candidate").exists());
    } else {
        bound.expect("unmodified observed run");
        for _ in 0..2 {
            assert_eq!(
                lane.drive(&mut ports).await.unwrap(),
                Progress::Pending(Stage::Training)
            );
        }
        assert_eq!(
            ports.starts,
            [Stage::Experience, Stage::Dataset, Stage::Training]
        );
        assert_eq!(ports.reads, 1);
    }
    cancel.cancel();
    worker.await.unwrap().unwrap();
    format!(
        "{} {} {} {} {} {}",
        source.agent.as_str(),
        source.objective,
        source.trust,
        source.snapshot,
        source.expiry,
        ports.pending.unwrap_or(Digest32::ZERO)
    )
}

pub(super) fn recover(storage: &Path, run: StableId, completed: Digest32, censored: bool) {
    let expected = std::env::var("HEPTA_PUBLISHED_TEST_TRAINING").unwrap();
    let fields = expected.split_ascii_whitespace().collect::<Vec<_>>();
    assert_eq!(fields.len(), 6);
    let source = Source {
        agent: id(fields[0]),
        run,
        completed,
        objective: fields[1].parse().unwrap(),
        trust: fields[2].parse().unwrap(),
        snapshot: fields[3].parse().unwrap(),
        expiry: fields[4].parse().unwrap(),
    };
    let (binding, _) = source.prepare();
    let open = |name| File::open(storage.join(name)).unwrap();
    let wrong = Source {
        completed: digest("other.outcome"),
        ..source
    };
    let (other, _) = wrong.prepare();
    assert!(Owner::recover(open("training"), open("training-witness"), other).is_err());
    let mut recovered =
        Owner::recover(open("training"), open("training-witness"), binding).unwrap();
    assert!(recovered.selected().unwrap().is_none());
    let journal = recovered.snapshot().unwrap();
    let candidate_path = storage.join("candidate");
    if censored {
        assert!(journal.receipts.is_empty());
        assert!(!candidate_path.exists());
        assert!(recovered.needs_first_dispatch().unwrap());
        return;
    }
    assert_eq!(journal.head_digest, fields[5].parse::<Digest32>().unwrap());
    assert_eq!(journal.receipts.len(), 2);
    assert!(!recovered.needs_first_dispatch().unwrap());
    let Obs::Dataset {
        snapshot_digest,
        rows,
        ..
    } = &journal.receipts[1].observation
    else {
        panic!("no frozen dataset");
    };
    assert_eq!(*rows, 2);
    assert_eq!(*snapshot_digest, journal.receipts[1].evidence_digest);
    assert!(!candidate_path.exists());
    assert_eq!(
        recovered.reserve(now_ms().unwrap() / 1000).unwrap(),
        crate::AgentdLearningActionV1::ReadBack(Stage::Training)
    );
}
