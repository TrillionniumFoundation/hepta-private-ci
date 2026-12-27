#![cfg(unix)]
//! Real configured Agentd, App Server, physical driver, signed observer and
//! ledger witness. Model responses and stage signatures are fixtures.
//! The fit submodule uses the actual bound tabular trainer on these inputs.
//! No external effect or deployment is enabled by these tests.
use std::sync::Arc;
use std::time::Duration;

use codex_hepta_agentd::AgentdLearningBindingV1 as Binding;
use codex_hepta_agentd::AgentdLearningErrorV1 as Error;
use codex_hepta_agentd::AgentdLearningOwnerV1 as Owner;
use codex_hepta_agentd::AgentdLearningPortsV1;
use codex_hepta_agentd::AgentdLearningProgressV1 as Progress;
use codex_hepta_agentd::AgentdLearningRuntimeV1;
use codex_hepta_agentd::NativeTerminalCaptureAcknowledgementV1 as Capture;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::NativeLearningCaptureV1;
use codex_hepta_learning_artifacts::LearningIterationObservationV1 as Obs;
use codex_hepta_learning_artifacts::LearningIterationReceiptV1 as Receipt;
use codex_hepta_learning_artifacts::LearningIterationSnapshotV1 as Snapshot;
use codex_hepta_learning_artifacts::LearningIterationStageV1 as Stage;
use codex_hepta_learning_artifacts::*;
use core_test_support::responses;
use tokio_util::sync::CancellationToken;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

#[path = "support/native_capture_effect.rs"]
mod effect;
#[path = "../src/learning_owner_fixture.rs"]
mod fixture;
#[path = "support/native_capture_driver_host.rs"]
mod host;
#[path = "support/native_capture_observer.rs"]
mod observer;
#[path = "../src/native_terminal_owners_test_support.rs"]
mod owners;
#[path = "support/native_capture_durable_response.rs"]
mod response;

struct Stages {
    starts: Vec<Stage>,
    training: Option<Receipt>,
    drop_notice: Option<tokio::sync::oneshot::Sender<()>>,
    reads: usize,
    disposition: LearningEvaluationDispositionV1,
}

impl AgentdLearningPortsV1 for Stages {
    async fn start(&mut self, stage: Stage, generation: u64, frozen: &Snapshot) -> Option<Receipt> {
        assert_eq!(generation, 2);
        assert!(!self.starts.contains(&stage));
        self.starts.push(stage);
        let coordinator = LearningIterationCoordinatorV1::from_snapshot(frozen.clone())
            .unwrap_or_else(|err| panic!("invalid {stage:?} fixture snapshot: {err}"));
        assert_eq!(coordinator.next_stage(), Some(stage));
        let mut receipt = fixture::receipt(&coordinator)
            .unwrap_or_else(|err| panic!("failed to produce {stage:?} receipt: {err}"));
        receipt.observed_unix_seconds = owners::now_ms()
            .unwrap_or_else(|err| panic!("missing {stage:?} timestamp: {err}"))
            / 1000;
        if let Obs::Evaluation { disposition, .. } = &mut receipt.observation {
            *disposition = self.disposition;
        }
        if stage == Stage::Training {
            self.training = Some(receipt);
            if let Some(notice) = self.drop_notice.take() {
                assert!(
                    notice.send(()).is_ok(),
                    "training cancellation listener dropped"
                );
                return std::future::pending().await;
            }
            return None;
        }
        Some(receipt)
    }

    async fn read_back(
        &mut self,
        stage: Stage,
        generation: u64,
        frozen: &Snapshot,
    ) -> Option<Receipt> {
        assert_eq!((stage, generation), (Stage::Training, 2));
        self.reads += 1;
        let mut receipt = self.training.clone()?;
        assert_eq!(receipt.predecessor, frozen.head_digest);
        if self.reads == 1 {
            receipt.actor_id = frozen.owners.evaluator.clone();
        }
        Some(receipt)
    }
}

fn provision(host: &host::DriverHost, capture: &Capture) -> TestResult<Owner> {
    let mut request = fixture::request();
    request.agent_id = fixture::id(host.identity.agent_id.as_str());
    request.source_run_id = capture.binding.observation.run_id.clone();
    request.completed_task_receipt = capture.append.event_digest;
    request.envelope.objective_digest = host.signing.verifier.objective_digest();
    request.envelope.expiry_unix_seconds = owners::now_ms()? / 1000 + 120;
    let mut owners = fixture::owners();
    owners.evidence_trust_digest = host.signing.verifier.trust_digest();
    let scope = FrozenLearningScopeV2::freeze(
        &request,
        &owners,
        LearningUpdateScopeV2::Cell,
        fixture::digest("rule"),
    )?;
    Ok(Owner::initialize(
        tempfile::tempfile()?,
        tempfile::tempfile()?,
        Binding {
            request,
            owners,
            scope,
        },
    )
    .map_err(|err| format!("initialize learning journal {err:?}"))?)
}

async fn qualification(disposition: LearningEvaluationDispositionV1) -> TestResult<()> {
    let server = responses::start_mock_server().await;
    let mut tx = None;
    let mut host = host::DriverHost::start_configured(
        &server.uri(),
        /*expected_turns*/ 2,
        |config, ledger, signing| {
            let (worker, driver) =
                AgentdLearningRuntimeV1::channel(ledger.clone(), Arc::clone(&signing.verifier));
            tx = Some(driver);
            Ok(config.with_learning_runtime(worker)?)
        },
    )
    .await?;
    let mut lane = tx.ok_or("missing host handle")?;
    let mut control = DurableInferenceControl::open(host.root.path().join("driver"), 8)?;
    let mut stages = Stages {
        starts: Vec::new(),
        training: None,
        drop_notice: None,
        reads: 0,
        disposition,
    };
    assert_eq!(lane.drive(&mut stages).await, Err(Error::Unreserved));
    for (label, mode) in [
        ("first", observer::ObserverMode::Censored),
        (
            "second",
            observer::ObserverMode::ExactMatch("physical durable-capture qualification"),
        ),
    ] {
        let physical = response::mount_response(&server, label).await;
        let scorer = observer::Observer::new(Arc::clone(&host.signing), mode);
        let capture = host.learning(scorer, Duration::from_secs(5))?;
        let result = host
            .driver
            .run_intelligence_with_learning(
                &mut control,
                host.request(),
                Some(&capture),
                &CancellationToken::new(),
            )
            .await?;
        let NativeLearningCaptureV1::Acknowledged(ack) = result.capture else {
            return Err("no signed terminal acknowledgement".into());
        };
        assert_eq!(physical.requests().len(), 1);
        let owner = provision(&host, &ack)?;
        if label == "first" {
            assert_eq!(
                lane.bind(owner, *ack).await,
                Err(Error::Rejected(LearningIterationError::ContextMismatch))
            );
            assert_eq!(lane.drive(&mut stages).await, Err(Error::Unreserved));
            host.admit_next().await?;
            continue;
        }
        let mut wrong = ack.clone();
        wrong.binding.run.terminal_revision += 1;
        assert!(lane.bind(provision(&host, &wrong)?, *wrong).await.is_err());
        let mut wrong = ack.clone();
        wrong.append.event_digest = fixture::digest("other-task");
        assert!(lane.bind(provision(&host, &wrong)?, *wrong).await.is_err());
        let mut mixed = ack.clone();
        mixed.relation_evidence = mixed.intent.evidence.clone();
        assert!(lane.bind(provision(&host, &mixed)?, *mixed).await.is_err());
        assert_eq!(lane.bind(owner, *ack.clone()).await, Ok(()));
        assert_eq!(
            lane.bind(provision(&host, &ack)?, *ack).await,
            Err(Error::Unavailable)
        );
        let ledger = host.records().await?;
        if disposition == LearningEvaluationDispositionV1::NoUpdate {
            let (notice, dropped) = tokio::sync::oneshot::channel();
            stages.drop_notice = Some(notice);
            tokio::select! {
                result = lane.drive(&mut stages) => panic!("unexpected return {result:?}"),
                seen = dropped => seen?,
            }
        } else {
            assert_eq!(
                lane.drive(&mut stages).await,
                Ok(Progress::Pending(Stage::Training))
            );
        }
        assert_eq!(
            lane.drive(&mut stages).await,
            Err(Error::Rejected(LearningIterationError::WrongOwner))
        );
        let Ok(Progress::Complete(done)) = lane.drive(&mut stages).await else {
            return Err("failed to complete driver".into());
        };
        let expected = if disposition == LearningEvaluationDispositionV1::Qualified {
            assert!(matches!(
                done.receipts.last().map(|r| &r.observation),
                Some(Obs::NextUse { .. })
            ));
            vec![
                Stage::Experience,
                Stage::Dataset,
                Stage::Training,
                Stage::Evaluation,
                Stage::Proposal,
                Stage::Selection,
                Stage::NextUse,
            ]
        } else {
            assert!(matches!(
                done.receipts.last().map(|r| &r.observation),
                Some(Obs::RetainedModelNextUse { .. })
            ));
            vec![
                Stage::Experience,
                Stage::Dataset,
                Stage::Training,
                Stage::Evaluation,
                Stage::Selection,
                Stage::NextUse,
            ]
        };
        assert_eq!(
            done.request.completed_task_receipt,
            ledger.last().ok_or("empty ledger")?.event_digest
        );
        assert_eq!(done.receipts.len(), expected.len());
        assert_eq!(lane.drive(&mut stages).await, Ok(Progress::Complete(done)));
        assert_eq!(stages.starts, expected);
        assert_eq!(stages.reads, 2);
        assert_eq!(host.records().await?, ledger);
        assert_eq!(physical.requests().len(), 1);
    }
    host.shutdown().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn learning_runtime_qualified() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(qualification(LearningEvaluationDispositionV1::Qualified))
        .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn learning_runtime_no_update() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(qualification(LearningEvaluationDispositionV1::NoUpdate))
        .await
}

#[path = "support/learning_fit.rs"]
mod learning_fit;
