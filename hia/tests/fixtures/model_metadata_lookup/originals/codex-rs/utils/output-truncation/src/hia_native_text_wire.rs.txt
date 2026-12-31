//! Checked transport for HIA output-text and content-collection commands.

const SOURCE_BYTES: usize = 64;
const RESULT_BYTES: usize = 96;
type NativeResult<T> = Result<T, &'static str>;

#[derive(Clone, Copy)]
#[repr(u64)]
pub(super) enum Operation {
    FormatText = 0,
    TruncateText = 1,
    SignedTokenCount = 2,
    CollectKind = 3,
    CollectionStart = 4,
    Append = 5,
    CollectionFinish = 6,
    OutputKind = 7,
}

#[derive(Clone, Copy)]
pub(super) struct Request {
    pub(super) operation: Operation,
    pub(super) selector: u64,
    pub(super) state: u64,
    pub(super) first: u64,
    pub(super) second: u64,
    pub(super) third: u64,
}

impl Request {
    pub(super) fn new(operation: Operation) -> Self {
        Self {
            operation,
            selector: 0,
            state: 0,
            first: 0,
            second: 0,
            third: 0,
        }
    }

    fn encode(self) -> [u8; SOURCE_BYTES] {
        let mut source = [0_u8; SOURCE_BYTES];
        for (bytes, value) in source.chunks_exact_mut(8).zip([
            1,
            self.operation as u64,
            self.selector,
            self.state,
            self.first,
            self.second,
            self.third,
            0,
        ]) {
            bytes.copy_from_slice(&value.to_le_bytes());
        }
        source
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(super) enum Action {
    KeepText,
    FormatText { original_tokens: u64 },
    TruncateBytes,
    TruncateTokens,
    ReturnCount(u64),
    CollectText,
    IgnoreInput,
    CloneItems,
    BeginCombined,
    Append,
    NewlineAppend,
    BuildFormatted { original_tokens: u64 },
    IgnoreText,
    CloneOpaque,
}

#[derive(Debug, PartialEq, Eq)]
pub(super) struct Reply {
    pub(super) action: Action,
    pub(super) next_state: u64,
}

unsafe extern "C" {
    fn codex_hia_output_text_helpers(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_capacity: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

pub(super) fn call(request: Request) -> NativeResult<Reply> {
    let source = request.encode();
    let mut output = [0_u8; RESULT_BYTES];
    let mut workspace = [];
    // SAFETY: separate live arrays cover all advertised extents for this
    // synchronous call. HIA keeps no pointers and checks before writing.
    let returned = unsafe {
        codex_hia_output_text_helpers(
            source.as_ptr(),
            source.len() as u64,
            output.as_mut_ptr(),
            output.len() as u64,
            workspace.as_mut_ptr(),
            workspace.len() as u64,
        )
    };
    decode(request, &source, returned, &output)
}

fn word(bytes: &[u8], offset: usize) -> NativeResult<u64> {
    let field = bytes
        .get(offset..offset + 8)
        .ok_or("incomplete output-text word")?;
    let mut encoded = [0_u8; 8];
    encoded.copy_from_slice(field);
    Ok(u64::from_le_bytes(encoded))
}

fn decode(
    request: Request,
    source: &[u8; SOURCE_BYTES],
    returned: u64,
    output: &[u8],
) -> NativeResult<Reply> {
    if returned != RESULT_BYTES as u64 || output.len() != RESULT_BYTES {
        return Err("native output-text call rejected or returned an invalid extent");
    }
    if output[..SOURCE_BYTES] != source[..] || word(output, /*offset*/ 88)? != 0 {
        return Err("native output-text reply does not bind the whole request");
    }
    let command = word(output, /*offset*/ 64)?;
    let next_state = word(output, /*offset*/ 72)?;
    let value = word(output, /*offset*/ 80)?;
    if !matches!(command, 2 | 5 | 12) && value != 0 {
        return Err("native output-text command has an unexpected value");
    }
    if value > u64::MAX / 4 {
        return Err("native output-text count is outside its result domain");
    }
    let action = match (request.operation, command) {
        (Operation::FormatText, 1) => Action::KeepText,
        (Operation::FormatText, 2) => Action::FormatText {
            original_tokens: value,
        },
        (Operation::TruncateText, 3) if request.selector == 0 => Action::TruncateBytes,
        (Operation::TruncateText, 4) if request.selector == 1 => Action::TruncateTokens,
        (Operation::SignedTokenCount, 5) => Action::ReturnCount(value),
        (Operation::CollectKind, 6) if request.selector == 0 => Action::CollectText,
        (Operation::CollectKind, 7) if matches!(request.selector, 1..=3) => Action::IgnoreInput,
        (Operation::CollectionStart | Operation::CollectionFinish, 8) => Action::CloneItems,
        (Operation::CollectionStart, 9) => Action::BeginCombined,
        (Operation::Append, 10) => Action::Append,
        (Operation::Append, 11) => Action::NewlineAppend,
        (Operation::CollectionFinish, 12) => Action::BuildFormatted {
            original_tokens: value,
        },
        (Operation::OutputKind, 13) if request.selector == 0 => Action::IgnoreText,
        (Operation::OutputKind, 14) if matches!(request.selector, 1..=3) => Action::CloneOpaque,
        _ => return Err("native output-text command is outside the operation domain"),
    };
    match request.operation {
        Operation::Append => {
            if request.state >= request.first || request.state.checked_add(1) != Some(next_state) {
                return Err("native output-text append counter is invalid");
            }
        }
        Operation::CollectionFinish => {
            if request.first == 0 || request.state != request.first || next_state != request.state {
                return Err("native output-text collection is unfinished");
            }
        }
        Operation::FormatText
        | Operation::TruncateText
        | Operation::SignedTokenCount
        | Operation::CollectKind
        | Operation::CollectionStart
        | Operation::OutputKind => {
            if next_state != 0 {
                return Err("native output-text stateless result has state");
            }
        }
    }
    Ok(Reply { action, next_state })
}

#[cfg(test)]
#[path = "hia_native_text_wire_tests.rs"]
mod tests;
