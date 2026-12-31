//! Typed transport for HIA-owned complete support ordering and normalization.
//!
//! The packet contains complete typed records. This adapter performs no support
//! comparison, validity decision, duplicate admission, or fallback calculation.
use super::KnowledgeGenerationErrorV2;
use super::KnowledgeSupportV2;
use super::MAX_SUPPORTS_PER_RELATION_V2;

const HEADER_BYTES: usize = 64;
const RECORD_BYTES: usize = 256;

#[derive(Clone, Copy)]
pub(super) enum Action {
    #[cfg(test)]
    KeepAll,
    RemoveTombstones,
}

impl Action {
    fn word(self) -> u64 {
        match self {
            #[cfg(test)]
            Self::KeepAll => 1,
            Self::RemoveTombstones => 2,
        }
    }
}

pub(super) fn normalize(
    supports: &mut [KnowledgeSupportV2],
    action: Action,
) -> Result<usize, KnowledgeGenerationErrorV2> {
    let source = encode(supports, action.word())?;
    let encoded_count = if supports.len() <= MAX_SUPPORTS_PER_RELATION_V2 {
        supports.len()
    } else {
        0
    };
    let mut output = vec![0xa5; HEADER_BYTES + encoded_count * 8];
    let mut workspace = vec![0; encoded_count * 16];
    let written = codex_utils_hia_native::knowledge_support_normalize(
        &source,
        &mut output,
        &mut workspace,
    )
    .map_err(|_| KnowledgeGenerationErrorV2::NativeBoundary)?;
    let reply = decode(&source, supports.len(), written, &output)?;
    if reply.status == 1 {
        return Err(KnowledgeGenerationErrorV2::SupportLimitExceeded);
    }
    apply_permutation(supports, reply.destinations)?;
    match reply.status {
        0 => Ok(reply.retained),
        2 => Err(KnowledgeGenerationErrorV2::EmptyDigest("support_fact")),
        3 => Err(KnowledgeGenerationErrorV2::EmptyDigest("support_validity")),
        4 => Err(KnowledgeGenerationErrorV2::InvalidValidityWindow),
        5 => Err(KnowledgeGenerationErrorV2::DuplicateSupport),
        _ => Err(KnowledgeGenerationErrorV2::NativeBoundary),
    }
}

fn encode(
    supports: &[KnowledgeSupportV2],
    action: u64,
) -> Result<Vec<u8>, KnowledgeGenerationErrorV2> {
    let count = u64::try_from(supports.len())
        .map_err(|_| KnowledgeGenerationErrorV2::NativeBoundary)?;
    let encoded_count = if supports.len() <= MAX_SUPPORTS_PER_RELATION_V2 {
        supports.len()
    } else {
        0
    };
    let mut source = vec![0; HEADER_BYTES + encoded_count * RECORD_BYTES];
    put(&mut source, /* offset */ 0, /* value */ 1);
    put(&mut source, /* offset */ 8, action);
    put(&mut source, /* offset */ 16, count);
    put(
        &mut source,
        /* offset */ 24,
        /* value */ RECORD_BYTES as u64,
    );
    for (index, support) in supports.iter().take(encoded_count).enumerate() {
        let start = HEADER_BYTES + index * RECORD_BYTES;
        let record = &mut source[start..start + RECORD_BYTES];
        let id = support.source_id.as_str().as_bytes();
        put(
            record,
            /* offset */ 0,
            u64::try_from(id.len()).map_err(|_| KnowledgeGenerationErrorV2::NativeBoundary)?,
        );
        record[8..136]
            .get_mut(..id.len())
            .ok_or(KnowledgeGenerationErrorV2::NativeBoundary)?
            .copy_from_slice(id);
        put(record, /* offset */ 136, support.source_revision.get());
        record[144..176].copy_from_slice(support.source_fact_digest.as_array());
        record[176..208].copy_from_slice(support.validity_digest.as_array());
        put_option(
            record,
            /* offset */ 208,
            support.valid_from_unix_seconds,
        );
        put_option(
            record,
            /* offset */ 224,
            support.valid_to_unix_seconds,
        );
        put(record, /* offset */ 240, u64::from(support.tombstoned));
    }
    Ok(source)
}

struct Reply {
    status: u64,
    retained: usize,
    destinations: Vec<usize>,
}

fn decode(
    source: &[u8],
    count: usize,
    written: u32,
    output: &[u8],
) -> Result<Reply, KnowledgeGenerationErrorV2> {
    let boundary = || KnowledgeGenerationErrorV2::NativeBoundary;
    if source.len() < HEADER_BYTES
        || output.len() < HEADER_BYTES
        || usize::try_from(written).map_err(|_| boundary())? != output.len()
        || word(output, /* offset */ 0) != 1
        || output[8..24] != source[8..24]
    {
        return Err(boundary());
    }
    let status = word(output, /* offset */ 24);
    let error_index = word(output, /* offset */ 32);
    let error_rank = word(output, /* offset */ 40);
    let retained = usize::try_from(word(output, /* offset */ 48)).map_err(|_| boundary())?;
    let permutation_count =
        usize::try_from(word(output, /* offset */ 56)).map_err(|_| boundary())?;
    if count > MAX_SUPPORTS_PER_RELATION_V2 {
        if !(status == 1
            && output.len() == HEADER_BYTES
            && error_index == u64::MAX
            && error_rank == u64::MAX
            && retained == 0
            && permutation_count == 0)
        {
            return Err(boundary());
        }
        return Ok(Reply {
            status,
            retained,
            destinations: Vec::new(),
        });
    }
    if output.len() != HEADER_BYTES + count * 8 || permutation_count != count {
        return Err(boundary());
    }
    let action = word(source, /* offset */ 8);
    match status {
        0 => {
            if !(error_index == u64::MAX
                && error_rank == u64::MAX
                && retained <= count
                && (action == 2 || (action == 1 && retained == count)))
            {
                return Err(boundary());
            }
        }
        2..=5 => {
            let rank = usize::try_from(error_rank).map_err(|_| boundary())?;
            let index = usize::try_from(error_index).map_err(|_| boundary())?;
            if retained != count
                || rank >= count
                || index >= count
                || (status == 5 && rank == 0)
                || word(output, HEADER_BYTES + rank * 8) != error_index
            {
                return Err(boundary());
            }
        }
        _ => return Err(boundary()),
    }
    let mut destinations = vec![usize::MAX; count];
    for (destination, bytes) in output[HEADER_BYTES..].chunks_exact(8).enumerate() {
        let original =
            usize::try_from(word(bytes, /* offset */ 0)).map_err(|_| boundary())?;
        let slot = destinations.get_mut(original).ok_or_else(boundary)?;
        if *slot != usize::MAX {
            return Err(boundary());
        }
        *slot = destination;
    }
    if destinations.contains(&usize::MAX) {
        return Err(boundary());
    }
    Ok(Reply {
        status,
        retained,
        destinations,
    })
}

fn apply_permutation(
    supports: &mut [KnowledgeSupportV2],
    mut destinations: Vec<usize>,
) -> Result<(), KnowledgeGenerationErrorV2> {
    if destinations.len() != supports.len() {
        return Err(KnowledgeGenerationErrorV2::NativeBoundary);
    }
    // The complete bijection was admitted before mutation. Only its in-place
    // transport remains; identity and field comparisons stay in the HIA owner.
    for index in 0..supports.len() {
        while destinations[index] != index {
            let destination = destinations[index];
            supports.swap(index, destination);
            destinations.swap(index, destination);
        }
    }
    Ok(())
}

fn put_option(bytes: &mut [u8], offset: usize, value: Option<i64>) {
    put(bytes, offset, u64::from(value.is_some()));
    put(bytes, offset + 8, value.unwrap_or_default() as u64);
}

fn put(bytes: &mut [u8], offset: usize, value: u64) {
    bytes[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

fn word(bytes: &[u8], offset: usize) -> u64 {
    let mut value = [0; 8];
    value.copy_from_slice(&bytes[offset..offset + 8]);
    u64::from_le_bytes(value)
}

#[cfg(test)]
#[path = "support_normalization_native_tests.rs"]
mod tests;
