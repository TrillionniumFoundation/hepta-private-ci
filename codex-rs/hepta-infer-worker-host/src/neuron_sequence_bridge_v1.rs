//! Exact worker request -> dual-WAL readback -> one live Agentd neuron owner.
//! No production invocation provider, source admission or evaluation is supplied.

use std::fs::File;
use std::time::Instant;

use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::NeuronRuntimeError;
use codex_hepta_neuron::NeuronRuntimeOutputV1;
use codex_hepta_neuron::NeuronTickInputV1;
use codex_hepta_neuron::PreparedNeuronFeatureRequestV1;
use codex_hepta_neuron::PublishedNeuronTickV1;

use super::*;
use crate::CellSequenceReaderV1;

#[path = "neuron_sequence_owner_v1.rs"]
mod owner;
pub use owner::SequenceNeuronOwnerV1;

pub struct NeuronSequenceDispatchV1<'a, 'source> {
    pub reader: &'a CellSequenceReaderV1<'source>,
    pub context: &'a SequenceReaderPlanContextV1,
    pub control: &'a mut DurableInferenceControl,
    pub attempt_file: File,
    pub resources: NeuronHostResourceSampleV1,
    pub input: NeuronTickInputV1,
    /// Original enclosing cutoff, including queue/acquisition. Never reset it
    /// when recovering; the original context's Unix deadline is also enforced.
    pub deadline: Instant,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NeuronSequenceOriginV1 {
    Executed,
    Recovered,
}

#[derive(Debug, Eq, PartialEq)]
pub struct NeuronSequenceCommitV1 {
    input: NeuronTickInputV1,
    neuron: NeuronRuntimeOutputV1,
    feature: NeuronFeatureReceiptV1,
    origin: NeuronSequenceOriginV1,
    /// Measured only on this call's physical dispatch. Historical readback does
    /// not replace the unavailable original admission/issuer wait with zero.
    original_host_queue_micros: Option<u64>,
}

impl NeuronSequenceCommitV1 {
    pub fn input(&self) -> &NeuronTickInputV1 {
        &self.input
    }
    pub fn neuron(&self) -> &NeuronRuntimeOutputV1 {
        &self.neuron
    }
    pub fn feature(&self) -> &NeuronFeatureReceiptV1 {
        &self.feature
    }
    pub fn origin(&self) -> NeuronSequenceOriginV1 {
        self.origin
    }
    pub fn original_host_queue_micros(&self) -> Option<u64> {
        self.original_host_queue_micros
    }
}

#[derive(Debug, Eq, PartialEq)]
pub enum NeuronSequenceBridgeErrorV1 {
    BindingMismatch,
    CurrentnessUnavailable,
    DeadlineExceeded,
    ReconcileOnly,
    Owner(NeuronRuntimeError),
    Provider(SequenceProviderErrorV1),
    Host(SequenceReaderHostErrorV2),
    Control(NeuronFeatureControlErrorV2),
    CommittedButNotAdmissible {
        fact: Box<NeuronSequenceCommitV1>,
        cause: Box<NeuronSequenceBridgeErrorV1>,
    },
}

impl std::fmt::Display for NeuronSequenceBridgeErrorV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl std::error::Error for NeuronSequenceBridgeErrorV1 {}

/// One-use, non-wire material constructed only after the original worker and
/// control journals agree. Its request remains bound to the live runtime owner.
#[must_use]
pub struct PreparedNeuronSequenceV1 {
    prepared: PreparedNeuronFeatureRequestV1,
    request: NeuronFeatureRequestV1,
    receipt: NeuronFeatureReceiptV1,
    deadline: Instant,
    unix_deadline: u64,
    origin: NeuronSequenceOriginV1,
    host_queue: Option<u64>,
}

/// The original dual-WAL fact plus its same-call owned neuron publication.
/// Historical readback alone cannot construct this continuation material.
#[must_use]
pub struct NeuronSequencePublicationV1<C> {
    fact: NeuronSequenceCommitV1,
    publication: PublishedNeuronTickV1<C>,
}

impl<C> NeuronSequencePublicationV1<C> {
    pub fn fact(&self) -> &NeuronSequenceCommitV1 {
        &self.fact
    }
    pub fn into_publication(self) -> PublishedNeuronTickV1<C> {
        self.publication
    }
}

impl PreparedNeuronSequenceV1 {
    pub fn input(&self) -> &NeuronTickInputV1 {
        self.prepared.input()
    }

    /// Revalidate the caller's current authority/source/lease at consumption.
    /// A late/revoked result after actual journal publication is returned only
    /// as a non-admissible historical fact, never a canonical success.
    pub fn commit<W: AnchorWitnessStore>(
        self,
        owner: &mut SequenceNeuronOwnerV1<W>,
        current: impl FnMut() -> Result<(), NeuronSequenceBridgeErrorV1>,
    ) -> Result<NeuronSequenceCommitV1, NeuronSequenceBridgeErrorV1> {
        self.commit_with_context(owner, (), current)
            .map(|value| value.fact)
    }

    /// Bind the host's original opaque continuation during the actual owner
    /// publication. Failure/late publication drops that continuation context;
    /// the historical fact in an error cannot become a current success token.
    pub fn commit_with_context<W: AnchorWitnessStore, C>(
        self,
        owner: &mut SequenceNeuronOwnerV1<W>,
        context: C,
        mut current: impl FnMut() -> Result<(), NeuronSequenceBridgeErrorV1>,
    ) -> Result<NeuronSequencePublicationV1<C>, NeuronSequenceBridgeErrorV1> {
        current()?;
        check_deadline(self.deadline, self.unix_deadline)?;
        owner
            .runtime()
            .validate_feature_request(&self.prepared)
            .map_err(NeuronSequenceBridgeErrorV1::Owner)?;
        {
            let mut slot = owner
                .slot
                .lock()
                .map_err(|_| NeuronSequenceBridgeErrorV1::ReconcileOnly)?;
            if slot.is_some() {
                return Err(NeuronSequenceBridgeErrorV1::ReconcileOnly);
            }
            *slot = Some((self.request, self.receipt.clone()));
        }
        let input = self.prepared.input().clone();
        let result = owner
            .owner
            .tick_prepared_feature_with_context(self.prepared, context);
        // A preflight rejection must not leave a usable receipt in the port.
        owner
            .slot
            .lock()
            .map_err(|_| NeuronSequenceBridgeErrorV1::ReconcileOnly)?
            .take();
        let publication = result.map_err(NeuronSequenceBridgeErrorV1::Owner)?;
        let fact = NeuronSequenceCommitV1 {
            input,
            neuron: publication.output().clone(),
            feature: self.receipt,
            origin: self.origin,
            original_host_queue_micros: self.host_queue,
        };
        owner.pending = None;
        if let Err(cause) =
            current().and_then(|()| check_deadline(self.deadline, self.unix_deadline))
        {
            return Err(NeuronSequenceBridgeErrorV1::CommittedButNotAdmissible {
                fact: Box::new(fact),
                cause: Box::new(cause),
            });
        }
        Ok(NeuronSequencePublicationV1 { fact, publication })
    }
}

impl SequenceReaderHostV2 {
    /// Use actual runtime preflight, the selected Reader and the original async
    /// acquisition path. The required host callback revalidates current source,
    /// authority and leases after await and immediately before actual math.
    /// Dropping the returned material publishes no neuron checkpoint. Retrying
    /// the exact request reads both WALs; unknown results cannot dispatch again.
    pub async fn prepare_neuron_tick<W: AnchorWitnessStore>(
        &mut self,
        owner: &mut SequenceNeuronOwnerV1<W>,
        dispatch: NeuronSequenceDispatchV1<'_, '_>,
        mut current: impl FnMut() -> Result<(), NeuronSequenceBridgeErrorV1>,
    ) -> Result<PreparedNeuronSequenceV1, NeuronSequenceBridgeErrorV1> {
        let NeuronSequenceDispatchV1 {
            reader,
            context,
            control,
            attempt_file,
            resources,
            input,
            deadline,
        } = dispatch;
        let entered = Instant::now();
        current()?;
        check_deadline(deadline, context.deadline_unix_ms)?;
        let prepared = owner
            .runtime()
            .prepare_feature_request(input)
            .map_err(NeuronSequenceBridgeErrorV1::Owner)?;
        let request = reader
            .bind_neuron_request(&prepared, context)
            .map_err(NeuronSequenceBridgeErrorV1::Provider)?;
        let plan = reader
            .freeze_cell_plan(&request, context)
            .map_err(NeuronSequenceBridgeErrorV1::Provider)?;
        // Validate the ordinary owner before retaining the live admission.
        recover_neuron_feature_v2(control, &self.worker, &plan)
            .map_err(NeuronSequenceBridgeErrorV1::Control)?;
        let deadline = match &mut owner.pending {
            Some((original, digest, cutoff)) => {
                if original != &request || *digest != plan.digest() {
                    return Err(NeuronSequenceBridgeErrorV1::ReconcileOnly);
                }
                *cutoff = (*cutoff).min(deadline);
                *cutoff
            }
            slot @ None => {
                *slot = Some((request.clone(), plan.digest(), deadline));
                deadline
            }
        };
        check_deadline(deadline, context.deadline_unix_ms)?;
        let mut host_queue = None;
        let mut dispatch_error = None;
        let outcome = {
            let mut material = reader.bind_request(request.clone(), || {
                let check = current()
                    .and_then(|()| check_deadline(deadline, context.deadline_unix_ms))
                    .and_then(|()| {
                        owner
                            .runtime()
                            .validate_feature_request(&prepared)
                            .map_err(NeuronSequenceBridgeErrorV1::Owner)
                    });
                if let Err(error) = check {
                    dispatch_error = Some(error);
                    return Err(NeuronMicrobatchErrorV1::BackendRejected);
                }
                host_queue = Some(u64::try_from(entered.elapsed().as_micros()).unwrap_or(u64::MAX));
                Ok(())
            });
            tokio::time::timeout_at(
                tokio::time::Instant::from_std(deadline),
                self.run_existing_material(
                    &mut material,
                    context,
                    control,
                    attempt_file,
                    resources,
                ),
            )
            .await
            .map_err(|_| NeuronSequenceBridgeErrorV1::DeadlineExceeded)?
        };
        if let Some(error) = dispatch_error {
            return Err(error);
        }
        let (observed, origin) = match outcome.map_err(NeuronSequenceBridgeErrorV1::Host)? {
            SequenceReaderHostOutcomeV2::Executed(receipt) => {
                (receipt, NeuronSequenceOriginV1::Executed)
            }
            SequenceReaderHostOutcomeV2::Recovered(receipt) => {
                (receipt, NeuronSequenceOriginV1::Recovered)
            }
            SequenceReaderHostOutcomeV2::ReconcileOnly => {
                return Err(NeuronSequenceBridgeErrorV1::ReconcileOnly);
            }
        };
        let receipt = recover_neuron_feature_v2(control, &self.worker, &plan)
            .map_err(NeuronSequenceBridgeErrorV1::Control)?
            .ok_or(NeuronSequenceBridgeErrorV1::ReconcileOnly)?;
        if *observed != receipt {
            return Err(NeuronSequenceBridgeErrorV1::BindingMismatch);
        }
        current()?;
        check_deadline(deadline, context.deadline_unix_ms)?;
        owner
            .runtime()
            .validate_feature_request(&prepared)
            .map_err(NeuronSequenceBridgeErrorV1::Owner)?;
        Ok(PreparedNeuronSequenceV1 {
            prepared,
            request,
            receipt,
            deadline,
            unix_deadline: context.deadline_unix_ms,
            origin,
            host_queue,
        })
    }
}

fn check_deadline(
    deadline: Instant,
    unix_deadline: u64,
) -> Result<(), NeuronSequenceBridgeErrorV1> {
    if Instant::now() >= deadline
        || system_unix_ms().map_err(|_| NeuronSequenceBridgeErrorV1::CurrentnessUnavailable)?
            >= unix_deadline
    {
        return Err(NeuronSequenceBridgeErrorV1::DeadlineExceeded);
    }
    Ok(())
}
