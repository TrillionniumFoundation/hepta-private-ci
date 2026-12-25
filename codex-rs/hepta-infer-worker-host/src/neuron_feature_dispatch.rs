//! One-use Neuron dispatch through actual current owners.
//!
//! The actual FinalUse owner consumes its opaque token and holds its existing
//! active-effect fence. The existing Worker performs its complete current
//! admission/memory checks and invokes the explicit metered Driver once.
//! A diagnostic, recovered journal record or P5 intent receipt is not accepted
//! as execution authority. This module creates no issuer, model or quota owner.

use std::panic::AssertUnwindSafe;
use std::panic::catch_unwind;
use std::time::Instant;

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseError;
use codex_hepta_contracts::VerifiedUseToken;
use codex_hepta_contracts::VerifiedUseTokenWitnessV1;
use codex_hepta_contracts::effect_final_use_with_witness;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::Error as ControlError;
use codex_hepta_infer_core::durable_control::neuron::NeuronFeatureNoEffectReasonV1;
use codex_hepta_infer_core::durable_control::neuron::NeuronFeaturePreEffectAbortTokenV1;
use codex_hepta_infer_core::durable_control::neuron::NeuronFeatureRecordV1;
use codex_hepta_ndu::NduAuthenticatedOwnerV1;
use codex_hepta_ndu::NduCurrentProjectionV1;
use codex_hepta_ndu::NduOwnerError;

use crate::model_worker::Error as WorkerError;
use crate::model_worker::InferenceWorker;
use crate::model_worker::MeteredNeuronFeatureDriver;
use crate::model_worker::ModelDriver;

use super::NeuronFeatureClaimEvidenceV1;
use super::NeuronFeatureIntentError;
use super::NeuronFeatureIntentPlanV1;

/// A checked signing plan. It is not a live effect capability and cannot
/// recreate a consumed Dispatching record. Every execution rechecks the same
/// actual journal, Worker and NDU proof rather than trusting this cached check.
/// The declared owner_revision and quota ceiling are retained signed inputs,
/// not proof of an independent quota pool or a live external assignment owner.
/// The embedding host must keep that separate reservation unresolved until
/// its actual usage/settlement contract is satisfied.
#[derive(Debug)]
pub struct CurrentNeuronFeatureAssignmentV1 {
    intent: NeuronFeatureIntentPlanV1,
    // Installed by read after the actual current-owner checks. It is private,
    // process-local state and is never recovered from a receipt or journal.
    time_anchor: Option<NeuronFeatureTimeAnchorV1>,
}

#[derive(Debug)]
struct NeuronFeatureTimeAnchorV1 {
    observed_unix_ms: u64,
    sampled_at: Instant,
}

impl CurrentNeuronFeatureAssignmentV1 {
    #[allow(
        clippy::result_large_err,
        reason = "Keep the public dispatch error and its complete journal and effect observations."
    )]
    pub fn read<D: ModelDriver>(
        owner: &DurableInferenceControl,
        worker: &InferenceWorker<D>,
        ndu: &NduAuthenticatedOwnerV1,
        projection: &NduCurrentProjectionV1,
        authority: &FinalUseAuthority,
        request_id: &str,
    ) -> Result<Self, NeuronFeatureDispatchErrorV1> {
        let mut assignment = Self {
            intent: NeuronFeatureIntentPlanV1::from_owner(owner, request_id)
                .map_err(intent_before)?,
            time_anchor: None,
        };
        assignment
            .require_ndu(ndu, projection)
            .map_err(ndu_before)?;
        // Capture before the clock callback: subsequent owner reads, token
        // claims, WAL sync and time spent retaining this assignment all count.
        let sampled_at = Instant::now();
        let now = authority
            .observe_authority_time_unix_ms()
            .map_err(authority_before)?;
        assignment.time_anchor = Some(NeuronFeatureTimeAnchorV1 {
            observed_unix_ms: now,
            sampled_at,
        });
        worker
            .check_neuron_feature_assignment(now, assignment.intent.retained.binding())
            .map_err(worker_before)?;
        assignment
            .intent
            .require_current(owner)
            .map_err(|error| intent_before(NeuronFeatureIntentError::Control(error)))?;
        Ok(assignment)
    }

    // Supplement every fresh owner-clock sample with elapsed process time.
    // A retained assignment cannot reuse an earlier timestamp if that source
    // pauses. Absolute time and restart trust still belong to the authority.
    fn observe_current_time(
        &self,
        authority: &FinalUseAuthority,
    ) -> Result<(u64, u64), FinalUseError> {
        let now = authority.observe_authority_time_unix_ms()?;
        let anchor = self
            .time_anchor
            .as_ref()
            .ok_or(FinalUseError::Unavailable)?;
        if now < anchor.observed_unix_ms {
            return Err(FinalUseError::Unavailable);
        }
        let elapsed = Instant::now()
            .checked_duration_since(anchor.sampled_at)
            .ok_or(FinalUseError::Unavailable)?;
        let elapsed_ms =
            u64::try_from(elapsed.as_millis()).map_err(|_| FinalUseError::Unavailable)?;
        let minimum = anchor
            .observed_unix_ms
            .checked_add(elapsed_ms)
            .ok_or(FinalUseError::Unavailable)?;
        // Keep the raw sample separate: the effect-entry guard must still
        // reject a clock that moved behind its actual admission witness.
        Ok((now, now.max(minimum)))
    }

    pub fn final_use_binding(&self) -> &FinalUseBinding {
        self.intent.final_use_binding()
    }

    pub(crate) fn retained_record(&self) -> &NeuronFeatureRecordV1 {
        &self.intent.retained
    }

    fn require_ndu(
        &self,
        owner: &NduAuthenticatedOwnerV1,
        projection: &NduCurrentProjectionV1,
    ) -> Result<(), NduOwnerError> {
        owner.revalidate_current_projection(projection)?;
        let context = self.intent.retained.binding().context();
        if context.principal_id != owner.context().principal_id.as_str()
            || context.scope_digest != owner.context().principal_scope_digest.to_string()
            || context.ndu_snapshot_digest != projection.digest().to_string()
        {
            return Err(NduOwnerError::InvalidContext(
                "Neuron assignment NDU binding",
            ));
        }
        // NDU host generation, logical Neuron generation and physical Worker
        // generation are different identities. Never compare them by name.
        Ok(())
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NeuronFeatureEffectCertaintyV1 {
    NotStarted,
    Unknown,
    TerminalObserved,
}

#[derive(Debug)]
pub enum NeuronFeatureDispatchCauseV1 {
    Intent(NeuronFeatureIntentError),
    Authority(FinalUseError),
    Ndu(NduOwnerError),
    Worker(WorkerError),
    BackendObservationUnresolved,
    LocalPanic,
}

#[derive(Debug)]
#[allow(
    clippy::large_enum_variant,
    reason = "Preserve the public by-value journal record in uncertain dispatch outcomes."
)]
pub enum NeuronFeatureJournalOutcomeV1 {
    Unchanged,
    Persisted(NeuronFeatureRecordV1),
    Failed(ControlError),
}

/// Same-call observation only. Unknown billing units remain None even with a
/// terminal receipt or a measured token count. Neither this value nor journal
/// terminality is quota settlement; no quota release/refund API is invoked.
#[derive(Debug)]
pub struct NeuronFeatureUsageObservationV1 {
    pub receipt: NeuronFeatureReceiptV1,
    pub observed_tokens: Option<u32>,
    pub observed_usage_units: Option<u64>,
}

/// A genuine observed terminal plus its successfully retained journal record.
/// Request/reservation tombstones remain occupied. This is not quota settlement
/// and is never an execution grant for a second call.
#[derive(Debug)]
pub struct NeuronFeatureDispatchResultV1 {
    pub record: NeuronFeatureRecordV1,
    pub observation: NeuronFeatureUsageObservationV1,
    pub witness: VerifiedUseTokenWitnessV1,
}

#[derive(Debug)]
pub struct NeuronFeatureDispatchErrorV1 {
    pub cause: NeuronFeatureDispatchCauseV1,
    pub effect: NeuronFeatureEffectCertaintyV1,
    pub journal: NeuronFeatureJournalOutcomeV1,
    /// Preserve actual observations on indeterminate/failed persistence;
    /// absence here means unavailable, never zero consumption.
    pub observation: Option<Box<NeuronFeatureUsageObservationV1>>,
    pub witness: Option<VerifiedUseTokenWitnessV1>,
}

impl std::fmt::Display for NeuronFeatureDispatchErrorV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl std::error::Error for NeuronFeatureDispatchErrorV1 {}

fn before(cause: NeuronFeatureDispatchCauseV1) -> NeuronFeatureDispatchErrorV1 {
    NeuronFeatureDispatchErrorV1 {
        cause,
        effect: NeuronFeatureEffectCertaintyV1::NotStarted,
        journal: NeuronFeatureJournalOutcomeV1::Unchanged,
        observation: None,
        witness: None,
    }
}
fn intent_before(error: NeuronFeatureIntentError) -> NeuronFeatureDispatchErrorV1 {
    before(NeuronFeatureDispatchCauseV1::Intent(error))
}
fn authority_before(error: FinalUseError) -> NeuronFeatureDispatchErrorV1 {
    before(NeuronFeatureDispatchCauseV1::Authority(error))
}
fn ndu_before(error: NduOwnerError) -> NeuronFeatureDispatchErrorV1 {
    before(NeuronFeatureDispatchCauseV1::Ndu(error))
}
fn worker_before(error: WorkerError) -> NeuronFeatureDispatchErrorV1 {
    before(NeuronFeatureDispatchCauseV1::Worker(error))
}

fn close_before_effect(
    owner: &mut DurableInferenceControl,
    token: NeuronFeaturePreEffectAbortTokenV1,
    reason: NeuronFeatureNoEffectReasonV1,
    cause: NeuronFeatureDispatchCauseV1,
) -> NeuronFeatureDispatchErrorV1 {
    let journal = match owner.close_neuron_feature_before_effect(token, reason) {
        Ok(record) => NeuronFeatureJournalOutcomeV1::Persisted(record),
        Err(error) => NeuronFeatureJournalOutcomeV1::Failed(error),
    };
    NeuronFeatureDispatchErrorV1 {
        cause,
        effect: NeuronFeatureEffectCertaintyV1::NotStarted,
        journal,
        observation: None,
        witness: None,
    }
}

fn retain_unresolved(
    owner: &mut DurableInferenceControl,
    record: &NeuronFeatureRecordV1,
    cause: NeuronFeatureDispatchCauseV1,
    observation: Option<NeuronFeatureUsageObservationV1>,
) -> NeuronFeatureDispatchErrorV1 {
    let journal = match record.binding().request() {
        Ok(request) => match owner
            .mark_neuron_feature_indeterminate(request.request_id.as_str(), record.revision())
        {
            Ok(record) => NeuronFeatureJournalOutcomeV1::Persisted(record),
            Err(error) => NeuronFeatureJournalOutcomeV1::Failed(error),
        },
        Err(error) => NeuronFeatureJournalOutcomeV1::Failed(error),
    };
    NeuronFeatureDispatchErrorV1 {
        cause,
        effect: NeuronFeatureEffectCertaintyV1::Unknown,
        journal,
        observation: observation.map(Box::new),
        witness: None,
    }
}

/// Use one genuine host-supplied token for this complete dedicated operation.
/// The existing authority's active-dispatch guard spans WAL intent, the single
/// synchronous Driver call and journal observation. Revocation commits retain
/// their original DispatchInProgress behavior. Panic/return releases the same
/// guard; release is not proof that an unobserved external backend terminated.
///
/// Holding the actual NDU owner borrow prevents mutation of that Rust owner.
/// Its authenticated read is revalidated, but this is not a new cross-owner
/// transaction or lease over a different authority's updates.
///
/// Grant/control validity is checked at the original active-effect entry.
/// The configured owner clock and request deadlines are checked again after
/// WAL sync, with the assignment's checked monotonic elapsed-time lower bound.
/// This does not renew a grant or create a second FinalUse entry.
/// A pre-effect refusal does not refund the token's already consumed nonce.
///
/// No production metered Driver is installed by this API. The embedding host
/// must provide an actual approved producer; a fixture count, feature width or
/// an unrelated Native AppServer/Memory receipt cannot satisfy that contract.
#[allow(
    clippy::result_large_err,
    reason = "Preserve the public dispatch error, including the same-call effect witness."
)]
pub fn dispatch_neuron_feature_with_current_owners<D: MeteredNeuronFeatureDriver>(
    owner: &mut DurableInferenceControl,
    worker: &mut InferenceWorker<D>,
    ndu: &NduAuthenticatedOwnerV1,
    projection: &NduCurrentProjectionV1,
    authority: &FinalUseAuthority,
    assignment: &CurrentNeuronFeatureAssignmentV1,
    token: VerifiedUseToken,
) -> Result<NeuronFeatureDispatchResultV1, NeuronFeatureDispatchErrorV1> {
    let intent = &assignment.intent;
    intent
        .require_current(owner)
        .map_err(|error| intent_before(NeuronFeatureIntentError::Control(error)))?;
    assignment
        .require_ndu(ndu, projection)
        .map_err(ndu_before)?;
    let (_, now) = assignment
        .observe_current_time(authority)
        .map_err(authority_before)?;
    worker
        .check_neuron_feature_assignment(now, intent.retained.binding())
        .map_err(worker_before)?;
    let claim = NeuronFeatureClaimEvidenceV1::from_token(intent, &token).map_err(intent_before)?;

    let (result, witness) =
        effect_final_use_with_witness(authority, token, &intent.expected, |entry| {
            run_inside_effect(
                owner, worker, ndu, projection, authority, assignment, &claim, entry,
            )
        })
        .map_err(authority_before)?;
    match result {
        Ok((record, observation)) => Ok(NeuronFeatureDispatchResultV1 {
            record,
            observation,
            witness,
        }),
        Err(mut error) => {
            error.witness = Some(witness);
            Err(error)
        }
    }
}

#[allow(
    clippy::result_large_err,
    clippy::too_many_arguments,
    reason = "Retain the explicit current-owner borrows and the complete dispatch error."
)]
fn run_inside_effect<D: MeteredNeuronFeatureDriver>(
    owner: &mut DurableInferenceControl,
    worker: &mut InferenceWorker<D>,
    ndu: &NduAuthenticatedOwnerV1,
    projection: &NduCurrentProjectionV1,
    authority: &FinalUseAuthority,
    assignment: &CurrentNeuronFeatureAssignmentV1,
    claim: &NeuronFeatureClaimEvidenceV1,
    entry: &VerifiedUseTokenWitnessV1,
) -> Result<(NeuronFeatureRecordV1, NeuronFeatureUsageObservationV1), NeuronFeatureDispatchErrorV1>
{
    let intent = &assignment.intent;
    intent
        .require_current(owner)
        .map_err(|error| intent_before(NeuronFeatureIntentError::Control(error)))?;
    assignment
        .require_ndu(ndu, projection)
        .map_err(ndu_before)?;
    let evidence = intent
        .dispatch_evidence(claim, entry)
        .map_err(intent_before)?;
    let request = intent
        .retained
        .binding()
        .request()
        .map_err(|error| intent_before(NeuronFeatureIntentError::Control(error)))?;
    let (dispatch, abort) = owner
        .record_neuron_feature_dispatch_with_abort(
            request.request_id.as_str(),
            intent.retained.revision(),
            evidence,
        )
        .map_err(|error| NeuronFeatureDispatchErrorV1 {
            cause: NeuronFeatureDispatchCauseV1::Intent(NeuronFeatureIntentError::Control(
                error.clone(),
            )),
            effect: NeuronFeatureEffectCertaintyV1::NotStarted,
            journal: NeuronFeatureJournalOutcomeV1::Failed(error),
            observation: None,
            witness: None,
        })?;
    // Durable intent and current NDU revalidation may both perform I/O.
    // Complete both before the final authority-clock observation. The successful
    // path after that observation performs only in-memory Worker admission
    // before entering the driver once; it does not reclaim the effect token.
    if let Err(error) = assignment.require_ndu(ndu, projection) {
        return Err(close_before_effect(
            owner,
            abort,
            NeuronFeatureNoEffectReasonV1::CurrentOwnerChanged,
            NeuronFeatureDispatchCauseV1::Ndu(error),
        ));
    }
    let now = match assignment.observe_current_time(authority) {
        Ok((observed_now, now))
            if observed_now >= entry.verified_at_unix_ms
                && now < dispatch.binding().context().deadline_ms
                && now < dispatch.binding().context().reservation_valid_until_ms =>
        {
            now
        }
        Ok(_) => {
            return Err(close_before_effect(
                owner,
                abort,
                NeuronFeatureNoEffectReasonV1::DeadlineExpired,
                NeuronFeatureDispatchCauseV1::Authority(FinalUseError::Expired),
            ));
        }
        Err(error) => {
            return Err(close_before_effect(
                owner,
                abort,
                NeuronFeatureNoEffectReasonV1::CurrentOwnerChanged,
                NeuronFeatureDispatchCauseV1::Authority(error),
            ));
        }
    };

    let mut abort = Some(abort);
    let mut driver_entered = false;
    let result = catch_unwind(AssertUnwindSafe(|| {
        worker.run_bound_neuron_feature_metered(now, dispatch.binding(), || {
            // Consume the live no-effect evidence before the one physical call.
            // Neither a caught panic nor cold replay may recreate it.
            driver_entered = true;
            drop(abort.take());
        })
    }));
    let observed = match result {
        Ok(Ok((receipt, observed_tokens))) => NeuronFeatureUsageObservationV1 {
            receipt,
            observed_tokens: Some(observed_tokens),
            observed_usage_units: None,
        },
        Ok(Err(error)) if !driver_entered => {
            let Some(token) = abort.take() else {
                worker.fence_neuron_feature_worker();
                return Err(retain_unresolved(
                    owner,
                    &dispatch,
                    NeuronFeatureDispatchCauseV1::Worker(error),
                    /*observation*/ None,
                ));
            };
            return Err(close_before_effect(
                owner,
                token,
                NeuronFeatureNoEffectReasonV1::WorkerPreflight,
                NeuronFeatureDispatchCauseV1::Worker(error),
            ));
        }
        Ok(Err(error)) => {
            worker.fence_neuron_feature_worker();
            return Err(retain_unresolved(
                owner,
                &dispatch,
                NeuronFeatureDispatchCauseV1::Worker(error),
                /*observation*/ None,
            ));
        }
        Err(_) if !driver_entered => {
            worker.fence_neuron_feature_worker();
            let Some(token) = abort.take() else {
                return Err(retain_unresolved(
                    owner,
                    &dispatch,
                    NeuronFeatureDispatchCauseV1::LocalPanic,
                    /*observation*/ None,
                ));
            };
            return Err(close_before_effect(
                owner,
                token,
                NeuronFeatureNoEffectReasonV1::LocalPanicBeforeDriver,
                NeuronFeatureDispatchCauseV1::LocalPanic,
            ));
        }
        Err(_) => {
            worker.fence_neuron_feature_worker();
            return Err(retain_unresolved(
                owner,
                &dispatch,
                NeuronFeatureDispatchCauseV1::LocalPanic,
                /*observation*/ None,
            ));
        }
    };
    if observed.receipt.status == NeuronFeatureTerminalStatusV1::Indeterminate {
        worker.fence_neuron_feature_worker();
        return Err(retain_unresolved(
            owner,
            &dispatch,
            NeuronFeatureDispatchCauseV1::BackendObservationUnresolved,
            Some(observed),
        ));
    }
    match owner.finish_neuron_feature(
        request.request_id.as_str(),
        dispatch.revision(),
        &request,
        &observed.receipt,
        observed.observed_tokens,
        observed.observed_usage_units,
    ) {
        Ok(record) => Ok((record, observed)),
        Err(error) => Err(NeuronFeatureDispatchErrorV1 {
            cause: NeuronFeatureDispatchCauseV1::Intent(NeuronFeatureIntentError::Control(
                error.clone(),
            )),
            effect: NeuronFeatureEffectCertaintyV1::TerminalObserved,
            journal: NeuronFeatureJournalOutcomeV1::Failed(error),
            observation: Some(Box::new(observed)),
            witness: None,
        }),
    }
}

#[cfg(all(test, unix))]
#[path = "neuron_feature_dispatch_tests.rs"]
mod tests;
