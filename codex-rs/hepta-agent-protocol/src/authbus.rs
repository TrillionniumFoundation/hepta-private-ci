use serde::Deserialize;
use serde::Serialize;

/// The only AuthBus payload admitted by the Agentd text profile. The signature
/// covers the canonical JSON of this struct and the host-derived owner/route.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct AuthBusTextBody {
    pub spawn_generation: u64,
    pub thread_id: String,
    pub text: String,
}

/// Signed text ingress; contains no issuer registration or effect authority.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct AuthBusTextIngress {
    pub issuer_id: String,
    pub key_epoch: u64,
    pub message_id: String,
    pub sequence: u64,
    pub expires_at_ms: u64,
    pub signature_hex: String,
    pub body: AuthBusTextBody,
}

/// Product-bounded structured objective body admitted by Agentd. The signed
/// source JSON is intentionally capped below the generic compiler ceiling so a
/// complete request remains inside the local control-frame bound.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct AuthBusObjectiveBody {
    pub spawn_generation: u64,
    pub run_id: String,
    pub objective_revision: u64,
    pub source_envelope_json: String,
    pub runtime_body_digest: String,
    pub preference_state_digest: String,
    pub model_tuple_digest: String,
    pub prompt_registry_digest: String,
    pub artifact_set_digest: String,
    pub authority_epoch: u64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub frozen_credit_v1: Option<crate::frozen_credit::FrozenCreditBatchV1>,
}

impl AuthBusObjectiveBody {
    pub const MAX_SOURCE_ENVELOPE_JSON_BYTES: usize = 32 * 1024;
    pub const MAX_CANONICAL_BODY_JSON_BYTES: usize = 48 * 1024;
}

/// Signed objective ingress. The signature covers the body plus the
/// host-derived owner and objective route; it carries no effect authority.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct AuthBusObjectiveIngress {
    pub issuer_id: String,
    pub key_epoch: u64,
    pub message_id: String,
    pub sequence: u64,
    pub expires_at_ms: u64,
    pub signature_hex: String,
    pub body: AuthBusObjectiveBody,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ObjectiveRunAdmission {
    pub run_id: String,
    pub objective_digest: String,
    pub hard_constraint_digest: String,
    pub publication_digest: String,
    pub chain_digest: String,
    pub disposition: String,
    pub idempotent: bool,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub frozen_credit_preview_v1: Option<crate::frozen_credit::FrozenCreditPreviewV1>,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
pub enum ObjectiveStartOutcome {
    Admitted {
        receipt: ObjectiveRunAdmission,
    },
    Conflict {
        run_id: String,
        conflict_digest: String,
    },
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum AuthBusTextState {
    Queued,
    Leased,
    /// The existing Core queue confirmed this exact client ID and payload.
    /// This is not a model-completion or external-effect receipt.
    QueueAccepted,
    Expired,
    Quarantined,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct AuthBusTextStatus {
    pub delivery_id: String,
    pub state: AuthBusTextState,
    pub delivery_attempts: u32,
    pub queue_receipt_digest: Option<String>,
}

/// Runtime binding from one admitted checkpointed record. It is not a retained
/// default RunStart frame and does not grant external-effect authority.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ObjectiveRunExecutionBinding {
    pub request_digest: String,
    pub objective_digest: String,
    pub body_digest: String,
    pub artifact_set_digest: String,
    pub authority_epoch: u64,
    pub generation: u64,
    pub fence_digest: String,
    pub deadline_ms: u64,
}

/// Explicit compatibility response. The current admission wire remains nested
/// and unchanged, including its optional frozen-credit preview field.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct CheckpointedObjectiveRunAdmission {
    pub admission: ObjectiveRunAdmission,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub execution: Option<ObjectiveRunExecutionBinding>,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
pub enum CheckpointedObjectiveStartOutcome {
    Admitted {
        receipt: Box<CheckpointedObjectiveRunAdmission>,
    },
    Conflict {
        run_id: String,
        conflict_digest: String,
    },
}
