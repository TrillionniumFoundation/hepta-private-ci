//! Explicit Unix wall-clock bridge; signed timestamps are never rescaled.

use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::LedgerSnapshot;

use crate::IndependentEvaluationBundleV1;
use crate::LongitudinalTimeEvidenceV1;
use crate::MetricRoleContractV2;
use crate::PreparedSelfEvolutionSelectionV1;
use crate::SelfEvolutionSelectionError;
use crate::SelfEvolutionSelectionPolicyV1;
use crate::SelfEvolutionSelectionRequestV1;
use crate::SignedEvaluationEvidenceV1;
use crate::self_evolution_selection::prepare_self_evolution_selection_with_times_v1;

/// Two resolutions of one host-supplied Unix wall-clock sample. This value
/// grants no clock, signer or evaluation authority. The private representation
/// guarantees unix_micros / 1_000 == unix_millis without a second clock read.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct SelfEvolutionUnixTimeV1 {
    unix_micros: u64,
}

impl SelfEvolutionUnixTimeV1 {
    /// A native caller passes one SystemTime::now() immediately before checking
    /// evidence. Sub-microsecond precision is discarded; the microsecond phase
    /// within each millisecond is retained. Pre-epoch/overflow values fail.
    pub fn from_system_time(sample: SystemTime) -> Result<Self, SelfEvolutionSelectionError> {
        let elapsed = sample
            .duration_since(UNIX_EPOCH)
            .map_err(|_| SelfEvolutionSelectionError::Arithmetic)?;
        let unix_micros = u64::try_from(elapsed.as_micros())
            .map_err(|_| SelfEvolutionSelectionError::Arithmetic)?;
        Ok(Self { unix_micros })
    }

    #[must_use]
    pub const fn unix_millis(self) -> u64 {
        self.unix_micros / 1_000
    }

    #[must_use]
    pub const fn unix_micros(self) -> u64 {
        self.unix_micros
    }
}

/// Admit a native millisecond ledger dataset with independently configured
/// Unix-microsecond evaluation trust. Dataset producer credentials, outcome
/// watermarks and the dataset digest remain byte-for-byte unchanged. Evaluation
/// principals, signatures, frozen time, observed windows and selector follow-up
/// all retain their existing microsecond contract. Different clock sources
/// (Memory grant seconds, task ticks, model horizons) are not converted here.
#[allow(clippy::too_many_arguments)]
pub fn prepare_self_evolution_selection_from_millisecond_ledger_v1(
    policy: &SelfEvolutionSelectionPolicyV1,
    request: SelfEvolutionSelectionRequestV1,
    evaluation_bundle: IndependentEvaluationBundleV1,
    metric_roles: Vec<MetricRoleContractV2>,
    evaluation_evidence: &SignedEvaluationEvidenceV1,
    longitudinal_time: &LongitudinalTimeEvidenceV1,
    dataset_receipt: &DatasetSnapshotReceiptV3,
    ledger_snapshot: &LedgerSnapshot,
    evaluation_verifier: &LearningEvidenceVerifierV1,
    time: SelfEvolutionUnixTimeV1,
) -> Result<PreparedSelfEvolutionSelectionV1, SelfEvolutionSelectionError> {
    prepare_self_evolution_selection_with_times_v1(
        policy,
        request,
        evaluation_bundle,
        metric_roles,
        evaluation_evidence,
        longitudinal_time,
        dataset_receipt,
        ledger_snapshot,
        evaluation_verifier,
        time.unix_millis(),
        time.unix_micros(),
    )
}
