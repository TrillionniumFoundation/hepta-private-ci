//! Qualified build.

use super::*;

#[allow(clippy::too_many_arguments)]
pub fn build_qualified_candidate(
    source_snapshot: CognitiveSnapshotKeyV1,
    source_memory_snapshot: &CognitiveSnapshot,
    generation: Generation,
    predecessor_checkpoint_digest: Option<Digest32>,
    policy: &CompactionPolicyV3,
    semantic_payload: &CompactionSemanticPayloadV2,
    trusted_tokenizer: &TrustedTokenizerV1,
    inputs: Vec<CompactionInputRecordV3>,
) -> Result<QualifiedCompactionCandidateV3, QualifiedCompactionError> {
    source_snapshot
        .validate()
        .map_err(QualifiedCompactionError::Contract)?;
    source_memory_snapshot
        .validate_integrity()
        .map_err(|error| QualifiedCompactionError::InvalidSourceSnapshot(error.to_string()))?;
    policy.validate()?;
    trusted_tokenizer.validate(&source_snapshot, policy)?;
    semantic_payload.validate_shape(
        &source_snapshot,
        source_memory_snapshot.snapshot_digest,
        policy,
    )?;
    semantic_payload.verify_tokenization(trusted_tokenizer)?;
    if inputs.len() > MAX_QUALIFIED_COMPACTION_INPUTS {
        return Err(QualifiedCompactionError::InputLimitExceeded);
    }

    let mut snapshot_heads = BTreeMap::<StableId, MemoryRecord>::new();
    for record in &source_memory_snapshot.records {
        if snapshot_heads
            .insert(record.record_id.clone(), record.clone())
            .is_some()
        {
            return Err(QualifiedCompactionError::SourceSnapshotNotHeadOnly(
                record.record_id.to_string(),
            ));
        }
    }

    let mut by_record = BTreeMap::<StableId, Vec<CompactionInputRecordV3>>::new();
    for input in inputs {
        input.validate(trusted_tokenizer)?;
        by_record
            .entry(input.record.record_id.clone())
            .or_default()
            .push(input);
    }

    if by_record.len() != snapshot_heads.len()
        || by_record
            .keys()
            .any(|record_id| !snapshot_heads.contains_key(record_id))
    {
        return Err(QualifiedCompactionError::SourceSnapshotCoverageMismatch);
    }

    let protected = policy
        .protected_record_ids
        .iter()
        .cloned()
        .collect::<BTreeSet<_>>();
    let current_ids = by_record.keys().cloned().collect::<BTreeSet<_>>();
    if let Some(missing) = protected.difference(&current_ids).next() {
        return Err(QualifiedCompactionError::ProtectedReferenceMissing(
            missing.to_string(),
        ));
    }

    let mut live_heads = Vec::<CompactionInputRecordV3>::new();
    let mut deleted_input_digests = Vec::<Digest32>::new();
    let mut source_current_heads = 0_u64;
    let mut deleted_records = 0_u64;
    let mut protected_deleted_records = 0_u64;

    for (record_id, mut lineage) in by_record {
        lineage.sort_by_key(|input| input.record.revision);
        validate_lineage(&record_id, &lineage)?;
        let Some(head) = lineage.pop() else {
            return Err(QualifiedCompactionError::EmptyLineage);
        };
        if snapshot_heads.get(&record_id) != Some(&head.record) {
            return Err(QualifiedCompactionError::SourceSnapshotRecordMismatch(
                record_id.to_string(),
            ));
        }
        source_current_heads = checked_add(source_current_heads, 1)?;
        if head.record.state == RecordState::Tombstone {
            deleted_input_digests.push(head.digest());
            deleted_records = checked_add(deleted_records, 1)?;
            if protected.contains(&record_id) {
                protected_deleted_records = checked_add(protected_deleted_records, 1)?;
            }
        } else {
            live_heads.push(head);
        }
    }

    live_heads.sort_by(|left, right| {
        protected
            .contains(&right.record.record_id)
            .cmp(&protected.contains(&left.record.record_id))
            .then_with(|| right.retention_priority.cmp(&left.retention_priority))
            .then_with(|| left.record.record_id.cmp(&right.record.record_id))
            .then_with(|| left.record.revision.cmp(&right.record.revision))
    });

    let protected_live_records = live_heads
        .iter()
        .filter(|input| protected.contains(&input.record.record_id))
        .count();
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

    if retained_inputs
        .iter()
        .filter(|input| protected.contains(&input.record.record_id))
        .count()
        != protected_live_records
    {
        return Err(QualifiedCompactionError::ProtectedReferenceLost);
    }

    let retained_records = retained_inputs
        .iter()
        .map(|input| input.record.clone())
        .collect::<Vec<_>>();
    let retained_input_digests = retained_inputs
        .iter()
        .map(CompactionInputRecordV3::digest)
        .collect::<Vec<_>>();
    let omitted_input_digests = omitted_inputs
        .iter()
        .map(CompactionInputRecordV3::digest)
        .collect::<Vec<_>>();

    let retained_count = u64::try_from(retained_records.len()).unwrap_or(u64::MAX);
    let omitted_count = u64::try_from(omitted_input_digests.len()).unwrap_or(u64::MAX);
    let live_source_heads = checked_add(retained_count, omitted_count)?;
    let omitted_live_bytes = live_source_bytes
        .checked_sub(retained_bytes)
        .ok_or(QualifiedCompactionError::Arithmetic)?;
    let omitted_live_tokens = live_source_tokens
        .checked_sub(retained_tokens)
        .ok_or(QualifiedCompactionError::Arithmetic)?;

    let mut support_digests = retained_input_digests.clone();
    support_digests.extend_from_slice(&omitted_input_digests);
    support_digests.extend_from_slice(&deleted_input_digests);
    let support_manifest_digest = digest_digests(SUPPORT_MANIFEST_DOMAIN, &support_digests);
    let omitted_information_digest = digest_digests(OMITTED_DOMAIN, &omitted_input_digests);

    let mut checkpoint = CompactCheckpointV2 {
        checkpoint_id: StableId::new(format!(
            "compact:{}:{}",
            generation.get(),
            source_snapshot.vector_digest
        ))
        .map_err(|_| QualifiedCompactionError::InvalidCheckpointIdentity)?,
        generation,
        source_snapshot: source_snapshot.clone(),
        source_memory_snapshot_digest: source_memory_snapshot.snapshot_digest,
        support_manifest_digest,
        algorithm_digest: policy.algorithm_digest,
        payload_digest: semantic_payload.payload_digest,
        omitted_information_digest,
        tombstone_cutoff: source_snapshot.vector.tombstone_frontier,
        predecessor_digest: predecessor_checkpoint_digest,
        compatibility_digest: policy.compatibility_digest,
        checkpoint_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    checkpoint.checkpoint_digest = checkpoint.compute_checkpoint_digest();
    checkpoint
        .validate()
        .map_err(QualifiedCompactionError::Contract)?;

    let mut loss_report = CompactionLossReportV3 {
        source_current_heads,
        live_source_heads,
        retained_records: retained_count,
        omitted_live_records: omitted_count,
        deleted_records,
        protected_live_records: u64::try_from(protected_live_records).unwrap_or(u64::MAX),
        protected_retained_records: u64::try_from(protected_live_records).unwrap_or(u64::MAX),
        protected_deleted_records,
        live_source_bytes,
        retained_bytes,
        omitted_live_bytes,
        live_source_tokens,
        retained_tokens,
        omitted_live_tokens,
        loss_report_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    loss_report.loss_report_digest = loss_report.compute_digest();
    loss_report.validate()?;

    let mut candidate = QualifiedCompactionCandidateV3 {
        source_snapshot,
        source_memory_snapshot_digest: source_memory_snapshot.snapshot_digest,
        policy: policy.clone(),
        semantic_payload: semantic_payload.clone(),
        tokenizer_attestation_digest: trusted_tokenizer.attestation_digest,
        tokenizer_key_digest: trusted_tokenizer.key_digest(),
        retained_records,
        retained_input_digests,
        omitted_input_digests,
        deleted_input_digests,
        checkpoint,
        loss_report,
        candidate_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    candidate.candidate_digest = candidate.compute_candidate_digest();
    candidate.validate()?;
    Ok(candidate)
}
