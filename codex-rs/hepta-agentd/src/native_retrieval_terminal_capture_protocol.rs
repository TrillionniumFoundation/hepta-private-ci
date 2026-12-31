//! Retrieval-specific signing material. Public fields are claims, not grants.
//! The live owner alone constructs Prepared; two Ledger identities and three
//! context roles stay distinct. This does not assign reward or activate learning.

use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use super::super::NativeTerminalBoundaryV1;
use super::super::NativeTerminalCaptureBindingV1;
use super::super::PreparedNativeTerminalCaptureV1;
use super::super::decode_native_terminal_capture_payload_v1;
use super::super::native_terminal_capture_payload_v1;
use crate::CognitiveRetrievalAssignmentCurrentV1;
use crate::CognitiveRetrievalAssignmentSelectorV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;

const CAPTURE_DOMAIN: &[u8] = b"hepta.agentd.native-retrieval-terminal-capture.v2\0";
const RELATION_DOMAIN: &[u8] = b"hepta.agentd.native-retrieval-terminal-outcome-relation.v2\0";
const MAX_CAPTURE_BYTES: usize = 32 * 1024;

/// Derived by Worker from its borrowed native owner view. Transport and decoding
/// never establish Started or authenticity; the independent Observer signs the
/// entire relation and the existing runtime checks its configured owners.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeRetrievalTerminalUseV1 {
    pub native_request_id: String,
    pub physical_record_digest: String,
    pub selector_binding_digest: String,
    pub native_request_digest: String,
    pub native_dispatch_digest: String,
    pub owner_context_digest: String,
    pub additional_context_digest: String,
    pub dispatch_revision: u64,
    pub started_revision: u64,
    pub terminal_revision: u64,
}

impl NativeRetrievalTerminalUseV1 {
    pub fn validate(&self) -> Result<(), Error> {
        if self.native_request_id.trim().is_empty()
            || self.native_request_id.len() > 256
            || self.native_request_id.as_bytes().contains(&0)
            || self.dispatch_revision == 0
            || self.started_revision <= self.dispatch_revision
            || self.terminal_revision <= self.started_revision
        {
            return Err(Error::Binding("retrieval native identity/Started ordering"));
        }
        for value in [
            &self.physical_record_digest,
            &self.selector_binding_digest,
            &self.native_request_digest,
            &self.native_dispatch_digest,
            &self.owner_context_digest,
            &self.additional_context_digest,
        ] {
            digest(value)?;
        }
        Ok(())
    }

    pub(super) fn validate_selector(
        &self,
        selector: &CognitiveRetrievalAssignmentSelectorV1,
    ) -> Result<(), Error> {
        self.validate()?;
        selector
            .validate()
            .map_err(|_| Error::Binding("retrieval selector shape"))?;
        let expected = codex_hepta_cognitive_types::native_retrieval_selector_binding_digest_v1(
            &self.native_request_id,
            self.dispatch_revision,
            &self.native_request_digest,
            &self.native_dispatch_digest,
            &self.owner_context_digest,
            selector,
        )
        .map_err(|_| Error::Binding("retrieval native canonical binding"))?;
        if expected.to_string() != self.selector_binding_digest {
            return Err(Error::Binding("retrieval selector binding digest differs"));
        }
        // An empty/abstaining ACK remains an explicit negative exposure. It has
        // no published context and is never silently changed into a positive.
        if let Some(published) = &selector.published_context_digest
            && published != &self.owner_context_digest
        {
            return Err(Error::Binding("retrieval published owner context"));
        }
        Ok(())
    }
}

/// Untrusted coordinates admitted only after shape checks and fresh owner reads.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeRetrievalTerminalInputV1 {
    pub selector: CognitiveRetrievalAssignmentSelectorV1,
    pub native_use: NativeRetrievalTerminalUseV1,
}

impl NativeRetrievalTerminalInputV1 {
    pub fn validate(
        &self,
        observation: &super::super::NativeTerminalObservationV1,
    ) -> Result<(), Error> {
        self.native_use.validate_selector(&self.selector)?;
        if self.selector.owner_agent_id != observation.agent_id
            || self.selector.owner_generation != observation.spawn_generation
            || self.native_use.native_request_id != observation.operation_id.as_str()
        {
            return Err(Error::Binding("retrieval native input owner"));
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeRetrievalTerminalCaptureBindingV2 {
    pub terminal: NativeTerminalCaptureBindingV1,
    pub retrieval: CognitiveRetrievalAssignmentCurrentV1,
    pub native_use: NativeRetrievalTerminalUseV1,
    pub learning_ledger_binding_digest: Digest32,
}

impl NativeRetrievalTerminalCaptureBindingV2 {
    pub fn outcome_support_digest(&self) -> Result<Digest32, Error> {
        Ok(Digest32::of_bytes(
            &native_retrieval_terminal_capture_payload_v2(self)?,
        ))
    }
}

/// The original runtime owns this process-local handle. Caller-provided wire
/// data cannot construct one or replace either configured Ledger owner.
#[derive(Clone)]
pub struct PreparedNativeRetrievalTerminalCaptureV2 {
    pub(super) original: PreparedNativeTerminalCaptureV1,
    pub(super) binding: NativeRetrievalTerminalCaptureBindingV2,
}

impl PreparedNativeRetrievalTerminalCaptureV2 {
    pub fn binding(&self) -> &NativeRetrievalTerminalCaptureBindingV2 {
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
struct CaptureWireV2 {
    schema_version: u32,
    terminal_v1_bytes: Vec<u8>,
    retrieval: CognitiveRetrievalAssignmentCurrentV1,
    native_use: NativeRetrievalTerminalUseV1,
    learning_ledger_binding_digest: String,
}

pub fn native_retrieval_terminal_capture_payload_v2(
    binding: &NativeRetrievalTerminalCaptureBindingV2,
) -> Result<Vec<u8>, Error> {
    binding
        .retrieval
        .validate()
        .map_err(|_| Error::Binding("retrieval current observation"))?;
    binding
        .native_use
        .validate_selector(&binding.retrieval.selector)?;
    let selector = &binding.retrieval.selector;
    let observation = &binding.terminal.observation;
    if binding.learning_ledger_binding_digest.is_zero()
        || selector.owner_agent_id != observation.agent_id
        || selector.owner_generation != observation.spawn_generation
        || binding.native_use.native_request_id != observation.operation_id.as_str()
        || matches!(
            observation.boundary,
            NativeTerminalBoundaryV1::Quarantined | NativeTerminalBoundaryV1::Indeterminate
        )
    {
        return Err(Error::Binding("retrieval native owner/terminal"));
    }
    let wire = CaptureWireV2 {
        schema_version: 2,
        terminal_v1_bytes: native_terminal_capture_payload_v1(&binding.terminal)?,
        retrieval: binding.retrieval.clone(),
        native_use: binding.native_use.clone(),
        learning_ledger_binding_digest: binding.learning_ledger_binding_digest.to_string(),
    };
    let mut bytes = CAPTURE_DOMAIN.to_vec();
    bytes.extend_from_slice(
        &serde_json::to_vec(&wire).map_err(|_| Error::Binding("retrieval capture encode"))?,
    );
    if bytes.len() > MAX_CAPTURE_BYTES {
        return Err(Error::Binding("retrieval capture bounds"));
    }
    Ok(bytes)
}

/// Strict canonical decoding, not authentication or a current owner read.
pub fn decode_native_retrieval_terminal_capture_payload_v2(
    bytes: &[u8],
) -> Result<NativeRetrievalTerminalCaptureBindingV2, Error> {
    if bytes.len() > MAX_CAPTURE_BYTES {
        return Err(Error::Binding("retrieval capture bounds"));
    }
    let body = bytes
        .strip_prefix(CAPTURE_DOMAIN)
        .ok_or(Error::Binding("retrieval capture domain"))?;
    let wire: CaptureWireV2 =
        serde_json::from_slice(body).map_err(|_| Error::Binding("retrieval capture wire"))?;
    if wire.schema_version != 2 {
        return Err(Error::Binding("retrieval capture version"));
    }
    let binding = NativeRetrievalTerminalCaptureBindingV2 {
        terminal: decode_native_terminal_capture_payload_v1(&wire.terminal_v1_bytes)
            .map_err(|_| Error::Binding("retrieval original terminal wire"))?,
        retrieval: wire.retrieval,
        native_use: wire.native_use,
        learning_ledger_binding_digest: digest(&wire.learning_ledger_binding_digest)?,
    };
    if native_retrieval_terminal_capture_payload_v2(&binding)? != bytes {
        return Err(Error::Binding("retrieval capture noncanonical bytes"));
    }
    Ok(binding)
}

pub fn native_retrieval_terminal_outcome_relation_payload_v2(
    binding: &NativeRetrievalTerminalCaptureBindingV2,
    outcome: &AuthenticatedOutcomeV1,
) -> Result<Vec<u8>, Error> {
    let capture = native_retrieval_terminal_capture_payload_v2(binding)?;
    if outcome.episode_id != binding.terminal.observation.run_id
        || outcome.support_digest != Digest32::of_bytes(&capture)
    {
        return Err(Error::Binding("retrieval Outcome episode/support"));
    }
    let mut bytes = RELATION_DOMAIN.to_vec();
    bytes.extend_from_slice(Digest32::of_bytes(&capture).as_array());
    bytes.extend_from_slice(Digest32::of_bytes(&outcome_signing_payload_v2(outcome)).as_array());
    Ok(bytes)
}

fn digest(text: &str) -> Result<Digest32, Error> {
    let value = text
        .parse::<Digest32>()
        .map_err(|_| Error::Binding("retrieval capture digest"))?;
    if value.is_zero() || value.to_string() != text {
        return Err(Error::Binding("retrieval capture canonical digest"));
    }
    Ok(value)
}
