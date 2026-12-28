//! Production effect interpreter for the HIA reconciliation batch loop.
//!
//! HIA selects each next effect, bounded iteration and terminal count. The
//! original writer, cursor CAS, complete identities and SQLx futures stay here;
//! failed effects return their original error without a second policy call.
use std::collections::BTreeSet;

use super::FinalUseProductionOutboxTarget;
use super::ProductionDispatchRequest;
use super::ProductionDurableWriter;
use super::ProductionTerminalObservation;
use super::ProductionWriterError;
use super::reconciliation_cursor::ReconciliationCursor;
use super::terminal_journal::TerminalObservation;
use crate::LocalReconcileOutcome;

#[path = "production_reconciliation_batch_codec.rs"]
mod codec;
use codec::Action;
use codec::Fact;
use codec::Machine;
use codec::boundary;

pub(super) async fn run<T>(
    writer: &ProductionDurableWriter,
    target: &T,
    limit: usize,
    cursor: &ReconciliationCursor,
) -> Result<usize, ProductionWriterError>
where
    T: FinalUseProductionOutboxTarget + ?Sized,
{
    let mut machine = Machine::new(limit)?;
    let mut invoke = codex_utils_hia_native::production_reconciliation_batch;
    let mut fact = Fact::Succeeded;
    let mut observed: Option<BTreeSet<String>> = None;
    let mut operation_id: Option<String> = None;
    let mut request: Option<ProductionDispatchRequest> = None;
    let mut observation: Option<ProductionTerminalObservation> = None;

    loop {
        match machine.advance(fact, &mut invoke)? {
            Action::VerifyAuthority => {
                writer.verify_authority().await?;
                fact = Fact::Succeeded;
            }
            Action::BeginBatch => {
                observed = Some(BTreeSet::new());
                fact = Fact::Succeeded;
            }
            Action::Reserve => {
                operation_id = cursor.reserve_next(writer, target.destination_id()).await?;
                fact = match &operation_id {
                    Some(_) => Fact::Reserved,
                    None => Fact::NoReservation,
                };
            }
            Action::RememberIdentity => {
                let operation_id = operation_id.as_ref().ok_or_else(|| {
                    boundary("HIA requested identity insertion without reservation")
                })?;
                let inserted = observed
                    .as_mut()
                    .ok_or_else(|| boundary("HIA requested insertion before batch initialization"))?
                    .insert(operation_id.clone());
                fact = if inserted {
                    Fact::NewIdentity
                } else {
                    Fact::RepeatedIdentity
                };
            }
            Action::BuildRequest => {
                let operation_id = operation_id
                    .as_ref()
                    .ok_or_else(|| boundary("HIA requested a request without reservation"))?;
                request = Some(
                    writer
                        .reconciliation_request(operation_id, target.destination_id())
                        .await?,
                );
                fact = Fact::Succeeded;
            }
            Action::Observe => {
                let request = request
                    .as_ref()
                    .ok_or_else(|| boundary("HIA requested observation without a request"))?;
                observation = Some(target.observe_terminal(request).await);
                fact = match observation.as_ref() {
                    Some(ProductionTerminalObservation::Applied { .. }) => Fact::Applied,
                    Some(ProductionTerminalObservation::NotApplied { .. }) => Fact::NotApplied,
                    Some(ProductionTerminalObservation::Quarantined { .. }) => Fact::Quarantined,
                    Some(ProductionTerminalObservation::Indeterminate { .. }) => {
                        Fact::Indeterminate
                    }
                    Some(ProductionTerminalObservation::Unavailable { .. }) => Fact::Unavailable,
                    None => {
                        return Err(boundary("completed observer did not supply an observation"));
                    }
                };
            }
            Action::SettleApplied => {
                let Some(ProductionTerminalObservation::Applied { receipt }) = observation.as_ref()
                else {
                    return Err(boundary(
                        "HIA requested committed settlement for another observation",
                    ));
                };
                writer
                    .reconcile_terminal_observation(
                        request
                            .as_ref()
                            .ok_or_else(|| boundary("settlement request is absent"))?,
                        TerminalObservation::Committed { receipt },
                    )
                    .await?;
                fact = Fact::Succeeded;
            }
            Action::SettleNotApplied => {
                let Some(ProductionTerminalObservation::NotApplied { reason }) =
                    observation.as_ref()
                else {
                    return Err(boundary(
                        "HIA requested not-applied settlement for another observation",
                    ));
                };
                writer
                    .reconcile_terminal_observation(
                        request
                            .as_ref()
                            .ok_or_else(|| boundary("settlement request is absent"))?,
                        TerminalObservation::NotApplied { reason },
                    )
                    .await?;
                fact = Fact::Succeeded;
            }
            Action::SettleQuarantined => {
                let Some(ProductionTerminalObservation::Quarantined { reason }) =
                    observation.as_ref()
                else {
                    return Err(boundary(
                        "HIA requested quarantined settlement for another observation",
                    ));
                };
                writer
                    .reconcile_terminal_observation(
                        request
                            .as_ref()
                            .ok_or_else(|| boundary("settlement request is absent"))?,
                        TerminalObservation::Quarantined { reason },
                    )
                    .await?;
                fact = Fact::Succeeded;
            }
            Action::SettleIndeterminate => {
                if !matches!(
                    observation.as_ref(),
                    Some(ProductionTerminalObservation::Indeterminate { .. })
                ) {
                    return Err(boundary(
                        "HIA requested indeterminate settlement for another observation",
                    ));
                }
                writer
                    .reconcile(
                        operation_id
                            .as_ref()
                            .ok_or_else(|| boundary("settlement identity is absent"))?,
                        LocalReconcileOutcome::StillIndeterminate,
                    )
                    .await?;
                fact = Fact::Succeeded;
            }
            Action::ReleaseIteration => {
                // Match the original match-arm/request/operation drop order.
                // No next SQL/observer await may retain these prior objects.
                drop(observation.take());
                drop(request.take());
                drop(operation_id.take());
                fact = Fact::Succeeded;
            }
            Action::Done => return machine.result(),
            Action::InvalidLimit => {
                return Err(ProductionWriterError::Invalid(
                    "reconcile batch limit must be 1..=256".to_string(),
                ));
            }
            Action::Start => return Err(boundary("HIA returned a non-effect initial phase")),
        }
    }
}

#[cfg(test)]
#[path = "production_reconciliation_batch_reference.rs"]
mod reference;

#[cfg(test)]
#[path = "production_reconciliation_batch_codec_tests.rs"]
mod codec_tests;

#[cfg(all(test, unix))]
#[path = "production_reconciliation_batch_tests.rs"]
mod tests;
