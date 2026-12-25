//! One-use Neuron typed port over the actual current owner dispatch.
//!
//! This adapter borrows the real journal, loaded Worker, authenticated NDU
//! projection and FinalUse authority. Its constructor accepts one existing
//! opaque token; it never claims another token or creates a grant, quota or
//! physical meter. The original logical-generation diagnostic remains local
//! DENY_ALL evidence, separate from the current generic telemetry domain.

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::VerifiedUseToken;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::Error as ControlError;
use codex_hepta_infer_core::durable_control::neuron::NeuronFeatureStateV1;
use codex_hepta_infer_core::verify_neuron_feature_receipt_v1;
use codex_hepta_ndu::NduAuthenticatedOwnerV1;
use codex_hepta_ndu::NduCurrentProjectionV1;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_neuron::NeuronModelError;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

use crate::model_worker::InferenceWorker;
use crate::model_worker::MeteredNeuronFeatureDriver;
use crate::neuron_feature_intent::CurrentNeuronFeatureAssignmentV1;
use crate::neuron_feature_intent::NeuronFeatureDispatchCauseV1;
use crate::neuron_feature_intent::NeuronFeatureDispatchErrorV1;
use crate::neuron_feature_intent::NeuronFeatureDispatchResultV1;
use crate::neuron_feature_intent::NeuronFeatureEffectCertaintyV1;
use crate::neuron_feature_intent::NeuronFeatureIntentError;
use crate::neuron_feature_intent::NeuronFeatureJournalOutcomeV1;
use crate::neuron_feature_intent::dispatch_neuron_feature_with_current_owners;

const USAGE_DOMAIN: &[u8] = b"hepta.infer-worker.neuron-metered-result.diagnostic.v1\0";

/// Owner-local backend resource fact emitted only after a fully verified typed
/// receipt. Tokens are taken from the actual physical ModelDriver return, not
/// from a caller's reserved quota. This is NOT a signed terminal observation,
/// production cost settlement or permission to dispatch.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NeuronWorkerMeteredResultV1 {
    pub request_id: String,
    pub reservation_id: String,
    pub worker_id: String,
    pub worker_generation: u64,
    pub neuron_generation: Generation,
    pub receipt_digest: Digest32,
    pub status: NeuronFeatureTerminalStatusV1,
    pub consumed_tokens: u32,
    pub diagnostic_digest: Digest32,
    pub authority: AuthorityPosture,
}

impl NeuronWorkerMeteredResultV1 {
    #[must_use]
    pub fn computed_digest(&self) -> Digest32 {
        let mut b = USAGE_DOMAIN.to_vec();
        for id in [&self.request_id, &self.reservation_id, &self.worker_id] {
            b.extend_from_slice(&(id.len() as u64).to_be_bytes());
            b.extend_from_slice(id.as_bytes());
        }
        b.extend_from_slice(&self.worker_generation.to_be_bytes());
        b.extend_from_slice(&self.neuron_generation.get().to_be_bytes());
        b.extend_from_slice(self.receipt_digest.as_array());
        b.push(match self.status {
            NeuronFeatureTerminalStatusV1::Succeeded => 1,
            NeuronFeatureTerminalStatusV1::Failed => 2,
            NeuronFeatureTerminalStatusV1::Cancelled => 3,
            NeuronFeatureTerminalStatusV1::Indeterminate => 4,
        });
        b.extend_from_slice(&self.consumed_tokens.to_be_bytes());
        Digest32::of_bytes(&b)
    }

    /// Detects mutation of the diagnostic, not fake evidence from a dishonest
    /// issuer. The durable Control Owner and independent usage authority still
    /// need to authenticate and settle the physical execution separately.
    #[must_use]
    pub fn validate_integrity(&self) -> bool {
        self.authority == AuthorityPosture::DENY_ALL
            && !self.request_id.is_empty()
            && !self.reservation_id.is_empty()
            && !self.worker_id.is_empty()
            && self.worker_generation != 0
            && !self.receipt_digest.is_zero()
            && self.diagnostic_digest == self.computed_digest()
    }
}

/// One existing current assignment and one already-claimed opaque token.
///
/// The historical caller-supplied WorkerRequest/time constructor is not
/// restored. A concrete metered Driver remains the embedding host's explicit
/// responsibility. No model, selected route, issuer or quota pool is installed.
pub struct WorkerNeuronControlPort<'a, D: MeteredNeuronFeatureDriver> {
    owner: &'a mut DurableInferenceControl,
    worker: &'a mut InferenceWorker<D>,
    ndu: &'a NduAuthenticatedOwnerV1,
    projection: &'a NduCurrentProjectionV1,
    authority: &'a FinalUseAuthority,
    assignment: CurrentNeuronFeatureAssignmentV1,
    expected_request: NeuronFeatureRequestV1,
    token: Option<VerifiedUseToken>,
    metered: Option<NeuronWorkerMeteredResultV1>,
    consumed_dispatch: Option<Result<NeuronFeatureDispatchResultV1, NeuronFeatureDispatchErrorV1>>,
}

impl<'a, D: MeteredNeuronFeatureDriver> WorkerNeuronControlPort<'a, D> {
    /// Bind an actual Assigned record while exclusively borrowing its owner
    /// and Worker. The token is supplied by the configured authority's caller;
    /// the guarded dispatch revalidates it and the other current owners.
    /// A constructor error drops this token and never refunds its used nonce.
    #[allow(
        clippy::result_large_err,
        reason = "Preserve the public constructor error and its retained dispatch observations."
    )]
    pub fn from_current_assignment(
        owner: &'a mut DurableInferenceControl,
        worker: &'a mut InferenceWorker<D>,
        ndu: &'a NduAuthenticatedOwnerV1,
        projection: &'a NduCurrentProjectionV1,
        authority: &'a FinalUseAuthority,
        assignment: CurrentNeuronFeatureAssignmentV1,
        token: VerifiedUseToken,
    ) -> Result<Self, NeuronFeatureDispatchErrorV1> {
        let retained = assignment.retained_record();
        let expected_request = retained.binding().request().map_err(before_control)?;
        if retained.state() != NeuronFeatureStateV1::Assigned
            || owner
                .neuron_feature_record(expected_request.request_id.as_str())
                .map_err(before_control)?
                != Some(retained)
        {
            return Err(before_control(ControlError::StaleRevision));
        }
        Ok(Self {
            owner,
            worker,
            ndu,
            projection,
            authority,
            assignment,
            expected_request,
            token: Some(token),
            metered: None,
            consumed_dispatch: None,
        })
    }

    /// True only before this port's first attempted execution or rejection.
    /// This does not assert that the externally supplied token is still valid.
    #[must_use]
    pub fn reservation_unconsumed(&self) -> bool {
        self.token.is_some()
    }

    /// Verified receipt-bound usage from the most recent attempted call.
    /// Every call clears this slot first, including an already-consumed call.
    #[must_use]
    pub fn metered_result_v1(&self) -> Option<&NeuronWorkerMeteredResultV1> {
        self.metered.as_ref()
    }

    /// Retained outcome of the sole token-owning attempt, including its actual
    /// usage, journal uncertainty and witness. Later rejected calls do not
    /// replace it or turn it into evidence for a new invocation.
    #[must_use]
    pub fn consumed_dispatch_outcome_v1(
        &self,
    ) -> Option<&Result<NeuronFeatureDispatchResultV1, NeuronFeatureDispatchErrorV1>> {
        self.consumed_dispatch.as_ref()
    }

    /// Move the sole attempt's genuine evidence to its caller without
    /// reconstructing a token or claiming that unknown usage was settled.
    pub fn take_consumed_dispatch_outcome_v1(
        &mut self,
    ) -> Option<Result<NeuronFeatureDispatchResultV1, NeuronFeatureDispatchErrorV1>> {
        self.consumed_dispatch.take()
    }

    fn retain_local_refusal(&mut self, error: &mut NeuronFeatureDispatchErrorV1) {
        // This path never crossed Driver entry. Preserve one-use identity even
        // on a preflight refusal, rather than leaving Assigned executable by a
        // reconstructed port. Cancellation releases only reserved WAL bytes.
        let retained = self.assignment.retained_record();
        let cancelled = match self
            .owner
            .neuron_feature_record(self.expected_request.request_id.as_str())
        {
            Ok(Some(current))
                if current == retained && current.state() == NeuronFeatureStateV1::Assigned =>
            {
                self.owner.cancel_neuron_feature_before_dispatch(
                    self.expected_request.request_id.as_str(),
                    retained.revision(),
                )
            }
            Ok(Some(_)) | Ok(None) => Err(ControlError::StaleRevision),
            Err(error) => Err(error),
        };
        error.journal = match cancelled {
            Ok(record) => NeuronFeatureJournalOutcomeV1::Persisted(record),
            Err(error) => {
                // Never pretend a failed cancellation durably consumed the
                // assignment. Keep the real error and refuse this live Worker.
                self.worker.fence_neuron_feature_worker();
                NeuronFeatureJournalOutcomeV1::Failed(error)
            }
        };
    }
}

impl<D: MeteredNeuronFeatureDriver> NeuronInferenceControlPort for WorkerNeuronControlPort<'_, D> {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.metered = None;
        let token = self.token.take().ok_or(NeuronModelError::Rejected)?;
        if request != &self.expected_request {
            drop(token);
            let mut error = before_control(ControlError::AssignmentMismatch);
            self.retain_local_refusal(&mut error);
            self.consumed_dispatch = Some(Err(error));
            return Err(NeuronModelError::Rejected);
        }

        let mut outcome = dispatch_neuron_feature_with_current_owners(
            self.owner,
            self.worker,
            self.ndu,
            self.projection,
            self.authority,
            &self.assignment,
            token,
        );
        if let Err(error) = &mut outcome
            && error.effect == NeuronFeatureEffectCertaintyV1::NotStarted
            && matches!(&error.journal, NeuronFeatureJournalOutcomeV1::Unchanged)
        {
            self.retain_local_refusal(error);
        }

        let observation = match &outcome {
            Ok(result) => Some(&result.observation),
            Err(error) => error.observation.as_deref(),
        };
        let mut verified_receipt = None;
        if let Some(observation) = observation {
            if verify_neuron_feature_receipt_v1(request, &observation.receipt).is_ok() {
                verified_receipt = Some(observation.receipt.clone());
                // A missing count remains absent, not a zero or a reservation
                // ceiling. Resource units remain in the exact dispatch outcome.
                if let Some(consumed_tokens) = observation.observed_tokens {
                    let context = self.assignment.retained_record().binding().context();
                    let mut metered = NeuronWorkerMeteredResultV1 {
                        request_id: request.request_id.to_string(),
                        reservation_id: context.reservation_id.clone(),
                        worker_id: context.worker_id.clone(),
                        worker_generation: context.worker_generation,
                        neuron_generation: request.generation,
                        receipt_digest: observation.receipt.receipt_digest,
                        status: observation.receipt.status,
                        consumed_tokens,
                        diagnostic_digest: Digest32::ZERO,
                        authority: AuthorityPosture::DENY_ALL,
                    };
                    metered.diagnostic_digest = metered.computed_digest();
                    self.metered = Some(metered);
                }
            } else {
                self.worker.fence_neuron_feature_worker();
            }
        }

        let response = match &outcome {
            Ok(_) => verified_receipt.ok_or(NeuronModelError::Indeterminate),
            Err(error) => {
                // Preserve the typed port's valid Indeterminate receipt
                // contract only when the real journal retained that state.
                // A terminal observation with failed persistence must not
                // become an Ok(Succeeded) response.
                let retained_unknown = error.effect == NeuronFeatureEffectCertaintyV1::Unknown
                    && matches!(
                        &error.cause,
                        NeuronFeatureDispatchCauseV1::BackendObservationUnresolved
                    )
                    && matches!(&error.journal, NeuronFeatureJournalOutcomeV1::Persisted(record)
                        if record.state() == NeuronFeatureStateV1::Indeterminate)
                    && verified_receipt.as_ref().is_some_and(|receipt| {
                        receipt.status == NeuronFeatureTerminalStatusV1::Indeterminate
                    });
                if retained_unknown {
                    verified_receipt.ok_or(NeuronModelError::Indeterminate)
                } else if error.effect == NeuronFeatureEffectCertaintyV1::NotStarted {
                    Err(NeuronModelError::Rejected)
                } else {
                    Err(NeuronModelError::Indeterminate)
                }
            }
        };
        self.consumed_dispatch = Some(outcome);
        response
    }
}

fn before_control(error: ControlError) -> NeuronFeatureDispatchErrorV1 {
    NeuronFeatureDispatchErrorV1 {
        cause: NeuronFeatureDispatchCauseV1::Intent(NeuronFeatureIntentError::Control(error)),
        effect: NeuronFeatureEffectCertaintyV1::NotStarted,
        journal: NeuronFeatureJournalOutcomeV1::Unchanged,
        observation: None,
        witness: None,
    }
}
