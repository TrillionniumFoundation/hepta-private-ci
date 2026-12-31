use crate::v2::FederatedCompletenessV2;
use crate::v2::FederatedLeaseV2;
use crate::v2::FederatedQueryV2;
use crate::v2::FederatedValidityV2;
use crate::v2::FederationAuthorityObservationV2;
use crate::v2::FederationAuthorityStateV2;
use crate::v2::RemoteFederatedResponseV2;

const REQUEST_BYTES: usize = 144;
const REPLY_BYTES: usize = 208;

#[derive(Debug, Eq, PartialEq)]
pub(crate) struct TerminalPlan {
    pub(crate) retained: usize,
    pub(crate) truncated: u32,
    pub(crate) completeness: FederatedCompletenessV2,
    pub(crate) validity: FederatedValidityV2,
    pub(crate) expires_unix_ms: u64,
}

/// HIA selects the retained prefix, validity, completeness and expiry after the
/// owner's original admission. This adapter only frames fields and admits replies.
pub(crate) fn terminal_plan(
    query: &FederatedQueryV2,
    lease: &FederatedLeaseV2,
    response: &RemoteFederatedResponseV2,
    authority: &FederationAuthorityObservationV2,
) -> TerminalPlan {
    let authority_code = match authority.state {
        FederationAuthorityStateV2::Current => 0,
        FederationAuthorityStateV2::Revoked => 1,
        FederationAuthorityStateV2::StaleGeneration => 2,
    };
    let completeness_code = match response.completeness {
        FederatedCompletenessV2::Complete => 0,
        FederatedCompletenessV2::Partial => 1,
        FederatedCompletenessV2::Empty => 2,
        FederatedCompletenessV2::Indeterminate => 3,
    };
    let count = u64::try_from(response.items.len())
        .unwrap_or_else(|_| panic!("federation terminal input count does not fit u64"));
    let words = [
        1,
        authority_code,
        u64::from(query.maximum_results),
        count,
        completeness_code,
        query.deadline_unix_ms,
        lease.expires_unix_ms,
        response.expires_unix_ms,
        authority.authority_expires_unix_ms,
        0,
    ];
    let mut source = [0_u8; REQUEST_BYTES];
    for (chunk, word) in source[..80].chunks_exact_mut(8).zip(words) {
        chunk.copy_from_slice(&word.to_le_bytes());
    }
    source[80..112].copy_from_slice(query.generation_vector_digest.as_array());
    source[112..144].copy_from_slice(response.generation_vector_digest.as_array());
    let mut output = [0_u8; REPLY_BYTES];
    let written = codex_utils_hia_native::federation_terminal_plan(&source, &mut output, &mut [])
        .unwrap_or_else(|error| panic!("federation terminal native ABI failed: {error:?}"));
    admit_reply(&source, &output, written)
        .unwrap_or_else(|error| panic!("federation terminal native reply rejected: {error}"))
}

fn word(bytes: &[u8], index: usize) -> u64 {
    let mut array = [0_u8; 8];
    array.copy_from_slice(&bytes[index * 8..(index + 1) * 8]);
    u64::from_le_bytes(array)
}

fn admit_reply(
    source: &[u8; REQUEST_BYTES],
    output: &[u8; REPLY_BYTES],
    written: u32,
) -> Result<TerminalPlan, &'static str> {
    if written != REPLY_BYTES as u32
        || word(output, /*index*/ 0) != 1
        || word(output, /*index*/ 6) != 0
        || word(output, /*index*/ 7) != 0
        || output[64..] != source[..]
    {
        return Err("length, schema, reserved field or request echo");
    }
    let retained_word = word(output, /*index*/ 1);
    let truncated_word = word(output, /*index*/ 2);
    let count = word(source, /*index*/ 3);
    let maximum = word(source, /*index*/ 2);
    if retained_word > count || retained_word > maximum || truncated_word > count {
        return Err("retained prefix or omitted count");
    }
    let completeness = match word(output, /*index*/ 3) {
        0 => FederatedCompletenessV2::Complete,
        1 => FederatedCompletenessV2::Partial,
        2 => FederatedCompletenessV2::Empty,
        _ => return Err("completeness"),
    };
    let validity = match word(output, /*index*/ 4) {
        0 => FederatedValidityV2::Valid,
        1 => FederatedValidityV2::StaleGeneration,
        2 => FederatedValidityV2::Revoked,
        _ => return Err("validity"),
    };
    // Verify the returned state against the echoed observation. These constraints
    // reject an inconsistent plan; they never construct a replacement plan.
    let revoked = word(source, /*index*/ 1) == 1;
    let stale = word(source, /*index*/ 1) == 2 || source[80..112] != source[112..144];
    if (validity == FederatedValidityV2::Revoked) != revoked
        || (validity == FederatedValidityV2::StaleGeneration) != (!revoked && stale)
        || (validity == FederatedValidityV2::Valid) != (!revoked && !stale)
    {
        return Err("validity differs from authority or generation observation");
    }
    if validity == FederatedValidityV2::Valid {
        if retained_word + truncated_word != count {
            return Err("item accounting");
        }
        if retained_word != count && retained_word != maximum {
            return Err("retained prefix is incomplete");
        }
        let partial = word(source, /*index*/ 4) == 1 || truncated_word != 0;
        if (completeness == FederatedCompletenessV2::Partial) != partial
            || (completeness == FederatedCompletenessV2::Empty) != (!partial && retained_word == 0)
            || (completeness == FederatedCompletenessV2::Complete)
                != (!partial && retained_word != 0)
        {
            return Err("completeness differs from coverage or retained prefix");
        }
    } else if retained_word != 0
        || truncated_word != 0
        || completeness != FederatedCompletenessV2::Partial
    {
        return Err("invalidated observation exposes evidence");
    }
    let expires_unix_ms = word(output, /*index*/ 5);
    let horizons = [
        word(source, /*index*/ 5),
        word(source, /*index*/ 6),
        word(source, /*index*/ 7),
        word(source, /*index*/ 8),
    ];
    if expires_unix_ms == 0
        || !horizons.contains(&expires_unix_ms)
        || horizons.iter().any(|horizon| expires_unix_ms > *horizon)
    {
        return Err("expiry horizon");
    }
    Ok(TerminalPlan {
        retained: usize::try_from(retained_word).map_err(|_| "retained conversion")?,
        truncated: u32::try_from(truncated_word).map_err(|_| "truncated conversion")?,
        completeness,
        validity,
        expires_unix_ms,
    })
}

#[cfg(test)]
#[path = "terminal_plan_tests.rs"]
mod tests;
