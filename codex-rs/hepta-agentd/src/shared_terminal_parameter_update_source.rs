//! Typed Sparse Cell history and actual owner evidence for one bias coordinate.
//! Fixed observations and policies are qualification inputs, not live feedback.

use std::sync::Arc;
use std::sync::Mutex;
use std::sync::RwLock;

use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
use codex_hepta_infer_worker_host::SEQUENCE_HEAD_BIAS_LAYER_V1;
use codex_hepta_infer_worker_host::SEQUENCE_HEAD_BIAS_PARAMETER_V1;
use codex_hepta_infer_worker_host::model_worker::SequenceCellHeadV3;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_ndu::NduProjectionJournalV1;
use codex_hepta_ndu::NduProjectionKindV1;
use codex_hepta_neuron::*;
use codex_hepta_plasticity::*;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

use super::head;
use super::native;
use super::publication;
use super::support;
use crate::AgentdPlasticityAdmissionInputV1;
use crate::ConcretePlasticityOwnerEvidenceResolverV1;
use crate::PlasticityArtifactOwnerBindingV1;
use crate::PlasticityDynamicOwnerEvidenceResolverV1;
use crate::PlasticityDynamicSignalBindingV1;
use crate::PlasticityOwnerEvidenceKindV1;
use crate::plasticity_modulator_broadcast_digest_v1;
use crate::plasticity_modulator_digest_v1;
use crate::plasticity_parameter_signal_digest_v1;

#[allow(dead_code, unused_imports)]
mod original {
    use codex_hepta_neuron::*;
    use codex_hepta_types::Digest32;
    include!("../../hepta-neuron/src/cell_test_support.rs");
}

struct NumericalControl {
    head: SequenceCellHeadV3,
    runtime: NeuronRuntimeConfigV1,
    calls: usize,
}

impl NeuronInferenceControlPort for NumericalControl {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.calls += 1;
        let drive = head::score(&self.head, &request.feature_vector_q24);
        assert!(drive > 0);
        Ok(build_neuron_feature_receipt_v1(
            request,
            NeuronModelRuntimeTupleV1 {
                model_id: self.runtime.model_id.clone(),
                model_manifest_digest: self.runtime.model_manifest_digest,
                weights_digest: self.runtime.weights_digest,
                tokenizer_digest: self.runtime.tokenizer_digest,
                preprocessor_digest: self.runtime.preprocessor_digest,
                quantization_digest: self.runtime.quantization_digest,
                runtime_digest: self.runtime.runtime_digest,
                device_digest: self.runtime.device_digest,
            },
            NeuronFeatureObservationV1 {
                encoder_digest: request.encoder_digest,
                head_digest: request.head_digest,
                drive_q24: vec![drive, 0, 0, 0, 0],
                prediction_q24: vec![0; 5],
                queue_age_micros: 3,
                latency_micros: 20,
                observed_memory_bytes: 4096,
                transient_allocation_bytes: 4096,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .expect("original receipt builder binds actual numeric observation"))
    }
}

pub(super) struct UpdateSources {
    pub input: AgentdPlasticityAdmissionInputV1,
    pub resolver: ConcretePlasticityOwnerEvidenceResolverV1,
    pub action: CellPlasticityActionV1,
}

pub(super) fn build(
    fixture: &mut native::Fixture,
    baseline: &publication::PublishedContextArtifact,
    selected: &SequenceCellHeadV3,
) -> UpdateSources {
    // Preserve the existing Cell factory's calibration/resource envelope, but
    // bind every model identity to the actual published canonical head.
    let mut definition = original::definition();
    definition.runtime.model_id = baseline.projection.artifact_id.clone();
    definition.runtime.model_manifest_digest = baseline.projection.support_digest;
    definition.native.model_digest = selected.digest();
    definition.runtime.head_digest = selected.digest();
    definition.runtime.weights_digest = selected.digest();
    definition.runtime.native_config_digest = definition.native.digest().expect("actual config");
    let witness = FileAnchorWitnessStore::open(
        tempfile::tempfile().expect("Cell independent witness"),
        JournalScope {
            scope_digest: native::digest("parameter-native-cell-owner"),
            objective_digest: native::digest("parameter-native-journal-owner"),
        },
        definition.runtime.generation,
        /*max_records*/ 64,
    )
    .expect("original independent Cell witness");
    let mut owner = CellOwnerJournalV1::open(
        tempfile::tempfile().expect("Cell journal"),
        witness,
        vec![CellJournalPartitionV1 {
            scope: original::scope("parameter-native-update"),
            definition: definition.clone(),
            source_frontier: native::digest("frontier"),
            writer_epoch: 1,
        }],
        /*max_records*/ 64,
    )
    .expect("original typed Sparse owner");
    let mut input = original::input("parameter-native-update");
    input.objective_digest = native::digest("native-objective");
    let prepared = prepare_cell_step(
        &definition,
        &owner,
        &original::Encoder,
        input,
        /*now_micros*/ 10,
    )
    .expect("original Cell prepare");
    let mut control = NumericalControl {
        head: selected.clone(),
        runtime: definition.runtime,
        calls: 0,
    };
    let inferred = infer_cell(prepared, &mut owner, &mut control, /*now_micros*/ 11)
        .expect("actual numerical head under original Cell inference checks");
    let proposal = decide_cell(inferred, /*now_micros*/ 12).expect("original Sparse kernel");
    let committed = commit_cell_step(&mut owner, proposal, /*now_micros*/ 13)
        .expect("original journal and independent witness commit");
    assert_eq!(control.calls, 1);
    let checkpoint = owner
        .witnessed_checkpoint(
            &committed.scope,
            &committed.operation_id,
            committed.semantic_request_digest,
        )
        .expect("actual committed checkpoint");
    let query = CellHistoricalCheckpointQueryV1 {
        commit_frame_anchor: checkpoint.shared_frame_anchor,
        scope: committed.scope,
        operation_id: committed.operation_id,
        semantic_request_digest: committed.semantic_request_digest,
    };
    let action = owner
        .witnessed_plasticity_action(&query)
        .expect("original action source");
    assert_eq!(
        (
            action.weights_digest(),
            action.objective_digest(),
            action.generation()
        ),
        (
            selected.digest(),
            native::digest("native-objective"),
            baseline.projection.generation
        ),
    );
    let eligibility = FixedQ32::from_raw(
        action.eligibility().eligibility_q24()[0]
            .checked_mul(/*rhs*/ 256)
            .expect("exact Q24 eligibility promotion"),
    );
    assert!(eligibility.raw() > 512);
    let cell = Arc::new(Mutex::new(owner));

    let mut decision = native::decision("native-parameter-update");
    decision.support_digest = action.action_subject_digest();
    decision.run_snapshot_digest = action.observed_current_head().checkpoint_digest;
    decision.policy_digest = selected.digest();
    let dataset =
        support::native_dataset_from_decision(fixture, decision, action.action_subject_digest());
    let observed = fixture
        .learning
        .with_writer(|writer| {
            let snapshot = writer.snapshot().expect("authenticated native snapshot");
            snapshot
                .records()
                .iter()
                .find_map(|record| match &record.event {
                    LedgerEvent::AuthenticatedOutcomeV2(outcome)
                        if outcome.support_digest == action.action_subject_digest() =>
                    {
                        assert!(!outcome.authentication_digest.is_zero());
                        Some((
                            record.chain_digest,
                            outcome.value.expect("fixed signed reward"),
                        ))
                    }
                    _ => None,
                })
                .expect("actual independent Observer outcome for declared action subject")
        })
        .expect("original ledger owner");
    assert_eq!(observed.1, FixedQ32::ONE);
    let modulator_values = vec![observed.1];
    let modulator_digest = plasticity_modulator_digest_v1(
        action.objective_digest(),
        action.action_subject_digest(),
        &modulator_values,
    )
    .expect("original modulator digest");
    let mut ndu = NduProjectionJournalV1::new();
    ndu.append_projection(
        NduProjectionKindV1::Utility,
        observed.0,
        action.objective_digest(),
        action.action_subject_digest(),
        modulator_digest,
    )
    .expect("original NDU projection from the controlled signed observation");
    ndu.select_projection(
        native::digest("parameter-native-ndu-selection"),
        action.objective_digest(),
        action.action_subject_digest(),
        modulator_digest,
    )
    .expect("original action-bound NDU selection");

    let binding = PlasticityDynamicSignalBindingV1 {
        layer_id: native::id(SEQUENCE_HEAD_BIAS_LAYER_V1),
        parameter_id: native::id(SEQUENCE_HEAD_BIAS_PARAMETER_V1),
        eligibility_index: 0,
        modulator_weights: vec![FixedQ32::ONE],
    };
    let broadcast_digest = plasticity_modulator_broadcast_digest_v1(std::iter::once(&binding))
        .expect("original ordered broadcast");
    let lower_bound = FixedQ32::from_raw(/*raw*/ -512);
    let upper_bound = FixedQ32::from_raw(/*raw*/ 512);
    let window = ProposalWindowV2 {
        window_id: native::id("window:parameter-native-update"),
        window_digest: native::digest("window:parameter-native-update"),
    };
    let mutation_policy = build_parameter_mutation_policy_v1(
        native::id("policy:parameter-native-bias"),
        native::digest("parameter-native-bias-only-grammar"),
        selected.digest(),
        window.clone(),
        vec![ParameterMutationRuleV1 {
            parameter_id: binding.parameter_id.clone(),
            layer_id: binding.layer_id.clone(),
            surface: ParameterMutationSurfaceV1::LearnableParameter,
            minimum_delta: lower_bound,
            maximum_delta: upper_bound,
        }],
    )
    .expect("original fixed lattice mutation policy");
    let evidence_digest = plasticity_parameter_signal_digest_v1(
        &binding.layer_id,
        &binding.parameter_id,
        eligibility,
        observed.1,
        FixedQ32::ONE,
        lower_bound,
        upper_bound,
        action.eligibility_digest(),
        modulator_digest,
        broadcast_digest,
    )
    .expect("original action-bound signal");
    let norm = selected
        .whole_head_squared_l2_raw_q64_v1()
        .expect("actual whole-head norm");
    assert_eq!(norm, 24_595_283_464_977_121_280);
    let profile = ParameterGeneratorProfileV3 {
        selected_artifact_digest: selected.digest(),
        window,
        norm_layers: vec![LayerNormDenominatorV2 {
            layer_id: binding.layer_id.clone(),
            baseline_squared_l2_raw_q64: norm,
        }],
        mutation_policy,
        update_scales: vec![FixedQ32::ONE],
        signals: vec![ParameterPlasticitySignalV3 {
            layer_id: binding.layer_id.clone(),
            parameter_id: binding.parameter_id.clone(),
            eligibility,
            modulator: observed.1,
            learning_rate: FixedQ32::ONE,
            lower_bound,
            upper_bound,
            evidence_digest,
        }],
    };
    let generated = generate_parameter_candidates_v3(profile.clone()).expect("actual V3 generator");
    verify_generated_parameter_candidates_v3(profile.clone(), &generated)
        .expect("original recomputation of generated candidates");
    let updates = generated
        .candidates
        .iter()
        .filter(|candidate| candidate.kind == ParameterCandidateKindV2::Update)
        .collect::<Vec<_>>();
    assert_eq!(updates.len(), 1);
    assert_eq!(updates[0].parameter_deltas[0].delta.raw(), 512);

    publication::publish(
        fixture,
        "policy:update-rule",
        ArtifactKind::Policy,
        b"update-rule:native-exact-bias-q32-v1".to_vec(),
        /*registry_generation*/ 2,
    );
    publication::publish(
        fixture,
        "policy:mutation",
        ArtifactKind::Policy,
        publication::mutation_payload(&profile.mutation_policy),
        /*registry_generation*/ 3,
    );
    publication::publish(
        fixture,
        "policy:broadcast",
        ArtifactKind::Policy,
        publication::broadcast_payload(&binding, broadcast_digest),
        /*registry_generation*/ 4,
    );
    let artifacts = fixture
        .owner
        .as_ref()
        .expect("owner")
        .artifacts
        .registry()
        .clone();
    let now = fixture.signing.now;
    let dynamic = PlasticityDynamicOwnerEvidenceResolverV1::new_with_cell_history(
        native::id("owner:utility.ndu"),
        native::id("owner:neuron.runtime"),
        Arc::new(RwLock::new(ndu)),
        modulator_values,
        cell,
        query,
        artifacts.clone(),
        native::id("policy:broadcast"),
        vec![binding],
        now,
        now + 60_000,
    )
    .expect("actual typed Cell and independent NDU source resolver");
    let resolver = ConcretePlasticityOwnerEvidenceResolverV1::new(
        dataset.clone(),
        artifacts,
        now,
        now + 60_000,
        vec![
            PlasticityArtifactOwnerBindingV1 {
                kind: PlasticityOwnerEvidenceKindV1::UpdateRule,
                artifact_id: native::id("policy:update-rule"),
            },
            PlasticityArtifactOwnerBindingV1 {
                kind: PlasticityOwnerEvidenceKindV1::MutationPolicy,
                artifact_id: native::id("policy:mutation"),
            },
        ],
        Box::new(dynamic),
    )
    .expect("original concrete owner composition");
    UpdateSources {
        input: AgentdPlasticityAdmissionInputV1 {
            baseline_id: baseline.projection.artifact_id.clone(),
            objective_digest: action.objective_digest(),
            generator_profile: profile,
            generated,
            baseline_generation: action.generation(),
            candidate_generation: Generation::new(/*value*/ 2).expect("candidate generation"),
            dataset_digest: dataset.snapshot.dataset_digest,
            update_rule_digest: native::digest("update-rule:native-exact-bias-q32-v1"),
            modulator_digest,
            modulator_broadcast_digest: broadcast_digest,
            eligibility_digest: action.eligibility_digest(),
        },
        resolver,
        action,
    }
}
