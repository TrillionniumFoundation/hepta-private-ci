//! Original ordinary-agent public MCP observations enter one explicit Cell row.
//! This path never constructs a Native worker record or lets the model-only
//! worker execute tools. Source, physical Encoder and Cell permissions stay separate.
use std::time::{Instant, SystemTime, UNIX_EPOCH};
use codex_hepta_agentd::{ExternalObservedMcpTurnV1, ExternalReplayMcpTurnV1,
    native_cell_request_bytes_profile_v1};
use codex_hepta_memory::{CognitiveStore, SharedExperienceUseV1};
use codex_hepta_neuron::{ExternalMcpParseAttemptV1, ExternalMcpSingleCallLabelV1,
    HeadLearningContractV1, SharedEncoderRequestV1, SharedFeatureBatchV1,
    TrajectoryHeadBatchV1, TrajectoryHeadErrorV1, TrajectoryHeadObservationV1,
    TrajectoryHeadSampleV1, TrajectoryProjectionV1, TrajectorySourceV1,
    canonical_shared_encoder_input_digest_v1, external_mcp_single_call_schema_v1};
use codex_hepta_types::{AuthorityPosture, Digest32, StableId};
use crate::native_app_server::NativeCellEncoderAttemptV1;

#[path = "external_mcp_cell_error.rs"]
mod error;
#[path = "external_mcp_cell_profile.rs"]
mod profile;
#[path = "external_mcp_cell_encoder.rs"]
mod encoder;
#[path = "external_mcp_cell_proposal.rs"]
mod proposal;
#[path = "external_mcp_cell_prediction.rs"]
mod prediction;
pub use error::ExternalMcpCellErrorV1;
pub use profile::ExternalMcpCellProfileV1;
pub use encoder::{ExternalMcpQ24EncoderV1, PreparedExternalMcpQ24EncoderV1};
pub use proposal::{ExternalMcpAdoptedCellHeadV1, ExternalMcpCellAdoptionErrorV1,
    ExternalMcpCellProposalV1};
pub use prediction::{ExternalMcpCellPredictionAttemptV1, ExternalMcpCellPredictionErrorV1,
    ExternalMcpCellPredictionV1};
use ExternalMcpCellErrorV1 as E;

pub struct ExternalMcpCellReplayV1 {
    pub(crate) replay: ExternalReplayMcpTurnV1,
    pub(crate) original: ExternalObservedMcpTurnV1,
    pub(crate) label: ExternalMcpSingleCallLabelV1,
    pub(crate) source: TrajectorySourceV1,
    pub(crate) input: Vec<i64>,
    profile: ExternalMcpCellProfileV1,
}

pub struct ExternalMcpCellObservationV1 {
    replay: ExternalReplayMcpTurnV1,
    features: SharedFeatureBatchV1,
    batch: TrajectoryHeadBatchV1,
    source_bytes: u64,
    parse_attempt: ExternalMcpParseAttemptV1,
    encoder_attempt: NativeCellEncoderAttemptV1,
}

impl ExternalMcpCellReplayV1 {
    /// Parse once from the original opaque Replay's exact owner-backed Memory
    /// document. Unknown mappings are refused before a physical plan/forward.
    pub async fn from_replay(replay: ExternalReplayMcpTurnV1, store: &CognitiveStore,
        profile: ExternalMcpCellProfileV1) -> Result<Self, E>
    {
        if replay.source_use().consumer() != &profile.consumer
            || replay.source_use().purpose() != &profile.purpose
        { return Err(E::Binding("external Replay consumer/workspace/parameter scope")); }
        let original = replay.read_observation(store).await?;
        if original.namespace() != profile.namespace {
            return Err(E::Binding("external capture namespace"));
        }
        let source = TrajectorySourceV1 {
            namespace_digest: original.namespace(), schema_digest: external_mcp_single_call_schema_v1(),
            host_version_digest: Digest32::of_bytes(original.server_version().as_bytes()),
            teacher_id: stable_id(original.owner().as_str())?,
            teacher_provider: stable_id(original.provider())?, teacher_model: stable_id(original.model())?,
            // An explicit host version declaration, not a teacher weight attestation.
            teacher_version_digest: profile.teacher_version,
            episode_id: stable_id(original.thread_id())?, occurrence_id: stable_id(original.request_id())?,
        };
        let label = ExternalMcpSingleCallLabelV1::parse(&source, replay.source_use().memory().content.as_bytes())?;
        let check = (|| {
            if !profile.action_map.label_to_action.contains_key(label.label()) {
                return Err(E::Trajectory(TrajectoryHeadErrorV1::UnknownAction));
            }
            let bytes = original.request_payload();
            if bytes.is_empty() || bytes.len() > 4096 {
                return Err(E::Binding("complete external request exceeds input profile"));
            }
            let input = bytes.iter().map(|byte| i64::from(*byte) << 16).collect::<Vec<_>>();
            if canonical_shared_encoder_input_digest_v1(&input) != label.input_digest() {
                return Err(E::Binding("original external request differs from admitted document"));
            }
            replay.source_use().revalidate_time_window(unix_seconds()?)?;
            Ok(input)
        })();
        let input = check.map_err(|error: E| error.with_parse(label.attempt()))?;
        Ok(Self { replay, original, source, label, input, profile })
    }

    pub fn parse_attempt(&self) -> &ExternalMcpParseAttemptV1 { self.label.attempt() }
    pub fn source_use(&self) -> &SharedExperienceUseV1 { self.replay.source_use() }
    pub fn original_observation(&self) -> &ExternalObservedMcpTurnV1 { &self.original }
    pub fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }

    /// The only accepted Encoder is the actual selected base/adapter backend
    /// prepared for this opaque observation. Its original FinalUse and WAL
    /// checks run normally; no arbitrary numerical driver can substitute it.
    pub async fn observe_cell_head(&self, store: &CognitiveStore,
        encoder: &mut ExternalMcpQ24EncoderV1<'_, '_>, contract: &HeadLearningContractV1,
        cell_id: &StableId) -> Result<ExternalMcpCellObservationV1, E>
    {
        let before = async {
            let current = self.replay.read_observation(store).await?;
            if current.digest() != self.original.digest()
                || encoder.observation_digest != current.digest()
                || encoder.source_binding != self.replay.binding_digest()
                || encoder.encoder.encoder_digest() != contract.encoder_digest
                || encoder.encoder.generation() != contract.generation
            { return Err(E::Binding("external current observation and actual Encoder binding")); }
            contract.digest().map_err(|_| E::Binding("external actual current head contract"))?;
            if self.profile.action_map.label_to_action.values()
                .any(|action| !contract.action_ids.contains(action))
            { return Err(E::Trajectory(TrajectoryHeadErrorV1::InvalidMapping)); }
            let request = SharedEncoderRequestV1 {
                request_id: self.source.occurrence_id.clone(), generation: contract.generation,
                encoder_digest: contract.encoder_digest, input_digest: self.label.input_digest(),
                input_features_q24: self.input.clone(),
            };
            if request != encoder.original_request {
                return Err(E::Binding("original complete external physical request"));
            }
            self.source_use().revalidate_time_window(unix_seconds()?)?;
            Ok::<_, E>(request)
        }.await;
        let request = before.map_err(|error| error.with_parse(self.label.attempt()))?;
        let began = Instant::now();
        let encoded = encoder.encoder.encode_for_cells(&request, std::slice::from_ref(cell_id));
        let cost = NativeCellEncoderAttemptV1 {
            owner_calls: 1, elapsed_micros: u64::try_from(began.elapsed().as_micros()).unwrap_or(u64::MAX),
            input_bytes: self.original.request_payload().len() as u64,
        };
        let features = encoded.map_err(|source| E::AfterEncoder { cost: cost.clone(),
            source: Box::new(E::Encoder(source)) }.with_parse(self.label.attempt()))?;
        let after = async {
            let current = self.replay.read_observation(store).await?;
            if current.digest() != self.original.digest()
                || features.request_id() != &request.request_id || features.input_digest() != request.input_digest
                || features.encoder_digest() != request.encoder_digest || features.generation() != request.generation
            { return Err(E::Binding("external actual feature invocation")); }
            let projection = TrajectoryProjectionV1 {
                source_record_digest: self.label.source_record_digest(), input_digest: request.input_digest,
                feature_digest: features.feature_digest(), profile_digest: Digest32::of_parts(&[
                    b"hepta.external-mcp.original-request-projection.v1\0",
                    native_cell_request_bytes_profile_v1().as_array(), self.original.digest().as_array(),
                    self.replay.binding_digest().as_array(), self.label.source_record_digest().as_array(),
                    request.input_digest.as_array(), &(self.input.len() as u64).to_be_bytes(),
                ]),
            };
            let observation = TrajectoryHeadObservationV1 {
                source: &self.source, action_map: &self.profile.action_map, projection: &projection,
                contract, features: &features, cell_id,
            };
            let sample = TrajectoryHeadSampleV1::from_external_mcp_record(&observation, &self.label)?;
            let batch = TrajectoryHeadBatchV1::from_samples(contract, &[sample])?;
            self.source_use().revalidate_time_window(unix_seconds()?)?;
            Ok::<_, E>(batch)
        }.await;
        let batch = after.map_err(|source| E::AfterEncoder { cost: cost.clone(),
            source: Box::new(source) }.with_parse(self.label.attempt()))?;
        Ok(ExternalMcpCellObservationV1 { replay: self.replay.clone(), features, batch,
            source_bytes: self.source_use().memory().content.len() as u64,
            parse_attempt: self.label.attempt().clone(), encoder_attempt: cost })
    }
}

impl ExternalMcpCellObservationV1 {
    pub fn features(&self) -> &SharedFeatureBatchV1 { &self.features }
    pub fn trajectories(&self) -> &TrajectoryHeadBatchV1 { &self.batch }
    pub fn source_bytes(&self) -> u64 { self.source_bytes }
    pub fn source_use(&self) -> &SharedExperienceUseV1 { self.replay.source_use() }
    pub fn parse_attempt(&self) -> &ExternalMcpParseAttemptV1 { &self.parse_attempt }
    pub fn encoder_attempt(&self) -> &NativeCellEncoderAttemptV1 { &self.encoder_attempt }
    pub fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }
    pub async fn revalidate_source(&self, store: &CognitiveStore) -> Result<(), E> {
        self.replay.read_observation(store).await?;
        self.source_use().revalidate_time_window(unix_seconds()?)?;
        Ok(())
    }
}
fn stable_id(value: &str) -> Result<StableId, E> {
    StableId::new(value).map_err(|_| E::Binding("bounded original external identity"))
}
fn unix_seconds() -> Result<i64, E> {
    let now = SystemTime::now().duration_since(UNIX_EPOCH).map_err(|_| E::Clock)?.as_secs();
    i64::try_from(now).map_err(|_| E::Clock)
}
