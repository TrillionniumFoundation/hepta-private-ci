//! Frozen 11e packet-validation and maximum bodies. Only self/callee spelling changes.

use super::*;

pub(super) fn maximum(
    engram: &EngramRecallReceiptV1,
    record_id: &StableId,
    record_revision: Revision,
) -> Option<FixedQ32> {
    engram
        .active_nodes
        .iter()
        .filter(|node| {
            // Callers validate the receipt first, including canonical support order.
            node.support
                .binary_search_by(|support| {
                    support
                        .record_id
                        .cmp(record_id)
                        .then_with(|| support.record_revision.cmp(&record_revision))
                })
                .is_ok()
        })
        .map(|node| node.activation)
        .max()
}

pub(super) fn validate(packet: &RecallPacketV1) -> Result<(), RecallErrorV1> {
    for (name, digest) in [
        ("cue", packet.cue_digest),
        ("policy", packet.policy_digest),
        ("candidate_union", packet.candidate_union_digest),
        ("generation_vector", packet.generation_vector_digest),
        ("recall_packet", packet.packet_digest),
    ] {
        ensure_digest(name, digest)?;
    }
    match packet.disposition {
        RecallDispositionV1::Recalled if packet.selections.is_empty() => {
            return Err(RecallErrorV1::InvalidRecallDisposition);
        }
        RecallDispositionV1::Abstained(_) if !packet.selections.is_empty() => {
            return Err(RecallErrorV1::InvalidRecallDisposition);
        }
        RecallDispositionV1::Abstained(_) if packet.omitted_count != 0 => {
            return Err(RecallErrorV1::InvalidRecallDisposition);
        }
        RecallDispositionV1::Recalled if packet.distinct_channels == 0 => {
            return Err(RecallErrorV1::InvalidRecallDisposition);
        }
        _ => {}
    }
    if packet.selections.len() > MAX_GENERATION_BOUND_RESULTS {
        return Err(RecallErrorV1::InvalidMaximumResults);
    }
    let candidate_count = packet
        .selections
        .len()
        .checked_add(usize::try_from(packet.omitted_count).unwrap_or(usize::MAX))
        .ok_or(RecallErrorV1::CandidateLimitExceeded)?;
    if candidate_count > MAX_GENERATION_BOUND_CANDIDATES {
        return Err(RecallErrorV1::CandidateLimitExceeded);
    }
    if packet.distinct_channels > RETRIEVAL_CHANNEL_COUNT {
        return Err(RecallErrorV1::InvalidRecallChannelCount);
    }
    if let Some(engram) = &packet.engram
        && packet.disposition == RecallDispositionV1::Recalled
    {
        let engram_candidates =
            usize::try_from(engram.resources.candidate_records).unwrap_or(usize::MAX);
        if engram_candidates < packet.selections.len() || engram_candidates > candidate_count {
            return Err(RecallErrorV1::InvalidEngram(
                "engram candidate count is outside the admitted/full candidate bounds".to_string(),
            ));
        }
    }
    if packet.authority.grants_any() {
        return Err(RecallErrorV1::AuthorityGranted);
    }
    if let Some(engram) = &packet.engram {
        engram
            .validate()
            .map_err(|error| RecallErrorV1::InvalidEngram(error.to_string()))?;
        if engram.generation_vector_digest != packet.generation_vector_digest {
            return Err(RecallErrorV1::InvalidEngram(
                "engram generation differs from recall packet".to_string(),
            ));
        }
    }
    let mut identities = BTreeSet::new();
    let mut previous: Option<&RecallSelectionV1> = None;
    for selection in &packet.selections {
        ensure_digest("selection_record", selection.record_digest)?;
        if selection.weighted_score < FixedQ32::ZERO || selection.weighted_score > FixedQ32::ONE {
            return Err(RecallErrorV1::ScoreOutOfRange("selection_weighted_score"));
        }
        if selection.channels.is_empty()
            || selection.support_digests.is_empty()
            || selection.support_digests.len() > selection.channels.len()
            || selection.contradiction_evidence.len() > selection.channels.len()
        {
            return Err(RecallErrorV1::InvalidRecallSelection(
                selection.record_id.to_string(),
            ));
        }
        if !is_strictly_sorted_unique(&selection.channels)
            || !is_strictly_sorted_unique(&selection.support_digests)
            || selection
                .support_digests
                .iter()
                .any(|digest| digest.is_zero())
            || !is_strictly_sorted_unique(&selection.contradiction_evidence)
            || selection
                .contradiction_evidence
                .iter()
                .any(|evidence| evidence.validate().is_err())
        {
            return Err(RecallErrorV1::NonCanonicalCollection("recall_selection"));
        }
        if !identities.insert((selection.record_id.clone(), selection.record_revision)) {
            return Err(RecallErrorV1::DuplicateRecallSelection(
                selection.record_id.to_string(),
            ));
        }
        if let Some(engram) = &packet.engram
            && engram
                .selected_support
                .binary_search(&crate::EngramSupportV1 {
                    record_id: selection.record_id.clone(),
                    record_revision: selection.record_revision,
                })
                .is_err()
        {
            return Err(RecallErrorV1::InvalidEngram(
                "selected record is outside declared engram support".to_string(),
            ));
        }
        if let Some(left) = previous {
            let ordered = if let Some(engram) = &packet.engram {
                let left_activation = maximum(engram, &left.record_id, left.record_revision)
                    .ok_or_else(|| {
                        RecallErrorV1::InvalidEngram(
                            "selected record has no active engram support".to_string(),
                        )
                    })?;
                let right_activation =
                    maximum(engram, &selection.record_id, selection.record_revision).ok_or_else(
                        || {
                            RecallErrorV1::InvalidEngram(
                                "selected record has no active engram support".to_string(),
                            )
                        },
                    )?;
                left_activation > right_activation
                    || (left_activation == right_activation
                        && (left.weighted_score > selection.weighted_score
                            || (left.weighted_score == selection.weighted_score
                                && (left.record_id < selection.record_id
                                    || (left.record_id == selection.record_id
                                        && left.record_revision < selection.record_revision)))))
            } else {
                left.weighted_score > selection.weighted_score
                    || (left.weighted_score == selection.weighted_score
                        && (left.record_id < selection.record_id
                            || (left.record_id == selection.record_id
                                && left.record_revision < selection.record_revision)))
            };
            if !ordered {
                return Err(RecallErrorV1::NonCanonicalCollection("recall_selections"));
            }
        } else if let Some(engram) = &packet.engram
            && maximum(engram, &selection.record_id, selection.record_revision).is_none()
        {
            return Err(RecallErrorV1::InvalidEngram(
                "selected record has no active engram support".to_string(),
            ));
        }
        previous = Some(selection);
    }
    let selected_channels = packet
        .selections
        .iter()
        .flat_map(|selection| selection.channels.iter().copied())
        .collect::<BTreeSet<_>>();
    if u32::try_from(selected_channels.len()).unwrap_or(u32::MAX) > packet.distinct_channels {
        return Err(RecallErrorV1::InvalidRecallChannelCount);
    }
    if packet.packet_digest != packet.compute_packet_digest() {
        return Err(RecallErrorV1::DigestMismatch("recall_packet"));
    }
    Ok(())
}
