//! Library qualification fixtures: real arithmetic/transport/WALs, fixture issuer.
use std::collections::BTreeMap;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::{self};
use std::path::Path;
use std::sync::Arc;
use std::sync::OnceLock;

use codex_hepta_infer_core::durable_control::Assignment;
use codex_hepta_infer_core::durable_control::InferenceRequest;
use codex_hepta_infer_core::durable_control::Reservation;
use codex_hepta_infer_core::neuron_feature_request_digest_v1;
use codex_hepta_neuron::*;
use codex_hepta_types::ContractRegistryV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::NumericProfileDefinitionV1;
use codex_hepta_types::NumericProfileV1;
use codex_hepta_types::NumericSignalV1;
use codex_hepta_types::RegistryDefinitionV1;
use codex_hepta_types::RegistryKindV1;
use codex_hepta_types::StableId;

use super::*;
use crate::HcsnNumeric32RuntimeV1;
use crate::final_use_authorizer::UnixFinalUseAuthorizer;
use crate::final_use_authorizer::feature_issuer_test_support as issuer;
use crate::neuron_microbatch::NeuronFeaturePlanV2;
use crate::sequence_reader_runtime_v1::unix_ms;

pub(super) const Q: i64 = 1 << 24;
pub(super) type Run = CellPopulationRunV1<FileAnchorWitnessStore, HcsnProjectedNumeric32KernelV1>;
pub(super) type Definition = CellDefinitionV1<HcsnProjectedNumeric32KernelV1>;

pub(super) fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture id")
}
pub(super) fn d(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn runtime_profile() -> HcsnNumeric32RuntimeV1 {
    static PROFILE: OnceLock<HcsnNumeric32RuntimeV1> = OnceLock::new();
    PROFILE
        .get_or_init(|| {
            let output = std::process::Command::new("sha256sum")
                .arg(format!("/proc/{}/exe", std::process::id()))
                .output()
                .expect("actual image hash");
            assert!(output.status.success());
            let digest = String::from_utf8(output.stdout)
                .expect("hash text")
                .split_whitespace()
                .next()
                .expect("hash")
                .parse::<Digest32>()
                .expect("digest");
            HcsnNumeric32RuntimeV1::bootstrap(digest).expect("independent image pin")
        })
        .clone()
}

fn profiles() -> issuer::Result<(HcsnNumeric32ProfileV1, HcsnNumeric32ProfileV1)> {
    let mut profiles = Vec::new();
    for name in ["source", "recurrent-input"] {
        let norm = RegistryDefinitionV1::new(
            RegistryKindV1::Normalization,
            id(&format!("normalization:affine-{name}")),
            /*version*/ 1,
            "explicit dimensionless box1 numeric32",
        )?;
        let normalization = norm.digest();
        // Each immutable registry has one definition for the fixed schema key.
        // Different normalizers are separately bound, never duplicate entries.
        let registry = Arc::new(ContractRegistryV1::new_with_numeric_profiles(
            vec![
                HcsnNumeric32ProfileV1::schema_definition(normalization)?,
                norm,
            ],
            vec![
                NumericProfileDefinitionV1::canonical(NumericProfileV1::SignedQ24NearestTiesEven)?,
                NumericProfileDefinitionV1::canonical(NumericProfileV1::SignedQ32NearestTiesEven)?,
            ],
        )?);
        profiles.push(HcsnNumeric32ProfileV1::bind(registry, normalization)?);
    }
    let output = profiles.pop().expect("two fixed profiles");
    let input = profiles.pop().expect("two fixed profiles");
    Ok((input, output))
}

fn original_definition(
    output: &HcsnNumeric32ProfileV1,
) -> issuer::Result<CellDefinitionV1<HcsnLeasedConfigV1>> {
    let dense = |scale: f32| {
        let mut values = vec![0.0; 16];
        for index in 0..4 {
            values[index * 4 + index] = scale;
        }
        HcsnLeasedDenseV1::new(/*columns*/ 4, values, vec![0.0; 4])
    };
    let mut input = vec![0.0; 128];
    for index in 0..4 {
        input[index * 32 + index] = 0.25;
    }
    let mut readout = vec![0.0; 28 * 11];
    for row in 0..28 {
        readout[row * 11 + row % 4] = 0.5;
        readout[row * 11 + 4 + row % 4] = 0.25;
    }
    let model = HcsnLeasedModelV1::new(
        HcsnLeasedDenseV1::new(/*columns*/ 32, input, vec![0.0; 4])?,
        vec![HcsnLeasedBlockV1 {
            drive: dense(/*scale*/ 0.25)?,
            time: dense(/*scale*/ 0.125)?,
            gate: dense(/*scale*/ 0.25)?,
            out: dense(/*scale*/ 0.25)?,
        }],
        HcsnLeasedDynamicsV1 {
            dt_min: 0.01,
            dt_max: 1.0,
            rms_epsilon: 1e-8,
            initial_boundary: 0.5,
            initial_ready: 0.5,
            residual_scale: 1.0,
        },
        readout,
        std::array::from_fn(|index| (index + 1) as f64),
        [1.0 / 15.0; 15],
        HcsnLeasedReceiptModeV1::Disabled,
    )?;
    let generation = Generation::new(/*value*/ 1)?;
    let normalization_digest = output.target_schema().normalization_digest;
    let native = HcsnLeasedConfigV1::new(model, normalization_digest, generation)?;
    let runtime = NeuronRuntimeConfigV1 {
        config_id: id("hcsn-config"),
        generation,
        model_id: id("local-hcsn"),
        model_manifest_digest: d("fixture recurrent manifest"),
        encoder_digest: hcsn_leased_numeric32_encoder_digest_v1(),
        head_digest: native.model().readout_digest(),
        weights_digest: native.model().digest(),
        tokenizer_digest: d("original numeric tokenizer"),
        preprocessor_digest: d("original numeric preprocessor"),
        quantization_digest: d("original q24"),
        runtime_digest: d("original local recurrent runtime"),
        device_digest: d("original scalar target"),
        normalization_digest,
        native_config_digest: native.digest(),
        input_feature_dimension: 32,
        state_width: 32,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: d("fixture permissive calibration"),
            ood_artifact_digest: d("fixture ood"),
            generation,
            valid_from_sequence: 1,
            expires_after_sequence: 64,
            zero_confidence_error_q24: 16 * Q,
            maximum_in_domain_error_q24: 8 * Q,
            minimum_confidence_ppm: 0,
            maximum_ood_ppm: 1_000_000,
            minimum_active_ppm: 0,
            maximum_active_ppm: 1_000_000,
            maximum_projection_count: 8,
            measured_ece_ppm: 0,
            maximum_ece_ppm: 1_000_000,
            measured_false_acceptance_ppm: 0,
            maximum_false_acceptance_ppm: 1_000_000,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 100_000,
            p99_latency_micros: 1_000_000,
            transient_allocation_bytes: 1 << 20,
            checkpoint_bytes: 65_536,
            write_amplification_ppm: 4_000_000,
        },
    };
    Ok(CellDefinitionV1 {
        cell_id: id("cell"),
        bundle_digest: d("fixture original bundle"),
        state_schema_digest: d("hcsn leased checkpoint"),
        runtime,
        native,
        candidates: vec![
            CellCandidateV1 {
                candidate_id: id("act"),
                activation_index: 0,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: id("slow"),
                activation_index: 1,
                kind: CellCandidateKindV1::SlowPath,
            },
            CellCandidateV1 {
                candidate_id: id("abstain"),
                activation_index: 4,
                kind: CellCandidateKindV1::Abstain,
            },
        ],
        max_input_bytes: HCSN_NUMERIC32_EVENT_BYTES_V1,
        max_queue_age_micros: 1_000_000,
        max_resident_bytes: 1 << 30,
    })
}

pub(super) struct Fixture {
    pub(super) root: tempfile::TempDir,
    pub(super) provider: HcsnNumeric32ProviderV1,
    pub(super) source: HcsnNumeric32SourceV1,
    pub(super) definition: Definition,
    pub(super) context: SequenceReaderPlanContextV1,
}

impl Fixture {
    pub(super) fn new(values: [i64; 32]) -> issuer::Result<Self> {
        let runtime = runtime_profile();
        let (input_profile, output_profile) = profiles()?;
        let mut weights = vec![0; 1024];
        let mut bias = vec![0; 32];
        for row in 0_usize..32 {
            let sign = if row.is_multiple_of(2) { 1 } else { -1 };
            weights[row * 32 + row] = Q / 2;
            weights[row * 32 + (row + 1) % 32] = sign * (Q / 4);
            bias[row] = sign * (Q / 8);
        }
        let projection =
            HcsnQ24Affine32V1::new(input_profile.clone(), output_profile.clone(), weights, bias)?;
        let provider = HcsnNumeric32ProviderV1::bind(
            id("actual-affine32"),
            Generation::new(/*value*/ 1)?,
            projection.clone(),
            runtime,
        )?;
        let definition = HcsnProjectedNumeric32KernelV1::bind_definition(
            original_definition(&output_profile)?,
            projection,
            provider.runtime().clone(),
        )?;
        let scope = CellScopeV1 {
            agent_id: id("agent"),
            cell_id: id("cell"),
            run_id: id("run"),
            principal_digest: d("fixture admitted subject"),
        };
        let raw = CellStepInputV1 {
            operation_id: id("numeric-operation"),
            scope: scope.clone(),
            source_frontier: d("source-frontier"),
            objective_digest: d("objective"),
            ndu_snapshot_digest: d("ndu"),
            monotonic_micros: 10,
            deadline_micros: 1_000_000,
            observation: Vec::new(),
            candidates: definition
                .candidates
                .iter()
                .map(|c| CellCandidateMaskV1 {
                    candidate_id: c.candidate_id.clone(),
                    allowed: true,
                })
                .collect(),
        };
        let event = input_profile.bind_input(
            raw,
            &NumericSignalV1 {
                schema: input_profile.target_schema().clone(),
                values: values.to_vec(),
            },
            d("source-fact"),
        )?;
        let deadline = unix_ms()? + 60_000;
        let source = HcsnNumeric32SourceV1::bind(
            event,
            id("subject"),
            /*authority_epoch*/ 1,
            deadline,
        )?;
        Ok(Self {
            root: tempfile::tempdir()?,
            provider,
            source,
            definition,
            context: SequenceReaderPlanContextV1 {
                request_id: id("unbound-request"),
                worker_id: id("worker"),
                reservation_id: id("reservation"),
                deadline_unix_ms: deadline,
                scope_digest: scope.digest(),
                ndu_snapshot_digest: d("ndu"),
            },
        })
    }

    pub(super) fn file(&self, name: &str) -> issuer::Result<File> {
        Ok(OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(self.root.path().join(name))?)
    }
    pub(super) fn attempt(&self) -> issuer::Result<File> {
        let file = self.file("acquire")?;
        file.sync_all()?;
        File::open(self.root.path())?.sync_all()?;
        Ok(file)
    }
    pub(super) fn run(&self) -> issuer::Result<Run> {
        let witness = FileAnchorWitnessStore::open(
            self.file("cell-witness")?,
            JournalScope {
                scope_digest: d("fixture complete population"),
                objective_digest: d("fixture population owner"),
            },
            Generation::new(/*value*/ 1)?,
            /*max_records*/ 128,
        )?;
        Ok(CellPopulationRunV1::open_with_kernel(
            self.file("cell-journal")?,
            witness,
            vec![CellJournalPartitionV1 {
                scope: self.source.event().input().scope.clone(),
                definition: self.definition.clone(),
                source_frontier: d("source-frontier"),
                writer_epoch: 1,
            }],
            /*max_records*/ 128,
        )?)
    }
    pub(super) fn ready(
        &mut self,
        run: &Run,
    ) -> issuer::Result<CellPreparedDispatchV1<HcsnProjectedNumeric32KernelV1>> {
        let CellDeferredPreparationV1::Ready(prepared) = run.prepare_deferred_step(
            self.provider.projection().input_profile(),
            self.source.event().input().clone(),
            /*now_micros*/ 50,
        )?
        else {
            return Err("expected fresh preparation".into());
        };
        self.context.request_id = prepared.feature_request().request_id;
        Ok(*prepared)
    }
    pub(super) fn metrics(&self) -> issuer::Result<NeuronMetricsGroupCommitWriterV1> {
        Ok(NeuronMetricsGroupCommitWriterV1::open(
            self.file("metrics")?,
            self.context.scope_digest,
            Generation::new(/*value*/ 1)?,
        )?)
    }
    pub(super) fn caller(
        &self,
        authorizer: UnixFinalUseAuthorizer,
    ) -> issuer::Result<SequenceReaderHostV2> {
        Ok(authorizer.into_sequence_reader_host(
            self.context.worker_id.clone(),
            Generation::new(/*value*/ 1)?,
            self.context.scope_digest,
            self.metrics()?,
        )?)
    }
    pub(super) fn control(&self) -> issuer::Result<DurableInferenceControl> {
        Ok(DurableInferenceControl::open(
            self.root.path().join("control"),
            /*capacity*/ 8,
        )?)
    }
    pub(super) fn assign(
        &self,
        control: &mut DurableInferenceControl,
        plan: &NeuronFeaturePlanV2,
    ) -> issuer::Result<()> {
        let now = unix_ms()?;
        let submitted = control.submit(
            now,
            InferenceRequest {
                request_id: self.context.request_id.to_string(),
                principal_id: self.source.subject_id().to_string(),
                model_digest: plan.runtime().model_manifest_digest.to_string(),
                payload_digest: neuron_feature_request_digest_v1(plan.request())?.to_string(),
                maximum_tokens: 1,
                deadline_ms: self.context.deadline_unix_ms,
                semantic_digest: plan.digest().to_string(),
            },
        )?;
        let reserved = control.reserve(
            now,
            self.context.request_id.as_str(),
            submitted.revision,
            Reservation {
                reservation_id: self.context.reservation_id.to_string(),
                quota_units: 1,
                maximum_tokens: 1,
                authority_epoch: 1,
                valid_until_ms: self.context.deadline_unix_ms,
            },
        )?;
        control.assign(
            self.context.request_id.as_str(),
            reserved.revision,
            Assignment {
                worker_id: self.context.worker_id.to_string(),
                worker_generation: 1,
                assignment_digest: d("fixture assignment").to_string(),
            },
        )?;
        Ok(())
    }
    pub(super) fn files(&self) -> issuer::Result<BTreeMap<String, Vec<u8>>> {
        fn visit(
            root: &Path,
            path: &Path,
            files: &mut BTreeMap<String, Vec<u8>>,
        ) -> issuer::Result<()> {
            for entry in fs::read_dir(path)? {
                let entry = entry?;
                let kind = entry.file_type()?;
                if kind.is_dir() {
                    visit(root, &entry.path(), files)?;
                } else if kind.is_file() {
                    files.insert(
                        entry
                            .path()
                            .strip_prefix(root)?
                            .to_string_lossy()
                            .into_owned(),
                        fs::read(entry.path())?,
                    );
                }
            }
            Ok(())
        }
        let mut files = BTreeMap::new();
        visit(self.root.path(), self.root.path(), &mut files)?;
        Ok(files)
    }
}
