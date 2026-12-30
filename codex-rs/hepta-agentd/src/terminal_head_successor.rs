//! Pure single-head bundle composition over exact, already loaded material.
//!
//! LoadedPinnedCandidate proves a pinned file's content, not publication trust
//! or continued currentness. The host loads/revalidates these materials under
//! the existing artifact owner. This helper performs no I/O, calibration,
//! evaluation, selection, runtime installation or state cutover.

use codex_hepta_learning_artifacts::ArtifactClosureError;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::CellBundleDecodeErrorV1;
use codex_hepta_learning_artifacts::CellBundleError;
use codex_hepta_learning_artifacts::CellCompatibilityBundleV1;
use codex_hepta_learning_artifacts::CellTrainingLineageV1;
use codex_hepta_learning_artifacts::FrozenLearningScopeV2;
use codex_hepta_learning_artifacts::LearningIterationError;
use codex_hepta_learning_artifacts::LearningIterationObservationV1;
use codex_hepta_learning_artifacts::LearningIterationOwnersV1;
use codex_hepta_learning_artifacts::LearningIterationRequestV1;
use codex_hepta_learning_artifacts::LoadedPinnedCandidate;
use codex_hepta_learning_artifacts::PinnedCandidateSpec;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::decode_cell_compatibility_bundle_canonical_v1;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::PreparedTerminalHeadUpdateV1;
use crate::terminal_head_publication::cell_head_payload_schema_digest_v1;

const MAX_PROFILE_BYTES: usize = 1024 * 1024;

#[path = "terminal_head_source_profiles.rs"]
mod profiles;
pub use profiles::TerminalHeadSourceProfilesV1;
pub use profiles::terminal_head_source_profiles_v1;

/// This profile is implemented only for the original Sparse kernel. Other
/// kernels need an explicit state-semantics encoding before using this helper.
pub struct TerminalHeadSuccessorContextV1<'a> {
    pub source_bundle: &'a LoadedPinnedCandidate,
    pub original_definition: &'a CellDefinitionV1,
    pub original_head: &'a CellHeadV1,
    pub iteration: &'a LearningIterationRequestV1,
    pub owners: &'a LearningIterationOwnersV1,
    pub frozen_scope: &'a FrozenLearningScopeV2,
}

/// All materials come from one exact pinned registry snapshot. The host
/// separately authenticates its trust/currentness at actual use.
pub struct TerminalHeadSuccessorMaterialsV1<'a> {
    pub head: &'a LoadedPinnedCandidate,
    pub composition: &'a LoadedPinnedCandidate,
    pub evaluation_profile: &'a LoadedPinnedCandidate,
    pub calibration: &'a LoadedPinnedCandidate,
    pub numeric_profile: &'a LoadedPinnedCandidate,
    pub output_schema: &'a LoadedPinnedCandidate,
    pub state_semantics: &'a LoadedPinnedCandidate,
    pub calibration_manifest: &'a ValidatedArtifactManifestV2,
    /// Registered format pin; opaque payload binding is not a metric check.
    pub calibration_schema_digest: Digest32,
    pub successor_artifact_id: StableId,
    /// Native Agentd Unix milliseconds; the iteration envelope uses seconds.
    pub now_unix_millis: u64,
}

#[derive(Clone, Debug)]
pub struct ComposedTerminalHeadBundleV1 {
    bundle: CellCompatibilityBundleV1,
    payload: Vec<u8>,
    digest: Digest32,
    material_pins: [PinnedCandidateSpec; 8],
}

impl ComposedTerminalHeadBundleV1 {
    pub fn bundle(&self) -> &CellCompatibilityBundleV1 {
        &self.bundle
    }
    pub fn payload(&self) -> &[u8] {
        &self.payload
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn material_pins(&self) -> &[PinnedCandidateSpec; 8] {
        &self.material_pins
    }
}

#[derive(Debug, thiserror::Error)]
pub enum TerminalHeadSuccessorErrorV1 {
    #[error("terminal successor binding: {0}")]
    Binding(&'static str),
    #[error("source bundle decode: {0}")]
    Decode(#[from] CellBundleDecodeErrorV1),
    #[error("compatibility bundle: {0}")]
    Bundle(#[from] CellBundleError),
    #[error("original Cell definition: {0}")]
    Cell(#[from] CellExecutionError),
    #[error("frozen iteration: {0}")]
    Iteration(#[from] LearningIterationError),
    #[error("calibration manifest: {0}")]
    Manifest(#[from] ArtifactClosureError),
}

/// Explicit one-head layout without adapters. Values and generation live in
/// the separate head payload. This names action/value/uncertainty, never
/// drive/prediction.
pub fn terminal_single_head_composition_bytes_v1(
    head: &CellHeadV1,
    action_ids: &[StableId],
    numeric_profile: Digest32,
    output_schema: Digest32,
) -> Result<Vec<u8>, TerminalHeadSuccessorErrorV1> {
    if action_ids.len() != head.action_width()
        || action_ids.windows(2).any(|pair| pair[0] >= pair[1])
        || numeric_profile.is_zero()
        || output_schema.is_zero()
    {
        return Err(TerminalHeadSuccessorErrorV1::Binding("single-head layout"));
    }
    let mut bytes = b"hepta.agentd.single-cell-head-composition.v1\0".to_vec();
    bytes.extend_from_slice(b"q24-features;one-canonical-head;no-adapters;ordered-actions,value,nonnegative-uncertainty;no-drive-prediction-adapter\0");
    for digest in [
        cell_head_payload_schema_digest_v1(),
        head.encoder_digest(),
        numeric_profile,
        output_schema,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for id in std::iter::once(head.cell_id()).chain(action_ids) {
        bytes.extend_from_slice(&(id.as_str().len() as u32).to_be_bytes());
        bytes.extend_from_slice(id.as_str().as_bytes());
    }
    bytes.extend_from_slice(&(head.input_width() as u64).to_be_bytes());
    bytes.extend_from_slice(&(head.action_width() as u64).to_be_bytes());
    Ok(bytes)
}

/// Compose a candidate over the exact original definition and loaded source.
///
/// Calibration bytes are opaque and schema-pinned: this checks their declared
/// lineage, not their measurements, independence of underlying examples, or a
/// passing result. The caller must obtain those facts from the original owners.
/// Neither the original runtime definition nor any owner state is changed.
/// The manifest runtime pin identifies the source execution engine, not a new
/// complete runtime tuple. New native/calibration runtime admission is separate.
pub fn compose_terminal_head_successor_v1(
    prepared: &PreparedTerminalHeadUpdateV1,
    context: TerminalHeadSuccessorContextV1<'_>,
    materials: TerminalHeadSuccessorMaterialsV1<'_>,
) -> Result<ComposedTerminalHeadBundleV1, TerminalHeadSuccessorErrorV1> {
    use TerminalHeadSuccessorErrorV1 as E;
    let binding = prepared.binding();
    let candidate = prepared.candidate();
    let definition = context.original_definition;
    let old_head = context.original_head;
    let new_head = prepared.head();
    let source = decode_cell_compatibility_bundle_canonical_v1(
        context.source_bundle.bytes(),
        binding.base_bundle_digest,
    )?;
    let source_manifest = &context.source_bundle.spec().manifest;
    if definition.semantic_digest()? != prepared.original_definition_digest()
        || definition.bundle_digest != binding.base_bundle_digest
        || definition.runtime.head_digest != old_head.head_digest()
        || definition.runtime.encoder_digest != old_head.encoder_digest()
        || definition.cell_id != *old_head.cell_id()
        || source.generation != definition.runtime.generation
        || source.generation != old_head.generation()
        || source.generation.next().ok() != Some(new_head.generation())
        || source_manifest.artifact_id != source.artifact_id
        || source_manifest.generation != source.generation
        || source_manifest.content_digest != definition.bundle_digest
        || source_manifest.kind != ArtifactKind::Model
        || source_manifest.objective_digest != prepared.dataset().snapshot.objective_digest
    {
        return Err(E::Binding("exact source bundle and original definition"));
    }
    let components = &source.components;
    if components.heads != old_head.head_digest()
        || components.organ_adapter.is_some()
        || components.cell_adapter.is_some()
        || components.encoder != old_head.encoder_digest()
        || components.tokenizer != definition.runtime.tokenizer_digest
        || components.normalizer != definition.runtime.normalization_digest
        || components.calibration != definition.runtime.calibration.calibration_artifact_digest
        || components.state_schema != definition.state_schema_digest
        || old_head.cell_id() != new_head.cell_id()
        || old_head.encoder_digest() != new_head.encoder_digest()
        || old_head.input_width() != new_head.input_width()
        || old_head.action_width() != new_head.action_width()
        || old_head.abstain_threshold_q24() != new_head.abstain_threshold_q24()
    {
        return Err(E::Binding("single-head source components"));
    }
    context
        .frozen_scope
        .validate_request(context.iteration, context.owners)?;
    let iteration = context.iteration;
    if iteration.selected_bundle != source
        || iteration.selected_artifact_digest != binding.selected_artifact_digest
        || iteration.agent_id != binding.scope.agent_id
        || iteration.cell_id != binding.scope.cell_id
        || iteration.source_run_id != binding.scope.run_id
        || iteration.envelope.objective_digest != prepared.dataset().snapshot.objective_digest
        || materials.now_unix_millis == 0
        || materials.now_unix_millis / 1000 >= iteration.envelope.expiry_unix_seconds
    {
        return Err(E::Binding("frozen iteration source"));
    }
    // The public iteration principal ID and the Cell principal digest use
    // different owner contracts; the host authenticates their correspondence.
    let pins = [
        context.source_bundle.spec(),
        materials.head.spec(),
        materials.composition.spec(),
        materials.evaluation_profile.spec(),
        materials.calibration.spec(),
        materials.numeric_profile.spec(),
        materials.output_schema.spec(),
        materials.state_semantics.spec(),
    ];
    if pins.iter().any(|pin| {
        pin.registry_receipt != pins[0].registry_receipt
            || pin.manifest.artifact_id == materials.successor_artifact_id
    }) {
        return Err(E::Binding(
            "one registry snapshot and a new artifact identity",
        ));
    }
    let head_manifest = &materials.head.spec().manifest;
    if materials.head.bytes() != prepared.payload()
        || head_manifest.content_digest != candidate.candidate_artifact_digest
        || head_manifest.artifact_id != *prepared.artifact_id()
        || head_manifest.producer_id != *prepared.producer_id()
        || head_manifest.generation != candidate.candidate_generation
        || head_manifest.kind != ArtifactKind::Parameters
        || head_manifest.objective_digest != prepared.dataset().snapshot.objective_digest
        || head_manifest.compatibility_digest != candidate.credit_profile_digest
    {
        return Err(E::Binding("exact prepared head material"));
    }
    for profile in [
        materials.composition,
        materials.evaluation_profile,
        materials.calibration,
        materials.numeric_profile,
        materials.output_schema,
        materials.state_semantics,
    ] {
        if profile.bytes().is_empty() || profile.bytes().len() > MAX_PROFILE_BYTES {
            return Err(E::Binding("bounded profile payload"));
        }
    }
    let profiles = terminal_head_source_profiles_v1(definition, old_head)?;
    for (material, expected, digest) in [
        (
            materials.numeric_profile,
            &profiles.numeric,
            components.numeric_profile,
        ),
        (
            materials.output_schema,
            &profiles.output,
            components.output_schema,
        ),
        (
            materials.state_semantics,
            &profiles.state,
            components.state_semantics,
        ),
    ] {
        if material.spec().manifest.kind != ArtifactKind::Policy
            || material.spec().manifest.content_digest != digest
            || material.bytes() != expected.as_slice()
        {
            return Err(E::Binding("actual numeric/output/state semantics"));
        }
    }
    let composition = terminal_single_head_composition_bytes_v1(
        old_head,
        &binding.action_ids,
        components.numeric_profile,
        components.output_schema,
    )?;
    if materials.composition.bytes() != composition.as_slice()
        || materials.composition.spec().manifest.content_digest != components.composition
        || materials.evaluation_profile.spec().manifest.content_digest
            != iteration.evaluation_profile
    {
        return Err(E::Binding(
            "explicit composition and frozen evaluation bytes",
        ));
    }
    let validated = materials.calibration_manifest;
    if validate_artifact_manifest_v2(validated.manifest.clone(), materials.now_unix_millis)?
        != *validated
    {
        return Err(E::Binding("canonical calibration manifest"));
    }
    let calibration = &validated.manifest;
    let calibration_projection = ArtifactManifest {
        artifact_id: calibration.artifact_id.clone(),
        kind: calibration.kind,
        generation: calibration.generation,
        predecessor_id: if calibration.predecessor_ids.len() == 1 {
            calibration.predecessor_ids.first().cloned()
        } else {
            None
        },
        content_digest: calibration.bytes_digest,
        objective_digest: calibration.objective_class_digest,
        support_digest: validated.manifest_digest,
        producer_id: calibration.producer_id.clone(),
        compatibility_digest: calibration.compatibility_digest,
        encoded_size_bytes: calibration.encoded_size_bytes,
    };
    if calibration_projection != materials.calibration.spec().manifest
        || calibration.kind != ArtifactKind::Policy
        || calibration.generation != candidate.candidate_generation
        || materials.calibration_schema_digest.is_zero()
        || calibration.schema_profile_digest != materials.calibration_schema_digest
        || calibration.runtime_tuple_digest != prepared.runtime_digest()
        || calibration.device_profile_digest != prepared.device_digest()
        || calibration.normalization_digest != prepared.normalization_digest()
        || calibration.objective_class_digest != prepared.dataset().snapshot.objective_digest
        || calibration.provenance_mode != ProvenanceModeV1::DatasetDerived
        || calibration
            .source_dataset_digests
            .contains(&candidate.dataset_digest)
        || [
            new_head.head_digest(),
            prepared.original_definition_digest(),
            iteration.evaluation_profile,
            components.numeric_profile,
            components.output_schema,
            components.state_semantics,
        ]
        .iter()
        .any(|digest| !calibration.lineage_digests.contains(digest))
    {
        return Err(E::Binding(
            "calibration material lineage and deployment pins",
        ));
    }
    let mut bundle = source;
    bundle.artifact_id = materials.successor_artifact_id;
    bundle.generation = candidate.candidate_generation;
    bundle.components.heads = new_head.head_digest();
    bundle.components.calibration = calibration.bytes_digest;
    bundle.training_lineage = Some(CellTrainingLineageV1 {
        source_bundle: binding.base_bundle_digest,
        dataset: candidate.dataset_digest,
        update_rule: candidate.credit_profile_digest,
        evaluation_profile: iteration.evaluation_profile,
    });
    bundle.rollback_predecessor = Some(binding.base_bundle_digest);
    let payload = bundle.canonical_bytes()?;
    let milliseconds = candidate.elapsed_micros.div_ceil(/*rhs*/ 1000);
    if candidate.executed_steps > iteration.budget.maximum_training_steps
        || milliseconds > iteration.budget.maximum_training_milliseconds
        || payload.len() as u64 > iteration.budget.maximum_artifact_bytes
    {
        return Err(E::Binding("iteration candidate budget"));
    }
    // Only a constraint check: this ephemeral value is not appended as an
    // authenticated owner receipt. Port cost retains its original narrow scope.
    context
        .frozen_scope
        .validate_observation(&LearningIterationObservationV1::Training {
            candidate: Box::new(bundle.clone()),
            steps: candidate.executed_steps,
            milliseconds,
            artifact_bytes: payload.len() as u64,
        })?;
    Ok(ComposedTerminalHeadBundleV1 {
        bundle,
        digest: Digest32::of_bytes(&payload),
        payload,
        material_pins: pins.map(Clone::clone),
    })
}

#[cfg(all(test, target_os = "linux"))]
#[path = "terminal_head_successor_tests.rs"]
mod tests;
