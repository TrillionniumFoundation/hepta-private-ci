//! Production effect interpreter for the HIA reconciliation batch loop.
//!
//! HIA selects each next effect, bounded iteration and terminal count. The
//! original writer, cursor CAS, complete identities and SQLx futures stay here;
//! failed effects return their original error without a second policy call.
//! Typed destination owners keep their original entry, settlement and retirement
//! boundaries inside these effects; the native wire and reply permissions are unchanged.
use std::collections::BTreeSet;

use super::FinalUseProductionOutboxTarget;
use super::Hos2OwnerUse;
use super::ProductionDispatchRequest;
use super::ProductionDurableWriter;
use super::ProductionTerminalObservation;
use super::ProductionTerminalReceiptProtocol;
use super::ProductionWriterError;
use super::operation_claims;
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
    notes_retirement_operation: Option<&str>,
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
    let mut streaming_completion: Option<usize> = None;
    let mut hos2_owner: Option<Hos2OwnerUse<'_>> = None;

    let result = async {
        loop {
            match machine.advance(fact, &mut invoke)? {
                Action::VerifyAuthority => {
                    writer.verify_observation_authority().await?;
                    fact = Fact::Succeeded;
                }
                Action::BeginBatch => {
                    // The native policy has already checked the original limit.
                    // Retain the cross-process owner and serialize HOS2 observation
                    // with live dispatch by every clone of that same owner.
                    if target.destination_id() == crate::HOS2_DESTINATION_V1 {
                        let Some(owner) = writer._writer_lock.hos2_uses.observe()? else {
                            return Ok(0);
                        };
                        hos2_owner = Some(owner);
                    }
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
                        .ok_or_else(|| {
                            boundary("HIA requested insertion before batch initialization")
                        })?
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
                            .observation_request(operation_id, target.destination_id())
                            .await?,
                    );
                    fact = Fact::Succeeded;
                }
                Action::Observe => {
                    let request = request
                        .as_ref()
                        .ok_or_else(|| boundary("HIA requested observation without a request"))?;
                    if target.terminal_receipt_protocol()
                        == ProductionTerminalReceiptProtocol::OriginalStreamingReceipt
                    {
                        // This original owner protocol observes and settles as
                        // one effect. Report only its actual bounded completion
                        // count; never reinterpret its receipt as another target's
                        // terminal evidence or execute its settlement twice.
                        let completed = writer
                            .reconcile_original_streaming_observation(target, request)
                            .await?;
                        streaming_completion = Some(completed);
                        fact = match completed {
                            0 => Fact::Unavailable,
                            1 => Fact::Applied,
                            _ => {
                                return Err(boundary(
                                    "streaming observer returned more than one completion",
                                ));
                            }
                        };
                    } else if request.topic == crate::HOS2_INSTALL_TOPIC_V1
                        && operation_claims::has_rejection_proof(
                            &writer.store,
                            &writer.reauthorization_binding(request),
                        )
                        .await?
                    {
                        // A never-entered request belongs to the original
                        // reauthorization path, not a target observer.
                        fact = Fact::Unavailable;
                    } else {
                        observation = Some(target.observe_terminal(request).await);
                        fact = match observation.as_ref() {
                            Some(ProductionTerminalObservation::Applied { .. }) => Fact::Applied,
                            Some(ProductionTerminalObservation::NotApplied { .. }) => {
                                Fact::NotApplied
                            }
                            Some(ProductionTerminalObservation::Quarantined { .. })
                            | Some(ProductionTerminalObservation::Hos2ProtocolConflict {
                                ..
                            }) => Fact::Quarantined,
                            Some(ProductionTerminalObservation::Indeterminate { .. }) => {
                                Fact::Indeterminate
                            }
                            Some(ProductionTerminalObservation::Unavailable { .. }) => {
                                Fact::Unavailable
                            }
                            None => {
                                return Err(boundary(
                                    "completed observer did not supply an observation",
                                ));
                            }
                        };
                    }
                }
                Action::SettleApplied => {
                    if streaming_completion == Some(1) {
                        // The original protocol above already acknowledged this
                        // one completion. The unchanged native policy accounts it.
                        fact = Fact::Succeeded;
                        continue;
                    }
                    let Some(ProductionTerminalObservation::Applied { receipt }) =
                        observation.as_ref()
                    else {
                        return Err(boundary(
                            "HIA requested committed settlement for another observation",
                        ));
                    };
                    let request = request
                        .as_ref()
                        .ok_or_else(|| boundary("settlement request is absent"))?;
                    if request.topic == crate::HOS2_INSTALL_TOPIC_V1 {
                        writer
                            .settle_hos2_terminal(
                                request,
                                receipt,
                                LocalReconcileOutcome::Committed,
                            )
                            .await?;
                    } else if crate::production_notes::is_notes_topic(&request.topic) {
                        writer
                            .settle_notes_terminal(
                                request,
                                receipt,
                                LocalReconcileOutcome::Committed,
                            )
                            .await?;
                    } else if request.topic == crate::CALCULATOR_EVALUATE_TOPIC_V1 {
                        writer
                            .settle_calculator_terminal(
                                request,
                                receipt,
                                LocalReconcileOutcome::Committed,
                            )
                            .await?;
                    } else {
                        writer
                            .reconcile_terminal_observation(
                                request,
                                TerminalObservation::Committed { receipt },
                            )
                            .await?;
                    }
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
                    let request = request
                        .as_ref()
                        .ok_or_else(|| boundary("settlement request is absent"))?;
                    if request.topic == crate::HOS2_INSTALL_TOPIC_V1 {
                        writer
                            .settle_hos2_terminal(request, reason, LocalReconcileOutcome::Rejected)
                            .await?;
                    } else if crate::production_notes::is_notes_topic(&request.topic) {
                        writer
                            .settle_notes_terminal(request, reason, LocalReconcileOutcome::Rejected)
                            .await?;
                    } else if request.topic == crate::CALCULATOR_EVALUATE_TOPIC_V1 {
                        writer
                            .settle_calculator_terminal(
                                request,
                                reason,
                                LocalReconcileOutcome::Rejected,
                            )
                            .await?;
                    } else {
                        writer
                            .reconcile_terminal_observation(
                                request,
                                TerminalObservation::NotApplied { reason },
                            )
                            .await?;
                    }
                    fact = Fact::Succeeded;
                }
                Action::SettleQuarantined => {
                    match observation.as_ref() {
                        Some(ProductionTerminalObservation::Hos2ProtocolConflict { evidence }) => {
                            if let Some(owner) = hos2_owner.as_mut() {
                                owner.contradiction_observed();
                            }
                            writer
                                .settle_hos2_protocol_conflict(
                                    request
                                        .take()
                                        .ok_or_else(|| boundary("settlement request is absent"))?,
                                    evidence,
                                )
                                .await?;
                            if let Some(owner) = hos2_owner.as_mut() {
                                owner.contradiction_recorded();
                            }
                        }
                        Some(ProductionTerminalObservation::Quarantined { reason }) => {
                            let request = request
                                .as_ref()
                                .ok_or_else(|| boundary("settlement request is absent"))?;
                            if request.topic == crate::HOS2_INSTALL_TOPIC_V1 {
                                writer
                                    .reconcile(
                                        operation_id.as_ref().ok_or_else(|| {
                                            boundary("settlement identity is absent")
                                        })?,
                                        LocalReconcileOutcome::StillIndeterminate,
                                    )
                                    .await?;
                            } else {
                                writer
                                    .reconcile_terminal_observation(
                                        request,
                                        TerminalObservation::Quarantined { reason },
                                    )
                                    .await?;
                            }
                        }
                        _ => {
                            return Err(boundary(
                                "HIA requested quarantined settlement for another observation",
                            ));
                        }
                    }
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
                    streaming_completion = None;
                    fact = Fact::Succeeded;
                }
                Action::Done => {
                    let reconciled = machine.result()?;
                    drop(observation.take());
                    drop(request.take());
                    drop(operation_id.take());
                    // Failed application ACKs retain the original durable source
                    // terminal result; only its existing retirement path retries.
                    if let Some(operation_id) = notes_retirement_operation {
                        let _ = writer.retire_notes_receipt(target, operation_id).await;
                    } else {
                        let _ = writer.retry_notes_retirement(target).await;
                    }
                    let _ = writer.retry_calculator_retirement(target).await;
                    return Ok(reconciled);
                }
                Action::InvalidLimit => {
                    return Err(ProductionWriterError::Invalid(
                        "reconcile batch limit must be 1..=256".to_string(),
                    ));
                }
                Action::Start => return Err(boundary("HIA returned a non-effect initial phase")),
            }
        }
    }
    .await;
    // Every normally returned result completes this owner exactly as the source
    // wrapper does. Cancellation drops it without completion; an unrecorded
    // contradiction also remains fenced by the owner's original Drop.
    if let Some(owner) = hos2_owner {
        owner.complete();
    }
    result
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
