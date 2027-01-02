//! Reuse the original native transition validator under the dedicated profile.
//! These trusted host ports retain unknown execution and unknown token usage.
use super::super::super::DurableInferenceControl;
use super::super::super::Error;
use super::super::super::native::NativeDispatchRejection;
use super::super::super::native::NativeRunOutput;
use super::super::super::native::NativeRunRecord;
use super::NativeEvent;
use super::binding;
use super::journal::Event;

impl DurableInferenceControl {
    pub fn native_retrieval_started_v1(
        &mut self,
        request_id: &str,
        turn_id: String,
    ) -> Result<NativeRunRecord, Error> {
        binding::lifecycle_started(request_id, &turn_id)?;
        self.commit_retrieval_lifecycle(
            request_id,
            NativeEvent::Started {
                request_id: request_id.to_string(),
                turn_id,
            },
        )
    }

    pub fn reject_native_retrieval_before_start_v1(
        &mut self,
        request_id: &str,
        rejection: NativeDispatchRejection,
    ) -> Result<NativeRunRecord, Error> {
        binding::lifecycle_rejection(request_id, &rejection)?;
        self.commit_retrieval_lifecycle(
            request_id,
            NativeEvent::RejectBeforeStart {
                request_id: request_id.to_string(),
                rejection,
            },
        )
    }

    /// A cancellation request preserves the unresolved execution reservation.
    pub fn cancel_native_retrieval_v1(
        &mut self,
        request_id: &str,
    ) -> Result<NativeRunRecord, Error> {
        binding::lifecycle_request(request_id)?;
        let prepared = self
            .native_retrieval_prepared_dispatch_v1(request_id)?
            .ok_or(Error::RequestNotFound)?;
        if prepared.current().cancel_requested {
            return Ok(prepared.current().clone());
        }
        self.commit_retrieval_lifecycle(
            request_id,
            NativeEvent::Cancel {
                request_id: request_id.to_string(),
            },
        )
    }

    /// Only the unchanged original terminal rules may release the native slot.
    /// Provider completion is not an observation symbol, refund, or permission.
    pub fn settle_native_retrieval_v1(
        &mut self,
        request_id: &str,
        output: NativeRunOutput,
    ) -> Result<NativeRunRecord, Error> {
        binding::lifecycle_observation(request_id, &output)?;
        self.commit_retrieval_lifecycle(
            request_id,
            NativeEvent::Observe {
                request_id: request_id.to_string(),
                output,
                protected_output: None,
            },
        )
    }

    pub(super) fn commit_retrieval_lifecycle(
        &mut self,
        request_id: &str,
        transition: NativeEvent,
    ) -> Result<NativeRunRecord, Error> {
        binding::lifecycle(&transition)?;
        binding::lifecycle_request(request_id)?;
        let prepared = self
            .native_retrieval_prepared_dispatch_v1(request_id)?
            .ok_or(Error::RequestNotFound)?;
        let preparation_digest = prepared.preparation_digest().to_string();
        if let NativeEvent::Observe { .. } = &transition {
            let mut normalized = self.native.clone();
            normalized.apply_retrieval_transition(transition.clone())?;
            let next = normalized
                .records
                .get(request_id)
                .ok_or(Error::RequestNotFound)?;
            let previous = prepared.current();
            if previous.state == next.state
                && previous.turn_id == next.turn_id
                && previous.observation == next.observation
                && previous.protected_output == next.protected_output
            {
                return Ok(previous.clone());
            }
        }
        self.commit_retrieval_delivery(Event::Transition {
            native_request_id: request_id.to_string(),
            preparation_digest,
            transition,
        })?;
        self.native_retrieval_prepared_dispatch_v1(request_id)?
            .map(|record| record.current().clone())
            .ok_or(Error::RequestNotFound)
    }
}
