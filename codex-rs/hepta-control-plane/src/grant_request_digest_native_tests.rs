use pretty_assertions::assert_eq;

use super::AdmittedReply;
use super::ExpectedReply;
use super::GrantRequestV1;
use super::INITIAL_CANONICAL_BYTES;
use super::Operation;
use super::REPLY_BYTES;
use super::Request;
use super::WORKSPACE_BYTES;
use super::admit;
use super::digest_grant_requests;
use super::grant_request;
use super::request;
use super::word;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

mod original {
    use super::GrantRequestV1;
    use codex_hepta_types::Digest32;
    use codex_hepta_types::StableId;

    include!(
        "../../../hia/tests/fixtures/control_grant_requests_digest/digest_grant_requests.rs.txt"
    );
    include!("../../../hia/tests/fixtures/control_grant_requests_digest/push_digest.rs.txt");
    include!("../../../hia/tests/fixtures/control_grant_requests_digest/push_u64.rs.txt");
    include!("../../../hia/tests/fixtures/control_grant_requests_digest/push_id.rs.txt");
    include!("../../../hia/tests/fixtures/control_grant_requests_digest/push_len.rs.txt");

    pub(super) fn digest(receipt: Digest32, requests: &[GrantRequestV1]) -> Digest32 {
        digest_grant_requests(receipt, requests)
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
        Err(error) => panic!("invalid grant fixture: {error:?}"),
    }
}

fn grant(index: u8) -> GrantRequestV1 {
    GrantRequestV1 {
        operation_id: id(&format!("operation:{index}")),
        candidate_id: id(&format!("candidate:{index}")),
        plan_digest: Digest32::from_array([index; 32]),
        final_payload_digest: Digest32::from_array([index.wrapping_add(1); 32]),
        objective_digest: Digest32::from_array([index.wrapping_add(2); 32]),
        snapshot_digest: Digest32::from_array([index.wrapping_add(3); 32]),
        revocation_frontier_digest: Digest32::from_array([index.wrapping_add(4); 32]),
        expires_at_micros: u64::from(index) * 0x0101_0101_0101_0101,
    }
}

fn actual(
    input: &Request,
    workspace: &mut [u8; WORKSPACE_BYTES],
    expected: ExpectedReply,
) -> Stage {
    let mut reply = [0; REPLY_BYTES];
    let written = match codex_utils_hia_native::control_grant_request_digest(
        &input.bytes[..input.length],
        &mut reply,
        workspace,
    ) {
        Ok(value) => value,
        Err(error) => panic!("native grant-digest fixture failed: {error:?}"),
    };
    assert_eq!(written, REPLY_BYTES as u32);
    assert!(admit(&reply, workspace, written, expected).is_ok());
    Stage {
        reply,
        workspace: *workspace,
        written,
        expected,
    }
}

fn stages(plan_receipt_digest: Digest32, requests: &[GrantRequestV1]) -> Vec<Stage> {
    let total = requests.len() as u64;
    let mut workspace = [0; WORKSPACE_BYTES];
    let mut processed = 0;
    let mut canonical_bytes = INITIAL_CANONICAL_BYTES;
    let mut rows = vec![actual(
        &request(Operation::Begin, total, plan_receipt_digest.as_array()),
        &mut workspace,
        ExpectedReply {
            operation: Operation::Begin,
            total,
            processed,
            canonical_bytes,
        },
    )];
    for grant in requests {
        let frame = grant_request(processed, grant);
        processed += 1;
        canonical_bytes += 176
            + grant.operation_id.as_str().len() as u64
            + grant.candidate_id.as_str().len() as u64;
        rows.push(actual(
            &frame,
            &mut workspace,
            ExpectedReply {
                operation: Operation::Grant,
                total,
                processed,
                canonical_bytes,
            },
        ));
    }
    rows.push(actual(
        &request(Operation::Finish, processed, &[]),
        &mut workspace,
        ExpectedReply {
            operation: Operation::Finish,
            total,
            processed,
            canonical_bytes,
        },
    ));
    rows
}

fn rejected(row: &Stage) {
    assert!(admit(&row.reply, &row.workspace, row.written, row.expected).is_err());
}

#[test]
fn native_request_lists_match_the_frozen_original_and_preserve_input() {
    let mut wide = grant(0);
    wide.operation_id = id(&"A".repeat(128));
    wide.candidate_id = id(&"B".repeat(128));
    wide.expires_at_micros = u64::MAX;
    let mut zero = grant(0);
    zero.final_payload_digest = Digest32::from_array([0; 32]);
    zero.objective_digest = Digest32::from_array([0; 32]);
    zero.snapshot_digest = Digest32::from_array([0; 32]);
    zero.revocation_frontier_digest = Digest32::from_array([0; 32]);
    let lists = [
        Vec::new(),
        vec![zero],
        vec![grant(2), grant(1), grant(2)],
        vec![grant(1), grant(2), grant(2)],
        vec![wide.clone(), grant(255)],
        (0..129).map(grant).collect(),
        vec![grant(7); 2049],
        vec![wide; 4096],
    ];
    for requests in lists {
        let before = requests.clone();
        for value in [0, 31, 255] {
            let receipt = Digest32::from_array([value; 32]);
            assert_eq!(
                digest_grant_requests(receipt, &requests),
                original::digest(receipt, &requests)
            );
            assert_eq!(requests, before);
        }
    }
}

#[test]
fn actual_progress_and_finish_admit_complete_expected_replies() {
    let receipt = Digest32::from_array([31; 32]);
    let requests = vec![grant(1), grant(2), grant(1)];
    let rows = stages(receipt, &requests);
    for row in &rows[..rows.len() - 1] {
        assert_eq!(
            admit(&row.reply, &row.workspace, row.written, row.expected),
            Ok(AdmittedReply::Progress)
        );
    }
    let row = &rows[rows.len() - 1];
    assert_eq!(
        admit(&row.reply, &row.workspace, row.written, row.expected),
        Ok(AdmittedReply::Finished(original::digest(
            receipt, &requests
        )))
    );
}

#[test]
fn every_reply_metadata_byte_is_bound_to_local_progress() {
    for row in stages(Digest32::from_array([11; 32]), &[grant(1)]) {
        for offset in (0..48).chain(80..88) {
            let mut changed = row.clone();
            changed.reply[offset] ^= 1;
            rejected(&changed);
        }
    }
}

#[test]
fn coordinated_reply_and_workspace_progress_changes_are_rejected() {
    for row in stages(Digest32::from_array([11; 32]), &[grant(1), grant(2)]) {
        for (reply_offset, workspace_offset) in [(16, 608), (24, 616), (32, 16), (40, 8)] {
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
    for row in stages(Digest32::from_array([11; 32]), &[grant(1)]) {
        for offset in (0..64).chain(128..320).chain(608..640) {
            let mut changed = row.clone();
            changed.workspace[offset] ^= 1;
            rejected(&changed);
        }
    }
}

#[test]
fn open_digest_is_zero_and_finish_digest_matches_same_native_workspace() {
    for row in stages(Digest32::from_array([11; 32]), &[grant(1)]) {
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
    for row in stages(Digest32::from_array([11; 32]), &[]) {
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
