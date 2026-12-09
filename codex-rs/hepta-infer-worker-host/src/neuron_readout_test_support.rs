use std::cell::Cell;
use std::collections::BTreeSet;
use std::fs::OpenOptions;
use std::rc::Rc;
use std::sync::Arc;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_neuron::CellCandidateKindV1;
use codex_hepta_neuron::CellCandidateV1;
use codex_hepta_neuron::CellReadoutArtifactV1;
use codex_hepta_neuron::CellReadoutHostObservationV1;
use codex_hepta_neuron::NeuronCalibrationProfileV1;
use codex_hepta_neuron::NeuronMetricsGroupCommitWriterV1;
use codex_hepta_neuron::NeuronResourceEnvelopeV1;
use codex_hepta_neuron::SparseConfig;
use codex_hepta_neuron::cell_readout_reconstruction_manifest_v1;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use super::super::*;
use crate::neuron_microbatch::NeuronSnapshotIdentityV1;

pub(super) const Q: i64 = 1 << 24;
pub(super) type Calls = Rc<Cell<(usize, usize)>>;

pub(super) fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture ID")
}

pub(super) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub(super) enum Observation {
    Success,
    Unavailable,
    WrongRuntime,
}

// Runtime identity, RSS and calibration here are explicit controlled fixture
// facts, not measured OS resources or a qualified production registration.
pub(super) struct Observer {
    calls: Calls,
    facts: CellReadoutHostObservationV1,
    outcome: Observation,
}

impl CellReadoutHostObserverV1 for Observer {
    fn begin(&mut self, _: &NeuronModelRequestV1) -> Result<(), NeuronModelError> {
        let (begin, finish) = self.calls.get();
        self.calls.set((begin + 1, finish));
        Ok(())
    }

    fn finish(
        &mut self,
        _: &NeuronModelRequestV1,
    ) -> Result<CellReadoutHostObservationV1, NeuronModelError> {
        let (begin, finish) = self.calls.get();
        self.calls.set((begin, finish + 1));
        match self.outcome {
            Observation::Success => Ok(self.facts.clone()),
            Observation::Unavailable => Err(NeuronModelError::Unavailable),
            Observation::WrongRuntime => {
                let mut facts = self.facts.clone();
                facts.runtime_tuple.runtime_digest = digest("wrong-runtime");
                Ok(facts)
            }
        }
    }
}

pub(super) struct Fixture {
    _root: tempfile::TempDir,
    metrics_path: std::path::PathBuf,
    pub(super) definition: CellDefinitionV1,
    pub(super) payload: Vec<u8>,
    pub(super) authority: FinalUseAuthority,
    pub(super) signing: SigningKey,
    pub(super) now: u64,
    pub(super) plan: NeuronMicrobatchPlanV1,
}

impl Fixture {
    pub(super) fn new() -> Self {
        let artifact = CellReadoutArtifactV1::new(
            digest("fixture-feature-schema").into_array(),
            (0..5).map(|n| format!("weight-{n}")).collect(),
            vec![Q / 2, -Q / 2, Q, 0, Q / 4],
        )
        .expect("artifact");
        let head = artifact.digest().expect("artifact digest");
        let generation = Generation::new(artifact.generation).expect("generation");
        let native = SparseConfig {
            model_digest: head,
            normalization_digest: digest("normalizer"),
            generation,
            width: 5,
            top_k: 1,
            temporal_decay_q24: Q / 2,
            inhibition_gain_q24: Q,
            inhibition: Vec::new(),
            activity_decay_q24: 0,
            target_activity_q24: Q / 8,
            threshold_rate_q24: Q / 8,
            threshold_min_q24: -Q,
            threshold_max_q24: Q,
            eligibility_decay_q24: Q / 2,
        };
        let runtime = NeuronRuntimeConfigV1 {
            config_id: id("reconstruction-config"),
            generation,
            model_id: id("reconstruction-model"),
            model_manifest_digest: cell_readout_reconstruction_manifest_v1(&artifact)
                .expect("semantic reconstruction manifest"),
            encoder_digest: Digest32::from_array(artifact.feature_schema),
            head_digest: head,
            weights_digest: head,
            tokenizer_digest: digest("tokenizer"),
            preprocessor_digest: digest("preprocessor"),
            quantization_digest: digest("quantization"),
            runtime_digest: digest("runtime"),
            device_digest: digest("device"),
            normalization_digest: native.normalization_digest,
            native_config_digest: native.digest().expect("native profile"),
            input_feature_dimension: 5,
            state_width: 5,
            modulator_dimension: 1,
            calibration: NeuronCalibrationProfileV1 {
                calibration_artifact_digest: digest("fixture-calibration"),
                ood_artifact_digest: digest("fixture-ood"),
                generation,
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
                p95_latency_micros: 1_000_000,
                p99_latency_micros: 2_000_000,
                transient_allocation_bytes: 16384,
                checkpoint_bytes: 8192,
                write_amplification_ppm: 4_000_000,
            },
        };
        let definition = CellDefinitionV1 {
            cell_id: id("reconstruction-cell"),
            bundle_digest: digest("fixture-bundle"),
            state_schema_digest: digest("state-schema"),
            runtime,
            native,
            candidates: vec![
                CellCandidateV1 {
                    candidate_id: id("action"),
                    activation_index: 0,
                    kind: CellCandidateKindV1::Action,
                },
                CellCandidateV1 {
                    candidate_id: id("abstain"),
                    activation_index: 4,
                    kind: CellCandidateKindV1::Abstain,
                },
            ],
            max_input_bytes: 256,
            max_queue_age_micros: 1000,
            max_resident_bytes: 16384,
        };
        let root = tempfile::tempdir().expect("isolated original owners");
        let signing = SigningKey::from_bytes(&[73; 32]);
        let authority = FinalUseAuthority::open_state_dir(
            &root.path().join("authority"),
            "fixture-reconstruction-issuer".to_owned(),
            signing.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 1,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
        )
        .expect("actual verifier and durable claim owner");
        let now = u64::try_from(
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .expect("host clock")
                .as_millis(),
        )
        .expect("bounded clock");
        let snapshot = NeuronFrozenFeatureV1::freeze(
            NeuronSnapshotIdentityV1 {
                subject_id: id("fixture-subject"),
                scope_digest: digest("fixture-scope"),
                ndu_snapshot_digest: digest("fixture-ndu"),
                generation,
                authority_epoch: 1,
                encoder_digest: definition.runtime.encoder_digest,
                tokenizer_digest: definition.runtime.tokenizer_digest,
                normalizer_digest: definition.runtime.normalization_digest,
                source_digest: digest("complete-fixture-input-identity"),
            },
            vec![Q, -Q, Q / 2, 2 * Q, -Q],
        )
        .expect("frozen snapshot");
        let plan = NeuronMicrobatchPlanV1::freeze(
            id("reconstruction-worker"),
            Arc::new(snapshot),
            now + 60_000,
            vec![NeuronBatchHeadV1 {
                request_id: id("reconstruction-request"),
                reservation_id: id("reconstruction-reservation"),
                head_digest: head,
                expected_width: 5,
            }],
        )
        .expect("exact plan");
        Self {
            metrics_path: root.path().join("original-metrics.wal"),
            _root: root,
            definition,
            payload: artifact.to_bytes().expect("cold payload"),
            authority,
            signing,
            now,
            plan,
        }
    }

    pub(super) fn worker(&self) -> NeuronMicrobatchWorkerV1 {
        let file = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(&self.metrics_path)
            .expect("original metrics file");
        NeuronMicrobatchWorkerV1::new_authorized(
            self.plan.worker_id.clone(),
            self.definition.runtime.generation,
            self.plan.snapshot.identity.scope_digest,
            NeuronMetricsGroupCommitWriterV1::open(
                file,
                self.plan.snapshot.identity.scope_digest,
                self.definition.runtime.generation,
            )
            .expect("open original metrics"),
            self.authority.clone(),
        )
        .expect("authorized original worker")
    }

    pub(super) fn observer(&self, outcome: Observation) -> (Observer, Calls) {
        let calls = Rc::new(Cell::new((0, 0)));
        let runtime = &self.definition.runtime;
        let facts = CellReadoutHostObservationV1 {
            runtime_tuple: NeuronModelRuntimeTupleV1 {
                model_id: runtime.model_id.clone(),
                model_manifest_digest: runtime.model_manifest_digest,
                weights_digest: runtime.weights_digest,
                tokenizer_digest: runtime.tokenizer_digest,
                preprocessor_digest: runtime.preprocessor_digest,
                quantization_digest: runtime.quantization_digest,
                runtime_digest: runtime.runtime_digest,
                device_digest: runtime.device_digest,
            },
            resident_bytes: 128,
            transient_allocation_bytes: 256,
            queue_age_micros: 3,
        };
        (
            Observer {
                calls: Rc::clone(&calls),
                facts,
                outcome,
            },
            calls,
        )
    }

    pub(super) fn model(
        &self,
        outcome: Observation,
    ) -> (CellReconstructionWorkerV1<Observer>, Calls) {
        let (observer, calls) = self.observer(outcome);
        let model = CellReconstructionWorkerV1::from_bytes(
            &self.definition,
            &self.payload,
            self.definition.runtime.head_digest,
            observer,
        )
        .expect("exact cold reconstruction");
        (model, calls)
    }

    pub(super) fn signed(&self, plan: &NeuronMicrobatchPlanV1) -> SignedFinalUseGrant {
        self.signed_for(plan, "fixture-reconstruction-grant", [82; 32], self.now)
    }

    pub(super) fn signed_for(
        &self,
        plan: &NeuronMicrobatchPlanV1,
        grant_id: &str,
        nonce: [u8; 32],
        issued_now: u64,
    ) -> SignedFinalUseGrant {
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "fixture-reconstruction-issuer".to_owned(),
            authority_epoch: 1,
            grant_id: grant_id.to_owned(),
            nonce,
            binding: plan.final_use_binding(),
            not_before_unix_ms: issued_now.saturating_sub(1000),
            expires_at_unix_ms: issued_now + 30_000,
        };
        SignedFinalUseGrant {
            signature: self
                .signing
                .sign(&grant.signing_bytes().expect("signing bytes"))
                .to_bytes()
                .to_vec(),
            grant,
        }
    }

    pub(super) fn request(&self) -> NeuronFeatureRequestV1 {
        let runtime = &self.definition.runtime;
        NeuronFeatureRequestV1 {
            request_id: self.plan.heads[0].request_id.clone(),
            generation: runtime.generation,
            model_id: runtime.model_id.clone(),
            encoder_digest: runtime.encoder_digest,
            head_digest: runtime.head_digest,
            weights_digest: runtime.weights_digest,
            input_digest: self.plan.snapshot.identity.source_digest,
            feature_vector_q24: self.plan.snapshot.features_q24().to_vec(),
            expected_output_width: runtime.state_width,
        }
    }
}
