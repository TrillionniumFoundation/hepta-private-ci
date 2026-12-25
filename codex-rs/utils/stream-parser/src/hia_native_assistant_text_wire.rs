//! Fixed borrowed-buffer transport for HIA assistant composition decisions.

pub(super) type NativeResult<T> = Result<T, &'static str>;
const SOURCE_BYTES: usize = 64;
const RESULT_BYTES: usize = 96;

#[derive(Clone, Copy)]
#[repr(u64)]
pub(super) enum Operation {
    Push = 0,
    Finish = 1,
    IsEmpty = 2,
}

#[derive(Clone, Copy, Default)]
pub(super) struct Observation {
    pub(super) visible_bytes: u64,
    pub(super) citations: u64,
    pub(super) segments: u64,
}

#[derive(Clone, Copy)]
pub(super) struct Request {
    pub(super) operation: Operation,
    pub(super) plan_mode: bool,
    pub(super) phase: u64,
    pub(super) observed: Observation,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(super) enum Action {
    CitationPush,
    CitationFinish,
    ReturnCitation,
    PlanPush,
    ReturnPlan,
    PlanFinish,
    ReturnPlanWithTail,
    ReturnPlanWithoutTail,
    Empty(bool),
}

#[derive(Debug)]
pub(super) struct Reply {
    pub(super) action: Action,
    pub(super) next_phase: u64,
}

unsafe extern "C" {
    fn codex_hia_assistant_text(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_capacity: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

impl Request {
    fn encode(self) -> [u8; SOURCE_BYTES] {
        let mut source = [0_u8; SOURCE_BYTES];
        for (field, value) in source.chunks_exact_mut(8).zip([
            1,
            self.operation as u64,
            u64::from(self.plan_mode),
            self.phase,
            self.observed.visible_bytes,
            self.observed.citations,
            self.observed.segments,
            0,
        ]) {
            field.copy_from_slice(&value.to_le_bytes());
        }
        source
    }
}

pub(super) fn call(request: Request) -> NativeResult<Reply> {
    let source = request.encode();
    let mut output = [0_u8; RESULT_BYTES];
    let mut workspace = [];
    // SAFETY: these separate live arrays cover the advertised extents during
    // this synchronous call. The checked native entry retains no pointers.
    let returned = unsafe {
        codex_hia_assistant_text(
            source.as_ptr(),
            source.len() as u64,
            output.as_mut_ptr(),
            output.len() as u64,
            workspace.as_mut_ptr(),
            workspace.len() as u64,
        )
    };
    decode(&source, returned, &output)
}

fn word(bytes: &[u8], offset: usize) -> NativeResult<u64> {
    let field = bytes
        .get(offset..offset + 8)
        .ok_or("assistant decision has an incomplete word")?;
    let mut encoded = [0_u8; 8];
    encoded.copy_from_slice(field);
    Ok(u64::from_le_bytes(encoded))
}

fn decode(source: &[u8; SOURCE_BYTES], returned: u64, output: &[u8]) -> NativeResult<Reply> {
    if returned >> 32 != 0 {
        return Err("native assistant wrapper rejected the request");
    }
    if returned == u64::from(u32::MAX) {
        return Err("native assistant request is invalid");
    }
    if returned == u64::from(u32::MAX - 1) {
        return Err("native assistant output capacity is insufficient");
    }
    if returned != RESULT_BYTES as u64 || output.len() != RESULT_BYTES {
        return Err("native assistant result extent is invalid");
    }
    if output[..SOURCE_BYTES] != source[..] || word(output, 88)? != 0 {
        return Err("native assistant result is not bound to the complete request");
    }
    let kind = word(output, 64)?;
    let next_phase = word(output, 72)?;
    let value = word(output, 80)?;
    if next_phase <= word(source, 24)? || next_phase > 4 {
        return Err("native assistant phase did not advance");
    }
    if kind != 9 && value != 0 {
        return Err("native assistant command has an unexpected value");
    }
    let (action, required_phase) = match kind {
        1 => (Action::CitationPush, 1),
        2 => (Action::CitationFinish, 1),
        3 => (Action::ReturnCitation, 4),
        4 => (Action::PlanPush, 2),
        5 => (Action::ReturnPlan, 4),
        6 => (Action::PlanFinish, 3),
        7 => (Action::ReturnPlanWithTail, 4),
        8 => (Action::ReturnPlanWithoutTail, 4),
        9 if value <= 1 => (Action::Empty(value != 0), 4),
        _ => return Err("native assistant command is unknown"),
    };
    if next_phase != required_phase {
        return Err("native assistant command phase is invalid");
    }
    Ok(Reply { action, next_phase })
}

#[cfg(test)]
#[path = "hia_native_assistant_text_wire_tests.rs"]
mod tests;
