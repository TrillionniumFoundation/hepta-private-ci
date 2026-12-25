//! Bounded process protocol for the explicitly configured capture owner.
//! Wire values are claims. Existing learning signatures, the current Memory
//! owner and the live run owner remain independently authoritative.

use codex_hepta_contracts::AgentId;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::HistoricalAppendReceiptV1;
use codex_hepta_learning_ledger::LearningTrustRootV1;
use codex_hepta_learning_ledger::SignedLearningTrustDistributionV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use crate::NativeTerminalDecisionV1;
use crate::NativeTerminalObservationV1;
use crate::NativeTerminalSignedOutcomeWireV1;

#[path = "native_capture_wire_learning.rs"]
mod learning;
#[path = "native_capture_wire_observation.rs"]
mod observation;
#[path = "native_capture_wire_scalars.rs"]
mod scalars;
#[path = "native_capture_wire_trust.rs"]
mod trust;
use scalars::*;

pub const NATIVE_CAPTURE_PROCESS_SCHEMA_V1: u16 = 1;
pub const MAX_NATIVE_CAPTURE_PROCESS_FRAME_BYTES: usize = 65_536;

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(transparent)]
pub struct NativeCaptureDecisionWireV1 {
    #[serde(with = "learning::NativeDecision")]
    pub original: NativeTerminalDecisionV1,
}

/// One already signed Generator intent, submitted explicitly before capture.
/// The actual run snapshot is read from Agentd; it is never supplied as authority
/// by this request. Keeping these exact bytes permits read-only reconciliation.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct NativeCaptureDecisionAdmissionV1 {
    pub agent_id: AgentId,
    pub spawn_generation: u64,
    #[serde(with = "digest")]
    pub ledger_binding: Digest32,
    #[serde(with = "id")]
    pub run_id: StableId,
    pub handoff_revision: u64,
    #[serde(with = "digest")]
    pub context_digest: Digest32,
    #[serde(with = "digest")]
    pub envelope_digest: Digest32,
    pub policy_id: String,
    pub decision: NativeCaptureDecisionWireV1,
    pub deadline_ms: u64,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct NativeCaptureTrustWireV1 {
    #[serde(with = "trust::Root")]
    pub root: LearningTrustRootV1,
    #[serde(with = "trust::SignedDistribution")]
    pub signed: SignedLearningTrustDistributionV1,
}

/// Exact pre-dispatch intent. It allocates no terminal operation or ledger row.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct NativeCapturePreflightV1 {
    pub agent_id: AgentId,
    pub spawn_generation: u64,
    #[serde(with = "id")]
    pub operation_id: StableId,
    #[serde(with = "id")]
    pub run_id: StableId,
    pub handoff_revision: u64,
    #[serde(with = "digest")]
    pub context_digest: Digest32,
    #[serde(with = "digest")]
    pub envelope_digest: Digest32,
    #[serde(with = "digest")]
    pub native_payload_digest: Digest32,
    pub model: String,
    pub policy_id: String,
    pub decision: NativeCaptureDecisionWireV1,
    #[serde(with = "id")]
    pub observer_principal: StableId,
    #[serde(with = "digest")]
    pub observer_endpoint_digest: Digest32,
    pub deadline_ms: u64,
}

/// Readback of one bounded current-owner admission. This is not an append grant;
/// a restart loses it and Commit still rechecks all original live authorities.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct NativeCapturePreflightReceiptV1 {
    #[serde(with = "digest")]
    pub owner_binding: Digest32,
    #[serde(with = "digest")]
    pub request_digest: Digest32,
    #[serde(with = "digest")]
    pub admission_digest: Digest32,
    pub deadline_ms: u64,
}

#[derive(Serialize, Deserialize)]
#[serde(tag = "operation", rename_all = "snake_case", deny_unknown_fields)]
pub(crate) enum Request {
    AdmitDecision {
        request: Box<NativeCaptureDecisionAdmissionV1>,
    },
    HistoricalDecision {
        #[serde(with = "digest")]
        ledger_binding: Digest32,
        decision: NativeCaptureDecisionWireV1,
    },
    Preflight {
        request: Box<NativeCapturePreflightV1>,
    },
    Prepare {
        admission: NativeCapturePreflightReceiptV1,
        #[serde(with = "observation::Observation")]
        observation: NativeTerminalObservationV1,
    },
    Historical {
        #[serde(with = "digest")]
        ledger_binding: Digest32,
        #[serde(with = "digest")]
        predecessor: Digest32,
        signed: NativeTerminalSignedOutcomeWireV1,
    },
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Commit {
    #[serde(with = "digest")]
    pub request_digest: Digest32,
    pub signed: NativeTerminalSignedOutcomeWireV1,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Packet<T> {
    pub schema: u16,
    #[serde(with = "digest")]
    pub owner_binding: Digest32,
    #[serde(with = "digest")]
    pub request_digest: Digest32,
    pub value: T,
}

#[derive(Serialize, Deserialize)]
#[serde(tag = "state", rename_all = "snake_case", deny_unknown_fields)]
pub(crate) enum Reply {
    Preflight {
        receipt: NativeCapturePreflightReceiptV1,
    },
    Prepared {
        binding_bytes: Vec<u8>,
        #[serde(with = "digest")]
        ledger_binding: Digest32,
        #[serde(with = "digest")]
        predecessor: Digest32,
    },
    Appended {
        #[serde(with = "learning::Append")]
        receipt: AppendReceipt,
    },
    CommittedUnacknowledged {
        #[serde(with = "learning::Append")]
        receipt: AppendReceipt,
    },
    Historical {
        #[serde(with = "learning::History")]
        receipt: HistoricalAppendReceiptV1,
    },
    NoReceiptObserved,
    Refused {
        reason: String,
    },
}

pub(crate) fn request_digest(request: &Request) -> Result<Digest32, serde_json::Error> {
    Ok(Digest32::of_parts(&[
        b"hepta.native-capture.process-request.v1\0",
        &serde_json::to_vec(request)?,
    ]))
}
