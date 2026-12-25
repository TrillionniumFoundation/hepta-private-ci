//! Lossless private Outcome and append-identity persistence.
use codex_hepta_learning_ledger::AppendDisposition;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::LogicalSequence;
use serde::Deserialize;
use serde::Serialize;

use super::super::AgentdPromptRuntimeError as Error;
use super::super::parse_id;
use super::signed::StoredPrincipal;

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct StoredOutcome {
    record_id: String,
    outcome_id: String,
    episode_id: String,
    observer: StoredPrincipal,
    observed_at: Option<u64>,
    value_raw: Option<i64>,
    unit_profile_digest: [u8; 32],
    support_digest: [u8; 32],
    latest_observable_at: u64,
    expected_delay_profile_digest: [u8; 32],
    terminality: u8,
    censoring_reason: Option<String>,
    correction_predecessor: Option<String>,
    finalized_at: Option<u64>,
}

impl From<&AuthenticatedOutcomeV1> for StoredOutcome {
    fn from(v: &AuthenticatedOutcomeV1) -> Self {
        Self {
            record_id: v.record_id.to_string(),
            outcome_id: v.outcome_id.to_string(),
            episode_id: v.episode_id.to_string(),
            observer: (&v.observer).into(),
            observed_at: v.observed_at,
            value_raw: v.value.map(FixedQ32::raw),
            unit_profile_digest: v.unit_profile_digest.into_array(),
            support_digest: v.support_digest.into_array(),
            latest_observable_at: v.watermark.latest_observable_at,
            expected_delay_profile_digest: v.watermark.expected_delay_profile_digest.into_array(),
            terminality: match v.watermark.terminality {
                OutcomeTerminalityV1::Pending => 0,
                OutcomeTerminalityV1::Censored => 1,
                OutcomeTerminalityV1::Terminal => 2,
            },
            censoring_reason: v
                .watermark
                .censoring_reason
                .as_ref()
                .map(ToString::to_string),
            correction_predecessor: v
                .watermark
                .correction_predecessor
                .as_ref()
                .map(ToString::to_string),
            finalized_at: v.watermark.finalized_at,
        }
    }
}

impl StoredOutcome {
    pub(super) fn restore(&self) -> Result<AuthenticatedOutcomeV1, Error> {
        Ok(AuthenticatedOutcomeV1 {
            record_id: parse_id(self.record_id.clone())?,
            outcome_id: parse_id(self.outcome_id.clone())?,
            episode_id: parse_id(self.episode_id.clone())?,
            observer: self.observer.restore()?,
            observed_at: self.observed_at,
            value: self.value_raw.map(FixedQ32::from_raw),
            unit_profile_digest: Digest32::from_array(self.unit_profile_digest),
            support_digest: Digest32::from_array(self.support_digest),
            watermark: OutcomeWatermarkV1 {
                latest_observable_at: self.latest_observable_at,
                expected_delay_profile_digest: Digest32::from_array(
                    self.expected_delay_profile_digest,
                ),
                terminality: match self.terminality {
                    0 => OutcomeTerminalityV1::Pending,
                    1 => OutcomeTerminalityV1::Censored,
                    2 => OutcomeTerminalityV1::Terminal,
                    _ => return Err(Error::CorruptState),
                },
                censoring_reason: self.censoring_reason.clone().map(parse_id).transpose()?,
                correction_predecessor: self
                    .correction_predecessor
                    .clone()
                    .map(parse_id)
                    .transpose()?,
                finalized_at: self.finalized_at,
            },
        })
    }
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct StoredAppend {
    disposition: u8,
    sequence: u64,
    event_digest: [u8; 32],
    chain_digest: [u8; 32],
}

impl From<&AppendReceipt> for StoredAppend {
    fn from(v: &AppendReceipt) -> Self {
        Self {
            disposition: match v.disposition {
                AppendDisposition::Appended => 0,
                AppendDisposition::IdempotentReplay => 1,
            },
            sequence: v.sequence.get(),
            event_digest: v.event_digest.into_array(),
            chain_digest: v.chain_digest.into_array(),
        }
    }
}

impl StoredAppend {
    pub(super) fn restore(&self) -> Result<AppendReceipt, Error> {
        if self.event_digest == [0; 32] || self.chain_digest == [0; 32] {
            return Err(Error::CorruptState);
        }
        Ok(AppendReceipt {
            disposition: match self.disposition {
                0 => AppendDisposition::Appended,
                1 => AppendDisposition::IdempotentReplay,
                _ => return Err(Error::CorruptState),
            },
            sequence: LogicalSequence::new(self.sequence).map_err(|_| Error::CorruptState)?,
            event_digest: Digest32::from_array(self.event_digest),
            chain_digest: Digest32::from_array(self.chain_digest),
        })
    }
}
