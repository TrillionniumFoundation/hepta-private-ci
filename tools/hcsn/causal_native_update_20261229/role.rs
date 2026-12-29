//! Stand-alone, test-only Predictor binding. Fixture fields follow the pinned
//! hepta-neuron cell_test_support.rs and cell_role_journal_tests.rs.
use super::*;
use codex_hepta_infer_core::{
    NeuronFeatureObservationV1, NeuronFeatureReceiptV1, NeuronFeatureRequestV1,
    NeuronFeatureTerminalStatusV1, NeuronModelRuntimeTupleV1, build_neuron_feature_receipt_v1,
};
use codex_hepta_types::{
    CellCapabilityProfileV1, CellDefinitionV2, CellPersistenceClassV1, CellRoleMetricProfileV1,
    CellRoleV1,
};
use std::cell::Cell;
use std::fs::{File, OpenOptions};

pub type Role = CellRoleKernelV1<TemporalTraceConfigV2>;
pub type Def = CellDefinitionV1<Role>;
pub type Owner = CellOwnerJournalV1<FileAnchorWitnessStore, Role>;
pub const TAU: u64 = 7_000_003;
pub const DELTA: u64 = 1_000_000;
fn checked<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("fixture failed: {error:?}"),
    }
}

pub fn id(value: &str) -> StableId {
    checked(StableId::new(value))
}

pub fn d(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub fn scope(_: &str) -> CellScopeV1 {
    CellScopeV1 {
        agent_id: id("fixture"),
        cell_id: id("predictor"),
        run_id: id("trial"),
        principal_digest: d("fixture.no_principal"),
    }
}
fn describe<K: CellKernelV1>(
    base: &CellDefinitionV1<K>,
    role: CellRoleV1,
) -> (CellDefinitionV2, CellRoleMetricProfileV1) {
    let profile = CellRoleMetricProfileV1::standard_for_role(
        role,
        d("objective"),
        d("unchanged"),
        d("comparison"),
        d("window"),
    );
    let cap = CellCapabilityProfileV1 {
        role,
        observation_schema_digest: d("observations"),
        output_schema_digest: d("out"),
        state_schema_digest: base.state_schema_digest,
        input_port_digest: d("inputs"),
        output_port_digest: d("outputs"),
        termination_port_digest: d("terminal"),
        owner_module: id("proposal"),
        persistence_class: CellPersistenceClassV1::Checkpointed,
        update_mode: CellUpdateModeV1::OutcomeProposal,
        fallback_role: None,
        objective_digest: profile.objective_digest,
        resource_budget_digest: d("budget"),
        evaluation_profile_digest: checked(profile.content_digest()),
        authority: AuthorityPosture::DENY_ALL,
    };
    let typed = CellDefinitionV2 {
        cell_id: base.cell_id.clone(),
        generation: base.runtime.generation,
        scope_digest: scope("run1").digest(),
        lineage_digest: d("lineage"),
        role,
        owner_module: cap.owner_module.clone(),
        capability_profile: cap,
        parameter_bundle_digest: base.bundle_digest,
        state_schema_digest: base.state_schema_digest,
        port_abi_digest: d("abi"),
        objective_digest: profile.objective_digest,
        fallback_role: None,
        evidence_owner: id("observer"),
        authority: AuthorityPosture::DENY_ALL,
    };
    (typed, profile)
}

pub fn definition(pkg: &Package, dense: &Dense, mode: CellUpdateModeV1) -> Def {
    let native = TemporalTraceConfigV2 {
        model_digest: digest(&floats(&dense.head)),
        normalization_digest: d("fixture.normalizer"),
        generation: Generation::new(1).unwrap(),
        width: 4,
        time_constant_micros: TAU,
    };
    let runtime = NeuronRuntimeConfigV1 {
        config_id: id("config"),
        generation: native.generation,
        model_id: id("model"),
        model_manifest_digest: pkg.graph,
        encoder_digest: d("event32-previous-trace4"),
        head_digest: native.model_digest,
        weights_digest: pkg.full,
        tokenizer_digest: d("tokenizer"),
        preprocessor_digest: d("preprocessor"),
        quantization_digest: d("quantization"),
        runtime_digest: d("runtime"),
        device_digest: d("device"),
        normalization_digest: native.normalization_digest,
        native_config_digest: checked(native.digest()),
        input_feature_dimension: 36,
        state_width: 4,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: d("calibration"),
            ood_artifact_digest: d("ood"),
            generation: native.generation,
            valid_from_sequence: 1,
            expires_after_sequence: 32,
            zero_confidence_error_q24: 16 * Q,
            maximum_in_domain_error_q24: 8 * Q,
            minimum_confidence_ppm: 500_000,
            maximum_ood_ppm: 500_000,
            minimum_active_ppm: 100_000,
            maximum_active_ppm: 300_000,
            maximum_projection_count: 8,
            measured_ece_ppm: 1000,
            maximum_ece_ppm: 50_000,
            measured_false_acceptance_ppm: 1000,
            maximum_false_acceptance_ppm: 20_000,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 1000,
            p99_latency_micros: 2000,
            transient_allocation_bytes: 16384,
            checkpoint_bytes: 8192,
            write_amplification_ppm: 4_000_000,
        },
    };

    let bundle = Digest32::of_parts(&[
        b"HCSN.update.predictor.v1",
        pkg.graph.as_array(),
        pkg.full.as_array(),
        native.model_digest.as_array(),
        from_s(RELEASE).as_array(),
    ]);
    let base = CellDefinitionV1 {
        cell_id: id("predictor"),
        bundle_digest: bundle,
        state_schema_digest: d("v2.predictor.trace4"),
        native,
        runtime,
        candidates: vec![
            CellCandidateV1 {
                candidate_id: id("slow"),
                activation_index: 0,
                kind: CellCandidateKindV1::SlowPath,
            },
            CellCandidateV1 {
                candidate_id: id("abstain"),
                activation_index: 1,
                kind: CellCandidateKindV1::Abstain,
            },
        ],
        max_input_bytes: 512,
        max_queue_age_micros: 1000,
        max_resident_bytes: 16384,
    };
    let (mut spec, profile) = describe(&base, CellRoleV1::Predictor);
    spec.capability_profile.update_mode = mode;
    base.bind_role(CellFamilyV1::Prediction, &scope("run1"), spec, profile)
        .unwrap()
}
pub fn open(def: &Def, new: bool) -> Owner {
    let file = |p: &str| -> File {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(new)
            .open(p)
            .unwrap()
    };
    let w = FileAnchorWitnessStore::open(
        file("state/witness"),
        JournalScope {
            scope_digest: scope("run1").digest(),
            objective_digest: d("objective"),
        },
        Generation::new(1).unwrap(),
        64,
    )
    .unwrap();
    let spec = CellJournalPartitionV1 {
        scope: scope("run1"),
        definition: def.clone(),
        source_frontier: d("fixed.synthetic.frontier"),
        writer_epoch: 1,
    };
    CellOwnerJournalV1::open(file("state/journal"), w, vec![spec], 64).expect("journal binding")
}
pub fn observation(t: usize) -> Vec<u8> {
    EVENTS[t].iter().flat_map(|x| x.to_le_bytes()).collect()
}
pub fn task(def: &Def, t: usize) -> CellStepInputV1 {
    let when = (t as u64 + 1) * DELTA;
    CellStepInputV1 {
        operation_id: id(&format!("step-{t}")),
        scope: scope("run1"),
        source_frontier: d("fixed.synthetic.frontier"),
        objective_digest: d("objective"),
        ndu_snapshot_digest: d("fixture.no_ndu"),
        monotonic_micros: when,
        deadline_micros: when + 100,
        observation: observation(t),
        candidates: def
            .candidates
            .iter()
            .map(|c| CellCandidateMaskV1 {
                candidate_id: c.candidate_id.clone(),
                allowed: true,
            })
            .collect(),
    }
}
#[derive(Default)]
pub struct Encoder(pub Cell<usize>);
impl CellInputEncoderV1<TemporalTraceConfigV2> for Encoder {
    fn encode(
        &self,
        r: &CellEncodingRequestV1<'_, TemporalTraceConfigV2>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        self.0.set(self.0.get() + 1);
        assert_eq!(r.observation.len(), 256);
        let mut x = r
            .observation
            .chunks_exact(8)
            .map(|v| i64::from_le_bytes(v.try_into().unwrap()))
            .collect::<Vec<_>>();
        x.extend(
            r.checkpoint
                .map_or_else(|| vec![0; 4], |s| s.trace_q24().collect()),
        );
        Ok(CellEncodedInputV1 {
            encoder_digest: r.encoder_digest,
            feature_vector_q24: x,
            consumed_bytes: 256,
            truncated_bytes: 0,
        })
    }
}
pub struct Port<'a, 'b> {
    pub dense: &'a Dense<'b>,
    pub pairs: Vec<[i64; 2]>,
    pub key: Vec<f32>,
    pub graph: Digest32,
    pub t: usize,
    pub calls: usize,
}
impl NeuronInferenceControlPort for Port<'_, '_> {
    fn execute_feature(
        &mut self,
        r: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.calls += 1;
        assert_eq!(self.calls, 1);
        let event: [i64; 32] = r.feature_vector_q24[..32].try_into().unwrap();
        assert_eq!(event, EVENTS[self.t]);
        let (key, y) = self.dense.advance(&event, &mut self.pairs);
        self.key = key;
        let drive = y[8..12]
            .iter()
            .map(|v| (*v * Q as f32).round() as i64)
            .collect();
        let tuple = NeuronModelRuntimeTupleV1 {
            model_id: r.model_id.clone(),
            model_manifest_digest: self.graph,
            weights_digest: r.weights_digest,
            tokenizer_digest: d("tokenizer"),
            preprocessor_digest: d("preprocessor"),
            quantization_digest: d("quantization"),
            runtime_digest: d("runtime"),
            device_digest: d("device"),
        };
        // Cost fields are upstream synthetic test data. No measured service claim.
        let feature = NeuronFeatureObservationV1 {
            encoder_digest: r.encoder_digest,
            head_digest: r.head_digest,
            drive_q24: drive,
            prediction_q24: r.feature_vector_q24[32..].to_vec(),
            queue_age_micros: 3,
            latency_micros: 20,
            observed_memory_bytes: 4096,
            transient_allocation_bytes: 4096,
            status: NeuronFeatureTerminalStatusV1::Succeeded,
        };
        build_neuron_feature_receipt_v1(r, tuple, feature).map_err(|_| NeuronModelError::Rejected)
    }
}
