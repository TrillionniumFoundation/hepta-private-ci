//! Opt-in lexical projections of this client's exact, plain TurnStart input.
//! These bounded statistics discard word order and semantics. They are not a
//! learned text encoder, a Cell execution, a teacher target or a use permission.
//! Only the live pre-send call site can create the retained input observation.
//! Its elapsed cost is not a timestamp witness or proof that a teacher completed.

use std::time::Instant;

use codex_app_server_protocol::TurnStartParams;
use codex_app_server_protocol::UserInput;
use codex_hepta_codex_adapter::request_digest;

use super::*;

const Q24: u64 = 1 << 24;
const SOURCE_BYTE_LIMIT: usize = 32 * 1024;
const FEATURE_BYTES: usize = (257 + 64) * std::mem::size_of::<i64>();
const EXACT_RECIPE: &[u8] = b"plain-utf8-byte-frequency-q24-v1\0single-Text.utf8;1<=n<=32768;coordinate[b=0..255]=floor(count(b)*16777216/n);coordinate[256]=n*512;no-normalization;no-truncation;word-order-lost";
const CLASS_RECIPE: &[u8] = b"plain-utf8-byte-class-frequency-q24-v1\0single-Text.utf8;1<=n<=32768;class[k=0..61]=bytes[4*k..4*k+3];class[62]=bytes[248..255];coordinate[k=0..62]=floor(class-count(k)*16777216/n);coordinate[63]=n*512;no-normalization;no-truncation;word-order-lost";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NativeLexicalRecipeV1 {
    ExactByte257,
    ByteClass64,
}

impl NativeLexicalRecipeV1 {
    pub fn recipe_digest(self) -> Digest32 {
        Digest32::of_parts(&[
            b"hepta.native.lexical-recipe.v1\0",
            match self {
                Self::ExactByte257 => EXACT_RECIPE,
                Self::ByteClass64 => CLASS_RECIPE,
            },
        ])
    }
    pub fn feature_schema_digest(self) -> Digest32 {
        Digest32::of_parts(&[
            b"hepta.native.lexical-feature-schema.v1\0",
            self.recipe_digest().as_array(),
            &(self.width() as u64).to_be_bytes(),
            b"signed-i64;Q24;fixed-coordinate-order;range=[0,16777216]",
        ])
    }
    pub fn width(self) -> usize {
        match self {
            Self::ExactByte257 => 257,
            Self::ByteClass64 => 64,
        }
    }
}

/// Additional retained numeric bytes, excluding bounded metadata, allocator
/// overhead and caller-held clones. Raw prompt/request bytes are not copied.
#[derive(Clone, Copy, Debug)]
pub struct NativeLexicalCaptureCapacityV1 {
    pub maximum_records: usize,
    pub maximum_feature_bytes: usize,
}

#[derive(Clone, Copy, Debug)]
pub struct NativeLexicalInputCostV1 {
    pub input_bytes: usize,
    pub payload_bytes_revalidated: usize,
    pub histogram_increments: usize,
    pub normalized_frequency_coordinates: usize,
    pub retained_feature_bytes: usize,
    /// Validation and histogram/projection elapsed time, excluding final hashing,
    /// retention and all model work. It is not a wall clock or ordering witness.
    pub elapsed_nanos: u64,
}

/// A private live input observation, independent of any later output. A stopped
/// or unknown turn can have this value without a corresponding completed turn.
/// No Deserialize or public constructor can recreate this provenance.
#[derive(Clone, Debug)]
pub struct NativePreTargetLexicalInputV1 {
    owner: AgentId,
    generation: u64,
    request_digest: Digest32,
    payload_digest: Digest32,
    user_input_digest: Digest32,
    text_digest: Digest32,
    exact: Arc<[i64]>,
    classes: Arc<[i64]>,
    capacity: NativeLexicalCaptureCapacityV1,
    cost: NativeLexicalInputCostV1,
    digest: Digest32,
}

impl NativePreTargetLexicalInputV1 {
    pub fn owner(&self) -> &AgentId {
        &self.owner
    }
    pub fn generation(&self) -> u64 {
        self.generation
    }
    pub fn request_digest(&self) -> Digest32 {
        self.request_digest
    }
    pub fn payload_digest(&self) -> Digest32 {
        self.payload_digest
    }
    pub fn text_digest(&self) -> Digest32 {
        self.text_digest
    }
    pub fn user_input_digest(&self) -> Digest32 {
        self.user_input_digest
    }
    pub fn values_q24(&self, recipe: NativeLexicalRecipeV1) -> &[i64] {
        match recipe {
            NativeLexicalRecipeV1::ExactByte257 => &self.exact,
            NativeLexicalRecipeV1::ByteClass64 => &self.classes,
        }
    }
    pub fn cost(&self) -> NativeLexicalInputCostV1 {
        self.cost
    }
    pub fn capacity(&self) -> NativeLexicalCaptureCapacityV1 {
        self.capacity
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    /// Equality to a separately captured, successfully settled physical turn.
    /// This establishes no Replay, training, model-quality or FinalUse grant.
    pub fn matches_observation(&self, observed: &NativeObservedTurnV1) -> Result<bool> {
        let binding = observed
            .binding
            .app_server_binding
            .as_ref()
            .ok_or("native observed turn is missing its request binding")?;
        Ok(observed.has_plain_visible_input_profile()
            && self.owner == observed.owner
            && self.generation == observed.generation
            && self.request_digest == request_digest(&observed.binding)
            && self.payload_digest == observed.binding.payload_digest
            && self.payload_digest == Digest32::of_bytes(observed.request_payload())
            && self.user_input_digest == binding.user_input_digest)
    }
}

pub(super) struct LexicalInputs {
    capacity: NativeLexicalCaptureCapacityV1,
    rows: BTreeMap<String, NativePreTargetLexicalInputV1>,
    capacity_refusals: u64,
}

impl NativeTurnObservationOwnerV1 {
    /// Default off. This does not set output_schema, alter the prompt, install a
    /// model, execute a Cell or grant later use. Both recipes have fixed widths;
    /// 257 is not accepted by the current <=64 ridge update profile. The 64-wide
    /// recipe has dependent frequencies and categories unreachable by valid UTF-8;
    /// width compatibility is not a rank, semantic or model-capability claim.
    pub fn with_lexical_input_capture(
        mut self,
        capacity: NativeLexicalCaptureCapacityV1,
    ) -> Result<Self> {
        if !(1..=256).contains(&capacity.maximum_records)
            || !(FEATURE_BYTES..=256 * FEATURE_BYTES).contains(&capacity.maximum_feature_bytes)
        {
            return Err("invalid native lexical capture capacity".into());
        }
        self.lexical_inputs = Some(Mutex::new(LexicalInputs {
            capacity,
            rows: BTreeMap::new(),
            capacity_refusals: 0,
        }));
        Ok(self)
    }

    pub fn lexical_input(&self, request_id: &str) -> Result<Option<NativePreTargetLexicalInputV1>> {
        let Some(state) = &self.lexical_inputs else {
            return Ok(None);
        };
        Ok(state
            .lock()
            .map_err(|_| "native lexical capture owner poisoned")?
            .rows
            .get(request_id)
            .cloned())
    }

    pub fn take_lexical_input(
        &self,
        request_id: &str,
    ) -> Result<Option<NativePreTargetLexicalInputV1>> {
        let Some(state) = &self.lexical_inputs else {
            return Ok(None);
        };
        Ok(state
            .lock()
            .map_err(|_| "native lexical capture owner poisoned")?
            .rows
            .remove(request_id))
    }

    pub fn lexical_capacity_refusals(&self) -> Result<u64> {
        let Some(state) = &self.lexical_inputs else {
            return Ok(0);
        };
        Ok(state
            .lock()
            .map_err(|_| "native lexical capture owner poisoned")?
            .capacity_refusals)
    }

    // Only the enclosing actual run_once path calls this before transport send.
    // plain_without_cognitive_context is frozen by that path, never a public claim.
    pub(in super::super) fn capture_lexical_input_before_send(
        &self,
        config: &NativeWorkerConfig,
        request: &TurnStartParams,
        payload: &[u8],
        intent: &CodexOperationIntent,
        plain_without_cognitive_context: bool,
    ) -> Result<()> {
        let Some(state) = &self.lexical_inputs else {
            return Ok(());
        };
        if !plain_without_cognitive_context {
            return Ok(());
        }
        self.require_config(config)?;
        let binding = intent
            .app_server_binding
            .as_ref()
            .ok_or("native lexical input is missing its request binding")?;
        let request_id = binding.client_user_message_id.as_str();
        let mut state = state
            .lock()
            .map_err(|_| "native lexical capture owner poisoned")?;
        let previous = state.rows.get(request_id).cloned();
        // Refuse before serialization or numeric work. Refusal is optional;
        // it neither retries nor suppresses the independently authorized turn.
        if previous.is_none()
            && (state.rows.len() >= state.capacity.maximum_records
                || (state.rows.len() + 1) * FEATURE_BYTES > state.capacity.maximum_feature_bytes)
        {
            state.capacity_refusals = state.capacity_refusals.saturating_add(/*rhs*/ 1);
            return Ok(());
        }
        let started = Instant::now();
        let [
            UserInput::Text {
                text,
                text_elements,
            },
        ] = request.input.as_slice()
        else {
            return Err("native lexical input requires one actual Text".into());
        };
        if text.is_empty()
            || text.len() > SOURCE_BYTE_LIMIT
            || !text_elements.is_empty()
            || request.additional_context.is_some()
            || !request.environments.as_ref().is_some_and(Vec::is_empty)
            || request.thread_id != intent.thread_id.as_str()
            || request.client_user_message_id.as_deref() != Some(request_id)
            || binding.agent_generation.get() != self.generation
            || payload.len() > MAX_RECORD_BYTES
            || intent.payload_digest != Digest32::of_bytes(payload)
            || binding.user_input_digest != Digest32::of_bytes(&serde_json::to_vec(&request.input)?)
        {
            return Err("native lexical input differs from the physical plain request".into());
        }
        let mut encoded = BoundedPayload {
            bytes: Vec::new(),
            maximum: payload.len(),
            exceeded: false,
        };
        serde_json::to_writer(&mut encoded, request)?;
        if encoded.bytes != payload {
            return Err("native lexical input DTO differs from its exact frozen payload".into());
        }
        let request_digest = request_digest(intent);
        if let Some(previous) = previous {
            if previous.request_digest != request_digest
                || previous.payload_digest != intent.payload_digest
            {
                return Err("native lexical input changed request replay".into());
            }
            return Ok(());
        }
        let mut exact_counts = [0_u64; 256];
        let mut class_counts = [0_u64; 63];
        for byte in text.bytes() {
            exact_counts[usize::from(byte)] += 1;
            // Disjoint exhaustive categories: 0..61 have four bytes each;
            // category 62 contains eight bytes, 248 through 255.
            class_counts[(usize::from(byte) / 4).min(/*other*/ 62)] += 1;
        }
        let n = text.len() as u64;
        let mut exact: Vec<i64> = exact_counts
            .iter()
            .map(|count| (count * Q24 / n) as i64)
            .collect();
        let mut classes: Vec<i64> = class_counts
            .iter()
            .map(|count| (count * Q24 / n) as i64)
            .collect();
        let length = (n * Q24 / SOURCE_BYTE_LIMIT as u64) as i64;
        exact.push(length);
        classes.push(length);
        let cost = NativeLexicalInputCostV1 {
            input_bytes: text.len(),
            payload_bytes_revalidated: payload.len(),
            histogram_increments: 2 * text.len(),
            normalized_frequency_coordinates: 319,
            retained_feature_bytes: FEATURE_BYTES,
            elapsed_nanos: u64::try_from(started.elapsed().as_nanos()).unwrap_or(u64::MAX),
        };
        let mut numeric_bytes = Vec::with_capacity(FEATURE_BYTES);
        for value in exact.iter().chain(classes.iter()) {
            numeric_bytes.extend_from_slice(&value.to_be_bytes());
        }
        let text_digest = Digest32::of_bytes(text.as_bytes());
        let capacity = state.capacity;
        let cost_digest = Digest32::of_parts(&[
            b"hepta.native.lexical-cost.v1\0",
            &(cost.input_bytes as u64).to_be_bytes(),
            &(cost.payload_bytes_revalidated as u64).to_be_bytes(),
            &(cost.histogram_increments as u64).to_be_bytes(),
            &(cost.normalized_frequency_coordinates as u64).to_be_bytes(),
            &(cost.retained_feature_bytes as u64).to_be_bytes(),
            &cost.elapsed_nanos.to_be_bytes(),
            &(capacity.maximum_records as u64).to_be_bytes(),
            &(capacity.maximum_feature_bytes as u64).to_be_bytes(),
        ]);
        let digest = Digest32::of_parts(&[
            b"hepta.native.pre-target-lexical-input.v1\0",
            self.agent_id.as_str().as_bytes(),
            &self.generation.to_be_bytes(),
            request_digest.as_array(),
            intent.payload_digest.as_array(),
            binding.user_input_digest.as_array(),
            text_digest.as_array(),
            NativeLexicalRecipeV1::ExactByte257
                .feature_schema_digest()
                .as_array(),
            NativeLexicalRecipeV1::ByteClass64
                .feature_schema_digest()
                .as_array(),
            Digest32::of_bytes(&numeric_bytes).as_array(),
            cost_digest.as_array(),
        ]);
        state.rows.insert(
            request_id.to_string(),
            NativePreTargetLexicalInputV1 {
                owner: self.agent_id.clone(),
                generation: self.generation,
                request_digest,
                payload_digest: intent.payload_digest,
                user_input_digest: binding.user_input_digest,
                text_digest,
                exact: Arc::from(exact),
                classes: Arc::from(classes),
                capacity,
                cost,
                digest,
            },
        );
        Ok(())
    }
}
