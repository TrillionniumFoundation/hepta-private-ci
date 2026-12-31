//! Immutable observer-callback prefixes for the existing ordinary trace owner.
//!
//! The caller can buffer or reorder events before invoking this observer. These
//! prefixes prove neither transport receive order nor what a model read before
//! choosing an action. This sidecar preserves both missing bindings explicitly.

use super::*;

/// The requested use of an observed prefix. Causal training requires evidence
/// from the actual model-input owner, which this client observation does not own.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum McpPrefixPurposeV1 {
    InspectCallbacks,
    TrainCausalPolicy,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum McpPrefixErrorV1 {
    UnknownCall,
    MissingModelInputBinding,
}

/// One immutable first-observation record. Bits address calls in the first-start
/// callback order of the bound V1 trace. They select only completion callbacks
/// observed before this call's first start callback. They do not assert transport
/// order or model visibility; timestamps and later replays never rewrite a mask.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ObservedMcpPrefixV1 {
    pub call_id: StableId,
    pub first_start_observation_ordinal: u64,
    pub first_completion_observation_ordinal: Option<u64>,
    pub observed_completions_mask: u64,
}

/// Opt-in wrapper over the original owner, request future and event receiver.
/// It adds no receiver, provider request, tool call or request-body observer.
pub struct OrdinaryMcpHistoryCaptureV1 {
    capture: OrdinaryMcpTraceCaptureV1,
    ordinal: u64,
    completed: u64,
    calls: Vec<ObservedMcpPrefixV1>,
}

impl OrdinaryMcpHistoryCaptureV1 {
    pub(super) fn new(capture: OrdinaryMcpTraceCaptureV1) -> CaptureResult<Self> {
        capture.check_live()?;
        if capture.phase != Phase::Prepared {
            return Err(CaptureError::InvalidSequence("late callback history"));
        }
        Ok(Self {
            capture,
            ordinal: 0,
            completed: 0,
            calls: Vec::new(),
        })
    }

    /// Directly delegates synchronous single-use dispatch to the original owner.
    pub fn dispatch<'a>(
        &'a mut self,
        client: &'a RemoteAppServerClient,
    ) -> impl Future<Output = CaptureResult<RemoteAppServerObservedResponse<TurnStartResponse>>> + 'a
    {
        self.capture.dispatch(client)
    }

    /// Pass the same borrowed event to this method from the original event loop.
    /// Source and pairing checks run before any history is retained. Duplicate
    /// events consume an ordinal but never replace a first-observation snapshot.
    /// The ordinal counts these invocations, not transport receive operations.
    pub fn observe(&mut self, event: &RemoteAppServerObservedEvent) -> CaptureResult<()> {
        let result = self.observe_checked(event);
        if let Err(error) = &result {
            self.capture.refuse(error.clone());
            self.calls.clear();
        }
        result
    }

    fn observe_checked(&mut self, event: &RemoteAppServerObservedEvent) -> CaptureResult<()> {
        self.capture.observe(event)?;
        self.ordinal = self
            .ordinal
            .checked_add(1)
            .ok_or(CaptureError::BudgetExceeded)?;
        let AppServerEvent::ServerNotification(notification) = event.event() else {
            return Ok(());
        };
        let (thread, turn, item, is_start) = match notification.as_ref() {
            ServerNotification::ItemStarted(value) => {
                (&value.thread_id, &value.turn_id, &value.item, true)
            }
            ServerNotification::ItemCompleted(value) => {
                (&value.thread_id, &value.turn_id, &value.item, false)
            }
            _ => return Ok(()),
        };
        if thread != self.capture.intent.thread_id.as_str()
            || self.capture.turn_id.as_ref().map(StableId::as_str) != Some(turn.as_str())
        {
            return Ok(());
        }
        let ThreadItem::McpToolCall { id, .. } = item else {
            return Ok(());
        };
        let index = self
            .calls
            .iter()
            .position(|call| call.call_id.as_str() == id);
        match (is_start, index) {
            (true, None) => {
                if self.calls.len() >= self.capture.scope.maximum_calls || self.calls.len() >= 64 {
                    return Err(CaptureError::BudgetExceeded);
                }
                self.calls.push(ObservedMcpPrefixV1 {
                    call_id: StableId::new(id.clone())
                        .map_err(|_| CaptureError::InvalidBinding("call ID"))?,
                    first_start_observation_ordinal: self.ordinal,
                    first_completion_observation_ordinal: None,
                    observed_completions_mask: self.completed,
                });
            }
            (false, Some(index))
                if self.calls[index]
                    .first_completion_observation_ordinal
                    .is_none() =>
            {
                self.calls[index].first_completion_observation_ordinal = Some(self.ordinal);
                self.completed |= 1_u64 << index;
            }
            (false, None) => {
                return Err(CaptureError::InvalidSequence(
                    "history completion without start",
                ));
            }
            (true, Some(_)) | (false, Some(_)) => {}
        }
        // Logical retained-byte accounting, matching the V1 capture convention.
        // Allocator overhead and caller-owned event copies are not RSS claims.
        let history_charge = self
            .calls
            .iter()
            .map(|call| 32 + call.call_id.as_str().len())
            .sum::<usize>();
        let pairing_charge = self
            .capture
            .pairing
            .as_ref()
            .ok_or(CaptureError::Incomplete)?
            .retained_charge();
        if HEADER_RESERVE + 128 + history_charge + pairing_charge
            > self.capture.scope.maximum_capture_bytes
        {
            return Err(CaptureError::BudgetExceeded);
        }
        Ok(())
    }

    pub fn cancel(&mut self) {
        self.capture.cancel();
        self.calls.clear();
    }

    pub fn revoke(&mut self) {
        self.capture.revoke();
        self.calls.clear();
    }

    pub fn observation_gap(&mut self) {
        self.capture.observation_gap();
        self.calls.clear();
    }

    /// The unchanged V1 trace and a separately versioned sidecar must jointly
    /// fit the original byte budget. The sidecar binds the exact V1 digest.
    pub fn finish(self) -> CaptureResult<OrdinaryObservedMcpHistoryV1> {
        let maximum = self.capture.scope.maximum_capture_bytes;
        let revocation = self.capture.revocation.clone();
        let deadline = self.capture.intent.deadline_ms;
        let started = self.capture.started;
        let duration = self.capture.scope.maximum_duration;
        let trace = self.capture.finish()?;
        if self.calls.len() != trace.call_count()
            || self
                .calls
                .iter()
                .any(|call| call.first_completion_observation_ordinal.is_none())
        {
            return Err(CaptureError::Incomplete);
        }
        let rows: Vec<_> = self.calls.iter().map(|call| json!({
            "callId": call.call_id.as_str(),
            "firstStartObservationOrdinal": call.first_start_observation_ordinal,
            "firstCompletionObservationOrdinal": call.first_completion_observation_ordinal,
            "observedCompletionsMaskHex": format!("{:016x}", call.observed_completions_mask),
        })).collect();
        let remaining = maximum
            .checked_sub(trace.payload().len())
            .ok_or(CaptureError::BudgetExceeded)?;
        let payload = BoundedCaptureBytes::encode(
            &json!({
                "schema": "hepta.observable_mcp_callback_history.v1",
                "traceDigest": trace.digest().to_string(),
                "prefixProfile": "observer_callback_completions_before_first_start.v1",
                "orderBasis": "observer_invocation_order",
                "transportDeliveryOrderBinding": "unknown",
                "modelInputBinding": "unknown",
                "decisionCohortBinding": "unknown",
                "observedCallbackCount": self.ordinal,
                "calls": rows,
            }),
            remaining,
        )?;
        // Encoding the second artifact must not extend the original export gate.
        if revocation.0.load(Ordering::Acquire) {
            return Err(CaptureError::Revoked);
        }
        if started.elapsed() >= duration || now_ms()? >= deadline {
            return Err(CaptureError::Expired);
        }
        let digest = Digest32::of_parts(&[b"hepta.observable_mcp_callback_history.v1", &payload]);
        Ok(OrdinaryObservedMcpHistoryV1 {
            trace,
            calls: self.calls,
            payload: Arc::from(payload),
            digest,
        })
    }
}

/// Process-local observed material. It has no wire constructor or training
/// authority. Callbacks may be reordered, and a call-start notification can
/// follow a result from the same model response cohort. Callback prefixes cannot
/// be promoted to transport-order evidence or model inputs.
pub struct OrdinaryObservedMcpHistoryV1 {
    trace: OrdinaryObservedMcpTraceArtifactV1,
    calls: Vec<ObservedMcpPrefixV1>,
    payload: Arc<[u8]>,
    digest: Digest32,
}

impl OrdinaryObservedMcpHistoryV1 {
    pub fn trace(&self) -> &OrdinaryObservedMcpTraceArtifactV1 {
        &self.trace
    }

    pub fn sidecar_payload(&self) -> &[u8] {
        &self.payload
    }

    pub fn sidecar_digest(&self) -> Digest32 {
        self.digest
    }

    /// Lookup keeps intended use explicit. Observation-only material cannot
    /// enter a causal imitation dataset through this accessor. This is not a
    /// global training gate: the existing trace and raw byte accessors remain.
    /// Actual input-owner evidence needs a distinct typed adapter and version.
    pub fn context_for_call(
        &self,
        call_id: &StableId,
        purpose: McpPrefixPurposeV1,
    ) -> Result<&ObservedMcpPrefixV1, McpPrefixErrorV1> {
        let prefix = self
            .calls
            .iter()
            .find(|call| &call.call_id == call_id)
            .ok_or(McpPrefixErrorV1::UnknownCall)?;
        match purpose {
            McpPrefixPurposeV1::InspectCallbacks => Ok(prefix),
            McpPrefixPurposeV1::TrainCausalPolicy => {
                Err(McpPrefixErrorV1::MissingModelInputBinding)
            }
        }
    }
}

#[cfg(test)]
#[path = "ordinary_mcp_history_tests.rs"]
mod tests;
