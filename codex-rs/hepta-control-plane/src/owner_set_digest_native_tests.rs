use pretty_assertions::assert_eq;

use super::AdmittedReply;
use super::ExpectedReply;
use super::INITIAL_CANONICAL_BYTES;
use super::Operation;
use super::REPLY_BYTES;
use super::Request;
use super::WORKSPACE_BYTES;
use super::admit;
use super::digest_owner_set;
use super::request;
use super::word;
use codex_hepta_types::StableId;

mod original {
    use codex_hepta_types::Digest32;
    use codex_hepta_types::StableId;

    include!("../../../hia/tests/fixtures/control_owner_set_digest/digest_owner_set.rs.txt");
    include!("../../../hia/tests/fixtures/control_owner_set_digest/push_ids.rs.txt");
    include!("../../../hia/tests/fixtures/control_owner_set_digest/push_id.rs.txt");
    include!("../../../hia/tests/fixtures/control_owner_set_digest/push_len.rs.txt");

    pub(super) fn digest(owners: &[StableId]) -> Digest32 {
        digest_owner_set(owners)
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
        Err(error) => panic!("invalid owner fixture: {error:?}"),
    }
}

fn actual(
    input: &Request,
    workspace: &mut [u8; WORKSPACE_BYTES],
    expected: ExpectedReply,
) -> Stage {
    let mut reply = [0; REPLY_BYTES];
    let written = match codex_utils_hia_native::control_owner_set_digest(
        &input.bytes[..input.length],
        &mut reply,
        workspace,
    ) {
        Ok(value) => value,
        Err(error) => panic!("native owner-set fixture failed: {error:?}"),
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

fn stages(owners: &[StableId]) -> Vec<Stage> {
    let total = owners.len() as u64;
    let mut workspace = [0; WORKSPACE_BYTES];
    let mut processed = 0;
    let mut canonical_bytes = INITIAL_CANONICAL_BYTES;
    let mut rows = vec![actual(
        &request(Operation::Begin, total, &[]),
        &mut workspace,
        ExpectedReply {
            operation: Operation::Begin,
            total,
            processed,
            canonical_bytes,
        },
    )];
    for owner in owners {
        let payload = owner.as_str().as_bytes();
        let frame = request(Operation::Owner, processed, payload);
        processed += 1;
        canonical_bytes += 4 + payload.len() as u64;
        rows.push(actual(
            &frame,
            &mut workspace,
            ExpectedReply {
                operation: Operation::Owner,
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
fn native_owner_lists_match_the_frozen_original_and_preserve_input() {
    let maximum_id = "A".repeat(128);
    let lists = [
        Vec::new(),
        vec![id("owner.one")],
        vec![id("owner.b"), id("owner.a"), id("owner.b")],
        vec![id("owner.a"), id("owner.b"), id("owner.b")],
        vec![id(&maximum_id), id("._-:AZaz09")],
        (0..129)
            .map(|index| id(&format!("owner:{index}")))
            .collect(),
        vec![id("repeated.owner"); 2049],
    ];
    for owners in lists {
        let before = owners.clone();
        assert_eq!(digest_owner_set(&owners), original::digest(&owners));
        assert_eq!(owners, before);
    }
}

#[test]
fn actual_progress_and_finish_admit_complete_expected_replies() {
    let owners = vec![id("owner.first"), id("owner.second"), id("owner.first")];
    let rows = stages(&owners);
    for row in &rows[..rows.len() - 1] {
        assert_eq!(
            admit(&row.reply, &row.workspace, row.written, row.expected),
            Ok(AdmittedReply::Progress)
        );
    }
    let row = &rows[rows.len() - 1];
    assert_eq!(
        admit(&row.reply, &row.workspace, row.written, row.expected),
        Ok(AdmittedReply::Finished(original::digest(&owners)))
    );
}

#[test]
fn every_reply_metadata_byte_is_bound_to_local_progress() {
    for row in stages(&[id("owner.one")]) {
        for offset in (0..48).chain(80..88) {
            let mut changed = row.clone();
            changed.reply[offset] ^= 1;
            rejected(&changed);
        }
    }
}

#[test]
fn coordinated_reply_and_workspace_progress_changes_are_rejected() {
    for row in stages(&[id("owner.one"), id("owner.two")]) {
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
    for row in stages(&[id("owner.one")]) {
        for offset in (0..64).chain(128..320).chain(608..640) {
            let mut changed = row.clone();
            changed.workspace[offset] ^= 1;
            rejected(&changed);
        }
    }
}

#[test]
fn open_digest_is_zero_and_finish_digest_matches_same_native_workspace() {
    for row in stages(&[id("owner.one")]) {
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
    for row in stages(&[]) {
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
