//! V1 mandatory-budget and ordered optional selection over validated rows.
//! The caller retains validation order, StableId ordering and receipt bytes.

use std::collections::BTreeSet;

use codex_hepta_types::StableId;
use codex_utils_hia_native::NativeAbiError;

use super::ContextItem;
use super::ContextRole;
use super::Error;
use super::MAX_ITEMS;

type Selection = (
    Vec<StableId>,
    Vec<StableId>,
    Vec<StableId>,
    u64,
    Vec<ContextItem>,
);

fn boundary(message: &str) -> Error {
    Error::NativeBoundary(message.to_owned())
}

fn word(bytes: &[u8], offset: usize) -> Result<u64, Error> {
    bytes
        .get(offset..offset + 8)
        .and_then(|value| value.try_into().ok())
        .map(u64::from_le_bytes)
        .ok_or_else(|| boundary("truncated native V1 Context reply"))
}

pub(super) fn select(
    items: Vec<ContextItem>,
    mandatory_ids: &BTreeSet<StableId>,
    token_budget: u64,
) -> Result<Selection, Error> {
    select_with(
        items,
        mandatory_ids,
        token_budget,
        codex_utils_hia_native::context_v1_selection,
    )
}

fn select_with(
    items: Vec<ContextItem>,
    mandatory_ids: &BTreeSet<StableId>,
    token_budget: u64,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<Selection, Error> {
    if items.len() > MAX_ITEMS {
        return Err(boundary("V1 Context exceeds its admitted item bound"));
    }
    let mut source = Vec::with_capacity(24 + items.len() * 16);
    for value in [1, items.len() as u64, token_budget] {
        source.extend_from_slice(&value.to_le_bytes());
    }
    // Recheck the native result against the host's typed mandatory membership.
    // This does not choose optional items or provide a Rust selection fallback.
    let mut required_tokens = 0_u128;
    let mut mandatory_count = 0_usize;
    for item in &items {
        let mandatory = mandatory_ids.contains(&item.item_id);
        source.extend_from_slice(&item.token_count.to_le_bytes());
        source.extend_from_slice(&u64::from(mandatory).to_le_bytes());
        if mandatory {
            mandatory_count += 1;
            required_tokens = required_tokens
                .checked_add(u128::from(item.token_count))
                .ok_or_else(|| boundary("V1 Context mandatory sum overflowed"))?;
        }
    }
    if mandatory_count != mandatory_ids.len() {
        return Err(boundary("V1 Context mandatory identity is absent"));
    }
    let mut output = vec![0xa5; 48 + items.len() * 8];
    let written = invoke(&source, &mut output, &mut [])
        .map_err(|error| boundary(&format!("native V1 Context selection failed: {error}")))?
        as usize;
    if written < 48 || written > output.len() || !written.is_multiple_of(8) {
        return Err(boundary("invalid native V1 Context reply length"));
    }
    let reply = &output[..written];
    let status = word(reply, /*offset*/ 8)?;
    let low = word(reply, /*offset*/ 16)?;
    let high = word(reply, /*offset*/ 24)?;
    let required = u128::from(low) | (u128::from(high) << 64);
    let used = word(reply, /*offset*/ 32)?;
    let count = word(reply, /*offset*/ 40)?;
    if word(reply, /*offset*/ 0)? != 1 || required != required_tokens {
        return Err(boundary(
            "native V1 Context version or mandatory sum differs",
        ));
    }
    if status == 1 {
        if written != 48 || required <= u128::from(token_budget) || used != 0 || count != 0 {
            return Err(boundary("invalid native V1 Context budget refusal"));
        }
        return Err(Error::InsufficientContext {
            required_tokens,
            token_budget,
        });
    }
    if status != 0
        || written != output.len()
        || count != items.len() as u64
        || required > u128::from(token_budget)
        || used > token_budget
    {
        return Err(boundary("invalid native V1 Context selection header"));
    }
    let mut trusted = Vec::new();
    let mut evidence = Vec::new();
    let mut omitted = Vec::new();
    let mut included = Vec::new();
    let mut selected_tokens = 0_u64;
    for (index, item) in items.into_iter().enumerate() {
        match word(reply, 48 + index * 8)? {
            0 => {
                if mandatory_ids.contains(&item.item_id) {
                    return Err(boundary("native V1 Context omitted a mandatory item"));
                }
                omitted.push(item.item_id);
            }
            1 => {
                selected_tokens = selected_tokens
                    .checked_add(item.token_count)
                    .ok_or_else(|| boundary("native V1 Context selected tokens overflowed"))?;
                match item.role {
                    ContextRole::TrustedInstruction => trusted.push(item.item_id.clone()),
                    ContextRole::UntrustedEvidence => evidence.push(item.item_id.clone()),
                }
                included.push(item);
            }
            _ => return Err(boundary("invalid native V1 Context selection flag")),
        }
    }
    if selected_tokens != used {
        return Err(boundary("native V1 Context selected token sum differs"));
    }
    Ok((trusted, evidence, omitted, used, included))
}

#[cfg(test)]
#[path = "context_v1_selection_native_tests.rs"]
mod tests;
