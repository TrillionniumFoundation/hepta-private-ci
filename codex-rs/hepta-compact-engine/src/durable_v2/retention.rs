use std::collections::BTreeSet;

use codex_hepta_types::StableId;

use super::CompactionInputRecordV2;
use super::CompactionPolicyV2;
use super::QualifiedCompactionError;
#[cfg(not(feature = "hia-native"))]
use super::checked_add;

#[cfg(any(feature = "hia-native", test))]
#[path = "retention_native.rs"]
mod native;

#[derive(Debug, Eq, PartialEq)]
pub(super) struct Selection {
    pub retained_inputs: Vec<CompactionInputRecordV2>,
    pub omitted_inputs: Vec<CompactionInputRecordV2>,
    pub retained_bytes: u64,
    pub retained_tokens: u64,
    pub live_source_bytes: u64,
    pub live_source_tokens: u64,
}

#[cfg(feature = "hia-native")]
pub(super) fn select(
    live_heads: Vec<CompactionInputRecordV2>,
    policy: &CompactionPolicyV2,
    protected: &BTreeSet<StableId>,
) -> Result<Selection, QualifiedCompactionError> {
    native::select(live_heads, policy, protected)
}

#[cfg(not(feature = "hia-native"))]
pub(super) fn select(
    live_heads: Vec<CompactionInputRecordV2>,
    policy: &CompactionPolicyV2,
    protected: &BTreeSet<StableId>,
) -> Result<Selection, QualifiedCompactionError> {
    let maximum_records = usize::try_from(policy.maximum_retained_records).unwrap_or(usize::MAX);

    let mut retained_inputs = Vec::new();
    let mut omitted_inputs = Vec::new();
    let mut retained_bytes = 0_u64;
    let mut retained_tokens = 0_u64;
    let mut live_source_bytes = 0_u64;
    let mut live_source_tokens = 0_u64;

    for input in live_heads {
        live_source_bytes = checked_add(live_source_bytes, input.encoded_bytes)?;
        live_source_tokens = checked_add(live_source_tokens, input.token_count)?;

        let next_bytes = retained_bytes.checked_add(input.encoded_bytes);
        let next_tokens = retained_tokens.checked_add(input.token_count);
        let fits = retained_inputs.len() < maximum_records
            && next_bytes.is_some_and(|value| value <= policy.maximum_retained_bytes)
            && next_tokens.is_some_and(|value| value <= policy.maximum_retained_tokens);

        if fits {
            retained_bytes = next_bytes.ok_or(QualifiedCompactionError::Arithmetic)?;
            retained_tokens = next_tokens.ok_or(QualifiedCompactionError::Arithmetic)?;
            retained_inputs.push(input);
        } else if protected.contains(&input.record.record_id) {
            return Err(QualifiedCompactionError::ProtectedReferencesExceedCapacity);
        } else {
            omitted_inputs.push(input);
        }
    }
    Ok(Selection {
        retained_inputs,
        omitted_inputs,
        retained_bytes,
        retained_tokens,
        live_source_bytes,
        live_source_tokens,
    })
}

#[cfg(test)]
#[path = "retention_tests.rs"]
mod tests;
