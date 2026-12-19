//! Actual owner setup with explicitly approved common mean-head scope.
use codex_hepta_learning_ledger::*;
use codex_hepta_memory::*;
use codex_hepta_neuron::*;
use codex_hepta_types::{FixedQ32, ProbabilityQ32, StableId};
use crate::{DecisionReplayBindingV1, cell_decision_source_manifest_v1, decision_replay_binding_payload_v1};
use super::*;
use super::head_support::{Bound, CommitTiming, GrantScope, Q, Target};
use super::source_support::{d, definition, id, input};

#[derive(Clone, Copy)]
pub(super) enum SecondRow {
    Terminal(FixedQ32), Pending, Censored, Missing, WrongUnits, WrongDelay, WrongPolicy,
}
pub(super) struct Case {
    pub bound: Bound,
    pub sources: BTreeMap<StableId, SharedExperienceUseV1>,
    pub second_outcome: AuthenticatedOutcomeV1,
}
struct Encoder(Vec<i64>);
impl CellInputEncoderV1 for Encoder {
    fn encode(&self, request: &CellEncodingRequestV1<'_>) -> Result<CellEncodedInputV1, CellExecutionError> {
        Ok(CellEncodedInputV1 { encoder_digest: request.encoder_digest, feature_vector_q24: self.0.clone(),
            consumed_bytes: request.observation.len(), truncated_bytes: 0 })
    }
}

pub(super) fn commit(bound: &mut Bound, name: &str, features: Vec<i64>, now: u64)
    -> (CellHistoricalCheckpointQueryV1, CellStepInputV1, CellDecisionReceiptV1)
{
    let mut request = input(); request.operation_id = id(name);
    request.monotonic_micros = now; request.deadline_micros = now + 1000;
    request.observation = name.as_bytes().to_vec();
    let prepared = prepare_cell_step(&definition(), &bound.cell, &Encoder(features), request.clone(), now).expect("real prepare");
    let inferred = infer_cell(prepared, &mut bound.cell, &mut bound.control, now + 1).expect("real admission");
    let proposed = decide_cell(inferred, now + 2).expect("real transition");
    let receipt = commit_cell_step(&mut bound.cell, proposed, now + 3).expect("real commit");
    let checkpoint = bound.cell.witnessed_checkpoint(&receipt.scope, &receipt.operation_id, receipt.semantic_request_digest).expect("actual witness");
    let query = CellHistoricalCheckpointQueryV1 { commit_frame_anchor: checkpoint.shared_frame_anchor,
        scope: receipt.scope.clone(), operation_id: receipt.operation_id.clone(), semantic_request_digest: receipt.semantic_request_digest };
    (query, request, receipt)
}

impl Case {
    pub async fn new(timing: CommitTiming, action_ids: Vec<StableId>, second: SecondRow, grant: GrantScope) -> Self {
        let mut bound = Bound::new(timing, action_ids, grant).await;
        bound.append_outcome(bound.outcome("first", Target::Terminal(FixedQ32::ONE), None)).expect("first actual Observer");
        let mut sources = BTreeMap::from([(bound.decision.record_id.clone(), bound.source.clone())]);
        let (query, input, receipt) = commit(&mut bound, "second-cell", vec![-Q, Q / 2], /*now*/ 200);
        let content = cell_decision_source_manifest_v1(&mut bound.cell, query, &definition(), &input).expect("second real manifest");
        let now = (crate::authbus_ingress::now_ms().expect("clock") / 1000) as i64;
        let key = format!("cohort.{}", Digest32::of_bytes(content.as_bytes()));
        let citation = bound.fixture.source.append_source(&bound.access, &SourceDraft {
            scope: CognitiveScope::AgentPrivate, kind: LedgerSourceKind::PersistedToolResult,
            event_key: key.clone(), content: content.as_bytes().to_vec(), observed_at_unix_seconds: now,
        }).await.expect("original Memory write owner");
        let memory = bound.fixture.source.remember_memory(&bound.access, &MemoryDraft {
            stable_key: key, revision: MemoryRevisionDraft { scope: CognitiveScope::AgentPrivate, content,
                verification: MemoryVerification::Verified, lifecycle: MemoryLifecycleState::Active,
                valid_from_unix_seconds: now, valid_to_unix_seconds: None, citations: vec![citation] },
        }).await.expect("persist original second source");
        let source = bound.fixture.source.grant_shared_experience(&bound.access, &SharedExperienceGrantV1 {
            memory_id: memory.id.memory_id, memory_revision: memory.id.revision,
            consumer: bound.source.consumer().clone(), purpose: bound.source.purpose().clone(),
            expires_at_unix_seconds: bound.source.expires_at_unix_seconds(),
        }, 0).await.expect("explicit owner approval of the same predeclared parameter target");
        let mut decision = runtime::decision("second");
        decision.selected_candidate_id = receipt.selected_candidate;
        decision.selected_propensity = ProbabilityQ32::from_raw(1 << 31).expect("Generator declaration");
        if matches!(second, SecondRow::WrongPolicy) { decision.policy_digest = d("other behavior policy"); }
        decision.support_digest = source.source_support_digest().as_str().parse().expect("actual source support");
        let prepared = bound.host.prepare_cell_decision_v1(source.policy_id(), &mut bound.cell, &definition(), decision)
            .await.expect("original Cell and Memory preparation");
        let decision = prepared.decision().clone();
        let evidence = bound.fixture.signing.sign(LearningEvidenceRoleV1::Generator, &prepared.signing_payload().expect("real signing payload"));
        let head = bound.fixture.learning.with_writer(|w| w.snapshot()).expect("lock").expect("snapshot").head_digest;
        bound.host.append_cell_decision_v1(prepared, &mut bound.cell, &definition(), &bound.fixture.learning, head, &evidence)
            .await.expect("second actual signed Decision");
        sources.insert(decision.record_id.clone(), source);
        let target = match second {
            SecondRow::Terminal(value) => Target::Terminal(value), SecondRow::Pending => Target::Pending,
            SecondRow::Censored => Target::Censored,
            SecondRow::Missing | SecondRow::WrongUnits | SecondRow::WrongDelay | SecondRow::WrongPolicy => Target::Terminal(FixedQ32::ONE),
        };
        let mut outcome = bound.outcome("second", target, None); outcome.episode_id = decision.episode_id;
        if matches!(second, SecondRow::WrongUnits) { outcome.unit_profile_digest = d("other units"); }
        if matches!(second, SecondRow::WrongDelay) { outcome.watermark.expected_delay_profile_digest = d("other delay"); }
        if !matches!(second, SecondRow::Missing) { bound.append_outcome(outcome.clone()).expect("second actual Observer"); }
        Self { bound, sources, second_outcome: outcome }
    }

    pub fn dataset(&self, name: &str) -> (DatasetSnapshotReceiptV3, Vec<SignedDecisionReplayBindingV1>) {
        self.bound.fixture.learning.with_writer(|writer| {
            let now = crate::authbus_ingress::now_ms().expect("clock");
            let plan = DatasetFreezePlanV2 { snapshot_id: id(name), objective_digest: self.bound.profile.contract.objective_digest,
                inclusion_policy_digest: d("complete-terminal-cohort") };
            let snapshot = writer.snapshot().expect("actual snapshot");
            let evidence = self.bound.fixture.signing.sign(LearningEvidenceRoleV1::Evaluator,
                &dataset_freeze_signing_payload_v2(&snapshot, &plan).expect("original whole freeze payload"));
            let dataset = writer.freeze_dataset(plan, &evidence, now).expect("uncropped owner dataset");
            let bindings = writer.read_dataset_records(&dataset, now).expect("complete records").into_iter()
                .filter(|record| matches!(record.event, LedgerEvent::AuthenticatedDecisionV2(_))).map(|record| {
                    let binding = DecisionReplayBindingV1::for_decision(&self.sources[record.event.record_id()], dataset.snapshot.dataset_digest, record).expect("original keyed source");
                    let evidence = self.bound.fixture.signing.sign(LearningEvidenceRoleV1::Generator,
                        &decision_replay_binding_payload_v1(&binding).expect("Generator relation payload"));
                    SignedDecisionReplayBindingV1 { binding, evidence }
                }).collect();
            (dataset, bindings)
        }).expect("sole writer")
    }

    pub async fn freeze(&mut self, dataset: &DatasetSnapshotReceiptV3, bindings: &[SignedDecisionReplayBindingV1])
        -> Result<FrozenCellTerminalCohortV1, Error>
    {
        self.bound.host.freeze_cell_terminal_cohort_v1(&mut self.bound.cell, &definition(), &self.bound.fixture.learning,
            dataset, bindings, self.bound.profile.clone()).await
    }
}
