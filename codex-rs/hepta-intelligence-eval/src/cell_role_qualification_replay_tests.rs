use pretty_assertions::assert_eq;

use super::*;
use codex_hepta_cell_roles::RoleIndependentEvaluatorDispositionV1;
use codex_hepta_cell_roles::RoleQualificationEvidenceOriginV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("stable id")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn replay_fixture() -> CellRoleQualificationReplayV1 {
    let mut qualification = RoleQualificationReceiptV1 {
        cell_id: id("memory-read-cell"),
        generation: Generation::new(1).expect("generation"),
        role: CellRoleV1::MemoryRead,
        definition_digest: digest("definition"),
        artifact_receipt_digest: digest("artifact"),
        step_receipt_digest: digest("step"),
        metric_receipt_digest: digest("metric"),
        fault_receipt_digest: digest("fault"),
        evaluator_receipt_digest: Digest32::ZERO,
        origin: RoleQualificationEvidenceOriginV1::RepositoryQualification,
        authority: AuthorityPosture::DENY_ALL,
    };
    // Construct the original pre-evaluator protocol from its five records.
    // Keep the fixture independent of the new receipt accessor.
    let mut evidence = b"hepta.cell-role.qualification.evidence-bundle.v1".to_vec();
    for part in [
        qualification.definition_digest,
        qualification.artifact_receipt_digest,
        qualification.step_receipt_digest,
        qualification.metric_receipt_digest,
        qualification.fault_receipt_digest,
    ] {
        evidence.extend_from_slice(&(part.as_array().len() as u64).to_be_bytes());
        evidence.extend_from_slice(part.as_array());
    }
    let evaluator = RoleIndependentEvaluatorReceiptV1 {
        cell_id: id("memory-read-cell"),
        generation: Generation::new(1).expect("generation"),
        role: CellRoleV1::MemoryRead,
        evaluator_id: id("independent-evaluator"),
        proposer_id: id("role-proposer"),
        evaluated_receipt_digest: Digest32::of_bytes(&evidence),
        disposition: RoleIndependentEvaluatorDispositionV1::InsufficientEvidence,
        evidence_digest: digest("evaluator-evidence"),
        authority: AuthorityPosture::DENY_ALL,
    };
    qualification.evaluator_receipt_digest = evaluator.content_digest();
    CellRoleQualificationReplayV1 {
        qualification,
        evaluator,
    }
}

#[test]
fn typed_role_and_evaluator_receipts_have_replay_payload() {
    let replay = replay_fixture();
    replay.validate().expect("typed binding");
    let payload = replay.encode_bounded().expect("bounded payload");
    assert!(payload.starts_with(CELL_ROLE_QUALIFICATION_REPLAY_SCHEMA_V1.as_bytes()));
    assert!(payload.len() > 32, "payload must retain typed fields");
}

#[test]
fn replay_rejects_rehashed_evaluator_and_changed_owner_records() {
    let mut replay = replay_fixture();
    let expected_bundle = replay.evaluator.evaluated_receipt_digest;
    replay.evaluator.evaluated_receipt_digest = digest("another-evidence-bundle");
    replay.qualification.evaluator_receipt_digest = replay.evaluator.content_digest();
    assert_ne!(replay.evaluator.evaluated_receipt_digest, expected_bundle);
    assert_eq!(replay.validate(), Err("role evaluator binding"));
    assert_eq!(replay.encode_bounded(), Err("role evaluator binding"));

    for field in 0..5 {
        let mut replay = replay_fixture();
        let different = digest("another-owner-record");
        match field {
            0 => replay.qualification.definition_digest = different,
            1 => replay.qualification.artifact_receipt_digest = different,
            2 => replay.qualification.step_receipt_digest = different,
            3 => replay.qualification.metric_receipt_digest = different,
            4 => replay.qualification.fault_receipt_digest = different,
            _ => unreachable!(),
        }
        replay.qualification.validate().expect("valid record shape");
        assert_eq!(replay.validate(), Err("role evaluator binding"));
        assert_eq!(replay.encode_bounded(), Err("role evaluator binding"));
    }
}
