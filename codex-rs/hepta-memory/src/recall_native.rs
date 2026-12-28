use std::cmp::Ordering;

use codex_hepta_contracts::MemoryRevision;
use codex_hepta_contracts::RankedMemoryRef;
use codex_hepta_contracts::RecallLimits;
use codex_hepta_contracts::RecallScorePpm;
use codex_hepta_contracts::SCORE_SCALE_PPM;
use codex_utils_hia_native::NativeAbiError;

use super::source_index;

const HEADER_BYTES: usize = 48;
const REPLY_HEADER_BYTES: usize = 112;
const MAX_CANDIDATES: usize = 512;
const MAX_QUERY_TOKENS: usize = 16_384;

pub(super) struct Candidate<'a> {
    pub(super) revision: &'a MemoryRevision,
    pub(super) source_updated_at_unix_seconds: i64,
    pub(super) token_count: u32,
    pub(super) overlap: u64,
}

pub(super) struct Selection {
    pub(super) matched: u32,
    pub(super) source_budget_excluded: u32,
    pub(super) total_token_budget_excluded: u32,
    pub(super) ranked: Vec<RankedMemoryRef>,
}

pub(super) fn select(
    candidates: &[Candidate<'_>],
    query_tokens: usize,
    limits: &RecallLimits,
) -> Result<Selection, String> {
    select_with(
        candidates,
        query_tokens,
        limits,
        |source, output, workspace| {
            let written =
                codex_utils_hia_native::memory_recall_decision(source, output, workspace)?;
            #[cfg(test)]
            let written = tests::native_reply_length(written);
            Ok(written)
        },
    )
}

fn select_with(
    candidates: &[Candidate<'_>],
    query_tokens: usize,
    limits: &RecallLimits,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<Selection, String> {
    if candidates.len() > MAX_CANDIDATES
        || !(1..=MAX_QUERY_TOKENS).contains(&query_tokens)
        || limits.validate().is_err()
        || candidates
            .windows(2)
            .any(|pair| pair[0].revision.memory_id >= pair[1].revision.memory_id)
        || candidates.iter().any(|candidate| {
            candidate.overlap > query_tokens as u64
                || candidate.token_count == 0
                || candidate.token_count > limits.max_item_tokens()
        })
    {
        return Err("native recall received an invalid admitted candidate frame".to_string());
    }

    let header = [
        1,
        candidates.len() as u64,
        query_tokens as u64,
        u64::from(limits.max_items()),
        u64::from(limits.max_items_per_source()),
        u64::from(limits.max_total_tokens()),
    ];
    let mut source = Vec::with_capacity(HEADER_BYTES + candidates.len() * 32);
    for value in header {
        source.extend_from_slice(&value.to_le_bytes());
    }
    for candidate in candidates {
        for value in [
            candidate.overlap,
            source_index(candidate.revision.provenance.source_kind) as u64,
            u64::from(candidate.token_count),
            candidate.source_updated_at_unix_seconds as u64,
        ] {
            source.extend_from_slice(&value.to_le_bytes());
        }
    }
    let mut output = vec![0xa5; REPLY_HEADER_BYTES + candidates.len() * 16];
    let mut workspace = vec![0x5a; 64 + candidates.len() * 16];
    let written = invoke(&source, &mut output, &mut workspace)
        .map_err(|error| format!("native recall invocation failed: {error}"))?;
    let written = usize::try_from(written)
        .map_err(|_| "native recall returned an unaddressable length".to_string())?;
    if written < REPLY_HEADER_BYTES || written > output.len() {
        return Err("native recall reply length is outside the output buffer".to_string());
    }
    output.truncate(written);
    let mut reply = [0_u64; 14];
    for (index, value) in reply.iter_mut().enumerate() {
        *value = word(&output, index)?;
    }
    if reply[..6] != header
        || reply[7] > u64::from(limits.max_items())
        || reply[7] > candidates.len() as u64
    {
        return Err("native recall reply header differs from its request".to_string());
    }
    let selected_count = usize::try_from(reply[7])
        .map_err(|_| "native recall selected count is not addressable".to_string())?;
    if written != REPLY_HEADER_BYTES + selected_count * 16 {
        return Err("native recall reply has trailing or missing selected rows".to_string());
    }
    let matched = candidates
        .iter()
        .filter(|candidate| candidate.overlap != 0)
        .count();
    if reply[6] != matched as u64 {
        return Err("native recall matched count differs from its candidates".to_string());
    }

    let mut selected = Vec::with_capacity(selected_count);
    let mut selected_mask = vec![false; candidates.len()];
    let mut scores = Vec::with_capacity(selected_count);
    let mut prefixes = vec![([0_u64; 3], 0_u64)];
    for rank in 0..selected_count {
        let index = usize::try_from(word(&output, 14 + rank * 2)?)
            .map_err(|_| "native recall candidate index is not addressable".to_string())?;
        let candidate = candidates
            .get(index)
            .ok_or_else(|| "native recall candidate index is outside its request".to_string())?;
        let score = word(&output, 15 + rank * 2)?;
        let numerator = candidate.overlap * u64::from(SCORE_SCALE_PPM);
        if selected_mask[index]
            || candidate.overlap == 0
            || score == 0
            || score > u64::from(SCORE_SCALE_PPM)
            || score * query_tokens as u64 > numerator
            || (score + 1) * query_tokens as u64 <= numerator
            || selected
                .last()
                .is_some_and(|previous| precedence(candidates, *previous, index) != Ordering::Less)
        {
            return Err("native recall selected identity, score or order is invalid".to_string());
        }
        let (mut source_counts, mut tokens) = prefixes[rank];
        let source = source_index(candidate.revision.provenance.source_kind);
        source_counts[source] += 1;
        tokens += u64::from(candidate.token_count);
        if source_counts[source] > u64::from(limits.max_items_per_source())
            || tokens > u64::from(limits.max_total_tokens())
        {
            return Err("native recall selected rows exceed an admitted budget".to_string());
        }
        prefixes.push((source_counts, tokens));
        selected_mask[index] = true;
        selected.push(index);
        scores.push(score);
    }

    // Verify the returned selection certificate without producing an alternative
    // selection: every earlier omitted match must be blocked at that exact prefix.
    // Query token count is below SCORE_SCALE_PPM, so distinct overlaps have strictly
    // distinct integer scores. This comparison needs no host score division.
    let mut source_excluded = 0_u64;
    let mut token_excluded = 0_u64;
    for (index, candidate) in candidates.iter().enumerate() {
        if selected_mask[index] || candidate.overlap == 0 {
            continue;
        }
        let prefix = selected
            .iter()
            .take_while(|picked| precedence(candidates, **picked, index) == Ordering::Less)
            .count();
        if prefix == selected_count && selected_count == limits.max_items() as usize {
            continue;
        }
        let (source_counts, tokens) = prefixes[prefix];
        let source = source_index(candidate.revision.provenance.source_kind);
        if source_counts[source] >= u64::from(limits.max_items_per_source()) {
            source_excluded += 1;
        } else if tokens + u64::from(candidate.token_count) > u64::from(limits.max_total_tokens()) {
            token_excluded += 1;
        } else {
            return Err(
                "native recall omitted a candidate that fits its returned prefix".to_string(),
            );
        }
    }
    let (source_counts, tokens) = prefixes[selected_count];
    if reply[8] != source_excluded
        || reply[9] != token_excluded
        || reply[10] != tokens
        || reply[11..14] != source_counts
    {
        return Err(
            "native recall budget counters differ from its selection certificate".to_string(),
        );
    }

    let mut ranked = Vec::with_capacity(selected_count);
    for (index, score) in selected.into_iter().zip(scores) {
        let candidate = &candidates[index];
        let score =
            u32::try_from(score).map_err(|_| "native recall score is outside u32".to_string())?;
        let score_ppm = RecallScorePpm::new(score)
            .map_err(|_| "native recall score is outside the contract".to_string())?;
        ranked.push(RankedMemoryRef {
            memory_id: candidate.revision.memory_id.clone(),
            revision: candidate.revision.revision.clone(),
            score_ppm,
            source_updated_at_unix_seconds: candidate.source_updated_at_unix_seconds,
        });
    }
    Ok(Selection {
        matched: matched as u32,
        source_budget_excluded: source_excluded as u32,
        total_token_budget_excluded: token_excluded as u32,
        ranked,
    })
}

fn precedence(candidates: &[Candidate<'_>], left: usize, right: usize) -> Ordering {
    candidates[right]
        .overlap
        .cmp(&candidates[left].overlap)
        .then_with(|| {
            candidates[right]
                .source_updated_at_unix_seconds
                .cmp(&candidates[left].source_updated_at_unix_seconds)
        })
        .then_with(|| left.cmp(&right))
}

fn word(bytes: &[u8], index: usize) -> Result<u64, String> {
    let start = index
        .checked_mul(8)
        .ok_or_else(|| "native recall word offset overflow".to_string())?;
    let end = start
        .checked_add(8)
        .ok_or_else(|| "native recall word extent overflow".to_string())?;
    let raw = bytes
        .get(start..end)
        .ok_or_else(|| "native recall reply word is missing".to_string())?;
    let array = raw
        .try_into()
        .map_err(|_| "native recall reply word is incomplete".to_string())?;
    Ok(u64::from_le_bytes(array))
}

#[cfg(test)]
#[path = "recall_native_tests.rs"]
pub(super) mod tests;
