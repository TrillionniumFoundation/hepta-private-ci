//! One original Tool owner slot, moved through queue and actual dispatch.
use super::*;

pub(super) struct ProviderToolSlot {
    owner: Arc<ToolAttemptCaptureV1>,
    generation: u64,
    state: Mutex<SlotState>,
}

struct SlotState {
    active: bool,
    origin: Option<(ProviderToolInputV1, ProviderToolOutputV1)>,
    arguments: Option<String>,
    tool: Option<ToolAttemptRecordV1>,
    terminal: Option<ProviderToolTerminalV1>,
}

struct ReleasedMaterial {
    origin: Option<(ProviderToolInputV1, ProviderToolOutputV1)>,
    arguments: Option<String>,
    tool: Option<ToolAttemptRecordV1>,
    terminal: Option<ProviderToolTerminalV1>,
}

impl SlotState {
    fn release(&mut self) -> ReleasedMaterial {
        self.active = false;
        ReleasedMaterial {
            origin: self.origin.take(),
            arguments: self.arguments.take(),
            tool: self.tool.take(),
            terminal: self.terminal.take(),
        }
    }
}

impl ProviderToolSlot {
    pub(super) fn reserve(owner: Arc<ToolAttemptCaptureV1>, generation: u64) -> Option<Arc<Self>> {
        {
            let mut state = owner.state.lock().ok()?;
            if !state.enabled || state.generation != generation {
                return None;
            }
            if state.pending + state.records.len() + state.bound_records.len() >= state.capacity {
                state.refused = state.refused.saturating_add(/*rhs*/ 1);
                return None;
            }
            state.pending += 1;
        }
        Some(Arc::new(Self {
            owner,
            generation,
            state: Mutex::new(SlotState {
                active: true,
                origin: None,
                arguments: None,
                tool: None,
                terminal: None,
            }),
        }))
    }

    pub(super) fn install(
        &self,
        input: ProviderToolInputV1,
        output: ProviderToolOutputV1,
        arguments: String,
    ) {
        if let Ok(mut state) = self.state.lock() {
            state.origin = Some((input, output));
            state.arguments = Some(arguments);
        }
    }

    pub(super) fn provider_closed(&self, terminal: ProviderToolTerminalV1) {
        let ready = if let Ok(mut state) = self.state.lock() {
            if !state.active {
                return;
            }
            state.terminal = Some(terminal);
            state.tool.is_some().then(|| state.release())
        } else {
            None
        };
        if let Some(ready) = ready {
            self.publish(ready);
        }
    }

    fn tool_closed(&self, tool: ToolAttemptRecordV1) {
        let ready = if let Ok(mut state) = self.state.lock() {
            if !state.active {
                return;
            }
            state.tool = Some(tool);
            state.terminal.is_some().then(|| state.release())
        } else {
            None
        };
        if let Some(ready) = ready {
            self.publish(ready);
        }
    }

    fn publish(&self, ready: ReleasedMaterial) {
        // Both locks are released during serialization and material destruction.
        let mut record = ready.origin.and_then(|(input, output)| {
            ProviderBoundToolRecordV1::new(input, output, ready.terminal?, ready.tool?)
        });
        drop(ready.arguments);
        if let Ok(mut owner) = self.owner.state.lock() {
            owner.pending -= 1;
            // This is the same mutex used by stop/restart: publication and slot
            // release have one owner linearization point, not two enabled reads.
            if owner.enabled
                && owner.generation == self.generation
                && let Some(record) = record.take()
            {
                owner.bound_records.push_back(Arc::new(record));
            }
        }
    }

    // Only the not-yet-attached ticket calls this. An executing tool instead
    // closes its actual record, even if provider evidence remains unknown.
    fn abandon(&self) {
        let discarded = if let Ok(mut state) = self.state.lock() {
            if !state.active {
                return;
            }
            state.release()
        } else {
            return;
        };
        if let Ok(mut owner) = self.owner.state.lock() {
            owner.pending -= 1;
        }
        drop(discarded);
    }
}

impl Drop for ProviderToolSlot {
    fn drop(&mut self) {
        self.abandon();
    }
}

/// No Clone or public constructor. A queued ticket is not a tool observation.
pub(crate) struct ProviderToolTicket {
    slot: Option<Arc<ProviderToolSlot>>,
}
impl fmt::Debug for ProviderToolTicket {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("ProviderToolTicket").finish_non_exhaustive()
    }
}
impl ProviderToolTicket {
    pub(super) fn new(slot: Arc<ProviderToolSlot>) -> Self {
        Self { slot: Some(slot) }
    }

    pub(crate) fn attach(
        mut self,
        session: &Session,
        turn: &TurnContext,
        call: &ToolCall,
        source: &ToolCallSource,
        attempt: &ToolDispatchAttemptId,
        cancellation: &CancellationToken,
    ) -> Option<PendingToolAttempt> {
        let slot = self.slot.as_ref()?;
        let mut state = slot.state.lock().ok()?;
        let (input, output) = state.origin.as_ref()?;
        let arguments = state.arguments.as_ref()?;
        let matches_payload = match &call.payload {
            ToolPayload::Function { arguments: actual } => {
                output.kind == "function_arguments" && actual == arguments
            }
            ToolPayload::Custom { input: actual } => {
                output.kind == "custom_input" && actual == arguments
            }
            _ => false,
        };
        let name_len =
            call.tool_name
                .name
                .len()
                .checked_add(call.tool_name.namespace.as_ref().map_or(
                    /*default*/ 0,
                    |name| name.len().saturating_add(/*rhs*/ 1),
                ));
        if !state.active
            || !matches!(source, ToolCallSource::Direct)
            || call.encrypted_function_args.is_some()
            || input.binding().thread_id != session.thread_id.to_string()
            || input.binding().turn_id != turn.sub_id
            || output.call_id != call.call_id
            || output.raw_tool_name.clone().with_default_namespace() != call.tool_name
            || attempt.as_str().len() > MAX_ID_BYTES
            || name_len.is_none_or(|length| length > MAX_ID_BYTES)
            || !matches_payload
        {
            return None;
        }
        let arguments = ToolAttemptTextV1::Text {
            format: output.kind,
            text: state.arguments.take()?,
        };
        drop(state);
        let slot = self.slot.take()?;
        Some(PendingToolAttempt {
            owner: Arc::clone(&slot.owner),
            record: Some(record_for_call(session, turn, call, attempt, arguments)),
            attempt: attempt.clone(),
            cancellation: cancellation.clone(),
            provider: Some(ProviderToolGuard { slot }),
        })
    }
}
impl Drop for ProviderToolTicket {
    fn drop(&mut self) {
        if let Some(slot) = self.slot.take() {
            slot.abandon();
        }
    }
}

pub(crate) struct ProviderToolGuard {
    slot: Arc<ProviderToolSlot>,
}
impl ProviderToolGuard {
    pub(crate) fn close(self, tool: ToolAttemptRecordV1) {
        self.slot.tool_closed(tool);
    }
}
