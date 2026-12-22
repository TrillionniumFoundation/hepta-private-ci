//! Native selection over already admitted, tokenized and generation-bound rows.

use super::ContextCandidateV2;
use super::ContextCompilerV2Error;
use super::MAX_CONTEXT_CANDIDATES_V2;
use super::role_code;
use codex_hepta_types::StableId;
use codex_utils_hia_native::NativeAbiError;
use std::collections::BTreeMap;
use std::collections::BTreeSet;

type Selection = (u64, Vec<ContextCandidateV2>, Vec<StableId>);

fn boundary(message: &str) -> ContextCompilerV2Error {
    ContextCompilerV2Error::NativeBoundary(message.to_owned())
}

fn word(bytes: &[u8], offset: usize) -> Result<u64, ContextCompilerV2Error> {
    bytes
        .get(offset..offset + 8)
        .and_then(|value| value.try_into().ok())
        .map(u64::from_le_bytes)
        .ok_or_else(|| boundary("truncated native Context selection reply"))
}

pub(super) fn select(
    by_id: &BTreeMap<StableId, ContextCandidateV2>,
    mandatory_ids: &BTreeSet<StableId>,
    token_budget: u64,
) -> Result<Selection, ContextCompilerV2Error> {
    select_with(
        by_id,
        mandatory_ids,
        token_budget,
        codex_utils_hia_native::context_selection,
    )
}

pub(super) fn select_with(
    by_id: &BTreeMap<StableId, ContextCandidateV2>,
    mandatory_ids: &BTreeSet<StableId>,
    token_budget: u64,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<Selection, ContextCompilerV2Error> {
    if by_id.len() > MAX_CONTEXT_CANDIDATES_V2 {
        return Err(boundary("Context selection exceeds its admitted row bound"));
    }
    let rows = by_id.values().collect::<Vec<_>>();
    let mut source = Vec::with_capacity(24 + rows.len() * 32);
    for value in [1, rows.len() as u64, token_budget] {
        source.extend_from_slice(&value.to_le_bytes());
    }
    for candidate in &rows {
        for value in [
            u64::from(role_code(candidate.role)),
            candidate.tokenization.token_count(),
            candidate.expected_value.raw() as u64,
            u64::from(mandatory_ids.contains(&candidate.item_id)),
        ] {
            source.extend_from_slice(&value.to_le_bytes());
        }
    }
    let mut output = vec![0; 48 + rows.len() * 8];
    let mut workspace = vec![0; rows.len() * 16];
    let written = invoke(&source, &mut output, &mut workspace)
        .map_err(|error| boundary(&format!("native Context selection failed: {error}")))?
        as usize;
    if written > output.len() || written < 48 || !written.is_multiple_of(8) {
        return Err(boundary("invalid native Context selection reply length"));
    }
    let reply = &output[..written];
    let status = word(reply, /*offset*/ 8)?;
    let required = word(reply, /*offset*/ 16)?;
    let used = word(reply, /*offset*/ 24)?;
    let selected_count = word(reply, /*offset*/ 32)?;
    let omitted_count = word(reply, /*offset*/ 40)?;
    // This checks the native reply against host-owned mandatory membership. It
    // does not choose optional rows or provide a Rust selection fallback.
    let required_tokens = mandatory_ids.iter().try_fold(0_u64, |total, item_id| {
        let candidate = by_id
            .get(item_id)
            .ok_or_else(|| boundary("mandatory Context identity is absent"))?;
        total
            .checked_add(candidate.tokenization.token_count())
            .ok_or_else(|| boundary("mandatory Context token total overflowed"))
    })?;
    if word(reply, /*offset*/ 0)? != 1 || required != required_tokens {
        return Err(boundary(
            "native Context version or mandatory total differs",
        ));
    }
    if status == 1 {
        if written != 48
            || required <= token_budget
            || used != 0
            || selected_count != 0
            || omitted_count != 0
        {
            return Err(boundary("invalid native mandatory-budget refusal"));
        }
        return Err(ContextCompilerV2Error::InsufficientMandatoryBudget {
            required_tokens,
            token_budget,
        });
    }
    if status != 0
        || written != output.len()
        || selected_count.checked_add(omitted_count) != Some(rows.len() as u64)
        || used > token_budget
        || required > token_budget
    {
        return Err(boundary("invalid native Context selection header"));
    }
    let count = usize::try_from(selected_count)
        .map_err(|_| boundary("native Context selected count cannot be represented"))?;
    let mut seen = vec![false; rows.len()];
    let mut selected = Vec::with_capacity(count);
    let mut omitted = Vec::with_capacity(rows.len() - count);
    let mut selected_tokens = 0_u64;
    let mut previous_selected = None;
    let mut previous_omitted = None;
    for position in 0..rows.len() {
        let index = usize::try_from(word(reply, 48 + position * 8)?)
            .map_err(|_| boundary("native Context identity cannot be represented"))?;
        let Some(candidate) = rows.get(index) else {
            return Err(boundary("native Context identity is outside the input"));
        };
        if seen[index] {
            return Err(boundary("native Context selected and omitted sets overlap"));
        }
        seen[index] = true;
        if position < count {
            let order = (candidate.role, index);
            if previous_selected.is_some_and(|previous| previous >= order) {
                return Err(boundary("native Context placement order differs"));
            }
            previous_selected = Some(order);
            selected_tokens = selected_tokens
                .checked_add(candidate.tokenization.token_count())
                .ok_or_else(|| boundary("native Context selected tokens overflowed"))?;
            selected.push((*candidate).clone());
        } else {
            if mandatory_ids.contains(&candidate.item_id)
                || previous_omitted.is_some_and(|previous| previous >= index)
            {
                return Err(boundary(
                    "native Context omitted a mandatory or unordered row",
                ));
            }
            previous_omitted = Some(index);
            omitted.push(candidate.item_id.clone());
        }
    }
    if selected_tokens != used {
        return Err(boundary("native Context selected token total differs"));
    }
    Ok((used, selected, omitted))
}
