//! Typed transport for the existing pure knowledge-query predicates.

use super::KnowledgeGenerationErrorV2;
#[cfg(feature = "hia-native")]
use super::KnowledgeQueryAdmissionErrorV2;
#[cfg(feature = "hia-native")]
use super::KnowledgeRelationQueryV2;
use super::KnowledgeSupportV2;
use super::MAX_QUERY_SUPPORT_WORK_V2;
#[cfg(feature = "hia-native")]
use super::SupportWorkBudget;
use super::saturating_u64;

const SOURCE_BYTES: usize = 128;
const REPLY_BYTES: usize = 192;

#[cfg(feature = "hia-native")]
pub(super) fn validate(support: &KnowledgeSupportV2) -> Result<(), KnowledgeGenerationErrorV2> {
    let reply = evaluate(encode_support(
        /* operation */ 1, support, /* now */ 0,
    ))?;
    match reply.status {
        0 => Ok(()),
        1 => Err(KnowledgeGenerationErrorV2::EmptyDigest("support_fact")),
        2 => Err(KnowledgeGenerationErrorV2::EmptyDigest("support_validity")),
        3 => Err(KnowledgeGenerationErrorV2::InvalidValidityWindow),
        _ => Err(KnowledgeGenerationErrorV2::NativeBoundary),
    }
}

#[cfg(feature = "hia-native")]
pub(super) fn try_visible_at(
    support: &KnowledgeSupportV2,
    unix_seconds: i64,
) -> Result<bool, KnowledgeGenerationErrorV2> {
    let reply = evaluate(encode_support(
        /* operation */ 2,
        support,
        unix_seconds,
    ))?;
    Ok(reply.value == 1)
}

#[cfg(feature = "hia-native")]
pub(super) fn external(
    maximum: Option<u64>,
) -> Result<SupportWorkBudget, KnowledgeQueryAdmissionErrorV2> {
    let reply = evaluate(encode_budget(
        /* operation */ 3, maximum, /* used */ 0, /* amount */ 0,
    ))?;
    match reply.status {
        0 => Ok(SupportWorkBudget {
            maximum: Some(reply.value),
            used: 0,
        }),
        4 => Err(KnowledgeQueryAdmissionErrorV2::InvalidBudget {
            requested_support_work: reply.value,
            maximum_support_work: reply.aux,
        }),
        _ => Err(KnowledgeGenerationErrorV2::NativeBoundary.into()),
    }
}

#[cfg(feature = "hia-native")]
pub(super) fn charge(
    budget: &mut SupportWorkBudget,
    amount: usize,
) -> Result<(), KnowledgeQueryAdmissionErrorV2> {
    let reply = evaluate(encode_budget(
        /* operation */ 4,
        budget.maximum,
        budget.used,
        saturating_u64(amount),
    ))?;
    match reply.status {
        0 => {
            budget.used = reply.value;
            Ok(())
        }
        5 => {
            let Some(maximum_support_work) = budget.maximum else {
                return Err(KnowledgeGenerationErrorV2::NativeBoundary.into());
            };
            Err(KnowledgeQueryAdmissionErrorV2::BudgetExceeded {
                maximum_support_work,
                attempted_support_work: reply.aux,
            })
        }
        _ => Err(KnowledgeGenerationErrorV2::NativeBoundary.into()),
    }
}

#[cfg(feature = "hia-native")]
pub(super) fn admit_external_query_shape(
    query: &KnowledgeRelationQueryV2,
) -> Result<(), KnowledgeGenerationErrorV2> {
    let reply = evaluate(encode_shape(
        query.seed_node_ids.len(),
        query.relation_kinds.len(),
    ))?;
    match reply.status {
        0 => Ok(()),
        6 => Err(KnowledgeGenerationErrorV2::InvalidQueryLimit),
        _ => Err(KnowledgeGenerationErrorV2::NativeBoundary),
    }
}

#[cfg(feature = "hia-native")]
fn evaluate(source: [u8; SOURCE_BYTES]) -> Result<Reply, KnowledgeGenerationErrorV2> {
    let mut reply = [0xa5; REPLY_BYTES];
    let written = codex_utils_hia_native::knowledge_query_rules(&source, &mut reply, &mut [])
        .map_err(|_| KnowledgeGenerationErrorV2::NativeBoundary)?;
    #[cfg(test)]
    let written = tests::corrupt_reply(word(&source, /* index */ 1), written, &mut reply);
    decode(&source, written, &reply)
}

fn request(operation: u64) -> [u8; SOURCE_BYTES] {
    let mut source = [0; SOURCE_BYTES];
    put(&mut source, /* word */ 0, /* value */ 1);
    put(&mut source, /* word */ 1, operation);
    source
}

fn encode_support(operation: u64, support: &KnowledgeSupportV2, now: i64) -> [u8; SOURCE_BYTES] {
    let mut source = request(operation);
    put_option(
        &mut source,
        /* word */ 2,
        support.valid_from_unix_seconds.map(|value| value as u64),
    );
    put_option(
        &mut source,
        /* word */ 4,
        support.valid_to_unix_seconds.map(|value| value as u64),
    );
    put(&mut source, /* word */ 6, now as u64);
    if operation == 1 {
        source[64..96].copy_from_slice(support.source_fact_digest.as_array());
        source[96..128].copy_from_slice(support.validity_digest.as_array());
    }
    source
}

fn encode_budget(
    operation: u64,
    maximum: Option<u64>,
    used: u64,
    amount: u64,
) -> [u8; SOURCE_BYTES] {
    let mut source = request(operation);
    put_option(&mut source, /* word */ 2, maximum);
    put(&mut source, /* word */ 4, used);
    put(&mut source, /* word */ 5, amount);
    source
}

fn encode_shape(seeds: usize, relations: usize) -> [u8; SOURCE_BYTES] {
    let mut source = request(/* operation */ 5);
    put(&mut source, /* word */ 2, saturating_u64(seeds));
    put(&mut source, /* word */ 3, saturating_u64(relations));
    source
}

fn put_option(source: &mut [u8; SOURCE_BYTES], word: usize, value: Option<u64>) {
    put(source, word, u64::from(value.is_some()));
    put(source, word + 1, value.unwrap_or_default());
}

fn put(source: &mut [u8; SOURCE_BYTES], word: usize, value: u64) {
    source[word * 8..word * 8 + 8].copy_from_slice(&value.to_le_bytes());
}

fn word(bytes: &[u8], index: usize) -> u64 {
    let mut value = [0; 8];
    value.copy_from_slice(&bytes[index * 8..index * 8 + 8]);
    u64::from_le_bytes(value)
}

#[derive(Debug, Eq, PartialEq)]
struct Reply {
    status: u64,
    value: u64,
    aux: u64,
}

fn decode(
    source: &[u8; SOURCE_BYTES],
    written: u32,
    reply: &[u8; REPLY_BYTES],
) -> Result<Reply, KnowledgeGenerationErrorV2> {
    if !(written == REPLY_BYTES as u32
        && word(reply, /* index */ 0) == 1
        && reply[8..16] == source[8..16]
        && reply[40..48] == [0; 8]
        && reply[48..176] == source[..]
        && reply[176..] == [0; 16])
    {
        return Err(KnowledgeGenerationErrorV2::NativeBoundary);
    }
    let result = Reply {
        status: word(reply, /* index */ 2),
        value: word(reply, /* index */ 3),
        aux: word(reply, /* index */ 4),
    };
    // Check the transport's operation-specific representation. Decisions and
    // budget arithmetic are supplied by HIA, not recomputed in this adapter.
    let canonical = match word(source, /* index */ 1) {
        1 => matches!(result.status, 0..=3) && result.value == 0 && result.aux == 0,
        2 => result.status == 0 && result.value <= 1 && result.aux == 0,
        3 => matches!(result.status, 0 | 4) && result.aux == MAX_QUERY_SUPPORT_WORK_V2,
        4 => match result.status {
            0 => result.aux == 0,
            5 => result.value == word(source, /* index */ 4),
            _ => false,
        },
        5 => matches!(result.status, 0 | 6) && result.value == 0 && result.aux == 0,
        _ => false,
    };
    if !canonical {
        return Err(KnowledgeGenerationErrorV2::NativeBoundary);
    }
    Ok(result)
}

#[cfg(test)]
#[path = "query_rules_tests.rs"]
mod tests;
