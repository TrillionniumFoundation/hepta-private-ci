use super::*;
use crate::CellDirectQuarterRequestV1;
use crate::CellVersionTraceOperationV1;
use crate::CellVersionTraceRequestV1;
use crate::CellVersionTraceStateV1;
use crate::cell_mem_credit_parameters::CREDIT_Q24;

pub(crate) struct ExpectedCall {
    pub(crate) kind: NativeKind,
    pub(crate) library: Digest32,
    pub(crate) input: Vec<u8>,
}
impl State {
    pub(crate) fn expected_native(&self) -> Result<ExpectedCall, CellExecutionError> {
        let p = self
            .pending
            .as_ref()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        if p.calls.last().is_some_and(|c| c.returned.is_none()) {
            return Err(CellExecutionError::InferencePending);
        }
        let n = p.calls.len();
        match &p.intent {
            Record::Write { .. } if n == 0 => {
                let parameters = p
                    .parameters
                    .as_ref()
                    .ok_or(CellExecutionError::JournalCorrupt)?;
                let r = CellDirectQuarterRequestV1::new(
                    self.profile.libraries.forward,
                    p.semantic,
                    i64::from(parameters.bias_q24()),
                )
                .map_err(|_| CellExecutionError::InvalidInput)?;
                Ok(ExpectedCall {
                    kind: NativeKind::Forward,
                    library: r.library_digest(),
                    input: r.input().to_vec(),
                })
            }
            Record::Write { .. } if n == 1 => {
                forward(&p.calls[0])?;
                trace_call(
                    self.profile.libraries.trace,
                    p.semantic,
                    p.semantic,
                    NativeKind::Birth,
                    &CellVersionTraceStateV1::genesis(),
                    CellVersionTraceOperationV1::Birth,
                )
            }
            Record::Write { .. } if n == 2 => {
                forward(&p.calls[0])?;
                let birth = trace(&p.calls[1])?;
                trace_call(
                    self.profile.libraries.trace,
                    p.semantic,
                    p.semantic,
                    NativeKind::Advance,
                    birth.state_after(),
                    CellVersionTraceOperationV1::Advance {
                        b_q24: i64::from(CREDIT_Q24 / 4),
                    },
                )
            }
            Record::Write { .. } => {
                self.memory_call(n.checked_sub(3).ok_or(CellExecutionError::JournalCorrupt)?)
            }
            Record::Read(_) | Record::Reset(_) => self.memory_call(n),
            Record::Credit { outcome, .. } if n == 0 => {
                let origin = p
                    .origin
                    .as_ref()
                    .ok_or(CellExecutionError::JournalCorrupt)?;
                let g = 2 * (i64::from(origin.value_q24()) - i64::from(outcome.target));
                if !(-i64::from(CREDIT_Q24)..=i64::from(CREDIT_Q24)).contains(&g) {
                    return Err(CellExecutionError::InvalidInput);
                }
                trace_call(
                    self.profile.libraries.trace,
                    origin.advance.request().context(),
                    p.semantic,
                    NativeKind::Credit,
                    origin.advance.state_after(),
                    CellVersionTraceOperationV1::Read { g_q24: g },
                )
            }
            _ => Err(CellExecutionError::OperationConflict),
        }
    }
    pub(super) fn begin_native(
        &mut self,
        kind: NativeKind,
        at: u64,
        library: Digest32,
        input: &[u8],
    ) -> Result<(), CellExecutionError> {
        let expected = self.expected_native()?;
        let window = self.window()?;
        if at < window.not_before || at >= window.deadline {
            return Err(CellExecutionError::DeadlineExceeded);
        }
        if let Record::Credit { outcome, .. } = &self
            .pending
            .as_ref()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?
            .intent
            && at < outcome.observed_at
        {
            return Err(CellExecutionError::DeadlineExceeded);
        }
        if kind != expected.kind || library != expected.library || input != expected.input {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        self.observe(at)?;
        let p = self
            .pending
            .as_mut()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        p.remaining_calls = p
            .remaining_calls
            .checked_sub(1)
            .ok_or(CellExecutionError::CapacityExceeded)?;
        self.begun = self
            .begun
            .checked_add(1)
            .ok_or(CellExecutionError::CapacityExceeded)?;
        p.calls.push(Call {
            kind,
            at,
            library,
            input: input.to_vec(),
            returned: None,
        });
        Ok(())
    }

    pub(super) fn return_native(
        &mut self,
        kind: NativeKind,
        elapsed_nanos: u64,
        raw: &RawReturn,
    ) -> Result<(), CellExecutionError> {
        raw.bounded()?;
        if (kind == NativeKind::Memory) != matches!(raw, RawReturn::Memory(_)) {
            return Err(CellExecutionError::InvalidInput);
        }
        let call = self
            .pending
            .as_mut()
            .and_then(|p| p.calls.last_mut())
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        if call.kind != kind || call.returned.is_some() {
            return Err(CellExecutionError::OperationConflict);
        }
        self.returned = self
            .returned
            .checked_add(1)
            .ok_or(CellExecutionError::CapacityExceeded)?;
        self.returned_wall_nanos = self
            .returned_wall_nanos
            .checked_add(u128::from(elapsed_nanos))
            .ok_or(CellExecutionError::CapacityExceeded)?;
        call.returned = Some(raw.clone());
        Ok(())
    }
    pub(super) fn finish_origin(&mut self) -> Result<(), CellExecutionError> {
        let p = self
            .pending
            .as_ref()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        let Record::Write { operation, .. } = &p.intent else {
            return Err(CellExecutionError::InvalidInput);
        };
        if p.calls.len() != 3 || p.origin.is_some() || p.mem_planned {
            return Err(CellExecutionError::OperationConflict);
        }
        let f = forward(&p.calls[0])?;
        let birth = trace(&p.calls[1])?;
        let advance = trace(&p.calls[2])?;
        let parameters = p
            .parameters
            .as_ref()
            .ok_or(CellExecutionError::JournalCorrupt)?
            .clone();
        let value =
            i32::try_from(f.value_q24()).map_err(|_| CellExecutionError::ModelBindingMismatch)?;
        let state = advance.state_after();
        if state.current_version() != 1
            || state.tick() != 1
            || state.eligibility_q24() != [i64::from(CREDIT_Q24 / 4), 0, 0, 0, 0, 0, 0, 0]
        {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        let input = crate::CellMemStepInputV1 {
            operation_id: operation.id.clone(),
            snapshot: p.before.clone(),
            macro_sequence: operation.sequence,
            action: crate::CellMemActionV1::Write(value),
        };
        let origin = Arc::new(CellMemWriteOriginV1 {
            identity: p.semantic,
            parameters,
            input,
            window: operation.window,
            forward: f,
            birth,
            advance,
        });
        self.pending
            .as_mut()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?
            .origin = Some(origin);
        Ok(())
    }
    fn memory_call(&self, index: usize) -> Result<ExpectedCall, CellExecutionError> {
        let p = self
            .pending
            .as_ref()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        if !p.mem_planned {
            return Err(CellExecutionError::InferenceNotAdmitted);
        }
        let input = self.mem_input()?;
        let schedule = crate::cell_mem_native::plan(&self.spec.definition, &input)?;
        let next = schedule
            .get(index)
            .ok_or(CellExecutionError::OperationConflict)?;
        let calls: Vec<_> = p
            .calls
            .iter()
            .filter(|c| c.kind == NativeKind::Memory)
            .collect();
        if calls.len() != index {
            return Err(CellExecutionError::OperationConflict);
        }
        let mut frames = input.snapshot.checkpoint.frames;
        for (step, call) in schedule.iter().zip(calls) {
            let Some(RawReturn::Memory(actual)) = &call.returned else {
                return Err(CellExecutionError::InferencePending);
            };
            let expected =
                crate::cell_mem_native::expected_output(&frames[step.slot], &step.command)?;
            if actual.status != 88 || actual.output != expected {
                return Err(CellExecutionError::StateTransitionRejected);
            }
            frames[step.slot].copy_from_slice(&actual.output[16..84]);
        }
        let mut input = frames[next.slot].to_vec();
        input.extend_from_slice(&next.command);
        Ok(ExpectedCall {
            kind: NativeKind::Memory,
            library: self.profile.libraries.memory,
            input,
        })
    }
    pub(crate) fn checked_credit(
        &self,
    ) -> Result<crate::CellVersionTraceReceiptV1, CellExecutionError> {
        let p = self
            .pending
            .as_ref()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        if !matches!(p.intent, Record::Credit { .. }) || p.calls.len() != 1 {
            return Err(CellExecutionError::InvalidInput);
        }
        trace(&p.calls[0])
    }
}
fn forward(call: &Call) -> Result<crate::CellDirectQuarterReceiptV1, CellExecutionError> {
    if call.kind != NativeKind::Forward {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let r = CellDirectQuarterRequestV1::decode(call.library, &call.input)
        .map_err(|_| CellExecutionError::JournalCorrupt)?;
    let raw = call
        .returned
        .as_ref()
        .ok_or(CellExecutionError::InferencePending)?
        .forward()?;
    r.validate_return(&raw)
        .map_err(|_| CellExecutionError::StateTransitionRejected)
}
fn trace(call: &Call) -> Result<crate::CellVersionTraceReceiptV1, CellExecutionError> {
    let r = CellVersionTraceRequestV1::decode(call.library, &call.input)
        .map_err(|_| CellExecutionError::JournalCorrupt)?;
    let raw = call
        .returned
        .as_ref()
        .ok_or(CellExecutionError::InferencePending)?
        .trace()?;
    r.validate_return(&raw)
        .map_err(|_| CellExecutionError::StateTransitionRejected)
}
fn trace_call(
    library: Digest32,
    context: Digest32,
    source: Digest32,
    kind: NativeKind,
    state: &CellVersionTraceStateV1,
    operation: CellVersionTraceOperationV1,
) -> Result<ExpectedCall, CellExecutionError> {
    let mut bytes = b"hepta.cell.mem-credit.trace-command.v1\0".to_vec();
    bytes.extend_from_slice(source.as_array());
    bytes.push(kind as u8);
    let r = CellVersionTraceRequestV1::new(
        library,
        context,
        Digest32::of_bytes(&bytes),
        state,
        operation,
    )
    .map_err(|_| CellExecutionError::InvalidInput)?;
    Ok(ExpectedCall {
        kind,
        library,
        input: r.input().to_vec(),
    })
}
