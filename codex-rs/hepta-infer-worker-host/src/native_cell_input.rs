//! A finite numerical-head profile over this client's actual ByteClass64 input.
//! This is a fixed lexical baseline, not a learned text encoder or a witnessed
//! sparse Cell checkpoint. Its immutable batches are created before the teacher
//! request is sent. Configuration and observation grant no model/source use.

use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_types::StableId;

use super::*;

#[path = "native_cell_sample.rs"]
mod sample;
pub use sample::NativeCellActionSampleV1;

const WIDTH: usize = 64;
// Conservatively charge both retained lexical vectors and the separate batch.
const NUMERIC_BYTES_PER_RECORD: usize = (257 + 64 + WIDTH) * 8;

/// Fixed coordinate identity for already computed ByteClass64 statistics. No
/// latent representation, rank, word-order preservation or model grant is implied.
pub fn native_byte_class64_feature_space_digest_v1() -> Digest32 {
    Digest32::of_parts(&[
        b"hepta.native.byte-class64.feature-space.v1\0",
        NativeLexicalRecipeV1::ByteClass64
            .feature_schema_digest()
            .as_array(),
        b"exact-identity-on-64-real-lexical-coordinates;no-parameters;no-generation-input",
    ])
}

/// The host explicitly declares the ordered meaning of the parent's numeric
/// rows. Construction binds that declaration to actual canonical parent bytes;
/// it does not authenticate an artifact or issue a current model-update grant.
#[derive(Clone, Debug)]
pub struct NativeFiniteCellProfileV1 {
    parent: CellHeadArtifactV1,
    parent_digest: Digest32,
    teacher: NativeTeacherProfileV1,
    consumer: FederationConsumerAccess,
    digest: Digest32,
}

impl NativeFiniteCellProfileV1 {
    pub fn new(
        parent: CellHeadArtifactV1,
        ordered_action_ids: Vec<StableId>,
        consumer: FederationConsumerAccess,
    ) -> Result<Self> {
        let teacher = NativeTeacherProfileV1::new(ordered_action_ids)?;
        let head = parent.head();
        if head.input_width() != WIDTH
            || head.encoder_digest() != native_byte_class64_feature_space_digest_v1()
            || head.action_width() != teacher.action_ids().len()
        {
            return Err("finite Cell profile differs from its actual lexical parent".into());
        }
        let parent_digest = Digest32::of_bytes(&parent.to_bytes()?);
        let digest = Digest32::of_parts(&[
            b"hepta.native.finite-cell-profile.v1\0",
            parent_digest.as_array(),
            head.head_digest().as_array(),
            &head.generation().get().to_be_bytes(),
            native_byte_class64_feature_space_digest_v1().as_array(),
            teacher.digest().as_array(),
            consumer.agent_id().as_str().as_bytes(),
            consumer.workspace_sha256().as_str().as_bytes(),
        ]);
        Ok(Self {
            parent,
            parent_digest,
            teacher,
            consumer,
            digest,
        })
    }

    pub fn parent(&self) -> &CellHeadArtifactV1 {
        &self.parent
    }
    pub fn parent_digest(&self) -> Digest32 {
        self.parent_digest
    }
    pub fn ordered_action_ids(&self) -> &[StableId] {
        self.teacher.action_ids()
    }
    pub fn consumer(&self) -> &FederationConsumerAccess {
        &self.consumer
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }

    /// A declaration to request from the real source owner, never a grant.
    /// The exact parent, action order and consumer workspace are domain-bound.
    pub fn replay_purpose(&self) -> SharedExperiencePurposeV1 {
        SharedExperiencePurposeV1::Replay {
            parameter_scope: format!("native.cell.byte64:{}", self.digest),
            artifact_consumer: self.consumer.agent_id().clone(),
        }
    }

    fn matches(&self, other: &Self) -> bool {
        self.parent == other.parent
            && self.parent_digest == other.parent_digest
            && self.teacher.action_ids() == other.teacher.action_ids()
            && self.consumer == other.consumer
            && self.digest == other.digest
    }
}

/// Numeric payload is charged per record even when its lexical Arc is shared.
/// The one parent and bounded metadata/allocator overhead are separate. This is
/// not an RSS bound and excludes copies retained by callers after a read/take.
#[derive(Clone, Copy, Debug)]
pub struct NativeCellInputCapacityV1 {
    pub maximum_records: usize,
    pub maximum_numeric_bytes: usize,
}

/// No public constructor/Deserialize. A later target or cold document cannot
/// supply a batch or replace the context frozen by the original pre-send call.
#[derive(Clone, Debug)]
pub struct NativePreTargetCellInputV1 {
    lexical: NativePreTargetLexicalInputV1,
    profile: Arc<NativeFiniteCellProfileV1>,
    request_id: StableId,
    batch: SharedFeatureBatchV1,
    digest: Digest32,
}

impl NativePreTargetCellInputV1 {
    pub fn lexical_input(&self) -> &NativePreTargetLexicalInputV1 {
        &self.lexical
    }
    pub fn profile(&self) -> &NativeFiniteCellProfileV1 {
        &self.profile
    }
    pub fn batch(&self) -> &SharedFeatureBatchV1 {
        &self.batch
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    fn validate(&self) -> Result<()> {
        let head = self.profile.parent.head();
        let values = self.lexical.values_q24(NativeLexicalRecipeV1::ByteClass64);
        if self.batch.request_id() != &self.request_id
            || self.batch.generation() != head.generation()
            || self.batch.encoder_digest() != head.encoder_digest()
            || self.batch.input_digest() != canonical_shared_encoder_input_digest_v1(values)
            || self.batch.feature_digest() != canonical_shared_encoder_feature_digest_v1(values)
            || self.batch.feature_vector_q24() != values
            || self.batch.cell_ids() != std::slice::from_ref(head.cell_id())
            || values.len() != head.input_width()
        {
            return Err("finite Cell input differs from its frozen parent/feature context".into());
        }
        Ok(())
    }
}

pub(super) struct CellInputs {
    profile: Arc<NativeFiniteCellProfileV1>,
    state: Mutex<CellInputRows>,
}

struct CellInputRows {
    encoder: SharedEncoderOwnerV1<ByteClass64Driver>,
    capacity: NativeCellInputCapacityV1,
    rows: BTreeMap<String, NativePreTargetCellInputV1>,
    refusals: u64,
}

/// This actual, parameter-free backend maps the previously computed statistics
/// to the exact same coordinates. It is private and is never a hash-as-latent
/// substitute or a constructor from persisted feature observations.
struct ByteClass64Driver;
impl SharedEncoderDriver for ByteClass64Driver {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> std::result::Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        if request.encoder_digest != native_byte_class64_feature_space_digest_v1()
            || request.input_features_q24.len() != WIDTH
            || request
                .input_features_q24
                .iter()
                .any(|v| !(0..=(1 << 24)).contains(v))
        {
            return Err(SharedEncoderDriverError::Rejected);
        }
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

impl NativeTurnObservationOwnerV1 {
    #[cfg(test)]
    pub(in super::super) fn has_finite_cell_inputs_for_test(&self) -> bool {
        self.cell_inputs.is_some()
    }

    /// Explicit, default-off capture for the existing finite teacher profile.
    /// Both the lexical recipe and this parent/context must be configured before
    /// attachment to the actual driver. No model execution or grant is installed.
    pub fn with_finite_cell_inputs(
        mut self,
        profile: NativeFiniteCellProfileV1,
        capacity: NativeCellInputCapacityV1,
    ) -> Result<Self> {
        if self.lexical_inputs.is_none()
            || self
                .teacher_profile
                .as_ref()
                .is_none_or(|teacher| teacher.action_ids() != profile.teacher.action_ids())
            || self.passive_visible_capture
            || !(1..=256).contains(&capacity.maximum_records)
            || !(NUMERIC_BYTES_PER_RECORD..=256 * NUMERIC_BYTES_PER_RECORD)
                .contains(&capacity.maximum_numeric_bytes)
        {
            return Err(
                "finite Cell capture requires its exact lexical/teacher profile and budget".into(),
            );
        }
        let encoder = SharedEncoderOwnerV1::new(
            profile.parent.head().encoder_digest(),
            profile.parent.head().generation(),
            ByteClass64Driver,
        )?;
        self.cell_inputs = Some(CellInputs {
            profile: Arc::new(profile),
            state: Mutex::new(CellInputRows {
                encoder,
                capacity,
                rows: BTreeMap::new(),
                refusals: 0,
            }),
        });
        Ok(self)
    }

    pub fn pre_target_cell_input(
        &self,
        request_id: &str,
    ) -> Result<Option<NativePreTargetCellInputV1>> {
        let Some(inputs) = &self.cell_inputs else {
            return Ok(None);
        };
        Ok(inputs
            .state
            .lock()
            .map_err(|_| "finite Cell capture owner poisoned")?
            .rows
            .get(request_id)
            .cloned())
    }

    pub fn take_pre_target_cell_input(
        &self,
        request_id: &str,
    ) -> Result<Option<NativePreTargetCellInputV1>> {
        let Some(inputs) = &self.cell_inputs else {
            return Ok(None);
        };
        Ok(inputs
            .state
            .lock()
            .map_err(|_| "finite Cell capture owner poisoned")?
            .rows
            .remove(request_id))
    }

    pub fn cell_input_capture_refusals(&self) -> Result<u64> {
        let Some(inputs) = &self.cell_inputs else {
            return Ok(0);
        };
        Ok(inputs
            .state
            .lock()
            .map_err(|_| "finite Cell capture owner poisoned")?
            .refusals)
    }

    // Only the real run_once call site calls this, after its exact lexical input
    // and before transport send. All optional capture refusals leave the original
    // authorized teacher path unchanged; they create no input/sample and never
    // retry the teacher. Invalid configuration is rejected earlier at attachment.
    pub(in super::super) fn capture_cell_input_before_send(
        &self,
        intent: &CodexOperationIntent,
        plain_without_cognitive_context: bool,
    ) {
        let Some(inputs) = &self.cell_inputs else {
            return;
        };
        if !plain_without_cognitive_context {
            return;
        }
        let Ok(mut state) = inputs.state.lock() else {
            return;
        };
        let Some(binding) = intent.app_server_binding.as_ref() else {
            state.refusals = state.refusals.saturating_add(/*rhs*/ 1);
            return;
        };
        let request_id = &binding.client_user_message_id;
        if let Some(previous) = state.rows.get(request_id.as_str()) {
            if previous.lexical.request_digest()
                != codex_hepta_codex_adapter::request_digest(intent)
            {
                state.refusals = state.refusals.saturating_add(/*rhs*/ 1);
            }
            return;
        }
        if state.rows.len() >= state.capacity.maximum_records
            || (state.rows.len() + 1) * NUMERIC_BYTES_PER_RECORD
                > state.capacity.maximum_numeric_bytes
        {
            state.refusals = state.refusals.saturating_add(/*rhs*/ 1);
            return;
        }
        let made = (|| -> Result<NativePreTargetCellInputV1> {
            let lexical = self
                .lexical_input(request_id.as_str())?
                .ok_or("finite Cell capture has no actual pre-send lexical input")?;
            if lexical.owner() != &self.agent_id
                || lexical.generation() != self.generation
                || lexical.request_digest() != codex_hepta_codex_adapter::request_digest(intent)
                || lexical.payload_digest() != intent.payload_digest
            {
                return Err("finite Cell capture source request changed".into());
            }
            let head = inputs.profile.parent.head();
            let values = lexical.values_q24(NativeLexicalRecipeV1::ByteClass64);
            let batch = state.encoder.encode_for_cells(
                &SharedEncoderRequestV1 {
                    request_id: request_id.clone(),
                    generation: head.generation(),
                    encoder_digest: head.encoder_digest(),
                    input_digest: canonical_shared_encoder_input_digest_v1(values),
                    input_features_q24: values.to_vec(),
                },
                std::slice::from_ref(head.cell_id()),
            )?;
            let digest = Digest32::of_parts(&[
                b"hepta.native.pre-target-cell-input.v1\0",
                lexical.digest().as_array(),
                inputs.profile.digest.as_array(),
                request_id.as_str().as_bytes(),
                &batch.generation().get().to_be_bytes(),
                batch.input_digest().as_array(),
                batch.feature_digest().as_array(),
            ]);
            let input = NativePreTargetCellInputV1 {
                lexical,
                profile: Arc::clone(&inputs.profile),
                request_id: request_id.clone(),
                batch,
                digest,
            };
            input.validate()?;
            Ok(input)
        })();
        match made {
            Ok(input) => {
                state.rows.insert(request_id.to_string(), input);
            }
            Err(_) => {
                state.refusals = state.refusals.saturating_add(/*rhs*/ 1);
            }
        }
    }
}

impl CellInputs {
    pub(super) fn matches_teacher(&self, teacher: Option<&NativeTeacherProfileV1>) -> bool {
        teacher.is_some_and(|teacher| teacher.action_ids() == self.profile.teacher.action_ids())
    }
}
