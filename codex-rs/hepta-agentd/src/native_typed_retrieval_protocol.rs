//! Typed operation capture, distinct from the legacy publication selector.
//! All public fields are claims. Only configured owners can prepare an append.

use codex_hepta_agent_protocol::cognitive_learning as wire;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use super::super::NativeTerminalBoundaryV1;
use super::super::NativeTerminalCaptureBindingV1;
use super::super::NativeTerminalObservationV1;
use super::super::NativeTerminalPhysicalStatusV1;
use super::super::PreparedNativeTerminalCaptureV1;
use super::super::decode_native_terminal_capture_payload_v1;
use super::super::native_terminal_capture_payload_v1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::cognitive_retrieval_learning::RetrievalCommitQueryV2;
use crate::cognitive_retrieval_learning::wire as projection;

const CAPTURE_DOMAIN: &[u8] = b"hepta.agentd.native-typed-retrieval-capture.v3\0";
const RELATION_DOMAIN: &[u8] = b"hepta.agentd.native-typed-retrieval-outcome.v3\0";
const MAX_CAPTURE_BYTES: usize = 64 * 1024;

/// Coordinates read from the original physical journal, never a send grant.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeTypedRetrievalUseV3 {
    pub native_request_id: String,
    pub physical_record_digest: String,
    pub intent_digest: String,
    pub preparation_digest: String,
    pub exchange_request_digest: String,
    pub exchange_reply_digest: String,
    pub native_request_digest: String,
    pub native_dispatch_digest: String,
    pub owner_context_digest: String,
    pub additional_context_digest: String,
    pub turn_payload_digest: String,
    pub dispatch_revision: u64,
    pub started_revision: u64,
    pub terminal_revision: u64,
}

/// The initial committed assignment is retained verbatim. Historical reads and
/// unknown states never stand in for the ACK used by the original physical turn.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeTypedRetrievalInputV3 {
    pub retrieval: wire::RetrievalCommitObservationV2,
    pub native_use: NativeTypedRetrievalUseV3,
}

impl NativeTypedRetrievalInputV3 {
    pub fn validate(&self, observation: &NativeTerminalObservationV1) -> Result<(), Error> {
        observation.validate()?;
        let native = &self.native_use;
        let key = &self.retrieval.key;
        let (assignment, append) = self.committed()?;
        self.query()?;
        if native.native_request_id != observation.operation_id.as_str()
            || key.owner_agent_id != observation.agent_id
            || key.original_body_generation != observation.spawn_generation
            || observation.boundary != NativeTerminalBoundaryV1::Succeeded
            || observation.physical_status != NativeTerminalPhysicalStatusV1::Completed
            || native.dispatch_revision == 0
            || native.started_revision <= native.dispatch_revision
            || native.terminal_revision <= native.started_revision
            || !assignment.context_exposed
            || assignment.published_context_digest.as_ref() != Some(&native.owner_context_digest)
            || append.sequence == 0
        {
            return Err(Error::Binding(
                "typed retrieval original owner/terminal/exposure",
            ));
        }
        for value in [
            &native.physical_record_digest,
            &native.intent_digest,
            &native.preparation_digest,
            &native.exchange_request_digest,
            &native.exchange_reply_digest,
            &native.native_request_digest,
            &native.native_dispatch_digest,
            &native.owner_context_digest,
            &native.additional_context_digest,
            &native.turn_payload_digest,
            &append.event_digest,
            &append.chain_digest,
            &assignment.cue_digest,
            &assignment.policy_digest,
            &assignment.source_completeness_digest,
            &assignment.candidate_union_digest,
            &assignment.recall_packet_digest,
            &assignment.support_digest,
        ] {
            digest(value)?;
        }
        let intent = digest(&native.intent_digest)?;
        let operation =
            Digest32::of_parts(&[b"hepta.native-retrieval.operation.v1\0", intent.as_array()]);
        if key.operation_id != format!("native.retrieval.v1:{operation}") {
            return Err(Error::Binding("typed retrieval original native intent"));
        }
        if assignment.enumerated_candidate_digests.len() > 512
            || assignment.legal_candidate_indices.len() > 512
            || assignment.selected_candidate_indices.len() > 512
            || assignment.delivered_candidate_indices.len() > 512
        {
            return Err(Error::Binding("typed retrieval candidate bounds"));
        }
        for value in &assignment.enumerated_candidate_digests {
            digest(value)?;
        }
        if let Some(value) = &assignment.downstream_policy_digest {
            digest(value)?;
        }
        Ok(())
    }

    pub(super) fn committed(
        &self,
    ) -> Result<
        (
            &wire::RetrievalAssignmentV2,
            &wire::RetrievalAppendReceiptV2,
        ),
        Error,
    > {
        match &self.retrieval.evidence {
            wire::RetrievalCommitEvidenceV2::Committed {
                assignment: Some(assignment),
                append,
                witness_acknowledged: true,
            } => Ok((assignment, append)),
            _ => Err(Error::Binding(
                "typed retrieval needs original acknowledged assignment",
            )),
        }
    }

    pub(super) fn query(&self) -> Result<RetrievalCommitQueryV2, Error> {
        let key = &self.retrieval.key;
        let query = RetrievalCommitQueryV2::new(
            key.owner_agent_id.clone(),
            key.original_body_generation,
            StableId::new(key.operation_id.clone())
                .map_err(|_| Error::Binding("typed retrieval operation"))?,
            digest(&key.ledger_binding_digest)?,
            digest(&key.request_digest)?,
        )
        .map_err(|_| Error::Binding("typed retrieval key"))?;
        if projection::key(&query) != *key {
            return Err(Error::Binding("typed retrieval canonical key differs"));
        }
        Ok(query)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeTypedRetrievalCaptureBindingV3 {
    pub terminal: NativeTerminalCaptureBindingV1,
    pub input: NativeTypedRetrievalInputV3,
    pub original_retrieval_predecessor: Digest32,
    pub retrieval_witness: wire::RetrievalWitnessV2,
    pub learning_ledger_binding_digest: Digest32,
}

impl NativeTypedRetrievalCaptureBindingV3 {
    pub fn outcome_support_digest(&self) -> Result<Digest32, Error> {
        Ok(Digest32::of_bytes(
            &native_typed_retrieval_capture_payload_v3(self)?,
        ))
    }
}

/// An opaque preparation belongs to one live runtime, without new permissions.
#[derive(Clone)]
pub struct PreparedNativeTypedRetrievalCaptureV3 {
    pub(super) original: PreparedNativeTerminalCaptureV1,
    pub(super) binding: NativeTypedRetrievalCaptureBindingV3,
}

impl PreparedNativeTypedRetrievalCaptureV3 {
    pub fn binding(&self) -> &NativeTypedRetrievalCaptureBindingV3 {
        &self.binding
    }
    pub fn expected_predecessor(&self) -> Digest32 {
        self.original.expected_predecessor()
    }
    pub fn ledger_binding_digest(&self) -> Digest32 {
        self.original.ledger_binding_digest()
    }
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct CaptureWireV3 {
    schema_version: u32,
    terminal_v1_bytes: Vec<u8>,
    input: NativeTypedRetrievalInputV3,
    original_retrieval_predecessor: String,
    retrieval_witness: wire::RetrievalWitnessV2,
    learning_ledger_binding_digest: String,
}

pub fn native_typed_retrieval_capture_payload_v3(
    binding: &NativeTypedRetrievalCaptureBindingV3,
) -> Result<Vec<u8>, Error> {
    binding.input.validate(&binding.terminal.observation)?;
    let (_, append) = binding.input.committed()?;
    if binding.learning_ledger_binding_digest.is_zero()
        || binding.retrieval_witness.sequence < append.sequence
        || (binding.retrieval_witness.sequence == append.sequence
            && binding.retrieval_witness.chain_digest != append.chain_digest)
    {
        return Err(Error::Binding("typed retrieval capture frontier"));
    }
    digest(&binding.retrieval_witness.chain_digest)?;
    let wire = CaptureWireV3 {
        schema_version: 3,
        terminal_v1_bytes: native_terminal_capture_payload_v1(&binding.terminal)?,
        input: binding.input.clone(),
        original_retrieval_predecessor: binding.original_retrieval_predecessor.to_string(),
        retrieval_witness: binding.retrieval_witness.clone(),
        learning_ledger_binding_digest: binding.learning_ledger_binding_digest.to_string(),
    };
    let mut bytes = CAPTURE_DOMAIN.to_vec();
    bytes.extend_from_slice(
        &serde_json::to_vec(&wire).map_err(|_| Error::Binding("typed retrieval encoding"))?,
    );
    if bytes.len() > MAX_CAPTURE_BYTES {
        return Err(Error::Binding("typed retrieval capture bounds"));
    }
    Ok(bytes)
}

/// Canonical decoding establishes no current permission or physical observation.
pub fn decode_native_typed_retrieval_capture_payload_v3(
    bytes: &[u8],
) -> Result<NativeTypedRetrievalCaptureBindingV3, Error> {
    if bytes.len() > MAX_CAPTURE_BYTES {
        return Err(Error::Binding("typed retrieval capture bounds"));
    }
    let body = bytes
        .strip_prefix(CAPTURE_DOMAIN)
        .ok_or(Error::Binding("typed retrieval domain"))?;
    let wire: CaptureWireV3 =
        serde_json::from_slice(body).map_err(|_| Error::Binding("typed retrieval wire"))?;
    if wire.schema_version != 3 {
        return Err(Error::Binding("typed retrieval schema"));
    }
    let predecessor = wire
        .original_retrieval_predecessor
        .parse::<Digest32>()
        .map_err(|_| Error::Binding("typed retrieval predecessor"))?;
    if predecessor.to_string() != wire.original_retrieval_predecessor {
        return Err(Error::Binding("typed retrieval canonical predecessor"));
    }
    let binding = NativeTypedRetrievalCaptureBindingV3 {
        terminal: decode_native_terminal_capture_payload_v1(&wire.terminal_v1_bytes)
            .map_err(|_| Error::Binding("typed retrieval terminal binding"))?,
        input: wire.input,
        original_retrieval_predecessor: predecessor,
        retrieval_witness: wire.retrieval_witness,
        learning_ledger_binding_digest: digest(&wire.learning_ledger_binding_digest)?,
    };
    if native_typed_retrieval_capture_payload_v3(&binding)? != bytes {
        return Err(Error::Binding("typed retrieval noncanonical bytes"));
    }
    Ok(binding)
}

pub fn native_typed_retrieval_outcome_relation_payload_v3(
    binding: &NativeTypedRetrievalCaptureBindingV3,
    outcome: &AuthenticatedOutcomeV1,
) -> Result<Vec<u8>, Error> {
    let capture = native_typed_retrieval_capture_payload_v3(binding)?;
    if outcome.episode_id != binding.terminal.observation.run_id
        || outcome.support_digest != Digest32::of_bytes(&capture)
    {
        return Err(Error::Binding("typed retrieval Outcome episode/support"));
    }
    let mut bytes = RELATION_DOMAIN.to_vec();
    bytes.extend_from_slice(Digest32::of_bytes(&capture).as_array());
    bytes.extend_from_slice(Digest32::of_bytes(&outcome_signing_payload_v2(outcome)).as_array());
    Ok(bytes)
}

pub(super) fn digest(text: &str) -> Result<Digest32, Error> {
    let value = text
        .parse::<Digest32>()
        .map_err(|_| Error::Binding("typed retrieval digest"))?;
    if value.is_zero() || value.to_string() != text {
        return Err(Error::Binding("typed retrieval canonical digest"));
    }
    Ok(value)
}
