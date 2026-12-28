use super::*;
use crate::RegistryAppendDisposition;
use crate::admit_manifest_at_withdrawal_head_v3;
use crate::registry::with_native_refusal;
use crate::test_support::artifact_test_dir;

fn durable_files(root: &Path) -> BTreeMap<PathBuf, Vec<u8>> {
    fn visit(root: &Path, path: &Path, files: &mut BTreeMap<PathBuf, Vec<u8>>) {
        for entry in fs::read_dir(path).expect("owner directory") {
            let entry = entry.expect("owner entry");
            let path = entry.path();
            let metadata = fs::symlink_metadata(&path).expect("owner metadata");
            if metadata.is_dir() {
                visit(root, &path, files);
            } else {
                assert!(metadata.is_file());
                files.insert(
                    path.strip_prefix(root).expect("beneath owner").to_owned(),
                    fs::read(path).expect("owner file"),
                );
            }
        }
    }
    let mut files = BTreeMap::new();
    visit(root, root, &mut files);
    files
}

#[test]
fn actual_owner_native_refusal_preserves_prepared_checkpoint_and_retry_publishes() {
    let directory = artifact_test_dir();
    let signer = tests::signer();
    let scope = tests::withdrawal_scope();
    let scope_digest = scope.digest();
    let owner = LearningArtifactOwnerHost::open(
        directory.path(),
        tests::trust(&signer, scope_digest),
        tests::lease(&signer, scope_digest),
        /*now*/ 20,
    )
    .expect("signed single writer");
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope);
    let admission = admit_manifest_at_withdrawal_head_v3(
        &withdrawals,
        withdrawals.head_digest(),
        tests::manifest(),
        /*now*/ 20,
    )
    .expect("ordinary V3 admission");
    let mut registry = ArtifactRegistry::new();
    let operation = tests::id("native-boundary-operation");
    let mut transaction = owner
        .begin_publication(
            operation.clone(),
            admission,
            &withdrawals,
            &registry,
            Digest32::ZERO,
            /*now*/ 20,
        )
        .expect("existing owner persists Prepared");
    let files = durable_files(directory.path());
    let before_transaction = transaction.snapshot();
    let before_registry = registry.snapshot();
    let recovery = owner
        .recover_publication(&operation)
        .expect("recover Prepared");
    assert_eq!(transaction.phase(), ArtifactPublicationPhaseV1::Prepared);

    with_native_refusal(|| {
        assert!(matches!(
            owner.stage_compatibility_registration(&transaction, &mut registry, /*now*/ 20),
            Err(ArtifactOwnerHostError::Registry(
                ArtifactRegistryError::InternalInvariant
            ))
        ));
    });
    assert_eq!(registry.snapshot(), before_registry);
    assert_eq!(registry.manifest(&tests::id("candidate")), None);
    assert_eq!(transaction.snapshot(), before_transaction);
    assert_eq!(
        owner
            .recover_publication(&operation)
            .expect("unchanged checkpoint"),
        recovery
    );
    assert_eq!(durable_files(directory.path()), files);

    let receipt = owner
        .stage_compatibility_registration(&transaction, &mut registry, /*now*/ 20)
        .expect("same operation retries through actual native kernel");
    assert_eq!(receipt.disposition, RegistryAppendDisposition::Appended);
    assert!(registry.is_eligible(&tests::id("candidate")));
    assert_eq!(durable_files(directory.path()), files);

    // The production payload writer calls the same native lineage decision
    // before creating a final path. A refusal also preserves Prepared here.
    with_native_refusal(|| {
        assert!(matches!(
            owner.ensure_payload_durable(&mut transaction, &registry, b"payload", /*now*/ 20),
            Err(ArtifactOwnerHostError::Storage(
                crate::ArtifactStorageError::Unavailable
            ))
        ));
    });
    assert_eq!(transaction.snapshot(), before_transaction);
    assert_eq!(durable_files(directory.path()), files);
    owner
        .ensure_payload_durable(&mut transaction, &registry, b"payload", /*now*/ 20)
        .expect("owner alone writes admitted payload");
    let signed = tests::signed_head(&signer, scope_digest, registry.snapshot().head_digest);
    owner
        .ensure_registry_durable(
            &mut transaction,
            &registry,
            &withdrawals,
            signed.binding,
            /*now*/ 20,
        )
        .expect("owner alone persists admitted registry");
    assert_eq!(
        transaction.phase(),
        ArtifactPublicationPhaseV1::RegistryDurable
    );
    owner
        .ensure_witness_durable(&mut transaction, &signed, &withdrawals, /*now*/ 20)
        .expect("owner persists the authenticated current head");
    owner
        .acknowledge(&mut transaction, &withdrawals, /*now*/ 20)
        .expect("retry reaches the original owner acknowledgement");
    assert_eq!(
        transaction.phase(),
        ArtifactPublicationPhaseV1::Acknowledged
    );
    assert_eq!(
        owner
            .recover_publication(&operation)
            .expect("reopen completed checkpoint")
            .expect("checkpoint retained")
            .checkpoint
            .phase,
        ArtifactPublicationPhaseV1::Acknowledged,
    );
    assert_ne!(durable_files(directory.path()), files);
}
