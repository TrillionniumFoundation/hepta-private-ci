//! Retain local observations when a real thread/read supplies terminal facts.

use super::NativeBoundaryStatus;
use super::NativeOwnerAuthority;
use super::NativeRunOutput;
use super::NativeRunRecord;
use super::Result;
use super::append_stop_reason;

pub(super) fn retain_local_history(
    record: &NativeRunRecord,
    output: &mut NativeRunOutput,
) -> Result<()> {
    let dispatch = record
        .dispatch
        .as_ref()
        .ok_or("reconciliation history has no durable dispatch")?;
    if output.thread_id != dispatch.thread_id
        || output.model_provider != dispatch.model_provider
        || output.model != record.request.model
        || record
            .turn_id
            .as_ref()
            .is_some_and(|turn| turn != &output.turn_id)
    {
        return Err("reconciled terminal does not match durable history identity".into());
    }

    let mut retained_non_success = false;
    if let Some(previous) = &record.observation {
        if previous.thread_id != output.thread_id
            || (!previous.turn_id.is_empty() && previous.turn_id != output.turn_id)
            || previous.model != output.model
            || previous.model_provider != output.model_provider
        {
            return Err("reconciled terminal does not match prior observation identity".into());
        }
        // A pre-ack observation may have no turn ID; the durable core permits
        // the actual receipt to bind it. A known different turn is rejected.
        // thread/read supplies no new usage. This is the earlier observation,
        // not a provider's final bill or proof that no later tokens were used.
        super::retain_reconciled_native_facts(output, Some(previous));
        // Match live event handling: physical completion cannot erase a local
        // cancellation, timeout or other previously observed boundary.
        if previous.boundary_status != NativeBoundaryStatus::Indeterminate {
            output.boundary_status = previous.boundary_status;
        }
        // The current retainer already preserves reasons for these restrictive
        // boundaries. Add other durable reasons without dropping provider facts
        // or appending the same restrictive reason a second time.
        if !matches!(
            previous.boundary_status,
            NativeBoundaryStatus::Cancelled
                | NativeBoundaryStatus::TimedOut
                | NativeBoundaryStatus::Quarantined
        ) && let Some(reason) = &previous.stop_reason
            && output.stop_reason.as_ref() != Some(reason)
        {
            output.stop_reason = Some(append_stop_reason(
                output.stop_reason.take(),
                reason.clone(),
            ));
        }
        retained_non_success =
            matches!(
                previous.boundary_status,
                NativeBoundaryStatus::Cancelled
                    | NativeBoundaryStatus::TimedOut
                    | NativeBoundaryStatus::Quarantined
                    | NativeBoundaryStatus::Failed
                    | NativeBoundaryStatus::Interrupted
            ) || matches!(previous.owner_authority, NativeOwnerAuthority::Lost { .. });
    }
    if record.cancel_requested && !retained_non_success {
        // Cancel is durable intent, also used after transport failure. It does
        // not establish whether the user cancelled or a deadline elapsed, and
        // an untyped stop message cannot supply that missing classification.
        output.boundary_status = NativeBoundaryStatus::Quarantined;
        output.stop_reason = Some(append_stop_reason(
            output.stop_reason.take(),
            "recovered cancellation intent; prior stop cause is unknown".to_string(),
        ));
    }
    Ok(())
}
