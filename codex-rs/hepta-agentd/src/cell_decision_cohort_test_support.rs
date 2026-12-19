//! Synthetic numbers and credentials; original Cell, Memory and Ledger owners.
use std::fs::OpenOptions;
use std::path::Path;
use codex_hepta_infer_core::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_memory::*;
use codex_hepta_neuron::*;
use codex_hepta_types::{FixedQ32, Generation, ProbabilityQ32};
use crate::{DecisionReplayBindingV1, cell_decision_source_manifest_v1, decision_replay_binding_payload_v1};
use super::*;
use super::runtime::{Fixture, WitnessMode};
use super::source_support::{d, id, input, publish_source};

const Q: i64 = 1 << 24;
pub(super) enum Sources { Distinct, Shared }
pub(super) enum Layout { Small, WideHistory, LargeMemory }
pub(super) struct Case {
    pub fixture: Fixture,
    pub cell: CellOwnerJournalV1<FileAnchorWitnessStore>,
    pub definition: CellDefinitionV1,
    pub host: AgentdSharedReplayHostV1,
    pub sources: Vec<SharedExperienceUseV1>,
    pub source_indices: BTreeMap<StableId, usize>,
    pub queries: Vec<CellHistoricalCheckpointQueryV1>,
    pub outcomes: Vec<AuthenticatedOutcomeV1>,
    pub calls: usize,
}

pub(super) fn open_cell(path: &Path, definition: &CellDefinitionV1) -> CellOwnerJournalV1<FileAnchorWitnessStore> {
    let file = |name| OpenOptions::new().read(true).write(true).create(true).truncate(false)
        .open(path.join(name)).expect("original Cell file");
    let witness = FileAnchorWitnessStore::open(file("cell-witness"), JournalScope {
        scope_digest: d("cohort-cell-witness"), objective_digest: d("native-objective"),
    }, Generation::new(1).expect("generation"), 512).expect("independent witness");
    CellOwnerJournalV1::open(file("cell-journal"), witness, vec![CellJournalPartitionV1 {
        definition: definition.clone(), scope: input().scope, source_frontier: d("frontier"), writer_epoch: 1,
    }], 512).expect("actual journal")
}

struct Encoder(usize);
impl CellInputEncoderV1 for Encoder {
    fn encode(&self, request: &CellEncodingRequestV1<'_>) -> Result<CellEncodedInputV1, CellExecutionError> {
        Ok(CellEncodedInputV1 { encoder_digest: request.encoder_digest,
            feature_vector_q24: vec![Q; self.0], consumed_bytes: request.observation.len(), truncated_bytes: 0 })
    }
}
struct Control(usize);
impl NeuronInferenceControlPort for Control {
    fn execute_feature(&mut self, request: &NeuronFeatureRequestV1) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.0 += 1;
        Ok(build_neuron_feature_receipt_v1(request, NeuronModelRuntimeTupleV1 {
            model_id: request.model_id.clone(), model_manifest_digest: d("manifest"),
            weights_digest: request.weights_digest, tokenizer_digest: d("tokenizer"),
            preprocessor_digest: d("preprocessor"), quantization_digest: d("quantization"),
            runtime_digest: d("runtime"), device_digest: d("device"),
        }, NeuronFeatureObservationV1 { encoder_digest: request.encoder_digest, head_digest: request.head_digest,
            drive_q24: vec![Q; request.expected_output_width], prediction_q24: vec![0; request.expected_output_width],
            queue_age_micros: 3, latency_micros: 20, observed_memory_bytes: 4096,
            transient_allocation_bytes: 4096, status: NeuronFeatureTerminalStatusV1::Succeeded,
        }).expect("qualification numerical receipt"))
    }
}

impl Case {
    pub async fn new(count: usize, mode: Sources, layout: Layout) -> Self {
        let fixture = Fixture::new(WitnessMode::Writable).await;
        let mut definition = source_support::definition();
        definition.runtime.calibration.expires_after_sequence = 256;
        if matches!(layout, Layout::WideHistory) {
            definition.native.width = 256;
            definition.native.top_k = 16;
            definition.runtime.state_width = 256;
            definition.runtime.input_feature_dimension = 512;
            definition.runtime.native_config_digest = definition.native.digest().expect("native config");
            definition.runtime.resource_envelope.checkpoint_bytes = 131072;
            definition.runtime.resource_envelope.transient_allocation_bytes = 65536;
            definition.max_resident_bytes = 262144;
            definition.candidates = (0..128).map(|index| CellCandidateV1 {
                candidate_id: if index == 127 { id("abstain") } else { id(&format!("c{index:03}{}", "x".repeat(28))) },
                activation_index: index,
                kind: if index == 127 { CellCandidateKindV1::Abstain } else { CellCandidateKindV1::Action },
            }).collect();
        }
        if matches!(layout, Layout::LargeMemory) { definition.max_input_bytes = 16 * 1024; }
        let mut cell = open_cell(fixture.root.path(), &definition);
        let mut control = Control(0);
        let mut sources = Vec::new();
        let mut source_indices = BTreeMap::new();
        let mut queries = Vec::new();
        let mut outcomes = Vec::new();
        let mut host = None;
        for index in 0..count {
            if index == 0 || matches!(mode, Sources::Distinct) {
                let mut request = input();
                request.operation_id = id(&format!("cohort-cell-{index}"));
                request.monotonic_micros = 10 + index as u64 * 10;
                request.deadline_micros = request.monotonic_micros + 1000;
                request.candidates = definition.candidates.iter().map(|candidate| CellCandidateMaskV1 {
                    candidate_id: candidate.candidate_id.clone(), allowed: true,
                }).collect();
                if matches!(layout, Layout::LargeMemory) { request.observation = vec![255; 12 * 1024]; }
                let now = request.monotonic_micros;
                let prepared = prepare_cell_step(&definition, &cell, &Encoder(definition.runtime.input_feature_dimension),
                    request.clone(), now).expect("actual preparation");
                let inferred = infer_cell(prepared, &mut cell, &mut control, now + 1).expect("actual admission");
                let proposed = decide_cell(inferred, now + 2).expect("actual transition");
                let receipt = commit_cell_step(&mut cell, proposed, now + 3).expect("actual commit");
                let checkpoint = cell.witnessed_checkpoint(&receipt.scope, &receipt.operation_id,
                    receipt.semantic_request_digest).expect("independent witness");
                let query = CellHistoricalCheckpointQueryV1 { commit_frame_anchor: checkpoint.shared_frame_anchor,
                    scope: receipt.scope, operation_id: receipt.operation_id, semantic_request_digest: receipt.semantic_request_digest };
                let content = cell_decision_source_manifest_v1(&mut cell, query.clone(), &definition, &request).expect("actual manifest");
                let (replay, source, _) = publish_source(&fixture, content).await;
                host = Some(replay); sources.push(source); queries.push(query);
            }
            let source_index = sources.len() - 1;
            let source = &sources[source_index];
            let replay = host.as_ref().expect("existing Replay host");
            let mut decision = runtime::decision(&format!("cohort-{index}"));
            decision.candidate_ids = definition.candidates.iter().map(|candidate| candidate.candidate_id.clone()).collect();
            decision.completeness.candidates_digest = candidate_ids_digest_v2(&decision.candidate_ids);
            decision.completeness.canonical_order_digest = candidate_order_digest_v2(&decision.candidate_ids);
            decision.completeness.candidate_count = decision.candidate_ids.len() as u32;
            let history = cell.witnessed_admission_history(std::slice::from_ref(&queries[source_index])).expect("historical choice");
            decision.selected_candidate_id = history.admissions[0].checkpoint.receipt.selected_candidate.clone();
            decision.selected_propensity = ProbabilityQ32::from_raw(1 << 31).expect("Generator declaration");
            decision.support_digest = source.source_support_digest().as_str().parse().expect("original Memory support");
            let prepared = replay.prepare_cell_decision_v1(source.policy_id(), &mut cell, &definition, decision)
                .await.expect("actual source prepare");
            let decision = prepared.decision().clone();
            source_indices.insert(decision.record_id.clone(), source_index);
            let evidence = fixture.signing.sign(LearningEvidenceRoleV1::Generator, &prepared.signing_payload().expect("sign bytes"));
            let head = fixture.learning.with_writer(|w| w.snapshot()).expect("lock").expect("snapshot").head_digest;
            let receipt = replay.append_cell_decision_v1(prepared, &mut cell, &definition, &fixture.learning, head, &evidence)
                .await.expect("original signed Decision");
            let now = crate::authbus_ingress::now_ms().expect("clock");
            let outcome = AuthenticatedOutcomeV1 {
                record_id: id(&format!("cohort-{index}.outcome-record")), outcome_id: id(&format!("cohort-{index}.outcome")),
                episode_id: decision.episode_id, observer: fixture.signing.principals[1].clone(),
                observed_at: Some(now - 20), value: Some(FixedQ32::ONE), unit_profile_digest: d("native-units"),
                support_digest: d("observer-support"), watermark: OutcomeWatermarkV1 {
                    latest_observable_at: now - 10, expected_delay_profile_digest: d("native-delay"),
                    terminality: OutcomeTerminalityV1::Terminal, censoring_reason: None,
                    correction_predecessor: None, finalized_at: Some(now - 5),
                },
            };
            let evidence = fixture.signing.sign(LearningEvidenceRoleV1::Observer, &outcome_signing_payload_v2(&outcome));
            fixture.learning.with_writer(|w| w.append_outcome(receipt.chain_digest, outcome.clone(), &evidence, now))
                .expect("lock").expect("actual Outcome");
            outcomes.push(outcome);
        }
        Self { fixture, cell, definition, host: host.expect("nonempty fixture"), sources,
            source_indices, queries, outcomes, calls: control.0 }
    }

    pub fn freeze(&self, name: &str) -> (DatasetSnapshotReceiptV3, Vec<SignedDecisionReplayBindingV1>) {
        self.fixture.learning.with_writer(|writer| {
            let now = crate::authbus_ingress::now_ms().expect("clock");
            let plan = DatasetFreezePlanV2 { snapshot_id: id(name), objective_digest: d("native-objective"),
                inclusion_policy_digest: d("complete-cohort-plan") };
            let snapshot = writer.snapshot().expect("owner snapshot");
            let evidence = self.fixture.signing.sign(LearningEvidenceRoleV1::Evaluator,
                &dataset_freeze_signing_payload_v2(&snapshot, &plan).expect("owner freeze bytes"));
            let dataset = writer.freeze_dataset(plan, &evidence, now).expect("complete owner dataset");
            let bindings = writer.read_dataset_records(&dataset, now).expect("all owner records").into_iter()
                .filter(|record| matches!(record.event, LedgerEvent::AuthenticatedDecisionV2(_))).map(|record| {
                    let source = &self.sources[self.source_indices[record.event.record_id()]];
                    let binding = DecisionReplayBindingV1::for_decision(source, dataset.snapshot.dataset_digest, record).expect("relation");
                    let evidence = self.fixture.signing.sign(LearningEvidenceRoleV1::Generator,
                        &decision_replay_binding_payload_v1(&binding).expect("original Generator payload"));
                    SignedDecisionReplayBindingV1 { binding, evidence }
                }).collect();
            (dataset, bindings)
        }).expect("sole writer")
    }

    pub async fn observe(&mut self, dataset: &DatasetSnapshotReceiptV3, bindings: &[SignedDecisionReplayBindingV1])
        -> Result<CellDecisionReplayCohortV1, Error>
    {
        self.host.observe_cell_decision_cohort_v1(&mut self.cell, &self.definition,
            &self.fixture.learning, dataset, bindings).await
    }
}
