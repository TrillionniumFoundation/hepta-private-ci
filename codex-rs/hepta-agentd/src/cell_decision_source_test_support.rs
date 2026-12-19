//! Synthetic numerical receipts, real Cell journal/witness and Memory owners.
use std::fs::OpenOptions;
use std::path::Path;
use std::sync::Arc;

use codex_hepta_memory::*;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::AgentdSharedReplayHostV1;
use super::runtime::Fixture;

const Q: i64 = 1 << 24;
pub(super) fn d(value: &str) -> Digest32 { Digest32::of_bytes(value.as_bytes()) }
pub(super) fn id(value: &str) -> StableId { StableId::new(value).expect("fixture ID") }

pub(super) fn definition() -> CellDefinitionV1 {
    let native = SparseConfig {
        model_digest: d("head"), normalization_digest: d("normalizer"),
        generation: Generation::new(1).expect("generation"), width: 5, top_k: 1,
        temporal_decay_q24: Q / 2, inhibition_gain_q24: Q, inhibition: vec![],
        activity_decay_q24: 0, target_activity_q24: Q / 8, threshold_rate_q24: Q / 8,
        threshold_min_q24: -Q, threshold_max_q24: Q, eligibility_decay_q24: Q / 2,
    };
    CellDefinitionV1 {
        cell_id: id("cell"), bundle_digest: d("bundle"), state_schema_digest: d("schema"),
        runtime: NeuronRuntimeConfigV1 {
            config_id: id("config"), generation: native.generation, model_id: id("model"),
            model_manifest_digest: d("manifest"), encoder_digest: d("encoder"),
            head_digest: native.model_digest, weights_digest: d("weights"),
            tokenizer_digest: d("tokenizer"), preprocessor_digest: d("preprocessor"),
            quantization_digest: d("quantization"), runtime_digest: d("runtime"),
            device_digest: d("device"), normalization_digest: native.normalization_digest,
            native_config_digest: native.digest().expect("native"), input_feature_dimension: 2,
            state_width: 5, modulator_dimension: 1,
            calibration: NeuronCalibrationProfileV1 {
                calibration_artifact_digest: d("calibration"), ood_artifact_digest: d("ood"),
                generation: native.generation, valid_from_sequence: 1, expires_after_sequence: 32,
                zero_confidence_error_q24: 16 * Q, maximum_in_domain_error_q24: 8 * Q,
                minimum_confidence_ppm: 500_000, maximum_ood_ppm: 500_000,
                minimum_active_ppm: 100_000, maximum_active_ppm: 300_000,
                maximum_projection_count: 8, measured_ece_ppm: 1000, maximum_ece_ppm: 50_000,
                measured_false_acceptance_ppm: 1000, maximum_false_acceptance_ppm: 20_000,
            },
            resource_envelope: NeuronResourceEnvelopeV1 {
                p95_latency_micros: 1000, p99_latency_micros: 2000,
                transient_allocation_bytes: 16384, checkpoint_bytes: 8192,
                write_amplification_ppm: 4_000_000,
            },
        },
        native,
        candidates: vec![
            CellCandidateV1 { candidate_id: id("read"), activation_index: 0, kind: CellCandidateKindV1::Action },
            CellCandidateV1 { candidate_id: id("abstain"), activation_index: 4, kind: CellCandidateKindV1::Abstain },
        ],
        max_input_bytes: 64, max_queue_age_micros: 1000, max_resident_bytes: 16384,
    }
}

pub(super) fn input() -> CellStepInputV1 {
    CellStepInputV1 {
        operation_id: id("cell-operation"),
        scope: CellScopeV1 { agent_id: id("cell-agent"), cell_id: id("cell"),
            run_id: id("cell-run-is-not-episode"), principal_digest: d("principal") },
        source_frontier: d("frontier"), objective_digest: d("native-objective"),
        ndu_snapshot_digest: d("ndu-not-run-snapshot"), monotonic_micros: 10,
        deadline_micros: 100, observation: b"source input".to_vec(),
        candidates: definition().candidates.into_iter().map(|c| CellCandidateMaskV1 {
            candidate_id: c.candidate_id, allowed: true,
        }).collect(),
    }
}

pub(super) fn open_cell(path: &Path) -> CellOwnerJournalV1<FileAnchorWitnessStore> {
    let open = |name| OpenOptions::new().read(true).write(true).create(true).truncate(false)
        .open(path.join(name)).expect("Cell file");
    let witness = FileAnchorWitnessStore::open(open("cell-witness"), JournalScope {
        scope_digest: d("separate-cell-witness"), objective_digest: d("native-objective"),
    }, Generation::new(1).expect("generation"), 64).expect("independent witness");
    CellOwnerJournalV1::open(open("cell-journal"), witness, vec![CellJournalPartitionV1 {
        definition: definition(), scope: input().scope, source_frontier: d("frontier"), writer_epoch: 1,
    }], 64).expect("actual Cell owner")
}

struct Encoder;
impl CellInputEncoderV1 for Encoder {
    fn encode(&self, request: &CellEncodingRequestV1<'_>) -> Result<CellEncodedInputV1, CellExecutionError> {
        Ok(CellEncodedInputV1 { encoder_digest: request.encoder_digest,
            feature_vector_q24: vec![Q, Q / 2], consumed_bytes: request.observation.len(), truncated_bytes: 0 })
    }
}

pub(super) struct FixtureControl { pub calls: usize }
impl NeuronInferenceControlPort for FixtureControl {
    fn execute_feature(&mut self, request: &codex_hepta_infer_core::NeuronFeatureRequestV1)
        -> Result<codex_hepta_infer_core::NeuronFeatureReceiptV1, NeuronModelError>
    {
        use codex_hepta_infer_core::*;
        self.calls += 1;
        Ok(build_neuron_feature_receipt_v1(request, NeuronModelRuntimeTupleV1 {
            model_id: request.model_id.clone(), model_manifest_digest: d("manifest"),
            weights_digest: request.weights_digest, tokenizer_digest: d("tokenizer"),
            preprocessor_digest: d("preprocessor"), quantization_digest: d("quantization"),
            runtime_digest: d("runtime"), device_digest: d("device"),
        }, NeuronFeatureObservationV1 {
            encoder_digest: request.encoder_digest, head_digest: request.head_digest,
            drive_q24: vec![Q, Q / 2, 0, 0, 0], prediction_q24: vec![0; 5],
            queue_age_micros: 3, latency_micros: 20, observed_memory_bytes: 4096,
            transient_allocation_bytes: 4096, status: NeuronFeatureTerminalStatusV1::Succeeded,
        }).expect("bounded qualification receipt"))
    }
}

pub(super) fn commit_cell(owner: &mut CellOwnerJournalV1<FileAnchorWitnessStore>,
    control: &mut FixtureControl, commit_micros: u64) -> (CellHistoricalCheckpointQueryV1, CellDecisionReceiptV1)
{
    let prepared = prepare_cell_step(&definition(), owner, &Encoder, input(), 10).expect("prepare");
    let inferred = infer_cell(prepared, owner, control, 11).expect("persist admission and measured queue");
    let proposed = decide_cell(inferred, 12).expect("real Cell decision");
    let receipt = commit_cell_step(owner, proposed, commit_micros).expect("real commit");
    let observed = owner.witnessed_checkpoint(&receipt.scope, &receipt.operation_id,
        receipt.semantic_request_digest).expect("current independent witness");
    (CellHistoricalCheckpointQueryV1 { commit_frame_anchor: observed.shared_frame_anchor,
        scope: receipt.scope.clone(), operation_id: receipt.operation_id.clone(),
        semantic_request_digest: receipt.semantic_request_digest }, receipt)
}

pub(super) async fn publish_source(fixture: &Fixture, content: String)
    -> (AgentdSharedReplayHostV1, SharedExperienceUseV1, CognitiveAccess)
{
    let access = CognitiveAccess::agent_private(fixture.source.owner_agent_id().clone());
    let now = (crate::authbus_ingress::now_ms().expect("clock") / 1000) as i64;
    let key = format!("cell.{}", Digest32::of_bytes(content.as_bytes()));
    let citation = fixture.source.append_source(&access, &SourceDraft {
        scope: CognitiveScope::AgentPrivate, kind: LedgerSourceKind::PersistedToolResult,
        event_key: key.clone(), content: content.as_bytes().to_vec(), observed_at_unix_seconds: now,
    }).await.expect("existing source write authority");
    let memory = fixture.source.remember_memory(&access, &MemoryDraft {
        stable_key: key, revision: MemoryRevisionDraft { scope: CognitiveScope::AgentPrivate, content,
            verification: MemoryVerification::Verified, lifecycle: MemoryLifecycleState::Active,
            valid_from_unix_seconds: now, valid_to_unix_seconds: None, citations: vec![citation] },
    }).await.expect("persist manifest in actual Memory");
    let consumer = FederationConsumerAccess::new(fixture.identity.agent_id.clone(),
        workspace_binding_digest(&fixture.identity.workspace));
    let source = fixture.source.grant_shared_experience(&access, &SharedExperienceGrantV1 {
        memory_id: memory.id.memory_id, memory_revision: memory.id.revision, consumer: consumer.clone(),
        purpose: SharedExperiencePurposeV1::Replay { parameter_scope: "native.terminal".into(),
            artifact_consumer: fixture.identity.agent_id.clone() }, expires_at_unix_seconds: now + 3600,
    }, 0).await.expect("explicit existing fixture Replay grant");
    let host = AgentdSharedReplayHostV1::new(Arc::clone(&fixture.source), consumer,
        "native.terminal".into(), fixture.identity.agent_id.clone()).expect("real Replay host");
    (host, source, access)
}
