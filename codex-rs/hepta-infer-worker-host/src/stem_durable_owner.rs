//! Explicit reservation owner for one signed V2 feature execution.
//!
//! Assign is durable before the existing FinalUse path can reach a backend.
//! Settle follows the same call's observed usage and both existing journals.
//! No recovery path here replays work or releases an uncertain reservation.
//! The host must independently authorize Submit/Reserve and validate current
//! NDU, source, ArtifactLoad, runtime and unique Worker identity evidence. A plan
//! binds those claims; this adapter does not authenticate them or grant promotion.

use std::fmt;

use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::durable_control::Assignment;
use codex_hepta_infer_core::durable_control::ControlReceipt;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::Error as ControlError;
use codex_hepta_infer_core::durable_control::RequestRecord;
use codex_hepta_infer_core::durable_control::RequestState;
use codex_hepta_infer_core::durable_control::TerminalObservation;
use codex_hepta_infer_core::neuron_feature_request_digest_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use super::NeuronFeatureBackendV2;
use super::NeuronFeatureControlErrorV2;
use super::NeuronFeatureDispatchV2;
use super::NeuronFeatureObservedV2;
use super::NeuronFeaturePlanV2;
use super::NeuronHostResourceSampleV1;
use super::NeuronMicrobatchErrorV1;
use super::NeuronMicrobatchWorkerV1;
use super::recover_neuron_feature_v2;
use super::system_unix_ms;

/// A trusted backend's observations from this invocation, not a proposed bill.
/// Zero token usage is valid only when the actual operation consumed none.
#[derive(Clone, Debug)]
pub struct MeteredStemFeatureObservedV2 {
    pub feature: NeuronFeatureObservedV2,
    pub consumed_tokens: u32,
    pub usage_units: u64,
}

/// Exact ceilings from the current durable request and reservation.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct StemFeatureUsageLimitsV2 {
    pub maximum_tokens: u32,
    pub quota_units: u64,
}

/// Execute the exact selected request once and report its observed usage with
/// its numerical result. Implementations must not retry or substitute a runtime.
/// Implementations must honor the supplied ceilings before spending resources.
/// The host must supply a backend whose counters measure this actual operation;
/// this trait does not authenticate resource billing or authorize computation.
pub trait MeteredStemFeatureBackendV2 {
    fn execute_metered_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
        selected_runtime: &NeuronModelRuntimeTupleV1,
        limits: StemFeatureUsageLimitsV2,
    ) -> Result<MeteredStemFeatureObservedV2, NeuronMicrobatchErrorV1>;
}

/// Submit and reserve must already have been persisted by this same owner.
/// A frozen plan is not authority: signed must come from the independent issuer.
pub struct StemDurableDispatchV2<'a> {
    pub control: &'a mut DurableInferenceControl,
    pub expected_reserved_revision: u64,
    pub plan: &'a NeuronFeaturePlanV2,
    pub signed: &'a SignedFinalUseGrant,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum StemDurableErrorV2 {
    MissingReservation,
    StaleRevision,
    BindingMismatch,
    ReconciliationOnly,
    MissingObservation,
    Control(ControlError),
    Worker(NeuronMicrobatchErrorV1),
    Feature(NeuronFeatureControlErrorV2),
}

impl fmt::Display for StemDurableErrorV2 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for StemDurableErrorV2 {}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct StemDurableReceiptV2 {
    pub control: ControlReceipt,
    pub plan_digest: Digest32,
    pub feature: NeuronFeatureReceiptV1,
    pub consumed_tokens: u32,
    pub usage_units: u64,
    pub authority: AuthorityPosture,
}

impl NeuronMicrobatchWorkerV1 {
    /// Own Reserved -> Assign -> signed effect -> both journal facts -> Settle.
    /// The existing run/recover methods retain their non-settling contracts.
    /// Any prior Assigned/terminal record is reconciliation-only, even with a
    /// fresh grant. An error after Assign leaves that liability durable: no
    /// usage is invented, no automatic retry occurs, and no success is returned.
    pub fn dispatch_authorized_stem_durable_v2<B: MeteredStemFeatureBackendV2>(
        &mut self,
        dispatch: StemDurableDispatchV2<'_>,
        backend: &mut B,
        resources: NeuronHostResourceSampleV1,
    ) -> Result<StemDurableReceiptV2, StemDurableErrorV2> {
        let StemDurableDispatchV2 {
            control,
            expected_reserved_revision,
            plan,
            signed,
        } = dispatch;
        let request_id = plan.request.request_id.as_str();
        let record = control
            .get(request_id)
            .cloned()
            .ok_or(StemDurableErrorV2::MissingReservation)?;
        if record.state != RequestState::Reserved {
            return Err(StemDurableErrorV2::ReconciliationOnly);
        }
        if record.revision != expected_reserved_revision {
            return Err(StemDurableErrorV2::StaleRevision);
        }
        validate_reserved_binding(&record, plan)?;
        if control
            .neuron_feature_record(&plan.request)
            .map_err(StemDurableErrorV2::Control)?
            .is_some()
        {
            return Err(StemDurableErrorV2::ReconciliationOnly);
        }
        let now = system_unix_ms().map_err(StemDurableErrorV2::Worker)?;
        self.preflight(now, &plan.plan, /*frames*/ 2)
            .map_err(StemDurableErrorV2::Worker)?;
        if self.authority.is_none() {
            return Err(StemDurableErrorV2::Worker(
                NeuronMicrobatchErrorV1::MissingAuthority,
            ));
        }
        let reservation = record
            .reservation
            .as_ref()
            .ok_or(StemDurableErrorV2::MissingReservation)?;
        let assignment_digest = Digest32::of_parts(&[
            b"hepta.neuron.stem-durable-assignment.v2",
            plan.digest().as_array(),
            request_id.as_bytes(),
        ]);
        let assigned = control
            .assign(
                request_id,
                expected_reserved_revision,
                Assignment {
                    worker_id: self.worker_id.to_string(),
                    worker_generation: self.generation.get(),
                    assignment_digest: assignment_digest.to_string(),
                },
            )
            .map_err(StemDurableErrorV2::Control)?;
        let mut metered = MeteredBridge {
            backend,
            limits: StemFeatureUsageLimitsV2 {
                maximum_tokens: record
                    .request
                    .maximum_tokens
                    .min(reservation.maximum_tokens),
                quota_units: reservation.quota_units,
            },
            usage: None,
        };
        let feature = self
            .run_authorized_feature_v2(
                NeuronFeatureDispatchV2 {
                    control: &mut *control,
                    plan,
                    signed,
                },
                &mut metered,
                resources,
            )
            .map_err(StemDurableErrorV2::Feature)?;
        let (consumed_tokens, usage_units) = metered
            .usage
            .ok_or(StemDurableErrorV2::MissingObservation)?;
        // This existing reader requires the complete control receipt and the
        // matching post-intent terminal metric. It never settles or reexecutes.
        let recovered =
            recover_neuron_feature_v2(control, self, plan).map_err(StemDurableErrorV2::Feature)?;
        if feature.authority.grants_any() || recovered.as_ref() != Some(&feature) {
            return Err(StemDurableErrorV2::BindingMismatch);
        }
        let observation_digest = Digest32::of_parts(&[
            b"hepta.neuron.stem-durable-settlement.v2",
            plan.digest().as_array(),
            feature.receipt_digest.as_array(),
            &consumed_tokens.to_be_bytes(),
            &usage_units.to_be_bytes(),
        ]);
        let observation = TerminalObservation {
            request_id: request_id.to_owned(),
            reservation_id: reservation.reservation_id.clone(),
            worker_id: self.worker_id.to_string(),
            worker_generation: self.generation.get(),
            model_digest: record.request.model_digest,
            payload_digest: record.request.payload_digest,
            terminal_observed: true,
            terminal_status: Some(RequestState::Completed),
            output_digest: Some(feature.output_digest.to_string()),
            consumed_tokens,
            usage_units,
        };
        let control = control
            .settle(
                request_id,
                assigned.revision,
                observation_digest.to_string(),
                observation,
            )
            .map_err(StemDurableErrorV2::Control)?;
        Ok(StemDurableReceiptV2 {
            control,
            plan_digest: plan.digest(),
            feature,
            consumed_tokens,
            usage_units,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}

fn validate_reserved_binding(
    record: &RequestRecord,
    plan: &NeuronFeaturePlanV2,
) -> Result<(), StemDurableErrorV2> {
    let reservation = record
        .reservation
        .as_ref()
        .ok_or(StemDurableErrorV2::MissingReservation)?;
    let identity = plan.plan.snapshot.identity();
    let request_digest = neuron_feature_request_digest_v1(&plan.request)
        .map_err(|_| StemDurableErrorV2::BindingMismatch)?;
    if record.request.semantic_digest != plan.digest().to_string()
        || record.request.payload_digest != request_digest.to_string()
        || record.request.model_digest != plan.runtime.model_manifest_digest.to_string()
        || record.request.principal_id != identity.subject_id.as_str()
        || record.request.deadline_ms < plan.plan.deadline_unix_ms
        || reservation.valid_until_ms < plan.plan.deadline_unix_ms
        || reservation.authority_epoch != identity.authority_epoch
        || reservation.reservation_id != plan.plan.heads[0].reservation_id.as_str()
    {
        return Err(StemDurableErrorV2::BindingMismatch);
    }
    Ok(())
}

struct MeteredBridge<'a, B> {
    backend: &'a mut B,
    limits: StemFeatureUsageLimitsV2,
    usage: Option<(u32, u64)>,
}

impl<B: MeteredStemFeatureBackendV2> NeuronFeatureBackendV2 for MeteredBridge<'_, B> {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
        selected_runtime: &NeuronModelRuntimeTupleV1,
    ) -> Result<NeuronFeatureObservedV2, NeuronMicrobatchErrorV1> {
        if self.usage.is_some() {
            return Err(NeuronMicrobatchErrorV1::BackendRejected);
        }
        let observed =
            self.backend
                .execute_metered_feature(request, selected_runtime, self.limits)?;
        if observed.consumed_tokens > self.limits.maximum_tokens
            || observed.usage_units > self.limits.quota_units
        {
            return Err(NeuronMicrobatchErrorV1::BackendRejected);
        }
        self.usage = Some((observed.consumed_tokens, observed.usage_units));
        Ok(observed.feature)
    }
}

#[cfg(all(test, unix))]
#[path = "neuron_feature_durable_owner_tests.rs"]
mod tests;
