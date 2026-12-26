//! Bounded historical material in the original native control file/lock.
//! Public append inputs and cold JSON are caller-supplied, correlated claims,
//! not live observation handles, signed training rows, or permission to fit.
//! Only the actual live bridge establishes its own pre-send call ordering.

use std::collections::BTreeMap;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use super::DurableInferenceControl;
use super::Error;
use super::capture::native_capture_record_digest_v1;
use super::native::NativeReservationState;
use super::native::NativeRunRecord;
use super::validate_digest;

pub(super) const JOURNAL_PREFIX: &str = "native-turn-material-v1|";
pub const MAX_TURN_MATERIAL_INPUT_BYTES_V1: usize = 64 * 1024;
pub const MAX_TURN_MATERIAL_TERMINAL_BYTES_V1: usize = 64 * 1024;
pub const MAX_TURN_MATERIAL_MESSAGE_BYTES_V1: usize = 8192;
const COMPLETION_RESERVE: u64 =
    ((MAX_TURN_MATERIAL_TERMINAL_BYTES_V1 + MAX_TURN_MATERIAL_MESSAGE_BYTES_V1) * 6 + 4096) as u64;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeTurnMaterialInputV1 {
    pub request_id: String,
    pub source_payload_digest: String,
    pub codex_request_digest: String,
    // Omission preserves Option's original missing-field meaning of None.
    #[serde(
        default,
        serialize_with = "digest_hex::serialize_optional",
        deserialize_with = "digest_hex::deserialize_optional"
    )]
    pub teacher_profile_digest: Option<Digest32>,
    /// Caller-supplied TurnStartParams JSON matching the durable dispatch hash.
    /// The public core API does not prove when a physical send occurred.
    pub request_json: String,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeTurnObservedMaterialV1 {
    #[serde(with = "digest_hex")]
    pub observation_digest: Digest32,
    pub terminal_json: String,
    /// Exact bounded visible projection retained by the live owner, if any.
    pub teacher_message_json: Option<String>,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeTurnMaterialCompletionV1 {
    #[serde(with = "digest_hex")]
    pub native_record_digest: Digest32,
    /// None closes storage reservation without asserting an observed material.
    pub observed: Option<NativeTurnObservedMaterialV1>,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeTurnMaterialRecordV1 {
    pub input: NativeTurnMaterialInputV1,
    pub completion: Option<NativeTurnMaterialCompletionV1>,
}

impl NativeTurnMaterialRecordV1 {
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

#[derive(Clone, Debug, Default)]
pub(super) struct NativeTurnMaterialJournal {
    pub(super) records: BTreeMap<String, NativeTurnMaterialRecordV1>,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
enum Event {
    Input {
        input: NativeTurnMaterialInputV1,
    },
    Complete {
        request_id: String,
        completion: NativeTurnMaterialCompletionV1,
    },
}

impl DurableInferenceControl {
    /// Store correlated input at an already durable Dispatching boundary.
    /// A cold Dispatching record can represent an unknown past send: this
    /// method does not prove pre-send timing or permit a provider retry.
    pub fn begin_native_turn_material(
        &mut self,
        request_id: &str,
        request_json: String,
        teacher_profile_digest: Option<Digest32>,
    ) -> Result<NativeTurnMaterialRecordV1, Error> {
        self.require_capture_writer()?;
        let native = self
            .native
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?;
        let input = NativeTurnMaterialInputV1 {
            request_id: request_id.to_string(),
            source_payload_digest: native.request.payload_digest.clone(),
            codex_request_digest: native
                .dispatch
                .as_ref()
                .and_then(|dispatch| dispatch.codex_request_digest.clone())
                .ok_or(Error::InvalidTransition)?,
            teacher_profile_digest,
            request_json,
        };
        validate_input(&input, native)?;
        if let Some(previous) = self.material.records.get(request_id) {
            return if previous.input == input {
                Ok(previous.clone())
            } else {
                Err(Error::Conflict)
            };
        }
        if self.material.records.len() >= self.capacity {
            return Err(Error::CapacityExceeded);
        }
        let event = Event::Input { input };
        let encoded = encode(&event)?;
        let generation_reserved = self.generation.reserved_bytes()?;
        let required = self
            .journal_bytes
            .checked_add(encoded.len() as u64)
            .and_then(|n| n.checked_add(self.capture.pending_response_bytes()))
            .and_then(|n| n.checked_add(self.material.pending_completion_bytes()))
            .and_then(|n| n.checked_add(self.neuron.pending_receipt_bytes()))
            .and_then(|n| n.checked_add(self.neuron_dispatch.pending_completion_bytes()))
            .and_then(|n| n.checked_add(self.features.pending_response_bytes()))
            .and_then(|n| n.checked_add(generation_reserved))
            .and_then(|n| n.checked_add(COMPLETION_RESERVE))
            .and_then(|n| n.checked_add(2 * super::MAX_JOURNAL_LINE_BYTES as u64))
            .ok_or(Error::ArithmeticOverflow)?;
        if required > super::MAX_JOURNAL_BYTES {
            return Err(Error::CapacityExceeded);
        }
        self.commit_material(request_id, event, encoded)
    }

    /// Complete only an existing input and an actual terminal/proven stop record.
    /// A missing/refused live capture may close as None; it never creates input.
    pub fn complete_native_turn_material(
        &mut self,
        request_id: &str,
        observed: Option<NativeTurnObservedMaterialV1>,
    ) -> Result<NativeTurnMaterialRecordV1, Error> {
        self.require_capture_writer()?;
        let native = self
            .native
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?;
        let previous = self
            .material
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?;
        validate_input(&previous.input, native)?;
        // A later legal usage observation can advance the native revision.
        // Exact retries keep the completion validated at its historical cut.
        if let Some(current) = &previous.completion {
            return if current.observed == observed {
                Ok(previous.clone())
            } else {
                Err(Error::Conflict)
            };
        }
        let completion = NativeTurnMaterialCompletionV1 {
            native_record_digest: native_capture_record_digest_v1(native)?,
            observed,
        };
        validate_completion(&previous.input, &completion, native)?;
        let event = Event::Complete {
            request_id: request_id.to_string(),
            completion,
        };
        let encoded = encode(&event)?;
        self.commit_material(request_id, event, encoded)
    }

    /// Historical data only. Append and full replay validate a completion at
    /// its exact native event cut. Later legal usage revisions do not replace
    /// that cut, and reopening cannot reconstruct a live owner token.
    pub fn native_turn_material(
        &self,
        request_id: &str,
    ) -> Result<Option<&NativeTurnMaterialRecordV1>, Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        let Some(record) = self.material.records.get(request_id) else {
            return Ok(None);
        };
        let native = self
            .native
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?;
        validate_input(&record.input, native)?;
        Ok(Some(record))
    }

    fn commit_material(
        &mut self,
        id: &str,
        event: Event,
        encoded: String,
    ) -> Result<NativeTurnMaterialRecordV1, Error> {
        let mut next = self.material.clone();
        next.apply(event, &self.native.records)?;
        self.append_with_optional_budgets(
            &encoded,
            self.capture.pending_response_bytes(),
            next.pending_completion_bytes(),
        )?;
        self.material = next;
        self.material
            .records
            .get(id)
            .cloned()
            .ok_or(Error::RequestNotFound)
    }
}

impl NativeTurnMaterialJournal {
    pub(super) fn pending_completion_bytes(&self) -> u64 {
        self.records
            .values()
            .filter(|record| record.completion.is_none())
            .count() as u64
            * COMPLETION_RESERVE
    }
    pub(super) fn replay(
        &mut self,
        json: &str,
        native: &BTreeMap<String, NativeRunRecord>,
    ) -> Result<(), Error> {
        self.apply(
            serde_json::from_str(json)
                .map_err(|_| Error::CorruptJournal("turn material decode"))?,
            native,
        )
    }
    fn apply(
        &mut self,
        event: Event,
        native: &BTreeMap<String, NativeRunRecord>,
    ) -> Result<(), Error> {
        match event {
            Event::Input { input } => {
                let physical = native
                    .get(&input.request_id)
                    .ok_or(Error::RequestNotFound)?;
                validate_input(&input, physical)?;
                if physical.state != NativeReservationState::Dispatching
                    || physical.turn_id.is_some()
                    || physical.observation.is_some()
                    || self.records.contains_key(&input.request_id)
                {
                    return Err(Error::InvalidTransition);
                }
                self.records.insert(
                    input.request_id.clone(),
                    NativeTurnMaterialRecordV1 {
                        input,
                        completion: None,
                    },
                );
            }
            Event::Complete {
                request_id,
                completion,
            } => {
                let record = self
                    .records
                    .get_mut(&request_id)
                    .ok_or(Error::RequestNotFound)?;
                let physical = native.get(&request_id).ok_or(Error::RequestNotFound)?;
                validate_completion(&record.input, &completion, physical)?;
                if record.completion.is_some() {
                    return Err(Error::Conflict);
                }
                record.completion = Some(completion);
            }
        }
        Ok(())
    }
}

fn validate_input(
    input: &NativeTurnMaterialInputV1,
    native: &NativeRunRecord,
) -> Result<(), Error> {
    let request = bounded_json(&input.request_json, MAX_TURN_MATERIAL_INPUT_BYTES_V1)?;
    let dispatch = native.dispatch.as_ref().ok_or(Error::InvalidTransition)?;
    if input.request_id != native.request.request_id
        || input.source_payload_digest != native.request.payload_digest
        || Some(&input.codex_request_digest) != dispatch.codex_request_digest.as_ref()
        || Some(Digest32::of_bytes(input.request_json.as_bytes()).to_string())
            != dispatch.codex_payload_digest
        || request.get("threadId").and_then(serde_json::Value::as_str)
            != Some(dispatch.thread_id.as_str())
        || request
            .get("clientUserMessageId")
            .and_then(serde_json::Value::as_str)
            != Some(input.request_id.as_str())
    {
        return Err(Error::Conflict);
    }
    validate_digest(&input.codex_request_digest, "material request")?;
    if let Some(profile) = input.teacher_profile_digest {
        let schema = request
            .get("outputSchema")
            .filter(|value| value.is_object())
            .ok_or(Error::Conflict)?;
        let encoded =
            serde_json::to_vec(schema).map_err(|_| Error::CorruptJournal("material schema"))?;
        if profile != Digest32::of_parts(&[b"hepta.native.teacher-profile.v1\0", &encoded]) {
            return Err(Error::Conflict);
        }
    }
    Ok(())
}

fn validate_completion(
    input: &NativeTurnMaterialInputV1,
    completion: &NativeTurnMaterialCompletionV1,
    native: &NativeRunRecord,
) -> Result<(), Error> {
    validate_input(input, native)?;
    let terminal = native
        .observation
        .as_ref()
        .is_some_and(|output| output.terminal_observed);
    if native.state != NativeReservationState::Released
        || !(terminal || native.pre_dispatch_stop.is_some() || native.dispatch_rejection.is_some())
        || completion.native_record_digest != native_capture_record_digest_v1(native)?
    {
        return Err(Error::Conflict);
    }
    let Some(observed) = &completion.observed else {
        return Ok(());
    };
    let output = native
        .observation
        .as_ref()
        .ok_or(Error::TerminalObservationMissing)?;
    if !output.succeeded() {
        return Err(Error::TerminalObservationMissing);
    }
    let terminal = bounded_json(&observed.terminal_json, MAX_TURN_MATERIAL_TERMINAL_BYTES_V1)?;
    if terminal.get("threadId").and_then(serde_json::Value::as_str)
        != Some(output.thread_id.as_str())
        || terminal
            .get("turn")
            .and_then(|turn| turn.get("id"))
            .and_then(serde_json::Value::as_str)
            != Some(output.turn_id.as_str())
    {
        return Err(Error::Conflict);
    }
    let request_digest: Digest32 = input
        .codex_request_digest
        .parse()
        .map_err(|_| Error::Conflict)?;
    let mut teacher_digest = Digest32::ZERO;
    if let Some(message) = &observed.teacher_message_json {
        let profile = input.teacher_profile_digest.ok_or(Error::Conflict)?;
        let projection = bounded_json(message, MAX_TURN_MATERIAL_MESSAGE_BYTES_V1)?;
        let values = projection
            .as_array()
            .filter(|values| values.len() == 6)
            .ok_or(Error::Conflict)?;
        if values[0].as_str() != Some(output.thread_id.as_str())
            || values[1].as_str() != Some(output.turn_id.as_str())
            || values[3].as_str() != Some("final_answer")
        {
            return Err(Error::Conflict);
        }
        let correlation: Digest32 = output
            .codex_terminal_correlation_digest
            .as_deref()
            .ok_or(Error::Conflict)?
            .parse()
            .map_err(|_| Error::Conflict)?;
        teacher_digest = Digest32::of_parts(&[
            b"hepta.native.visible-teacher-answer.v1\0",
            profile.as_array(),
            request_digest.as_array(),
            correlation.as_array(),
            Digest32::of_bytes(message.as_bytes()).as_array(),
        ]);
    }
    let output_bytes =
        serde_json::to_vec(output).map_err(|_| Error::CorruptJournal("material output"))?;
    let original = Digest32::of_parts(&[
        b"hepta.native.observed-turn.v1",
        native.request.principal_id.as_bytes(),
        &native.request.worker_generation.to_be_bytes(),
        request_digest.as_array(),
        Digest32::of_bytes(input.request_json.as_bytes()).as_array(),
        Digest32::of_bytes(observed.terminal_json.as_bytes()).as_array(),
        Digest32::of_bytes(&output_bytes).as_array(),
    ]);
    let expected = match input.teacher_profile_digest {
        None => original,
        Some(profile) => Digest32::of_parts(&[
            b"hepta.native.observed-teacher-turn.v1\0",
            original.as_array(),
            profile.as_array(),
            teacher_digest.as_array(),
        ]),
    };
    if observed.observation_digest != expected {
        return Err(Error::Conflict);
    }
    Ok(())
}

fn bounded_json(value: &str, maximum: usize) -> Result<serde_json::Value, Error> {
    if value.is_empty() || value.len() > maximum {
        return Err(Error::CapacityExceeded);
    }
    serde_json::from_str(value).map_err(|_| Error::CorruptJournal("turn material JSON"))
}

fn encode(event: &Event) -> Result<String, Error> {
    let json =
        serde_json::to_string(event).map_err(|_| Error::CorruptJournal("turn material encode"))?;
    Ok(format!("{JOURNAL_PREFIX}{json}\n"))
}

// Keep the public typed digests and their hash domains unchanged. Only this
// journal's wire codec uses canonical lower-case 64-character hexadecimal.
mod digest_hex {
    use codex_hepta_types::Digest32;
    use serde::Deserialize;
    use serde::Serialize;

    pub fn serialize<S: serde::Serializer>(
        value: &Digest32,
        serializer: S,
    ) -> Result<S::Ok, S::Error> {
        serializer.serialize_str(&value.to_string())
    }

    pub fn deserialize<'de, D: serde::Deserializer<'de>>(
        deserializer: D,
    ) -> Result<Digest32, D::Error> {
        parse(String::deserialize(deserializer)?)
    }

    pub fn serialize_optional<S: serde::Serializer>(
        value: &Option<Digest32>,
        serializer: S,
    ) -> Result<S::Ok, S::Error> {
        value
            .as_ref()
            .map(ToString::to_string)
            .serialize(serializer)
    }

    pub fn deserialize_optional<'de, D: serde::Deserializer<'de>>(
        deserializer: D,
    ) -> Result<Option<Digest32>, D::Error> {
        Option::<String>::deserialize(deserializer)?
            .map(parse::<D::Error>)
            .transpose()
    }

    fn parse<E: serde::de::Error>(value: String) -> Result<Digest32, E> {
        if value.len() != 64
            || !value
                .bytes()
                .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
        {
            return Err(E::custom(
                "expected canonical lower-case 64-character hex digest",
            ));
        }
        value.parse().map_err(E::custom)
    }
}
