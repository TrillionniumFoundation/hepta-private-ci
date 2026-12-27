//! Independent canonical-JSON profile; not the original binary byte profile.
//! This source is a draft until its separate integration/tests complete.
//! Experimental encoding of the owner-captured canonical ObjectiveFunction JSON.
//!
//! This exact JSON byte profile is not a production tokenizer or the historical
//! 3072D text embedding profile. The body predates the run's dispatch; the
//! Encoder call happens now. A witness grants no training or effect authority.

use std::collections::BTreeSet;

use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_neuron::MAX_SHARED_ENCODER_CELLS_V1;
use codex_hepta_neuron::MAX_SHARED_ENCODER_FEATURES_V1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderError;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_objective::decode_objective_function_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::AgentdObjectiveReplayInputV1;
use super::ObjectiveInputReplayErrorV1;

/// Explicit host configuration for this experimental input profile. A declared
/// digest is not backend enrollment; the host must supply the matching driver.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ObjectiveJsonEncoderProfileV1 {
    pub encoder_digest: Digest32,
    pub encoder_generation: Generation,
    pub output_width: usize,
    pub parameter_scope: String,
    pub ordered_cell_ids: Vec<StableId>,
}

impl ObjectiveJsonEncoderProfileV1 {
    pub fn digest(&self) -> Result<Digest32, ObjectiveJsonFeatureErrorV1> {
        if self.encoder_digest.is_zero()
            || !(1..=MAX_SHARED_ENCODER_FEATURES_V1).contains(&self.output_width)
            || !(1..=MAX_SHARED_ENCODER_CELLS_V1).contains(&self.ordered_cell_ids.len())
            || self.ordered_cell_ids.iter().collect::<BTreeSet<_>>().len()
                != self.ordered_cell_ids.len()
            || self.parameter_scope.trim().is_empty()
            || self.parameter_scope.len() > 128
            || self.parameter_scope.as_bytes().contains(&0)
        {
            return Err(ObjectiveJsonFeatureErrorV1::Binding("encoder profile"));
        }
        let mut bytes = b"hepta.agentd.objective-json-encoder-profile.v1\0".to_vec();
        bytes.extend_from_slice(objective_json_byte_profile_digest_v1().as_array());
        bytes.extend_from_slice(self.encoder_digest.as_array());
        bytes.extend_from_slice(&self.encoder_generation.get().to_be_bytes());
        bytes.extend_from_slice(&(self.output_width as u64).to_be_bytes());
        bytes.extend_from_slice(&(self.parameter_scope.len() as u64).to_be_bytes());
        bytes.extend_from_slice(self.parameter_scope.as_bytes());
        bytes.extend_from_slice(&(self.ordered_cell_ids.len() as u64).to_be_bytes());
        for cell in &self.ordered_cell_ids {
            bytes.extend_from_slice(&(cell.as_str().len() as u64).to_be_bytes());
            bytes.extend_from_slice(cell.as_str().as_bytes());
        }
        Ok(Digest32::of_bytes(&bytes))
    }
}

/// Fences the requested historical body, not a claim about a live run's epoch.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ObjectiveJsonEncodeRequestV1 {
    pub request_id: StableId,
    pub observation_digest: Digest32,
    pub source_authority_epoch: u64,
    pub source_generation: u64,
}

#[derive(Debug, thiserror::Error)]
pub enum ObjectiveJsonFeatureErrorV1 {
    #[error("objective feature binding: {0}")]
    Binding(&'static str),
    #[error("objective canonical JSON body exceeds the explicit 1..4096 byte profile")]
    InputBound,
    #[error("objective feature source before encoding: {0}")]
    Source(#[from] ObjectiveInputReplayErrorV1),
    #[error("objective Encoder invocation: {0}")]
    Encoder(#[from] SharedEncoderError),
    #[error("objective Encoder completed but output width differs from its profile")]
    OutputWidth,
    #[error("objective Encoder completed but current source use was refused: {0}")]
    SourceAfterEncoding(ObjectiveInputReplayErrorV1),
}

/// No public constructor or wire decoder exists. Source permission is checked
/// again by read_features; retained copies cannot be recalled after export.
#[derive(Clone)]
pub struct AgentdObjectiveJsonFeatureWitnessV1 {
    replay: AgentdObjectiveReplayInputV1,
    profile: ObjectiveJsonEncoderProfileV1,
    batch: SharedFeatureBatchV1,
    witness_digest: Digest32,
}

impl AgentdObjectiveJsonFeatureWitnessV1 {
    pub fn witness_digest(&self) -> Digest32 {
        self.witness_digest
    }

    pub fn observation_digest(&self) -> Digest32 {
        self.replay.observation.observation_digest()
    }

    pub fn protocol_digest(&self) -> Digest32 {
        self.replay
            .observation
            .record()
            .objective_function_v1_digest
    }

    pub fn objective_digest(&self) -> Digest32 {
        self.replay.observation.record().snapshot.objective_digest
    }

    pub fn run_id(&self) -> &StableId {
        &self.replay.observation.record().snapshot.run_id
    }

    pub fn source_authority_epoch(&self) -> u64 {
        self.replay.observation.record().snapshot.authority_epoch
    }

    pub fn source_generation(&self) -> u64 {
        self.replay.observation.record().snapshot.generation
    }

    pub fn request_id(&self) -> &StableId {
        self.batch.request_id()
    }

    pub fn input_digest(&self) -> Digest32 {
        self.batch.input_digest()
    }

    pub fn feature_digest(&self) -> Digest32 {
        self.batch.feature_digest()
    }

    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    /// Validate current owner-backed Replay use immediately before consumption.
    /// This is not a global lock across Memory and a subsequent learner. A
    /// caller must still enforce its model scope and original Decision relation.
    pub async fn read_features(
        &self,
        store: &CognitiveStore,
        expected_profile: &ObjectiveJsonEncoderProfileV1,
    ) -> Result<&SharedFeatureBatchV1, ObjectiveJsonFeatureErrorV1> {
        expected_profile.digest()?;
        if expected_profile != &self.profile {
            return Err(ObjectiveJsonFeatureErrorV1::Binding(
                "current encoder profile",
            ));
        }
        self.replay.read_observation(store).await?;
        Ok(&self.batch)
    }
}

/// Exact, reversible input representation: one byte becomes byte*2^16 in Q24,
/// preserving order and length. Empty/overlong bodies fail without truncation.
pub fn objective_json_byte_profile_digest_v1() -> Digest32 {
    Digest32::of_bytes(b"hepta.objective-function-json.exact-u8-q16.v1;UTF8;scalar=byte*65536;length=1..4096;no-padding;no-truncation")
}

impl AgentdObjectiveReplayInputV1 {
    /// Invoke the supplied actual SharedEncoderOwner once on the exact captured
    /// canonical JSON body, after current Replay permission and before its recheck.
    /// It does not append a Decision, supply teacher probabilities or run a tool.
    pub async fn encode_json_body_for_cells<D: SharedEncoderDriver>(
        &self,
        store: &CognitiveStore,
        request: ObjectiveJsonEncodeRequestV1,
        profile: &ObjectiveJsonEncoderProfileV1,
        encoder: &mut SharedEncoderOwnerV1<D>,
    ) -> Result<AgentdObjectiveJsonFeatureWitnessV1, ObjectiveJsonFeatureErrorV1> {
        let profile_digest = profile.digest()?;
        if profile.encoder_digest != encoder.encoder_digest()
            || profile.encoder_generation != encoder.generation()
        {
            return Err(ObjectiveJsonFeatureErrorV1::Binding("actual Encoder owner"));
        }
        let SharedExperiencePurposeV1::Replay {
            parameter_scope,
            artifact_consumer,
        } = self.source.purpose()
        else {
            return Err(ObjectiveJsonFeatureErrorV1::Binding("Replay purpose"));
        };
        if parameter_scope != &profile.parameter_scope
            || artifact_consumer != self.source.consumer().agent_id()
        {
            return Err(ObjectiveJsonFeatureErrorV1::Binding("Replay model scope"));
        }
        let observation = self.read_observation(store).await?;
        let record = observation.record();
        if request.observation_digest != observation.observation_digest()
            || request.source_authority_epoch == 0
            || request.source_authority_epoch != record.snapshot.authority_epoch
            || request.source_generation == 0
            || request.source_generation != record.snapshot.generation
        {
            return Err(ObjectiveJsonFeatureErrorV1::Binding(
                "historical source epoch",
            ));
        }
        let body = &record.objective_function_v1_bytes;
        if !(1..=MAX_SHARED_ENCODER_FEATURES_V1).contains(&body.len()) {
            return Err(ObjectiveJsonFeatureErrorV1::InputBound);
        }
        let decoded = decode_objective_function_v1(body).map_err(|_| {
            ObjectiveJsonFeatureErrorV1::Binding("canonical ObjectiveFunction JSON")
        })?;
        if decoded.protocol_digest() != record.objective_function_v1_digest
            || decoded.canonical_bytes() != body
            || Digest32::of_bytes(&record.objective_semantic_bytes)
                != record.snapshot.objective_digest
        {
            return Err(ObjectiveJsonFeatureErrorV1::Binding(
                "captured JSON and native bodies",
            ));
        }
        let input_features_q24: Vec<i64> = body.iter().map(|byte| i64::from(*byte) << 16).collect();
        let input_digest = canonical_shared_encoder_input_digest_v1(&input_features_q24);
        let batch = encoder.encode_for_cells(
            &SharedEncoderRequestV1 {
                request_id: request.request_id,
                generation: profile.encoder_generation,
                encoder_digest: profile.encoder_digest,
                input_digest,
                input_features_q24,
            },
            &profile.ordered_cell_ids,
        )?;
        if batch.feature_vector_q24().len() != profile.output_width {
            return Err(ObjectiveJsonFeatureErrorV1::OutputWidth);
        }
        self.read_observation(store)
            .await
            .map_err(ObjectiveJsonFeatureErrorV1::SourceAfterEncoding)?;
        let witness_digest = Digest32::of_parts(&[
            b"hepta.agentd.objective-json-feature-witness.v1",
            self.binding_digest.as_array(),
            observation.observation_digest().as_array(),
            observation.record_digest().as_array(),
            observation.chain_digest().as_array(),
            &observation.generation().to_be_bytes(),
            &(record.snapshot.run_id.as_str().len() as u64).to_be_bytes(),
            record.snapshot.run_id.as_str().as_bytes(),
            record.snapshot.objective_digest.as_array(),
            record.objective_function_v1_digest.as_array(),
            &record.snapshot.authority_epoch.to_be_bytes(),
            &record.snapshot.generation.to_be_bytes(),
            &(batch.request_id().as_str().len() as u64).to_be_bytes(),
            batch.request_id().as_str().as_bytes(),
            profile_digest.as_array(),
            batch.input_digest().as_array(),
            batch.feature_digest().as_array(),
        ]);
        Ok(AgentdObjectiveJsonFeatureWitnessV1 {
            replay: self.clone(),
            profile: profile.clone(),
            batch,
            witness_digest,
        })
    }
}

impl AgentdObjectiveJsonFeatureWitnessV1 {
    /// Join the exact existing Decision before any Outcome, under a separate
    /// original-Generator relation. This returns one checked row, not a cohort.
    pub async fn join_learning_decision<'a>(
        &'a self,
        store: &CognitiveStore,
        ledger: &codex_hepta_learning_ledger::LedgerWriter,
        projection: &'a codex_hepta_learning_ledger::OwnerLearningDecisionProjectionV1,
        expected_profile: &ObjectiveJsonEncoderProfileV1,
        decision_event_digest: Digest32,
        signed: &'a super::decision_features::SignedDecisionSupervisionReplayBindingV1,
    ) -> Result<
        super::decision_features::AgentdObjectiveDecisionFeaturesV1<'a>,
        super::decision_features::ObjectiveDecisionFeatureErrorV1,
    > {
        let features = self.read_features(store, expected_profile).await?;
        super::decision_features::join_decision_features(
            &self.replay,
            features,
            self.witness_digest,
            expected_profile.digest()?,
            store,
            ledger,
            projection,
            decision_event_digest,
            signed,
        )
        .await
    }
}
