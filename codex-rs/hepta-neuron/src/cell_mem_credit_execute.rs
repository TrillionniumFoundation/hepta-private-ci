use super::*;
use crate::CellDirectQuarterPortV1;
use crate::CellDirectQuarterRequestV1;
use crate::CellMemNativePortV1;
use crate::CellMemNativeReturnV1;
use crate::CellMemStepEntryV1;
use crate::CellVersionTracePortV1;
use crate::CellVersionTraceRequestV1;
use crate::cell_mem_credit_records::NativeKind;
use crate::cell_mem_credit_records::RawReturn;
use crate::cell_mem_credit_wire::encode_parameters;
use std::time::Instant;

impl<W, CW, C, E> CellMemCreditOwnerV1<W, CW, C, E>
where
    W: AnchorWitnessStore,
    CW: AnchorWitnessStore,
    C: CellMemCreditClockV1,
    E: CellMemCreditCandidateEncoderV1,
{
    pub fn write(
        &mut self,
        operation: CellMemCreditOperationV1,
        source: &mut impl CellMemCreditParameterSourceV1,
        forward: &mut impl CellDirectQuarterPortV1,
        trace: &mut impl CellVersionTracePortV1,
        memory: &mut impl CellMemNativePortV1,
    ) -> Result<Arc<CellMemCreditWriteReceiptV1>, CellExecutionError> {
        self.require_current()?;
        if let Some(old) = self.completed_operation(&operation.id) {
            if let (
                Record::Write {
                    operation: original,
                    ..
                },
                Some(result),
            ) = (&old.intent, &old.write)
                && original == &operation
                && result.origin.parameters() == source.parameters()
            {
                return Ok(result.clone());
            }
            return Err(CellExecutionError::OperationConflict);
        }
        self.check_window(operation.window)?;
        if self.state.pending.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        if forward.library_digest() != self.state.profile.libraries.forward
            || trace.library_digest() != self.state.profile.libraries.trace
            || memory.library_digest() != self.state.profile.libraries.memory
        {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        // Measure and reserve before making the retained parameter copy.
        let p = source.parameters();
        let parameter_bytes = p
            .source_material()
            .len()
            .checked_add(p.head_bytes().len())
            .and_then(|n| n.checked_add(2048))
            .ok_or(CellExecutionError::CapacityExceeded)?;
        self.log.check_capacity(4096, 20)?;
        self.materials
            .reserve(parameter_bytes as u64 + 32768 + 36, 3)?;
        let held = p.clone();
        source.require_current()?;
        if source.parameters() != &held {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        self.check_window(operation.window)?;
        let parameters = self.materials.put(&encode_parameters(&held)?)?;
        self.start(
            Record::Write {
                operation: operation.clone(),
                parameters,
            },
            32768 + 36,
            2,
        )?;
        self.forward_call(forward)?;
        self.trace_call(trace)?;
        self.trace_call(trace)?;
        self.check_window(operation.window)?;
        self.record(Record::OriginReady)?;
        source.require_current()?;
        if source.parameters() != &held {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        self.check_window(operation.window)?;
        self.perform_mem(memory, || {
            source.require_current()?;
            if source.parameters() != &held {
                return Err(CellExecutionError::ModelBindingMismatch);
            }
            Ok(())
        })?;
        self.check_window(operation.window)?;
        self.completed_operation(&operation.id)
            .and_then(|c| c.write.clone())
            .ok_or(CellExecutionError::JournalCorrupt)
    }

    pub fn read(
        &mut self,
        request: CellMemCreditReadRequestV1,
        memory: &mut impl CellMemNativePortV1,
    ) -> Result<Arc<CellMemReadUseV1>, CellExecutionError> {
        self.require_current()?;
        if let Some(old) = self.completed_operation(&request.operation.id) {
            if old.intent == Record::Read(request.clone()) {
                let result = old.read.clone().ok_or(CellExecutionError::JournalCorrupt)?;
                self.check_window(request.operation.window)?;
                if !result.captured_within_original_window() {
                    return Err(CellExecutionError::DeadlineExceeded);
                }
                return Ok(result);
            }
            return Err(CellExecutionError::OperationConflict);
        }
        self.check_window(request.operation.window)?;
        if memory.library_digest() != self.state.profile.libraries.memory {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        self.start(Record::Read(request.clone()), 32768 + 36, 2)?;
        self.perform_mem(memory, || Ok(()))?;
        self.check_window(request.operation.window)?;
        self.completed_operation(&request.operation.id)
            .and_then(|c| c.read.clone())
            .ok_or(CellExecutionError::JournalCorrupt)
    }
    pub fn reset(
        &mut self,
        operation: CellMemCreditOperationV1,
        memory: &mut impl CellMemNativePortV1,
    ) -> Result<crate::CellMemReceiptV1, CellExecutionError> {
        self.require_current()?;
        if let Some(old) = self.completed_operation(&operation.id) {
            return if old.intent == Record::Reset(operation) {
                Ok(old.receipt.clone())
            } else {
                Err(CellExecutionError::OperationConflict)
            };
        }
        self.check_window(operation.window)?;
        if memory.library_digest() != self.state.profile.libraries.memory {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        self.start(Record::Reset(operation.clone()), 32768 + 36, 2)?;
        self.perform_mem(memory, || Ok(()))?;
        self.check_window(operation.window)?;
        self.completed_operation(&operation.id)
            .map(|c| c.receipt.clone())
            .ok_or(CellExecutionError::JournalCorrupt)
    }
    fn completed_operation(&self, id: &codex_hepta_types::StableId) -> Option<&state::Completed> {
        self.state.completed.iter().find(|c| match &c.intent {
            Record::Write { operation, .. } | Record::Reset(operation) => &operation.id == id,
            Record::Read(r) => &r.operation.id == id,
            _ => false,
        })
    }
    fn perform_mem(
        &mut self,
        memory: &mut impl CellMemNativePortV1,
        mut before_admit: impl FnMut() -> Result<(), CellExecutionError>,
    ) -> Result<(), CellExecutionError> {
        let input = self.state.mem_input()?;
        let prepared = match self.inner.prepare_mem(input)? {
            CellMemStepEntryV1::Ready(prepared) => *prepared,
            CellMemStepEntryV1::Replayed(_) => {
                return Err(CellExecutionError::OperationAlreadyCommitted);
            }
        };
        self.check_window(self.state.window()?)?;
        self.record(Record::MemPlanned)?;
        before_admit()?;
        self.check_window(self.state.window()?)?;
        let admitted = match self.inner.admit_mem(prepared) {
            Ok(admitted) => admitted,
            Err(error) => {
                self.healthy = false;
                return Err(error);
            }
        };
        let proposal = crate::run_cell_mem(
            admitted,
            &mut RecordedMem {
                owner: self,
                port: memory,
            },
        )?;
        let material = self.inner.seal_mem_result(&proposal)?;
        let bytes = self.state.envelope_bytes(&material)?;
        let semantic = self
            .state
            .pending
            .as_ref()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?
            .semantic;
        let reference = self.materials.put_envelope(semantic, &bytes)?;
        self.record(Record::Envelope(reference))?;
        // A complete native result remains recoverable/committable even when
        // return, file sync or commit crosses the original delivery deadline.
        self.finish_mem_readback()
    }

    fn forward_call(
        &mut self,
        port: &mut impl CellDirectQuarterPortV1,
    ) -> Result<(), CellExecutionError> {
        let expected = self.state.expected_native()?;
        if expected.kind != NativeKind::Forward || port.library_digest() != expected.library {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        let request = CellDirectQuarterRequestV1::decode(expected.library, &expected.input)
            .map_err(|_| CellExecutionError::InvalidInput)?;
        let at = self.check_window(self.state.window()?)?;
        self.record(Record::Begin {
            kind: expected.kind,
            at,
            library: expected.library,
            input: expected.input,
        })?;
        self.check_window(self.state.window()?)?;
        let started = Instant::now();
        let raw = request.dispatch(port)?;
        let elapsed_nanos = u64::try_from(started.elapsed().as_nanos())
            .map_err(|_| CellExecutionError::CapacityExceeded)?;
        self.record(Record::Returned {
            kind: NativeKind::Forward,
            elapsed_nanos,
            raw: RawReturn::from_forward(raw),
        })
    }
    pub(super) fn trace_call(
        &mut self,
        port: &mut impl CellVersionTracePortV1,
    ) -> Result<(), CellExecutionError> {
        let expected = self.state.expected_native()?;
        if !matches!(
            expected.kind,
            NativeKind::Birth | NativeKind::Advance | NativeKind::Credit
        ) || port.library_digest() != expected.library
        {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        let request = CellVersionTraceRequestV1::decode(expected.library, &expected.input)
            .map_err(|_| CellExecutionError::InvalidInput)?;
        let at = self.check_window(self.state.window()?)?;
        self.record(Record::Begin {
            kind: expected.kind,
            at,
            library: expected.library,
            input: expected.input,
        })?;
        self.check_window(self.state.window()?)?;
        let started = Instant::now();
        let raw = request.dispatch(port)?;
        let elapsed_nanos = u64::try_from(started.elapsed().as_nanos())
            .map_err(|_| CellExecutionError::CapacityExceeded)?;
        self.record(Record::Returned {
            kind: expected.kind,
            elapsed_nanos,
            raw: RawReturn::from_trace(raw),
        })
    }
}

struct RecordedMem<'a, W, CW, C, E, P>
where
    W: AnchorWitnessStore,
    CW: AnchorWitnessStore,
    C: CellMemCreditClockV1,
    E: CellMemCreditCandidateEncoderV1,
    P: CellMemNativePortV1,
{
    owner: &'a mut CellMemCreditOwnerV1<W, CW, C, E>,
    port: &'a mut P,
}
impl<W, CW, C, E, P> CellMemNativePortV1 for RecordedMem<'_, W, CW, C, E, P>
where
    W: AnchorWitnessStore,
    CW: AnchorWitnessStore,
    C: CellMemCreditClockV1,
    E: CellMemCreditCandidateEncoderV1,
    P: CellMemNativePortV1,
{
    fn library_digest(&self) -> Digest32 {
        self.port.library_digest()
    }
    fn transition(
        &mut self,
        source: &[u8; 68],
        command: &[u8; 68],
    ) -> Result<CellMemNativeReturnV1, CellExecutionError> {
        let expected = self.owner.state.expected_native()?;
        let mut input = source.to_vec();
        input.extend_from_slice(command);
        if expected.kind != NativeKind::Memory
            || expected.library != self.port.library_digest()
            || expected.input != input
        {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        let at = self.owner.check_window(self.owner.state.window()?)?;
        self.owner.record(Record::Begin {
            kind: NativeKind::Memory,
            at,
            library: expected.library,
            input,
        })?;
        self.owner.check_window(self.owner.state.window()?)?;
        let started = Instant::now();
        let actual = self.port.transition(source, command)?;
        let elapsed_nanos = u64::try_from(started.elapsed().as_nanos())
            .map_err(|_| CellExecutionError::CapacityExceeded)?;
        let raw = RawReturn::Memory(actual);
        raw.bounded()?;
        self.owner.record(Record::Returned {
            kind: NativeKind::Memory,
            elapsed_nanos,
            raw: raw.clone(),
        })?;
        let RawReturn::Memory(actual) = raw else {
            return Err(CellExecutionError::InvalidInput);
        };
        Ok(actual)
    }
}
