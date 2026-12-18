//! Lossless wire claims for native capture recovery. Decoding verifies shape,
//! not signatures, current permission, an append, or a physical observation.

use codex_hepta_contracts::AgentId;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use super::NativeTerminalBoundaryV1;
use super::NativeTerminalCaptureBindingV1;
use super::NativeTerminalObservationV1;
use super::NativeTerminalPhysicalStatusV1;
use super::NativeTerminalRunBindingV1;
use super::SignedNativeTerminalOutcomeV1;
use super::native_terminal_capture_payload_v1;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeTerminalSignedOutcomeWireV1 {
    outcome: NativeObserverOutcomeWireV1,
    outcome_evidence: NativeObserverEvidenceWireV1,
    relation_evidence: NativeObserverEvidenceWireV1,
}

impl NativeTerminalSignedOutcomeWireV1 {
    pub fn from_signed(value: &SignedNativeTerminalOutcomeV1) -> Self {
        Self {
            outcome: NativeObserverOutcomeWireV1::from_outcome(&value.outcome),
            outcome_evidence: NativeObserverEvidenceWireV1::from_evidence(&value.outcome_evidence),
            relation_evidence: NativeObserverEvidenceWireV1::from_evidence(
                &value.relation_evidence,
            ),
        }
    }

    pub fn into_signed(self) -> Result<SignedNativeTerminalOutcomeV1> {
        Ok(SignedNativeTerminalOutcomeV1 {
            outcome: self.outcome.into_outcome()?,
            outcome_evidence: self.outcome_evidence.into_evidence()?,
            relation_evidence: self.relation_evidence.into_evidence()?,
        })
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct NativeObserverPrincipalWireV1 {
    principal_id: String,
    credential_chain_digest: String,
    signing_key_digest: String,
    scope_digest: String,
    authority_epoch: u64,
    authenticated_at: u64,
    expires_at: u64,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
enum NativeObserverTerminalityWireV1 {
    Pending,
    Censored,
    Terminal,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct NativeObserverWatermarkWireV1 {
    latest_observable_at: u64,
    expected_delay_profile_digest: String,
    terminality: NativeObserverTerminalityWireV1,
    censoring_reason: Option<String>,
    correction_predecessor: Option<String>,
    finalized_at: Option<u64>,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct NativeObserverOutcomeWireV1 {
    record_id: String,
    outcome_id: String,
    episode_id: String,
    observer: NativeObserverPrincipalWireV1,
    observed_at: Option<u64>,
    pub value_q32_raw: Option<i64>,
    unit_profile_digest: String,
    support_digest: String,
    watermark: NativeObserverWatermarkWireV1,
}

impl NativeObserverOutcomeWireV1 {
    fn from_outcome(value: &AuthenticatedOutcomeV1) -> Self {
        let principal = &value.observer;
        let watermark = &value.watermark;
        Self {
            record_id: value.record_id.to_string(),
            outcome_id: value.outcome_id.to_string(),
            episode_id: value.episode_id.to_string(),
            observer: NativeObserverPrincipalWireV1 {
                principal_id: principal.principal_id.to_string(),
                credential_chain_digest: principal.credential_chain_digest.to_string(),
                signing_key_digest: principal.signing_key_digest.to_string(),
                scope_digest: principal.scope_digest.to_string(),
                authority_epoch: principal.authority_epoch,
                authenticated_at: principal.authenticated_at,
                expires_at: principal.expires_at,
            },
            observed_at: value.observed_at,
            value_q32_raw: value.value.map(FixedQ32::raw),
            unit_profile_digest: value.unit_profile_digest.to_string(),
            support_digest: value.support_digest.to_string(),
            watermark: NativeObserverWatermarkWireV1 {
                latest_observable_at: watermark.latest_observable_at,
                expected_delay_profile_digest: watermark.expected_delay_profile_digest.to_string(),
                terminality: match watermark.terminality {
                    OutcomeTerminalityV1::Pending => NativeObserverTerminalityWireV1::Pending,
                    OutcomeTerminalityV1::Censored => NativeObserverTerminalityWireV1::Censored,
                    OutcomeTerminalityV1::Terminal => NativeObserverTerminalityWireV1::Terminal,
                },
                censoring_reason: watermark.censoring_reason.as_ref().map(ToString::to_string),
                correction_predecessor: watermark
                    .correction_predecessor
                    .as_ref()
                    .map(ToString::to_string),
                finalized_at: watermark.finalized_at,
            },
        }
    }

    fn into_outcome(self) -> Result<AuthenticatedOutcomeV1> {
        let principal = self.observer;
        let watermark = self.watermark;
        Ok(AuthenticatedOutcomeV1 {
            record_id: StableId::new(self.record_id)?,
            outcome_id: StableId::new(self.outcome_id)?,
            episode_id: StableId::new(self.episode_id)?,
            observer: AuthenticatedPrincipalV1 {
                principal_id: StableId::new(principal.principal_id)?,
                credential_chain_digest: principal.credential_chain_digest.parse()?,
                signing_key_digest: principal.signing_key_digest.parse()?,
                scope_digest: principal.scope_digest.parse()?,
                authority_epoch: principal.authority_epoch,
                authenticated_at: principal.authenticated_at,
                expires_at: principal.expires_at,
            },
            observed_at: self.observed_at,
            value: self.value_q32_raw.map(FixedQ32::from_raw),
            unit_profile_digest: self.unit_profile_digest.parse()?,
            support_digest: self.support_digest.parse()?,
            watermark: OutcomeWatermarkV1 {
                latest_observable_at: watermark.latest_observable_at,
                expected_delay_profile_digest: watermark.expected_delay_profile_digest.parse()?,
                terminality: match watermark.terminality {
                    NativeObserverTerminalityWireV1::Pending => OutcomeTerminalityV1::Pending,
                    NativeObserverTerminalityWireV1::Censored => OutcomeTerminalityV1::Censored,
                    NativeObserverTerminalityWireV1::Terminal => OutcomeTerminalityV1::Terminal,
                },
                censoring_reason: watermark.censoring_reason.map(StableId::new).transpose()?,
                correction_predecessor: watermark
                    .correction_predecessor
                    .map(StableId::new)
                    .transpose()?,
                finalized_at: watermark.finalized_at,
            },
        })
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct NativeObserverEvidenceWireV1 {
    evidence_id: String,
    principal_id: String,
    role: String,
    trust_digest: String,
    scope_digest: String,
    objective_digest: String,
    authority_epoch: u64,
    issued_at: u64,
    expires_at: u64,
    payload_digest: String,
    signature: Vec<u8>,
}

impl NativeObserverEvidenceWireV1 {
    fn from_evidence(value: &SignedLearningEvidenceV1) -> Self {
        Self {
            evidence_id: value.evidence_id.to_string(),
            principal_id: value.principal_id.to_string(),
            role: match value.role {
                LearningEvidenceRoleV1::Observer => "observer",
                _ => "invalid-non-observer",
            }
            .to_string(),
            trust_digest: value.trust_digest.to_string(),
            scope_digest: value.scope_digest.to_string(),
            objective_digest: value.objective_digest.to_string(),
            authority_epoch: value.authority_epoch,
            issued_at: value.issued_at,
            expires_at: value.expires_at,
            payload_digest: value.payload_digest.to_string(),
            signature: value.signature.to_vec(),
        }
    }

    fn into_evidence(self) -> Result<SignedLearningEvidenceV1> {
        if self.role != "observer" {
            return Err("native capture requires Observer evidence".into());
        }
        Ok(SignedLearningEvidenceV1 {
            evidence_id: StableId::new(self.evidence_id)?,
            principal_id: StableId::new(self.principal_id)?,
            role: LearningEvidenceRoleV1::Observer,
            trust_digest: self.trust_digest.parse()?,
            scope_digest: self.scope_digest.parse()?,
            objective_digest: self.objective_digest.parse()?,
            authority_epoch: self.authority_epoch,
            issued_at: self.issued_at,
            expires_at: self.expires_at,
            payload_digest: self.payload_digest.parse()?,
            signature: self.signature.as_slice().try_into()?,
        })
    }
}

/// Read the existing v1 canonical payload without creating a preparation token.
/// Re-encoding must match exactly, so trailing bytes and alternate tags fail.
pub fn decode_native_terminal_capture_payload_v1(
    bytes: &[u8],
) -> Result<NativeTerminalCaptureBindingV1> {
    let prefix = b"hepta.agentd.native-terminal-capture.v1\0";
    if bytes.len() > 4096 || !bytes.starts_with(prefix) {
        return Err("invalid native capture payload version or bound".into());
    }
    let mut input = Decoder(&bytes[prefix.len()..]);
    let strings: Vec<String> = (0..12).map(|_| input.string()).collect::<Result<_>>()?;
    let [
        agent,
        run,
        operation,
        thread,
        turn,
        model,
        provider,
        decision,
        owner,
        consumer,
        artifact,
        scope,
    ]: [String; 12] = strings.try_into().map_err(|_| "capture string shape")?;
    let digests: Vec<Digest32> = (0..14).map(|_| input.digest()).collect::<Result<_>>()?;
    let [
        context,
        envelope,
        payload,
        request,
        admission,
        correlation,
        output,
        fence,
        event,
        support,
        snapshot,
        policy,
        source,
        workspace,
    ]: [Digest32; 14] = digests.try_into().map_err(|_| "capture digest shape")?;
    let numbers: Vec<u64> = (0..7).map(|_| input.number()).collect::<Result<_>>()?;
    let [
        spawn,
        handoff,
        terminal,
        generation,
        epoch,
        deadline,
        revision,
    ]: [u64; 7] = numbers.try_into().map_err(|_| "capture number shape")?;
    let output_tokens = match input.byte()? {
        0 => None,
        1 => Some(input.number()?),
        _ => return Err("invalid capture token option".into()),
    };
    let physical_status = match input.byte()? {
        0 => NativeTerminalPhysicalStatusV1::Completed,
        1 => NativeTerminalPhysicalStatusV1::Failed,
        2 => NativeTerminalPhysicalStatusV1::Interrupted,
        _ => return Err("invalid capture physical tag".into()),
    };
    let boundary = match input.byte()? {
        0 => NativeTerminalBoundaryV1::Succeeded,
        1 => NativeTerminalBoundaryV1::Failed,
        2 => NativeTerminalBoundaryV1::Cancelled,
        3 => NativeTerminalBoundaryV1::TimedOut,
        4 => NativeTerminalBoundaryV1::Quarantined,
        5 => NativeTerminalBoundaryV1::Indeterminate,
        6 => NativeTerminalBoundaryV1::Interrupted,
        _ => return Err("invalid capture boundary tag".into()),
    };
    if !input.0.is_empty() {
        return Err("trailing native capture bytes".into());
    }
    let value = NativeTerminalCaptureBindingV1 {
        observation: NativeTerminalObservationV1 {
            agent_id: AgentId::parse(&agent)?,
            spawn_generation: spawn,
            run_id: StableId::new(run)?,
            handoff_revision: handoff,
            context_digest: context,
            envelope_digest: envelope,
            operation_id: StableId::new(operation)?,
            native_payload_digest: payload,
            thread_id: StableId::new(thread)?,
            turn_id: StableId::new(turn)?,
            model,
            model_provider: provider,
            codex_request_digest: request,
            source_admission_digest: admission,
            correlation_digest: correlation,
            output_digest: output,
            output_tokens,
            physical_status,
            boundary,
        },
        run: NativeTerminalRunBindingV1 {
            terminal_revision: terminal,
            generation,
            authority_epoch: epoch,
            fence_digest: fence,
            deadline_ms: deadline,
        },
        decision_record_id: StableId::new(decision)?,
        decision_event_digest: event,
        decision_support_digest: support,
        decision_snapshot_digest: snapshot,
        source_owner: AgentId::parse(&owner)?,
        source_policy_id: policy,
        source_policy_revision: revision,
        source_support_digest: source,
        consumer: AgentId::parse(&consumer)?,
        consumer_workspace_digest: workspace,
        parameter_scope: scope,
        artifact_consumer: AgentId::parse(&artifact)?,
    };
    if native_terminal_capture_payload_v1(&value)? != bytes {
        return Err("noncanonical native capture payload".into());
    }
    Ok(value)
}

struct Decoder<'a>(&'a [u8]);

impl Decoder<'_> {
    fn take(&mut self, length: usize) -> Result<&[u8]> {
        if length > self.0.len() {
            return Err("incomplete native capture payload".into());
        }
        let (value, rest) = self.0.split_at(length);
        self.0 = rest;
        Ok(value)
    }

    fn byte(&mut self) -> Result<u8> {
        Ok(self.take(/*length*/ 1)?[0])
    }
    fn number(&mut self) -> Result<u64> {
        Ok(u64::from_be_bytes(self.take(/*length*/ 8)?.try_into()?))
    }
    fn digest(&mut self) -> Result<Digest32> {
        Ok(Digest32::from_array(self.take(/*length*/ 32)?.try_into()?))
    }

    fn string(&mut self) -> Result<String> {
        let length = usize::try_from(self.number()?)?;
        if length == 0 || length > 256 {
            return Err("native capture string bound".into());
        }
        Ok(std::str::from_utf8(self.take(length)?)?.to_string())
    }
}
