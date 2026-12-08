//! Complete population bytes and exact intents after concrete owner checks.
//! Read-only inspection never creates a model update or operation permission.
use crate::current_artifact_replay_source::CurrentArtifactReplayEntryV1;
use crate::population_capsule_source::PopulationCapsulePublicationV1;
use crate::population_capsule_source::PopulationCapsuleSourceErrorV1;
use crate::population_capsule_source::Result;
use crate::population_capsule_source::validate_population_capsule_publication;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_neuron::CellCapsuleCheckpointV1;
use codex_hepta_neuron::CellCapsuleRequestSpecV1;
use codex_hepta_neuron::CellCapsuleRequestV1;
use codex_hepta_types::Digest32;
use std::sync::Arc;

/// Full immutable decoded state plus the observed source/definition bindings.
/// This can leave the read scope as data, but cannot preserve its authorization.
pub(crate) struct InspectedPopulationCapsuleV1 {
    checkpoint: Arc<CellCapsuleCheckpointV1>,
    definition: Digest32,
    frontier: Digest32,
    consumer_agent: String,
}

impl InspectedPopulationCapsuleV1 {
    pub(crate) fn definition_digest(&self) -> Digest32 {
        self.definition
    }
    pub(crate) fn source_frontier(&self) -> Digest32 {
        self.frontier
    }

    pub(crate) fn request(
        &self,
        spec: CellCapsuleRequestSpecV1,
        input: Vec<u8>,
    ) -> Result<CellCapsuleRequestV1> {
        if spec.binding.definition_digest != self.definition
            || spec.binding.source_frontier != self.frontier
            || spec.binding.scope.agent_id.as_str() != self.consumer_agent
        {
            return Err(PopulationCapsuleSourceErrorV1::Binding(
                "request source, definition or consumer",
            ));
        }
        Ok(CellCapsuleRequestV1::new(
            spec,
            Arc::clone(&self.checkpoint),
            input,
        )?)
    }
}

fn frame(bytes: &mut Vec<u8>, value: &[u8]) {
    bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
    bytes.extend_from_slice(value);
}

/// Pure description of the existing fixture-only execution profile, not a grant.
pub(crate) fn population_capsule_definition(
    checkpoint: &CellCapsuleCheckpointV1,
) -> Result<Digest32> {
    let mut bytes = b"hepta.population-capsule.definition.HPCAPS01.v1".to_vec();
    for (name, digest) in checkpoint.components() {
        if name != "clock" && name != "state" {
            frame(&mut bytes, name.as_bytes());
            bytes.extend_from_slice(digest.as_array());
        }
    }
    for clock in checkpoint.clocks() {
        frame(&mut bytes, clock.model_id.as_bytes());
        bytes.extend_from_slice(&clock.period_ns.to_be_bytes());
        bytes.extend_from_slice(&clock.input_factor.to_be_bytes());
    }
    // The original clock component combines transient tick and immutable backend
    // metadata. Bind that metadata separately rather than dropping it with tick.
    let contract: serde_json::Value = serde_json::from_slice(&checkpoint.files().contract)
        .map_err(|_| PopulationCapsuleSourceErrorV1::Binding("complete model metadata"))?;
    let models = contract
        .get("models")
        .and_then(serde_json::Value::as_array)
        .ok_or(PopulationCapsuleSourceErrorV1::Binding(
            "complete model roster",
        ))?;
    for model in models {
        for name in [
            "id",
            "backend",
            "state_size",
            "tracks",
            "phase",
            "populations",
            "coordinate_stage",
        ] {
            let value = model
                .get(name)
                .ok_or(PopulationCapsuleSourceErrorV1::Binding(
                    "immutable clock metadata",
                ))?;
            frame(&mut bytes, name.as_bytes());
            frame(&mut bytes, value.to_string().as_bytes());
        }
    }
    Ok(Digest32::of_bytes(&bytes))
}

/// Read and prepare only. The surrounding source outcome's postcheck must also
/// be consumed. Old external capsules are not made native training provenance by
/// decoding, and this function creates no operation, journal or model update.
pub(crate) fn inspect_current_population_capsule(
    entry: &CurrentArtifactReplayEntryV1<'_>,
    owner: &LearningArtifactOwnerService,
    publication: &PopulationCapsulePublicationV1,
    expected_definition: Digest32,
) -> Result<InspectedPopulationCapsuleV1> {
    let observed = validate_population_capsule_publication(entry, owner, publication)?;
    let validated = &observed.manifest;
    let checkpoint =
        CellCapsuleCheckpointV1::from_bytes(entry.payload(), validated.manifest.bytes_digest)?;
    let definition = population_capsule_definition(&checkpoint)?;
    let component =
        |name: &str| {
            checkpoint.components().get(name).copied().ok_or(
                PopulationCapsuleSourceErrorV1::Binding("complete numerical component"),
            )
        };
    let manifest = &validated.manifest;
    let environment = component("environment")?;
    if definition != expected_definition
        || manifest.compatibility_digest != definition
        || manifest.schema_profile_digest
            != Digest32::of_bytes(b"hepta.population-capsule.HPCAPS01.v1")
        || manifest.training_code_digest != component("source_sha256")?
        || manifest.runtime_tuple_digest != environment
        || manifest.device_profile_digest
            != Digest32::of_parts(&[
                b"hepta.population-capsule.device.v1",
                environment.as_array(),
            ])
        || manifest.objective_class_digest != component("target_identity")?
        || manifest.normalization_digest != component("normalizer")?
    {
        return Err(PopulationCapsuleSourceErrorV1::Binding(
            "registered numerical profile",
        ));
    }
    if validate_population_capsule_publication(entry, owner, publication)? != observed {
        return Err(PopulationCapsuleSourceErrorV1::Binding(
            "source changed during complete decode",
        ));
    }
    Ok(InspectedPopulationCapsuleV1 {
        checkpoint: Arc::new(checkpoint),
        definition,
        frontier: observed.frontier,
        consumer_agent: observed.consumer_agent,
    })
}
