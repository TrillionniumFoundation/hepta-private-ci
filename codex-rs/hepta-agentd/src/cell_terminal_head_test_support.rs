//! Real owner fixture; numerical input and signed observations are test data.
use std::sync::Arc;
use codex_hepta_learning_ledger::*;
use codex_hepta_memory::*;
use codex_hepta_neuron::*;
use codex_hepta_types::{FixedQ32, Generation, ProbabilityQ32, StableId};
use crate::{AgentdSharedReplayHostV1, DecisionReplayBindingV1, SignedDecisionReplayBindingV1,
    cell_decision_source_manifest_v1, decision_replay_binding_payload_v1};
use super::*;
use super::runtime::{Fixture, WitnessMode};
use super::source_support::{FixtureControl, commit_cell, d, definition, id, input, open_cell};

pub(super) const Q: i64 = 1 << 24;
pub(super) enum CommitTiming { Timely, Late }
pub(super) enum Target { Terminal(FixedQ32), Pending, Censored }
pub(super) enum GrantScope { ExactProfile, Unrelated }

pub(super) struct Bound {
    pub fixture: Fixture,
    pub cell: CellOwnerJournalV1<FileAnchorWitnessStore>,
    pub control: FixtureControl,
    pub host: AgentdSharedReplayHostV1,
    pub source: SharedExperienceUseV1,
    pub access: CognitiveAccess,
    pub decision: ProductionDecisionV2,
    pub base: CellHeadV1,
    pub profile: CellTerminalHeadProfileV1,
}

impl Bound {
    pub async fn new(timing: CommitTiming, action_ids: Vec<StableId>, grant: GrantScope) -> Self {
        let fixture = Fixture::new(WitnessMode::Writable).await;
        let mut cell = open_cell(fixture.root.path());
        let mut control = FixtureControl { calls: 0 };
        let time = match timing { CommitTiming::Timely => 13, CommitTiming::Late => 100 };
        let (query, receipt) = commit_cell(&mut cell, &mut control, time);
        let content = cell_decision_source_manifest_v1(&mut cell, query, &definition(), &input()).expect("actual Cell manifest");
        let mut decision = runtime::decision("terminal-critic");
        decision.selected_candidate_id = receipt.selected_candidate;
        decision.selected_propensity = ProbabilityQ32::from_raw(1 << 31).expect("declared half propensity");
        // A distinct critic, with generation 7 while the behavior Cell is generation 1.
        let generation = Generation::new(7).expect("independent critic generation");
        let cell_id = id("independent-terminal-critic");
        let weights = vec![0; 8];
        let bias = vec![0, 0, Q / 16, Q / 8];
        let head_digest = canonical_cell_head_digest_v1(&cell_id, generation, d("encoder"), 2, 2, &weights, &bias, Q);
        let base = CellHeadV1::new(cell_id, generation, d("encoder"), head_digest, 2, 2, weights, bias, Q).expect("critic head");
        let profile = CellTerminalHeadProfileV1 {
            contract: HeadLearningContractV1 { encoder_digest: d("encoder"),
                feature_schema_digest: cell_terminal_feature_schema_v1(&definition()).expect("declared source layout"),
                normalization_digest: definition().runtime.normalization_digest, target_units_digest: d("terminal-units"),
                objective_digest: d("native-objective"), prior_digest: base.head_digest(), generation,
                feature_width: 2, action_ids },
            behavior_policy_digest: decision.policy_digest, run_snapshot_digest: decision.run_snapshot_digest,
            expected_delay_profile_digest: d("terminal-delay"),
        };
        let parameter_scope = match grant {
            GrantScope::ExactProfile => cell_terminal_head_scope_v1(&profile).expect("declared critic scope"),
            GrantScope::Unrelated => "unrelated.parameter-target".into(),
        };
        let access = CognitiveAccess::agent_private(fixture.source.owner_agent_id().clone());
        let now = (crate::authbus_ingress::now_ms().expect("clock") / 1000) as i64;
        let key = format!("cell.{}", Digest32::of_bytes(content.as_bytes()));
        let citation = fixture.source.append_source(&access, &SourceDraft {
            scope: CognitiveScope::AgentPrivate, kind: LedgerSourceKind::PersistedToolResult,
            event_key: key.clone(), content: content.as_bytes().to_vec(), observed_at_unix_seconds: now,
        }).await.expect("actual source owner");
        let memory = fixture.source.remember_memory(&access, &MemoryDraft {
            stable_key: key, revision: MemoryRevisionDraft { scope: CognitiveScope::AgentPrivate, content,
                verification: MemoryVerification::Verified, lifecycle: MemoryLifecycleState::Active,
                valid_from_unix_seconds: now, valid_to_unix_seconds: None, citations: vec![citation] },
        }).await.expect("persist actual manifest");
        let consumer = FederationConsumerAccess::new(fixture.identity.agent_id.clone(),
            workspace_binding_digest(&fixture.identity.workspace));
        let source = fixture.source.grant_shared_experience(&access, &SharedExperienceGrantV1 {
            memory_id: memory.id.memory_id, memory_revision: memory.id.revision, consumer: consumer.clone(),
            purpose: SharedExperiencePurposeV1::Replay { parameter_scope: parameter_scope.clone(),
                artifact_consumer: fixture.identity.agent_id.clone() }, expires_at_unix_seconds: now + 3600,
        }, 0).await.expect("owner explicitly approves this declared parameter target");
        let host = AgentdSharedReplayHostV1::new(Arc::clone(&fixture.source), consumer,
            parameter_scope, fixture.identity.agent_id.clone()).expect("real Replay host");
        decision.support_digest = source.source_support_digest().as_str().parse().expect("source digest");
        let prepared = host.prepare_cell_decision_v1(source.policy_id(), &mut cell, &definition(), decision)
            .await.expect("owner-derived prepared Decision");
        let decision = prepared.decision().clone();
        let evidence = fixture.signing.sign(LearningEvidenceRoleV1::Generator, &prepared.signing_payload().expect("original Generator bytes"));
        host.append_cell_decision_v1(prepared, &mut cell, &definition(), &fixture.learning, Digest32::ZERO, &evidence)
            .await.expect("real Decision append");
        Self { fixture, cell, control, host, source, access, decision, base, profile }
    }

    pub fn outcome(&self, name: &str, target: Target, predecessor: Option<StableId>) -> AuthenticatedOutcomeV1 {
        let now = crate::authbus_ingress::now_ms().expect("clock");
        let (value, observed_at, finalized_at, terminality, reason) = match target {
            Target::Terminal(value) => (Some(value), Some(now - 20), Some(now - 5), OutcomeTerminalityV1::Terminal, None),
            Target::Pending => (None, None, None, OutcomeTerminalityV1::Pending, None),
            Target::Censored => (None, None, Some(now - 5), OutcomeTerminalityV1::Censored, Some(id("unobserved"))),
        };
        AuthenticatedOutcomeV1 { record_id: id(&format!("{name}.record")), outcome_id: id(&format!("{name}.outcome")),
            episode_id: self.decision.episode_id.clone(), observer: self.fixture.signing.principals[1].clone(),
            observed_at, value, unit_profile_digest: self.profile.contract.target_units_digest,
            support_digest: d("observer-source"), watermark: OutcomeWatermarkV1 {
                latest_observable_at: now - 10, expected_delay_profile_digest: self.profile.expected_delay_profile_digest,
                terminality, censoring_reason: reason, correction_predecessor: predecessor, finalized_at,
            } }
    }

    pub fn append_outcome(&self, outcome: AuthenticatedOutcomeV1) -> Result<AppendReceipt, ProductionLedgerError> {
        let evidence = self.fixture.signing.sign(LearningEvidenceRoleV1::Observer, &outcome_signing_payload_v2(&outcome));
        self.fixture.learning.with_writer(|writer| {
            let head = writer.snapshot()?.head_digest;
            writer.append_outcome(head, outcome, &evidence, crate::authbus_ingress::now_ms().expect("clock"))
        }).expect("sole writer lock")
    }

    pub fn dataset(&self, name: &str) -> (DatasetSnapshotReceiptV3, Vec<SignedDecisionReplayBindingV1>) {
        self.fixture.learning.with_writer(|writer| {
            let now = crate::authbus_ingress::now_ms().expect("clock");
            let plan = DatasetFreezePlanV2 { snapshot_id: id(name), objective_digest: self.profile.contract.objective_digest,
                inclusion_policy_digest: d("fixed-terminal-scalar-plan") };
            let snapshot = writer.snapshot().expect("snapshot");
            let evidence = self.fixture.signing.sign(LearningEvidenceRoleV1::Evaluator,
                &dataset_freeze_signing_payload_v2(&snapshot, &plan).expect("freeze bytes"));
            let dataset = writer.freeze_dataset(plan, &evidence, now).expect("real dataset freeze");
            let bindings = writer.read_dataset_records(&dataset, now).expect("active owner rows").into_iter()
                .filter(|record| matches!(record.event, LedgerEvent::AuthenticatedDecisionV2(_))).map(|record| {
                    let binding = DecisionReplayBindingV1::for_decision(&self.source, dataset.snapshot.dataset_digest, record)
                        .expect("original relation");
                    let evidence = self.fixture.signing.sign(LearningEvidenceRoleV1::Generator,
                        &decision_replay_binding_payload_v1(&binding).expect("relation bytes"));
                    SignedDecisionReplayBindingV1 { binding, evidence }
                }).collect();
            (dataset, bindings)
        }).expect("sole writer lock")
    }

    pub async fn freeze(&mut self, dataset: &DatasetSnapshotReceiptV3, bindings: &[SignedDecisionReplayBindingV1])
        -> Result<FrozenCellTerminalRowV1, CellTerminalHeadErrorV1>
    {
        self.host.freeze_cell_terminal_row_v1(self.source.policy_id(), &mut self.cell, &definition(), &self.fixture.learning,
            dataset, bindings, self.profile.clone()).await
    }
}

struct Echo;
impl SharedEncoderDriver for Echo {
    fn encode(&mut self, request: &SharedEncoderRequestV1) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 { request_id: request.request_id.clone(), generation: request.generation,
            encoder_digest: request.encoder_digest, input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone() })
    }
}

pub(super) fn batch(head: &CellHeadV1, row: &MaskedHeadTrainingRowV1, generation: Generation) -> SharedFeatureBatchV1 {
    let request = SharedEncoderRequestV1 { request_id: id("critic-evaluation"), generation,
        encoder_digest: head.encoder_digest(), input_digest: canonical_shared_encoder_input_digest_v1(&row.features_q24),
        input_features_q24: row.features_q24.clone() };
    SharedEncoderOwnerV1::new(head.encoder_digest(), generation, Echo).expect("actual shared feature owner")
        .encode_for_cells(&request, &[head.cell_id().clone()]).expect("bound numerical evaluation input")
}
