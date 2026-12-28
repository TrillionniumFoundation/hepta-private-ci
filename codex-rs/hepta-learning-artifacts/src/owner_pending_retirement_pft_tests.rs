use super::*;
use pretty_assertions::assert_eq;

#[test]
fn retired_pft_operation_cannot_reuse_its_actual_sidecar_guard_or_contract() {
    let (fixture, proof) = full_fixture();
    let config = &fixture.config;
    let mut host = LearningArtifactOwnerHost::open(
        &fixture.root,
        config.trust.clone(),
        config.writer_lease.clone(),
        /*now*/ 10,
    )
    .fixture("actual fenced PFT owner");
    let empty = ArtifactRegistry::new();
    let preview = ArtifactPublicationTransactionV1::begin(
        fixture.request.operation_id.clone(),
        fixture.request.admission.clone(),
        &config.withdrawal_registry,
        &empty,
        Digest32::ZERO,
        /*now*/ 10,
    )
    .fixture("PFT preview");
    let mut staged = empty.clone();
    host.stage_compatibility_registration(&preview, &mut staged, /*now*/ 10)
        .fixture("stage");
    let payloads = full_payloads();
    host.record_pft_contract(
        &preview,
        &fixture.request.payload,
        &proof,
        &payloads,
        /*now*/ 10,
    )
    .fixture("real complete shard contract");
    let mut transaction = host
        .begin_publication(
            fixture.request.operation_id.clone(),
            fixture.request.admission.clone(),
            &config.withdrawal_registry,
            &empty,
            Digest32::ZERO,
            /*now*/ 10,
        )
        .fixture("real Prepared");
    let guard = host
        .persist_pft_sidecars(
            &transaction,
            &fixture.request.payload,
            &proof,
            &payloads,
            /*now*/ 10,
        )
        .fixture("actual retained sidecar durability guard");
    host.ensure_pft_payload_durable(
        &mut transaction,
        &staged,
        &fixture.request.payload,
        &guard,
        /*now*/ 10,
    )
    .fixture("real sharded PayloadDurable");
    let mut withdrawals = config.withdrawal_registry.clone();
    withdrawals
        .append(DatasetWithdrawalNoticeV1 {
            notice_id: id("pft-retirement-notice"),
            dataset_digest: digest("unrelated-dataset"),
            source_tombstone_digest: digest("tombstone"),
            authority_id: id("test-authority"),
            credential_chain_digest: digest("credential"),
            signing_key_digest: digest("withdrawal-key"),
            authority_epoch: 1,
            issued_at: 10,
        })
        .fixture("actual frontier extension");
    host.retire_unpublished_after_withdrawal(
        &fixture.request.operation_id,
        &withdrawals,
        config.storage_binding,
        /*now*/ 10,
    )
    .fixture("durable PFT retirement");
    let snapshot = transaction.snapshot();
    let contract = std::fs::read(contract_path(&fixture)).fixture("contract before rejection");
    let sidecar = std::fs::read(sidecar_path(&fixture)).fixture("sidecar before rejection");
    assert!(matches!(
        host.record_pft_contract(
            &transaction,
            &fixture.request.payload,
            &proof,
            &payloads,
            /*now*/ 10
        ),
        Err(ArtifactOwnerHostError::PublicationRetired)
    ));
    assert!(matches!(
        host.persist_pft_sidecars(
            &transaction,
            &fixture.request.payload,
            &proof,
            &payloads,
            /*now*/ 10
        ),
        Err(ArtifactOwnerHostError::PublicationRetired)
    ));
    assert!(matches!(
        host.ensure_pft_payload_durable(
            &mut transaction,
            &staged,
            &fixture.request.payload,
            &guard,
            /*now*/ 10
        ),
        Err(ArtifactOwnerHostError::PublicationRetired)
    ));
    assert!(matches!(
        host.ensure_pft_registry_durable(
            &mut transaction,
            &staged,
            &config.withdrawal_registry,
            config.storage_binding,
            &guard,
            /*now*/ 10
        ),
        Err(ArtifactOwnerHostError::PublicationRetired)
    ));
    assert!(matches!(
        host.ensure_pft_witness_durable(
            &mut transaction,
            &fixture.request.signed_current_head,
            &config.withdrawal_registry,
            &guard,
            /*now*/ 10
        ),
        Err(ArtifactOwnerHostError::PublicationRetired)
    ));
    assert!(matches!(
        host.acknowledge_pft(
            &mut transaction,
            &guard,
            &config.withdrawal_registry,
            /*now*/ 10
        ),
        Err(ArtifactOwnerHostError::PublicationRetired)
    ));
    assert_eq!(transaction.snapshot(), snapshot);
    assert_eq!(
        std::fs::read(contract_path(&fixture)).fixture("same contract"),
        contract
    );
    assert_eq!(
        std::fs::read(sidecar_path(&fixture)).fixture("same sidecar"),
        sidecar
    );
    assert!(
        host.discover_current_head(/*now*/ 10)
            .fixture("CURRENT still absent")
            .is_none()
    );
}
