use pretty_assertions::assert_eq;

use super::super::OwnerReadinessV1;
use super::AdmittedReply;
use super::CANONICAL_PREFIX_BYTES;
use super::ExpectedReply;
use super::GlobalStateSnapshotV1;
use super::Operation;
use super::OwnerSummaryV1;
use super::REPLY_BYTES;
use super::Request;
use super::WORKSPACE_BYTES;
use super::admit;
use super::begin_request;
use super::digest_snapshot;
use super::identifier_request;
use super::next_request;
use super::owner_request;
use super::request;
use super::word;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;

mod original {
    use super::GlobalStateSnapshotV1;
    use codex_hepta_types::Digest32;
    use codex_hepta_types::StableId;

    include!("../../../hia/tests/fixtures/control_snapshot_digest/digest_snapshot.rs.txt");
    include!("../../../hia/tests/fixtures/control_snapshot_digest/push_digest.rs.txt");
    include!("../../../hia/tests/fixtures/control_snapshot_digest/push_u64.rs.txt");
    include!("../../../hia/tests/fixtures/control_snapshot_digest/push_id.rs.txt");
    include!("../../../hia/tests/fixtures/control_snapshot_digest/push_ids.rs.txt");
    include!("../../../hia/tests/fixtures/control_snapshot_digest/push_len.rs.txt");

    pub(super) fn digest(snapshot: &GlobalStateSnapshotV1) -> Digest32 {
        digest_snapshot(snapshot)
    }
}

#[derive(Clone)]
struct Stage {
    reply: [u8; REPLY_BYTES],
    workspace: [u8; WORKSPACE_BYTES],
    written: u32,
    expected: ExpectedReply,
}

fn id(text: &str) -> StableId {
    match StableId::new(text) {
        Ok(value) => value,
        Err(error) => panic!("invalid snapshot fixture ID: {error:?}"),
    }
}

fn generation(value: u64) -> Generation {
    match Generation::new(value) {
        Ok(value) => value,
        Err(error) => panic!("invalid snapshot fixture generation: {error:?}"),
    }
}

fn revision(value: u64) -> Revision {
    match Revision::new(value) {
        Ok(value) => value,
        Err(error) => panic!("invalid snapshot fixture revision: {error:?}"),
    }
}

fn owner(index: u8, readiness: OwnerReadinessV1) -> OwnerSummaryV1 {
    OwnerSummaryV1 {
        owner_id: id(&format!("owner:{index}")),
        revision: revision(u64::MAX - u64::from(index)),
        objective_digest: Digest32::from_array([index; 32]),
        body_generation: generation(u64::from(index) + 1),
        configuration_digest: Digest32::from_array([index.wrapping_add(1); 32]),
        observed_at_micros: u64::from(index),
        expires_at_micros: u64::MAX - u64::from(index),
        readiness,
        source_frontier_digest: Digest32::from_array([index.wrapping_add(2); 32]),
        support_digest: Digest32::from_array([index.wrapping_add(3); 32]),
    }
}

fn snapshot(
    index: u8,
    owners: Vec<OwnerSummaryV1>,
    vectors: [Vec<StableId>; 3],
) -> GlobalStateSnapshotV1 {
    let [missing_owner_ids, stale_owner_ids, unavailable_owner_ids] = vectors;
    GlobalStateSnapshotV1 {
        objective_digest: Digest32::from_array([index; 32]),
        body_generation: generation(u64::from(index) + 1),
        configuration_digest: Digest32::from_array([index.wrapping_add(1); 32]),
        revocation_frontier_digest: Digest32::from_array([index.wrapping_add(2); 32]),
        snapshot_policy_digest: Digest32::from_array([index.wrapping_add(3); 32]),
        maximum_owner_age_micros: u64::from(index) * 0x0101_0101_0101_0101,
        required_owner_set_digest: Digest32::from_array([index.wrapping_add(4); 32]),
        collected_at_micros: u64::MAX - u64::from(index),
        expires_at_micros: u64::from(index),
        owner_summaries: owners,
        missing_owner_ids,
        stale_owner_ids,
        unavailable_owner_ids,
        snapshot_digest: Digest32::from_array([index.wrapping_add(5); 32]),
    }
}

fn sample() -> GlobalStateSnapshotV1 {
    snapshot(
        11,
        vec![
            owner(1, OwnerReadinessV1::Ready),
            owner(2, OwnerReadinessV1::Degraded),
            owner(1, OwnerReadinessV1::Unavailable),
        ],
        [
            vec![id("A"), id("B"), id("A")],
            vec![id("C")],
            vec![id("B"), id("A")],
        ],
    )
}

fn actual(
    input: &Request,
    workspace: &mut [u8; WORKSPACE_BYTES],
    expected: ExpectedReply,
) -> Stage {
    let mut reply = [0; REPLY_BYTES];
    let before = input.bytes;
    let written = match codex_utils_hia_native::control_snapshot_digest(
        &input.bytes[..input.length],
        &mut reply,
        workspace,
    ) {
        Ok(value) => value,
        Err(error) => panic!("native snapshot digest fixture failed: {error:?}"),
    };
    assert_eq!(input.bytes, before);
    assert_eq!(written, REPLY_BYTES as u32);
    assert!(admit(&reply, workspace, written, expected).is_ok());
    Stage {
        reply,
        workspace: *workspace,
        written,
        expected,
    }
}

fn stages(snapshot: &GlobalStateSnapshotV1) -> Vec<Stage> {
    let mut total = snapshot.owner_summaries.len() as u64;
    let mut workspace = [0; WORKSPACE_BYTES];
    let mut processed = 0;
    let mut canonical_bytes = CANONICAL_PREFIX_BYTES;
    let mut rows = vec![actual(
        &begin_request(total, snapshot),
        &mut workspace,
        ExpectedReply {
            operation: Operation::Begin,
            total,
            processed,
            canonical_bytes,
            vector_index: 0,
        },
    )];
    for summary in &snapshot.owner_summaries {
        let input = owner_request(processed, summary);
        processed += 1;
        canonical_bytes += 165 + summary.owner_id.as_str().len() as u64;
        rows.push(actual(
            &input,
            &mut workspace,
            ExpectedReply {
                operation: Operation::OwnerSummary,
                total,
                processed,
                canonical_bytes,
                vector_index: 0,
            },
        ));
    }
    let vectors = [
        &snapshot.missing_owner_ids,
        &snapshot.stale_owner_ids,
        &snapshot.unavailable_owner_ids,
    ];
    for (index, identifiers) in vectors.into_iter().enumerate() {
        let vector_index = index as u64 + 1;
        total = identifiers.len() as u64;
        processed = 0;
        canonical_bytes += 4;
        rows.push(actual(
            &next_request(total, vector_index),
            &mut workspace,
            ExpectedReply {
                operation: Operation::NextVector,
                total,
                processed,
                canonical_bytes,
                vector_index,
            },
        ));
        for identifier in identifiers {
            let input = identifier_request(processed, identifier);
            processed += 1;
            canonical_bytes += 4 + identifier.as_str().len() as u64;
            rows.push(actual(
                &input,
                &mut workspace,
                ExpectedReply {
                    operation: Operation::Identifier,
                    total,
                    processed,
                    canonical_bytes,
                    vector_index,
                },
            ));
        }
    }
    rows.push(actual(
        &request(Operation::Finish, processed, &[]),
        &mut workspace,
        ExpectedReply {
            operation: Operation::Finish,
            total,
            processed,
            canonical_bytes,
            vector_index: 3,
        },
    ));
    rows
}

fn rejected(row: &Stage) {
    assert!(admit(&row.reply, &row.workspace, row.written, row.expected).is_err());
}

#[test]
fn native_snapshots_match_frozen_original_and_preserve_complete_input() {
    let mut values = vec![snapshot(
        0,
        Vec::new(),
        [Vec::new(), Vec::new(), Vec::new()],
    )];
    for readiness in [
        OwnerReadinessV1::Ready,
        OwnerReadinessV1::Degraded,
        OwnerReadinessV1::Unavailable,
    ] {
        values.push(snapshot(
            1,
            vec![owner(0, readiness), owner(255, readiness)],
            [
                vec![id("B"), id("A"), id("B")],
                vec![id("C"), id("C")],
                vec![id("B"), id("A")],
            ],
        ));
    }
    for target in 0..3 {
        let mut vectors = [Vec::new(), Vec::new(), Vec::new()];
        vectors[target] = vec![id(&"A".repeat(128)); 8192];
        let mut wide = snapshot(
            255,
            vec![owner(255, OwnerReadinessV1::Unavailable)],
            vectors,
        );
        wide.body_generation = generation(u64::MAX);
        values.push(wide);
    }
    let mut summary = owner(255, OwnerReadinessV1::Degraded);
    summary.owner_id = id(&"B".repeat(128));
    summary.body_generation = generation(u64::MAX);
    summary.revision = revision(u64::MAX);
    values.push(snapshot(
        255,
        vec![summary; 4096],
        [Vec::new(), Vec::new(), Vec::new()],
    ));
    let mut reordered = sample();
    reordered.owner_summaries.rotate_left(1);
    reordered.missing_owner_ids.rotate_left(1);
    reordered.unavailable_owner_ids.reverse();
    values.push(reordered);
    let mut zero = sample();
    zero.objective_digest = Digest32::from_array([0; 32]);
    zero.configuration_digest = Digest32::from_array([0; 32]);
    zero.revocation_frontier_digest = Digest32::from_array([0; 32]);
    zero.snapshot_policy_digest = Digest32::from_array([0; 32]);
    zero.required_owner_set_digest = Digest32::from_array([0; 32]);
    values.push(zero);
    values.push(sample());
    for input in values {
        let before = input.clone();
        assert_eq!(digest_snapshot(&input), original::digest(&input));
        assert_eq!(input, before);
    }
}

#[test]
fn stored_snapshot_digest_remains_outside_its_original_preimage() {
    let input = sample();
    let mut changed = input.clone();
    changed.snapshot_digest = Digest32::from_array([255; 32]);
    assert_eq!(original::digest(&input), original::digest(&changed));
    assert_eq!(digest_snapshot(&changed), original::digest(&changed));
    assert_eq!(digest_snapshot(&input), digest_snapshot(&changed));
}

#[test]
fn actual_progress_and_finish_admit_complete_expected_replies() {
    let input = sample();
    let rows = stages(&input);
    for row in &rows[..rows.len() - 1] {
        assert_eq!(
            admit(&row.reply, &row.workspace, row.written, row.expected),
            Ok(AdmittedReply::Progress)
        );
    }
    let row = &rows[rows.len() - 1];
    assert_eq!(
        admit(&row.reply, &row.workspace, row.written, row.expected),
        Ok(AdmittedReply::Finished(original::digest(&input)))
    );
}

#[test]
fn every_reply_metadata_byte_is_bound_to_local_progress() {
    for row in stages(&sample()) {
        for offset in (0..48).chain(80..88) {
            let mut changed = row.clone();
            changed.reply[offset] ^= 1;
            rejected(&changed);
        }
    }
}

#[test]
fn coordinated_reply_and_workspace_progress_changes_are_rejected() {
    for row in stages(&sample()) {
        for (reply_offset, workspace_offset) in [(16, 608), (24, 616), (32, 16), (40, 8), (80, 632)]
        {
            let mut changed = row.clone();
            let forged = word(&changed.reply, reply_offset) + 1;
            changed.reply[reply_offset..reply_offset + 8].copy_from_slice(&forged.to_le_bytes());
            changed.workspace[workspace_offset..workspace_offset + 8]
                .copy_from_slice(&forged.to_le_bytes());
            rejected(&changed);
        }
    }
}

#[test]
fn private_workspace_header_and_reserved_regions_must_remain_consistent() {
    for row in stages(&sample()) {
        for offset in (0..64).chain(128..320).chain(608..640) {
            let mut changed = row.clone();
            changed.workspace[offset] ^= 1;
            rejected(&changed);
        }
    }
}

#[test]
fn open_digest_is_zero_and_finish_digest_matches_same_native_workspace() {
    for row in stages(&sample()) {
        for offset in 48..80 {
            let mut changed = row.clone();
            changed.reply[offset] ^= 1;
            rejected(&changed);
        }
        if row.expected.operation == Operation::Finish {
            for offset in 320..352 {
                let mut changed = row.clone();
                changed.workspace[offset] ^= 1;
                rejected(&changed);
            }
        }
    }
}

#[test]
fn malformed_lengths_are_rejected_before_reading_any_fields() {
    for row in stages(&snapshot(
        11,
        Vec::new(),
        [Vec::new(), Vec::new(), Vec::new()],
    )) {
        for written in [0, 87, 89, u32::MAX] {
            assert!(admit(&row.reply, &row.workspace, written, row.expected).is_err());
        }
        for length in 0..REPLY_BYTES {
            assert!(
                admit(
                    &row.reply[..length],
                    &row.workspace,
                    row.written,
                    row.expected
                )
                .is_err()
            );
        }
        let mut extended = row.reply.to_vec();
        extended.push(0);
        assert!(admit(&extended, &row.workspace, row.written, row.expected).is_err());
        for length in [0, 607, 639] {
            assert!(
                admit(
                    &row.reply,
                    &row.workspace[..length],
                    row.written,
                    row.expected
                )
                .is_err()
            );
        }
        let mut extended = row.workspace.to_vec();
        extended.push(0);
        assert!(admit(&row.reply, &extended, row.written, row.expected).is_err());
    }
}
