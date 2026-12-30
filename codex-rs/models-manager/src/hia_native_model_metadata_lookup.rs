//! One native decision for the complete, ordered model metadata candidate list.
//!
//! Rust transports UTF-8 strings and admits an index. It does not perform a
//! prefix scan or a namespace retry. The caller retains the original ModelInfo
//! construction, unknown-model warning, and configuration overrides.

use codex_protocol::openai_models::ModelInfo;

const HEADER_BYTES: usize = 32;
const REPLY_BYTES: usize = 64;

#[derive(Debug, Eq, PartialEq)]
enum ReplyError {
    Extent,
    Schema,
    RequestEcho,
    Decision,
    Index,
    SelectedLength,
    MatchOffset,
}

pub(crate) fn select_index(model: &str, candidates: &[ModelInfo]) -> Option<usize> {
    let request = encode_request(model, candidates);
    let mut reply = [0_u8; REPLY_BYTES];
    let written =
        codex_utils_hia_native::model_metadata_lookup(&request, &mut reply, &mut [])
            .unwrap_or_else(|error| panic!("HIA model metadata lookup ABI failed: {error}"));
    admit(model, candidates, request.len(), &reply, written)
        .unwrap_or_else(|error| panic!("HIA model metadata lookup reply failed: {error:?}"))
}

fn length_word(value: usize) -> u64 {
    u64::try_from(value)
        .unwrap_or_else(|_| panic!("model metadata lookup length exceeds the u64 transport"))
}

fn add_extent(total: usize, added: usize) -> usize {
    total
        .checked_add(added)
        .filter(|length| *length <= isize::MAX.unsigned_abs())
        .unwrap_or_else(|| panic!("model metadata lookup frame exceeds a safe slice extent"))
}

fn encode_request(model: &str, candidates: &[ModelInfo]) -> Vec<u8> {
    let mut size = add_extent(HEADER_BYTES, model.len());
    for candidate in candidates {
        size = add_extent(size, 8);
        size = add_extent(size, candidate.slug.len());
    }
    let mut request = Vec::new();
    request
        .try_reserve_exact(size)
        .unwrap_or_else(|error| panic!("allocate model metadata lookup frame: {error}"));
    request.extend_from_slice(&1_u64.to_le_bytes());
    request.extend_from_slice(&length_word(candidates.len()).to_le_bytes());
    request.extend_from_slice(&length_word(model.len()).to_le_bytes());
    request.extend_from_slice(&0_u64.to_le_bytes());
    request.extend_from_slice(model.as_bytes());
    for candidate in candidates {
        request.extend_from_slice(&length_word(candidate.slug.len()).to_le_bytes());
        request.extend_from_slice(candidate.slug.as_bytes());
    }
    assert_eq!(request.len(), size, "model metadata lookup frame extent");
    request
}

fn word(bytes: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(
        bytes[at..at + 8]
            .try_into()
            .unwrap_or_else(|_| unreachable!("fixed model metadata lookup reply word")),
    )
}

fn admit(
    model: &str,
    candidates: &[ModelInfo],
    source_bytes: usize,
    reply: &[u8],
    written: u32,
) -> Result<Option<usize>, ReplyError> {
    if written as usize != REPLY_BYTES || reply.len() != REPLY_BYTES {
        return Err(ReplyError::Extent);
    }
    if word(reply, 0) != 1 {
        return Err(ReplyError::Schema);
    }
    if word(reply, 32) != length_word(model.len())
        || word(reply, 40) != length_word(candidates.len())
        || word(reply, 48) != length_word(source_bytes)
    {
        return Err(ReplyError::RequestEcho);
    }

    let kind = word(reply, 8);
    let index_word = word(reply, 16);
    let matched_length = word(reply, 24);
    let offset_word = word(reply, 56);
    if kind == 0 {
        if index_word != u64::MAX || matched_length != 0 || offset_word != 0 {
            return Err(ReplyError::Decision);
        }
        return Ok(None);
    }
    if kind != 1 && kind != 2 {
        return Err(ReplyError::Decision);
    }
    let index = usize::try_from(index_word).map_err(|_| ReplyError::Index)?;
    let selected = candidates.get(index).ok_or(ReplyError::Index)?;
    if matched_length != length_word(selected.slug.len()) {
        return Err(ReplyError::SelectedLength);
    }
    let offset = usize::try_from(offset_word).map_err(|_| ReplyError::MatchOffset)?;
    if kind == 1 && offset != 0 {
        return Err(ReplyError::MatchOffset);
    }
    if kind == 2
        && (offset == 0
            || offset > model.len()
            || !model.is_char_boundary(offset)
            || model.as_bytes().get(offset - 1) != Some(&b'/'))
    {
        return Err(ReplyError::MatchOffset);
    }
    let available = model
        .len()
        .checked_sub(offset)
        .ok_or(ReplyError::MatchOffset)?;
    if selected.slug.len() > available {
        return Err(ReplyError::SelectedLength);
    }
    Ok(Some(index))
}

#[cfg(test)]
#[path = "hia_native_model_metadata_lookup_tests.rs"]
mod tests;
