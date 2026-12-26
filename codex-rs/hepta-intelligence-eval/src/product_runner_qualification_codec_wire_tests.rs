//! Malformed wire tests use field positions from the complete original object.

use super::*;
use pretty_assertions::assert_eq;

struct Layout {
    principals: [[usize; 7]; 2],
    retention_count: usize,
    snapshot_count: usize,
    failed_count: usize,
    windows_count: Option<usize>,
    roles: Vec<usize>,
    signatures: Vec<std::ops::Range<usize>>,
    timing_tag: usize,
    scope_tag: usize,
    disposition_tag: usize,
    authorities: [usize; 2],
    receipt: usize,
    seal: usize,
}

fn id_len(value: &StableId) -> usize {
    2 + value.as_str().len()
}

fn principal_positions(cursor: &mut usize, value: &AuthenticatedPrincipalV1) -> [usize; 7] {
    let mut offsets = [*cursor + 2; 7];
    *cursor += id_len(&value.principal_id);
    for offset in &mut offsets[1..4] {
        *offset = *cursor;
        *cursor += 32;
    }
    for offset in &mut offsets[4..7] {
        *offset = *cursor;
        *cursor += 8;
    }
    offsets
}

fn evidence_positions(
    cursor: &mut usize,
    value: &SignedLearningEvidenceV1,
    roles: &mut Vec<usize>,
    signatures: &mut Vec<std::ops::Range<usize>>,
) {
    *cursor += id_len(&value.evidence_id) + id_len(&value.principal_id);
    roles.push(*cursor);
    *cursor += 1 + 3 * 32 + 3 * 8 + 32;
    signatures.push(*cursor..*cursor + 64);
    *cursor += 64;
}

fn layout(capsule: &StoredQualificationCapsuleV1, encoded_len: usize) -> Layout {
    let request = &capsule.request;
    let mut cursor = CAPSULE_DOMAIN.len();
    let principals = [
        principal_positions(&mut cursor, &request.context.generator),
        principal_positions(&mut cursor, &request.context.evaluator),
    ];
    let retention_count = cursor;
    cursor += 8 + request.context.retention_receipt_digests.len() * 32 + 32;
    let mut roles = Vec::new();
    let mut signatures = Vec::new();
    evidence_positions(
        &mut cursor,
        &request.evidence.generator_plan,
        &mut roles,
        &mut signatures,
    );
    evidence_positions(
        &mut cursor,
        &request.evidence.evaluator_bundle,
        &mut roles,
        &mut signatures,
    );
    let timing_tag = cursor;
    cursor += 1;
    let windows_count = match &request.timing {
        StoredQualificationTimingV1::Qualification => None,
        StoredQualificationTimingV1::SystemLongitudinal { timing, .. } => {
            cursor += 8;
            let count = cursor;
            cursor += 8;
            for window in &timing.windows {
                cursor += id_len(&window.window_id) + id_len(&window.snapshot_id) + 3 * 8 + 32;
            }
            evidence_positions(&mut cursor, &timing.observer, &mut roles, &mut signatures);
            cursor += 8;
            Some(count)
        }
    };
    cursor += 8;
    let receipt = cursor;
    let value = &capsule.receipt;
    cursor += 32 + id_len(&value.candidate_id);
    principal_positions(&mut cursor, &value.evaluator);
    principal_positions(&mut cursor, &value.generator);
    cursor += 2 * 32;
    let snapshot_count = cursor;
    cursor += 8 + value.snapshot_ids.iter().map(id_len).sum::<usize>();
    let scope_tag = cursor;
    cursor += 1;
    let decision = &value.decision.decision;
    cursor += id_len(&decision.evaluation_id)
        + id_len(&decision.candidate_id)
        + id_len(&decision.baseline_id);
    let disposition_tag = cursor;
    cursor += 1;
    let failed_count = cursor;
    cursor += 8 + decision.failed_metrics.iter().map(id_len).sum::<usize>() + 32;
    let decision_authority = cursor;
    cursor += 1 + 2 * 32 + 2 * 32;
    let receipt_authority = cursor;
    cursor += 1;
    let seal = cursor;
    cursor += 32;
    assert_eq!(cursor, encoded_len);
    Layout {
        principals,
        retention_count,
        snapshot_count,
        failed_count,
        windows_count,
        roles,
        signatures,
        timing_tag,
        scope_tag,
        disposition_tag,
        authorities: [decision_authority, receipt_authority],
        receipt,
        seal,
    }
}

#[test]
fn strict_domains_tags_ids_authority_and_complete_input_are_required()
-> Result<(), ResultCodecErrorV1> {
    let mut source = fixture();
    source.cross_fold.claim_scope = EvaluationClaimScopeV1::SystemLongitudinal;
    let capsule = qualified_fixture(source).capsule;
    let bytes = encode_capsule(&capsule, limits())?;
    let positions = layout(&capsule, bytes.len());
    let mut tags = vec![
        (CAPSULE_DOMAIN.len() - 2, b'2'),
        (positions.timing_tag, 2),
        (positions.scope_tag, 2),
        (positions.disposition_tag, 3),
    ];
    tags.extend(positions.roles.iter().map(|offset| (*offset, 6)));
    for (offset, byte) in tags {
        let mut changed = bytes.clone();
        changed[offset] = byte;
        assert!(matches!(
            decode_capsule(&changed, limits()),
            Err(ResultCodecErrorV1::Encoding)
        ));
    }
    for offset in positions.authorities {
        for mask in [1, 128, 255] {
            let mut changed = bytes.clone();
            changed[offset] = mask;
            assert!(matches!(
                decode_capsule(&changed, limits()),
                Err(ResultCodecErrorV1::Encoding)
            ));
        }
    }
    for length in [0_u16, 129, u16::MAX] {
        let mut changed = bytes.clone();
        changed[CAPSULE_DOMAIN.len()..CAPSULE_DOMAIN.len() + 2]
            .copy_from_slice(&length.to_be_bytes());
        assert!(matches!(
            decode_capsule(&changed, limits()),
            Err(ResultCodecErrorV1::Encoding)
        ));
    }
    let mut invalid_utf8 = bytes.clone();
    invalid_utf8[CAPSULE_DOMAIN.len() + 2] = 0xff;
    assert!(matches!(
        decode_capsule(&invalid_utf8, limits()),
        Err(ResultCodecErrorV1::Encoding)
    ));
    let mut ends = vec![
        0,
        CAPSULE_DOMAIN.len() - 1,
        CAPSULE_DOMAIN.len(),
        bytes.len() - 1,
    ];
    for signature in &positions.signatures {
        ends.extend([signature.start, signature.start + 32, signature.end - 1]);
    }
    for end in ends {
        assert!(matches!(
            decode_capsule(&bytes[..end], limits()),
            Err(ResultCodecErrorV1::Encoding)
        ));
    }
    let mut trailing = bytes;
    trailing.push(/*value*/ 0);
    assert!(matches!(
        decode_capsule(&trailing, limits()),
        Err(ResultCodecErrorV1::Encoding)
    ));
    Ok(())
}

#[test]
fn each_count_is_bounded_and_remaining_bytes_are_checked_before_reserve()
-> Result<(), ResultCodecErrorV1> {
    let mut source = fixture();
    source.cross_fold.claim_scope = EvaluationClaimScopeV1::SystemLongitudinal;
    let capsule = qualified_fixture(source).capsule;
    let bytes = encode_capsule(&capsule, limits())?;
    let positions = layout(&capsule, bytes.len());
    for (offset, maximum) in [
        (positions.retention_count, limits().retention_digests),
        (positions.snapshot_count, limits().snapshot_ids),
        (positions.failed_count, 128),
        (positions.windows_count.expect("longitudinal count"), 32),
    ] {
        for count in [u64::try_from(maximum).expect("small cap") + 1, u64::MAX] {
            let mut changed = bytes.clone();
            changed[offset..offset + 8].copy_from_slice(&count.to_be_bytes());
            assert!(matches!(
                decode_capsule(&changed, limits()),
                Err(ResultCodecErrorV1::Capacity)
            ));
        }
        let mut incomplete = bytes[..offset + 8].to_vec();
        incomplete[offset..].copy_from_slice(&1_u64.to_be_bytes());
        assert!(matches!(
            decode_capsule(&incomplete, limits()),
            Err(ResultCodecErrorV1::Encoding)
        ));
    }
    Ok(())
}

#[test]
fn raw_principal_changes_and_original_receipt_seal_fail_after_decode()
-> Result<(), ResultCodecErrorV1> {
    let mut source = fixture();
    source.cross_fold.claim_scope = EvaluationClaimScopeV1::SystemLongitudinal;
    let capsule = qualified_fixture(source).capsule;
    let bytes = encode_capsule(&capsule, limits())?;
    let positions = layout(&capsule, bytes.len());
    for offset in positions.principals.into_iter().flatten() {
        let mut changed = bytes.clone();
        changed[offset] ^= 1;
        assert!(matches!(
            decode_capsule(&changed, limits()),
            Err(ResultCodecErrorV1::Integrity("qualification principals"))
        ));
    }
    for offset in [positions.receipt, positions.seal, bytes.len() - 1] {
        let mut changed = bytes.clone();
        changed[offset] ^= 1;
        assert!(matches!(
            decode_capsule(&changed, limits()),
            Err(ResultCodecErrorV1::Integrity("qualification receipt"))
        ));
    }
    let width = id_len(&capsule.receipt.snapshot_ids[0]);
    assert_eq!(capsule.receipt.snapshot_ids.len(), 3);
    assert!(
        capsule
            .receipt
            .snapshot_ids
            .iter()
            .all(|value| id_len(value) == width)
    );
    let first = positions.snapshot_count + 8;
    let last = first + 2 * width;
    let mut reordered = bytes.clone();
    reordered[first..first + width].copy_from_slice(&bytes[last..last + width]);
    reordered[last..last + width].copy_from_slice(&bytes[first..first + width]);
    // Normalizing IDs during decode would incorrectly erase this corruption.
    assert!(matches!(
        decode_capsule(&reordered, limits()),
        Err(ResultCodecErrorV1::Integrity("qualification receipt"))
    ));
    Ok(())
}
