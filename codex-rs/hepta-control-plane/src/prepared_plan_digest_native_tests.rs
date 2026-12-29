use pretty_assertions::assert_eq;

use super::AdmittedReply;
use super::CANONICAL_PREFIX_WITHOUT_ID_BYTES;
use super::ExpectedReply;
use super::Operation;
use super::PreparedPlanInputV1;
use super::REPLY_BYTES;
use super::Request;
use super::WORKSPACE_BYTES;
use super::admit;
use super::begin_request;
use super::digest_prepared_plan;
use super::identifier_request;
use super::request;
use super::word;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

mod original {
    use super::PreparedPlanInputV1;
    use codex_hepta_types::Digest32;
    use codex_hepta_types::StableId;

    include!(
        "../../../hia/tests/fixtures/control_prepared_plan_digest/digest_prepared_plan.rs.txt"
    );
    include!("../../../hia/tests/fixtures/control_prepared_plan_digest/push_digest.rs.txt");
    include!("../../../hia/tests/fixtures/control_prepared_plan_digest/push_u64.rs.txt");
    include!("../../../hia/tests/fixtures/control_prepared_plan_digest/push_id.rs.txt");
    include!("../../../hia/tests/fixtures/control_prepared_plan_digest/push_ids.rs.txt");
    include!("../../../hia/tests/fixtures/control_prepared_plan_digest/push_len.rs.txt");

    pub(super) fn digest(prepared: &PreparedPlanInputV1) -> Digest32 {
        digest_prepared_plan(prepared)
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
        Err(error) => panic!("invalid prepared-plan fixture ID: {error:?}"),
    }
}

fn generation(value: u64) -> Generation {
    match Generation::new(value) {
        Ok(value) => value,
        Err(error) => panic!("invalid prepared-plan fixture generation: {error:?}"),
    }
}

fn prepared(index: u8, ids: Vec<StableId>) -> PreparedPlanInputV1 {
    PreparedPlanInputV1 {
        plan_id: id(&format!("plan:{index}")),
        objective_digest: Digest32::from_array([index; 32]),
        body_generation: generation(u64::from(index) + 1),
        configuration_digest: Digest32::from_array([index.wrapping_add(1); 32]),
        revocation_frontier_digest: Digest32::from_array([index.wrapping_add(2); 32]),
        snapshot_digest: Digest32::from_array([index.wrapping_add(3); 32]),
        evaluation_policy_digest: Digest32::from_array([index.wrapping_add(4); 32]),
        resource_profile_digest: Digest32::from_array([index.wrapping_add(5); 32]),
        source_candidate_set_digest: Digest32::from_array([index.wrapping_add(6); 32]),
        candidate_set_digest: Digest32::from_array([index.wrapping_add(7); 32]),
        feasible_candidates: Vec::new(),
        resource_rejected_candidate_ids: ids,
        expires_at_micros: u64::from(index) * 0x0101_0101_0101_0101,
        prepared_digest: Digest32::from_array([index.wrapping_add(8); 32]),
        authority: AuthorityPosture::DENY_ALL,
    }
}

fn actual(
    input: &Request,
    workspace: &mut [u8; WORKSPACE_BYTES],
    expected: ExpectedReply,
) -> Stage {
    let mut reply = [0; REPLY_BYTES];
    let before = input.bytes;
    let written = match codex_utils_hia_native::control_prepared_plan_digest(
        &input.bytes[..input.length],
        &mut reply,
        workspace,
    ) {
        Ok(value) => value,
        Err(error) => panic!("native prepared-plan digest fixture failed: {error:?}"),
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

fn stages(prepared: &PreparedPlanInputV1) -> Vec<Stage> {
    let total = prepared.resource_rejected_candidate_ids.len() as u64;
    let mut workspace = [0; WORKSPACE_BYTES];
    let mut processed = 0;
    let mut canonical_bytes =
        CANONICAL_PREFIX_WITHOUT_ID_BYTES + prepared.plan_id.as_str().len() as u64;
    let mut rows = vec![actual(
        &begin_request(total, prepared),
        &mut workspace,
        ExpectedReply {
            operation: Operation::Begin,
            total,
            processed,
            canonical_bytes,
        },
    )];
    for identifier in &prepared.resource_rejected_candidate_ids {
        let frame = identifier_request(processed, identifier);
        processed += 1;
        canonical_bytes += 4 + identifier.as_str().len() as u64;
        rows.push(actual(
            &frame,
            &mut workspace,
            ExpectedReply {
                operation: Operation::RejectedId,
                total,
                processed,
                canonical_bytes,
            },
        ));
    }
    canonical_bytes += 8;
    rows.push(actual(
        &request(
            Operation::Finish,
            processed,
            &prepared.expires_at_micros.to_le_bytes(),
        ),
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
fn native_prepared_objects_match_frozen_original_and_preserve_input() {
    let mut wide = prepared(255, vec![id(&"A".repeat(128)); 8192]);
    wide.plan_id = id(&"B".repeat(128));
    wide.body_generation = generation(u64::MAX);
    wide.expires_at_micros = u64::MAX;
    let mut zero = prepared(0, Vec::new());
    zero.objective_digest = Digest32::from_array([0; 32]);
    zero.configuration_digest = Digest32::from_array([0; 32]);
    zero.revocation_frontier_digest = Digest32::from_array([0; 32]);
    zero.snapshot_digest = Digest32::from_array([0; 32]);
    zero.evaluation_policy_digest = Digest32::from_array([0; 32]);
    zero.resource_profile_digest = Digest32::from_array([0; 32]);
    zero.source_candidate_set_digest = Digest32::from_array([0; 32]);
    zero.candidate_set_digest = Digest32::from_array([0; 32]);
    let values = [
        zero,
        prepared(1, vec![id("A")]),
        prepared(2, vec![id("B"), id("A"), id("B")]),
        prepared(2, vec![id("A"), id("B"), id("B")]),
        prepared(
            31,
            (0..129).map(|i| id(&format!("candidate:{i}"))).collect(),
        ),
        prepared(7, vec![id("._-:"); 2049]),
        wide,
    ];
    for input in values {
        let before = input.clone();
        assert_eq!(digest_prepared_plan(&input), original::digest(&input));
        assert_eq!(input, before);
    }
}

#[test]
fn actual_progress_and_finish_admit_complete_expected_replies() {
    let input = prepared(31, vec![id("A"), id("B"), id("A")]);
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
    for row in stages(&prepared(11, vec![id("A")])) {
        for offset in (0..48).chain(80..88) {
            let mut changed = row.clone();
            changed.reply[offset] ^= 1;
            rejected(&changed);
        }
    }
}

#[test]
fn coordinated_reply_and_workspace_progress_changes_are_rejected() {
    for row in stages(&prepared(11, vec![id("A"), id("B")])) {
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
    for row in stages(&prepared(11, vec![id("A")])) {
        for offset in (0..64).chain(128..320).chain(608..640) {
            let mut changed = row.clone();
            changed.workspace[offset] ^= 1;
            rejected(&changed);
        }
    }
}

#[test]
fn open_digest_is_zero_and_finish_digest_matches_same_native_workspace() {
    for row in stages(&prepared(11, vec![id("A")])) {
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
    for row in stages(&prepared(11, Vec::new())) {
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
