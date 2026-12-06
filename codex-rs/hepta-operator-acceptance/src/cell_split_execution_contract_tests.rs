use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use super::CellSplitExecutionErrorV1;
use super::CellSplitExecutionIntentV1;
use super::CellSplitExecutionPlanV1;
use super::CellSplitExecutionReceiptV1;
use super::CellSplitExecutionStepV1;
use super::cell_split_execution_signing_payload_v1;
use super::make_intent;
use super::receipt_digest;
use crate::durable::canonical_json;
use crate::durable::sha256;

use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

fn plan() -> CellSplitExecutionPlanV1 {
    CellSplitExecutionPlanV1 {
        split_id: "split-42".into(),
        scope_digest: "11".repeat(32),
        parent_generation: 3,
        child_generation: 4,
        parent_artifact_digest: "22".repeat(32),
        child_artifact_digest: "33".repeat(32),
        ndu_snapshot_digest: "44".repeat(32),
        route_fence_digest: "55".repeat(32),
        owner_ids: [
            "artifact-cas-owner".into(),
            "state-migration-owner".into(),
            "cns-owner".into(),
            "supervisor-owner".into(),
        ],
    }
}

#[test]
fn frozen_split_plan_rejects_noncanonical_split_and_owner_ids() {
    assert!(plan().digest().is_ok());
    for invalid_id in ["../other", "parent/child", "line\nspoof", "nul\0id"] {
        let mut invalid_split = plan();
        invalid_split.split_id = invalid_id.into();
        assert!(
            invalid_split.digest().is_err(),
            "invalid split ID: {invalid_id:?}"
        );

        let mut invalid_owner = plan();
        invalid_owner.owner_ids[2] = invalid_id.into();
        assert!(
            invalid_owner.digest().is_err(),
            "invalid owner ID: {invalid_id:?}"
        );
    }
}

#[test]
fn invalid_frozen_plans_cannot_derive_a_trusted_effect_digest() {
    let original = plan();
    assert_eq!(
        original.digest().expect("validated plan"),
        sha256(&canonical_json(&original).expect("canonical plan"))
    );

    let mut invalid = original.clone();
    invalid.owner_ids[1] = invalid.owner_ids[0].clone();
    assert!(invalid.digest().is_err());

    invalid = original.clone();
    invalid.scope_digest = "00".repeat(32);
    assert!(invalid.digest().is_err());

    invalid = original.clone();
    invalid.child_generation = invalid.parent_generation;
    assert!(invalid.digest().is_err());

    invalid = original;
    invalid.split_id.clear();
    assert!(invalid.digest().is_err());
}

// Deterministic in-memory receipt factory for the original signature regressions.
struct FixturePort;

impl FixturePort {
    fn receipt(intent: &CellSplitExecutionIntentV1) -> CellSplitExecutionReceiptV1 {
        let receipt_bytes = canonical_json(intent).expect("fixture receipt bytes");
        let mut receipt = CellSplitExecutionReceiptV1 {
            intent: intent.clone(),
            owner_sequence: intent.step.index() as u64 + 1,
            output_digest: sha256(&receipt_bytes),
            owner_receipt_bytes: receipt_bytes,
            owner_signature_bytes: Vec::new(),
            receipt_digest: String::new(),
        };
        receipt.owner_signature_bytes = signing_key(intent.step.index())
            .sign(&cell_split_execution_signing_payload_v1(&receipt).expect("payload"))
            .to_bytes()
            .to_vec();
        receipt.receipt_digest = receipt_digest(&receipt).expect("fixture receipt digest");
        receipt
    }
}

fn signing_key(index: usize) -> SigningKey {
    SigningKey::from_bytes(&[u8::try_from(index).expect("bounded index") + 1; 32])
}

#[test]
fn cns_predecessor_bridge_rejects_wrong_signer_receipt_and_plan() {
    let frozen = plan();
    let digest = frozen.digest().expect("frozen plan");
    let intent = super::make_intent(
        &frozen,
        &digest,
        super::CellSplitExecutionStepV1::CnsRouteCutover,
        &"ab".repeat(32),
    );
    let original = FixturePort::receipt(&intent);
    let key = signing_key(2).verifying_key();
    super::verify_cell_split_cns_step_receipt_v1(&frozen, &original, &key)
        .expect("signed CNS owner predecessor");
    assert_eq!(
        super::cell_split_execution_receipt_digest_v1(&original).expect("outer digest"),
        original.receipt_digest
    );
    assert_ne!(
        original.output_digest, original.receipt_digest,
        "the original CNS payload and signed coordinator receipt differ"
    );

    assert!(
        super::verify_cell_split_cns_step_receipt_v1(
            &frozen,
            &original,
            &signing_key(0).verifying_key(),
        )
        .is_err()
    );
    let mut changed = original.clone();
    changed.receipt_digest = "cd".repeat(32);
    assert!(super::verify_cell_split_cns_step_receipt_v1(&frozen, &changed, &key).is_err());
    changed = original.clone();
    changed.owner_receipt_bytes[0] ^= 1;
    assert!(super::verify_cell_split_cns_step_receipt_v1(&frozen, &changed, &key).is_err());
    changed = original.clone();
    changed.intent.owner_id = frozen.owner_ids[3].clone();
    assert!(super::verify_cell_split_cns_step_receipt_v1(&frozen, &changed, &key).is_err());
}

#[test]
fn oversized_encoded_receipt_is_denied_before_an_unreadable_commit_is_written() {
    let request = make_intent(
        &plan(),
        &plan().digest().expect("plan digest"),
        CellSplitExecutionStepV1::ArtifactCas,
        &plan().digest().expect("plan digest"),
    );
    let mut proof = FixturePort::receipt(&request);
    // 20 KiB of raw bytes serializes as >64 KiB of JSON integer tokens.
    // The old raw-byte bound accepted it but replay could never read it.
    proof.owner_receipt_bytes = vec![255; 20 * 1024];
    proof.output_digest = sha256(&proof.owner_receipt_bytes);
    proof.owner_signature_bytes = signing_key(0)
        .sign(&cell_split_execution_signing_payload_v1(&proof).expect("payload"))
        .to_bytes()
        .to_vec();
    proof.receipt_digest = receipt_digest(&proof).expect("digest");
    assert!(matches!(
        super::validate_receipt(&request, &proof),
        Err(CellSplitExecutionErrorV1::Invalid(_))
    ));
}
