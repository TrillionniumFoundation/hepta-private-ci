//! Checked borrowed-buffer transport for native stream-text helper decisions.

pub(super) type NativeResult<T> = Result<T, &'static str>;
const SOURCE_BYTES: usize = 64;
const RESULT_BYTES: usize = 96;

#[derive(Clone, Copy)]
#[repr(u64)]
pub(super) enum Operation {
    Empty = 0,
    Collect = 1,
    Extract = 2,
    Map = 3,
}

#[derive(Clone, Copy)]
pub(super) struct Request {
    pub(super) operation: Operation,
    pub(super) selector: u64,
    pub(super) state: u64,
    pub(super) first: u64,
    pub(super) second: u64,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(super) enum Action {
    Empty(bool),
    CitationPush,
    CitationFinish,
    CitationReturn,
    PlanPush,
    PlanFinish,
    PlanReturn,
    ExtractIgnore,
    ExtractClear,
    ExtractAppend,
    ExtractNone,
    ExtractSome,
    MapNormal,
    MapStart,
    MapDelta,
    MapEnd,
}

#[derive(Debug)]
pub(super) struct Reply {
    pub(super) action: Action,
    pub(super) next_state: u64,
}

unsafe extern "C" {
    fn codex_hia_stream_text_helpers(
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
            self.selector,
            self.state,
            self.first,
            self.second,
            0,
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
    // SAFETY: separate live arrays cover every advertised extent throughout
    // this synchronous call. The native entry retains no pointers.
    let returned = unsafe {
        codex_hia_stream_text_helpers(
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
        .ok_or("stream helper response has an incomplete word")?;
    let mut encoded = [0_u8; 8];
    encoded.copy_from_slice(field);
    Ok(u64::from_le_bytes(encoded))
}

fn decode(source: &[u8; SOURCE_BYTES], returned: u64, output: &[u8]) -> NativeResult<Reply> {
    if returned >> 32 != 0 {
        return Err("native stream helper wrapper rejected the frame");
    }
    if returned == u64::from(u32::MAX) {
        return Err("native stream helper frame is invalid");
    }
    if returned == u64::from(u32::MAX - 1) {
        return Err("native stream helper output is too short");
    }
    if returned != RESULT_BYTES as u64 || output.len() != RESULT_BYTES {
        return Err("native stream helper result extent is invalid");
    }
    if output[..SOURCE_BYTES] != source[..] || word(output, /*offset*/ 88)? != 0 {
        return Err("native stream helper response does not bind the complete request");
    }
    let operation = word(source, /*offset*/ 8)?;
    let selector = word(source, /*offset*/ 16)?;
    let state = word(source, /*offset*/ 24)?;
    let command = word(output, /*offset*/ 64)?;
    let next_state = word(output, /*offset*/ 72)?;
    let value = word(output, /*offset*/ 80)?;
    if command != 1 && value != 0 {
        return Err("native stream helper command has an unexpected value");
    }
    let (action, domain) = match command {
        1 if value <= 1 => (Action::Empty(value != 0), 0),
        2 => (Action::CitationPush, 1),
        3 => (Action::CitationFinish, 1),
        4 => (Action::CitationReturn, 1),
        5 => (Action::PlanPush, 1),
        6 => (Action::PlanFinish, 1),
        7 => (Action::PlanReturn, 1),
        8 => (Action::ExtractIgnore, 2),
        9 => (Action::ExtractClear, 2),
        10 => (Action::ExtractAppend, 2),
        11 => (Action::ExtractNone, 2),
        12 => (Action::ExtractSome, 2),
        13 => (Action::MapNormal, 3),
        14 => (Action::MapStart, 3),
        15 => (Action::MapDelta, 3),
        16 => (Action::MapEnd, 3),
        _ => return Err("native stream helper command is unknown"),
    };
    if operation != domain {
        return Err("native stream helper command has the wrong operation");
    }
    match operation {
        0 | 3 if next_state != 0 => {
            return Err("native stream helper stateless result has state");
        }
        1 => {
            let required = match action {
                Action::CitationPush | Action::PlanPush => 1,
                Action::CitationFinish | Action::PlanFinish => 2,
                Action::CitationReturn | Action::PlanReturn => 3,
                _ => return Err("native stream helper has a non-collector command"),
            };
            if state >= 3
                || next_state != state + 1
                || next_state != required
                || (selector == 0) != (command < 5)
            {
                return Err("native stream helper collector phase is invalid");
            }
        }
        2 if next_state > 1 => {
            return Err("native stream helper extraction state is invalid");
        }
        _ => {}
    }
    Ok(Reply { action, next_state })
}

#[cfg(test)]
#[path = "hia_native_stream_text_helpers_wire_tests.rs"]
mod tests;
