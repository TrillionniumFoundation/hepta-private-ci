//! Original millisecond credentials joined to the V4 microsecond window proof.
//! The private wrapper prevents passing a millisecond token into an untyped V1
//! consumer. Original signed fields and the V1 selection payload stay unchanged;
//! that payload commits the distinct V4 evaluation authentication digest.

use super::*;
use crate::SignedEvaluationDecisionV1;
use crate::UnixMillisecondsV1;

pub(super) enum SelectionClockV2 {
    OriginalMicros(u64),
    OriginalMillis(UnixMillisecondsV1),
}

impl SelectionClockV2 {
    pub(super) fn original_now(&self) -> u64 {
        match self {
            Self::OriginalMicros(now) => *now,
            Self::OriginalMillis(now) => now.0,
        }
    }

    #[allow(clippy::too_many_arguments)]
    pub(super) fn evaluate(
        self,
        bundle: IndependentEvaluationBundleV1,
        roles: Vec<MetricRoleContractV2>,
        evidence: &SignedEvaluationEvidenceV1,
        timing: &LongitudinalTimeEvidenceV1,
        minimum_window_micros: u64,
        verifier: &LearningEvidenceVerifierV1,
    ) -> Result<(SignedEvaluationDecisionV1, Vec<u8>), SignedEvaluationError> {
        match self {
            Self::OriginalMicros(now) => {
                let payload = crate::longitudinal_evaluation_signing_payload_v3(
                    &bundle, &roles, timing, minimum_window_micros,
                )?;
                let decision = crate::decide_with_signed_longitudinal_evidence_v3(
                    bundle, roles, evidence, timing, minimum_window_micros, verifier, now,
                )?;
                Ok((decision, payload))
            }
            Self::OriginalMillis(now) => {
                let payload = crate::longitudinal_evaluation_signing_payload_v4_unix_millis(
                    &bundle, &roles, timing, minimum_window_micros,
                )?;
                let decision = crate::longitudinal_time_ms::decide_with_signed_longitudinal_evidence_v4_unix_millis(
                    bundle, roles, evidence, timing, minimum_window_micros, verifier, now,
                )?;
                Ok((decision, payload))
            }
        }
    }
}

#[derive(Debug)]
pub struct PreparedSelfEvolutionSelectionUnixMillisV2(PreparedSelfEvolutionSelectionV1);

impl PreparedSelfEvolutionSelectionUnixMillisV2 {
    pub fn receipt(&self) -> &SelfEvolutionSelectionReceiptV1 { self.0.receipt() }
    /// Original evaluation actors remain current until the separate selector
    /// signs. The actual Dataset/source owners still need their own live gate.
    pub fn revalidate_current(&self,verifier:&LearningEvidenceVerifierV1,now:UnixMillisecondsV1)
        -> Result<(),SelfEvolutionSelectionError> {
        now.checked_microseconds().map_err(SignedEvaluationError::from)?;
        for actor in [&self.0.generator,&self.0.evaluator,&self.0.observer] {
            actor.revalidate_current(verifier,now.0)?;
        }Ok(())
    }
}

/// No conversion to the untyped token, deserialization, or authority upgrade.
#[derive(Debug)]
pub struct VerifiedSelfEvolutionSelectionUnixMillisV2(VerifiedSelfEvolutionSelectionV1);

impl VerifiedSelfEvolutionSelectionUnixMillisV2 {
    pub fn receipt(&self) -> &SelfEvolutionSelectionReceiptV1 { self.0.receipt() }
    pub fn selection_digest(&self) -> Digest32 { self.0.selection_digest() }

    pub fn revalidate_current(
        &self,
        verifier: &LearningEvidenceVerifierV1,
        now: UnixMillisecondsV1,
    ) -> Result<(), SelfEvolutionSelectionError> {
        now.checked_microseconds().map_err(SignedEvaluationError::from)?;
        self.0.selector.revalidate_current(verifier, now.0)?;
        for actor in &self.0.evaluation_actors {
            actor.revalidate_current(verifier, now.0)?;
        }
        self.0.revalidate_current(verifier, now.0)
    }
}

/// `verifier`, the original ledger producer credentials, and every evidence
/// timestamp must belong to the host's original Unix-millisecond domain.
/// Observed windows and the minimum window remain microseconds. All original
/// ledger projection, longitudinal, statistical, and role gates still apply.
#[allow(clippy::too_many_arguments)]
pub fn prepare_self_evolution_selection_v2_unix_millis(
    policy: &SelfEvolutionSelectionPolicyV1,
    request: SelfEvolutionSelectionRequestV1,
    evaluation_bundle: IndependentEvaluationBundleV1,
    metric_roles: Vec<MetricRoleContractV2>,
    evaluation_evidence: &SignedEvaluationEvidenceV1,
    longitudinal_time: &LongitudinalTimeEvidenceV1,
    dataset_receipt: &DatasetSnapshotReceiptV3,
    ledger_snapshot: &LedgerSnapshot,
    verifier: &LearningEvidenceVerifierV1,
    now: UnixMillisecondsV1,
) -> Result<PreparedSelfEvolutionSelectionUnixMillisV2, SelfEvolutionSelectionError> {
    prepare_with_clock(
        policy, request, evaluation_bundle, metric_roles, evaluation_evidence,
        longitudinal_time, dataset_receipt, ledger_snapshot, verifier,
        SelectionClockV2::OriginalMillis(now),
    ).map(PreparedSelfEvolutionSelectionUnixMillisV2)
}

/// The selector signs `selection_signing_payload_v1(prepared.receipt())`, which
/// binds the V4 authentication digest. Its issued/expiry fields remain ms.
pub fn admit_self_evolution_selection_v2_unix_millis(
    prepared: PreparedSelfEvolutionSelectionUnixMillisV2,
    selector_evidence: &SignedLearningEvidenceV1,
    verifier: &LearningEvidenceVerifierV1,
    now: UnixMillisecondsV1,
) -> Result<VerifiedSelfEvolutionSelectionUnixMillisV2, SelfEvolutionSelectionError> {
    prepared.revalidate_current(verifier,now)?;
    let selected = VerifiedSelfEvolutionSelectionUnixMillisV2(
        admit_self_evolution_selection_v1(prepared.0, selector_evidence, verifier, now.0)?,
    );
    selected.revalidate_current(verifier, now)?;
    Ok(selected)
}
