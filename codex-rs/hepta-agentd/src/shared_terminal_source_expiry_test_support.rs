//! Real local owners and fitted terminal records with explicit fixture credentials.

use std::fs::File;

use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::ProductionDecisionV2;
use codex_hepta_learning_ledger::dataset_freeze_signing_payload_v2;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;

use crate::DecisionReplayBindingV1;
use crate::SharedTerminalCandidateV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::SignedDecisionReplayBindingV1;
use crate::decision_replay_binding_payload_v1;
use crate::intuition_policy::shared_terminal_runtime_tests::capture::support::Capture;
use crate::intuition_policy::shared_terminal_runtime_tests::support::decision;
use crate::intuition_policy::shared_terminal_runtime_tests::support::digest;
use crate::intuition_policy::shared_terminal_runtime_tests::support::id;
use crate::shared_terminal_runtime::SharedTerminalRuntimeOwnerV1;

pub(super) fn now_ms() -> u64 {
    crate::authbus_ingress::now_ms().expect("actual native clock")
}

pub(super) struct SourceWindowFixture {
    pub capture: Capture,
    pub owner: SharedTerminalRuntimeOwnerV1,
    pub candidate: SharedTerminalCandidateV1,
}

impl SourceWindowFixture {
    pub async fn new() -> Self {
        Self::new_with_source_lifetime(std::time::Duration::from_secs(/*secs*/ 5)).await
    }

    pub async fn new_with_source_lifetime(source_lifetime: std::time::Duration) -> Self {
        let mut capture = Capture::new().await;
        let initial = capture.records();
        let head = initial.last().expect("original Decision").chain_digest;
        let read = &capture.original.decision;
        let observed = append_outcome(&capture, read, head, FixedQ32::ONE);
        let mut abstain = decision("source-window-abstain");
        abstain.selected_candidate_id = id("abstain");
        let signed = capture.fixture.signing.sign(
            LearningEvidenceRoleV1::Generator,
            &decision_signing_payload_v2(&abstain).expect("Decision payload"),
        );
        let appended = capture
            .fixture
            .learning
            .with_writer(|writer| {
                writer.append_decision(observed.chain_digest, abstain.clone(), &signed, now_ms())
            })
            .expect("original writer")
            .expect("same production Decision writer");
        append_outcome(&capture, &abstain, appended.chain_digest, FixedQ32::ZERO);
        let dataset = capture
            .fixture
            .learning
            .with_writer(|writer| {
                let plan = DatasetFreezePlanV2 {
                    snapshot_id: id("source-window-dataset"),
                    objective_digest: digest("native-objective"),
                    inclusion_policy_digest: digest("source-window-terminal-profile"),
                };
                let evidence = capture.fixture.signing.sign(
                    LearningEvidenceRoleV1::Evaluator,
                    &dataset_freeze_signing_payload_v2(
                        &writer.snapshot().expect("owner snapshot"),
                        &plan,
                    )
                    .expect("freeze payload"),
                );
                writer
                    .freeze_dataset(plan, &evidence, now_ms())
                    .expect("actual frozen owner dataset")
            })
            .expect("sole writer");

        // Establish the requested lease only after the owner/data fixture is
        // ready. Expiry tests retain their real five-second boundary.
        capture.grant.expires_at_unix_seconds = i64::try_from(now_ms() / 1_000)
            .expect("Unix seconds")
            + i64::try_from(source_lifetime.as_secs()).expect("source lifetime seconds");
        capture.source = capture
            .fixture
            .source
            .grant_shared_experience(
                &capture.access,
                &capture.grant,
                capture.source.policy_revision(),
            )
            .await
            .expect("current short Replay grant");
        let bindings = capture
            .fixture
            .learning
            .with_writer(|writer| {
                writer
                    .read_dataset_records(&dataset, now_ms())
                    .expect("actual records")
                    .into_iter()
                    .filter(|record| {
                        matches!(record.event, LedgerEvent::AuthenticatedDecisionV2(_))
                    })
                    .map(|record| {
                        let binding = DecisionReplayBindingV1::for_decision(
                            &capture.source,
                            dataset.snapshot.dataset_digest,
                            record,
                        )
                        .expect("exact original Decision/source relation");
                        let evidence = capture.fixture.signing.sign(
                            LearningEvidenceRoleV1::Generator,
                            &decision_replay_binding_payload_v1(&binding)
                                .expect("relation payload"),
                        );
                        SignedDecisionReplayBindingV1 { binding, evidence }
                    })
                    .collect()
            })
            .expect("original writer");
        let mut owner = capture.fixture.owner.take().expect("real native owner");
        let Reply::Candidate(candidate) = owner
            .execute(
                Request::TrainBound {
                    policy_id: capture.source.policy_id().clone(),
                    dataset: Box::new(dataset),
                    profile: TerminalCellProfileV1 {
                        artifact_id: id("source-window-terminal"),
                        producer_id: id("native-cell-producer"),
                        generation: Generation::new(/*value*/ 1).expect("generation"),
                        sensor_id: id("source-window-state"),
                        objective_digest: digest("native-objective"),
                        run_snapshot_digest: digest("native-run-snapshot"),
                        unit_profile_digest: digest("native-reward-units"),
                        action_ids: vec![id("read"), id("abstain")],
                        minimum_samples_per_action: 1,
                    },
                    source_bindings: bindings,
                },
                &capture.fixture.state,
                &capture.fixture.cancellation,
            )
            .await
            .expect("actual native bound fitting")
        else {
            panic!("native training returns the exact fitted candidate");
        };
        Self {
            capture,
            owner,
            candidate: *candidate,
        }
    }

    pub fn files(&self) -> (File, File) {
        let root = self.capture.fixture.root.path().join("artifacts");
        let head = self.owner.artifacts.registry().snapshot().head_digest;
        let snapshot = std::fs::read_dir(root.join("registries"))
            .expect("registry directory")
            .map(|entry| entry.expect("registry entry").path())
            .find(|path| {
                path.file_name()
                    .expect("registry name")
                    .to_string_lossy()
                    .starts_with(&format!("{head}-"))
            })
            .expect("owner-published registry snapshot");
        let digest = Digest32::of_bytes(
            &encode_tabular_payload_v1(self.candidate.artifact()).expect("fitted payload"),
        );
        let artifact = &self.candidate.artifact().artifact_id;
        let payload = root
            .join("payloads")
            .join(format!("{artifact}-{digest}.bin"));
        (
            File::open(snapshot).expect("snapshot"),
            File::open(payload).expect("payload"),
        )
    }
}

fn append_outcome(
    capture: &Capture,
    decision: &ProductionDecisionV2,
    predecessor: Digest32,
    value: FixedQ32,
) -> AppendReceipt {
    let now = now_ms();
    let episode = &decision.episode_id;
    let outcome = AuthenticatedOutcomeV1 {
        record_id: id(&format!("{episode}.source-window-record")),
        outcome_id: id(&format!("{episode}.source-window-outcome")),
        episode_id: episode.clone(),
        observer: capture.fixture.signing.principals[1].clone(),
        observed_at: Some(now - 20),
        value: Some(value),
        unit_profile_digest: digest("native-reward-units"),
        support_digest: digest("source-window-observation"),
        watermark: OutcomeWatermarkV1 {
            latest_observable_at: now - 10,
            expected_delay_profile_digest: digest("native-delay-profile"),
            terminality: OutcomeTerminalityV1::Terminal,
            censoring_reason: None,
            correction_predecessor: None,
            finalized_at: Some(now - 5),
        },
    };
    let evidence = capture.fixture.signing.sign(
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&outcome),
    );
    capture
        .fixture
        .learning
        .with_writer(|writer| {
            writer
                .append_outcome(predecessor, outcome, &evidence, now_ms())
                .expect("actual durable outcome")
        })
        .expect("original writer")
}
