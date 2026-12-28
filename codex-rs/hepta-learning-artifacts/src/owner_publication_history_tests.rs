use std::fs;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;

use super::super::tests::digest;
use super::super::tests::id;
use super::super::tests::lease;
use super::super::tests::manifest;
use super::super::tests::signed_head;
use super::super::tests::signer;
use super::super::tests::trust;
use super::super::tests::withdrawal_scope;
use super::*;
use crate::ArtifactEvent;
use crate::ArtifactRegistry;
use crate::DatasetWithdrawalRegistry;
use crate::MAX_DURABLE_ARTIFACT_RECORDS;
use crate::admit_manifest_at_withdrawal_head_v3;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;

fn open(root: &std::path::Path) -> LearningArtifactOwnerHost {
    let key = signer();
    let scope = withdrawal_scope().digest();
    LearningArtifactOwnerHost::open(root, trust(&key, scope), lease(&key, scope), 20)
        .fixture("original artifact writer")
}

fn binding(operation: &str) -> ArtifactPublicationHistoryBindingV1 {
    ArtifactPublicationHistoryBindingV1 {
        agent_id: AgentId::parse("00000000-0000-4000-8000-000000000032").fixture("agent"),
        policy_id: Sha256Digest::for_bytes(b"policy"),
        operation_id: id(operation),
    }
}

#[test]
fn interrupted_history_recovers_without_promoting_partial_or_replacing_final() {
    let root = artifact_test_dir();
    let original = binding("operation");
    let bytes = b"complete original historical material";
    let owner = open(root.path());
    owner
        .require_publication_capacity(&ArtifactRegistry::new(), Some(&original.operation_id))
        .fixture("one charged operation");
    INTERRUPT_STAGE.with(|flag| flag.set(true));
    assert!(matches!(
        owner.retain_publication_history(&original, bytes),
        Err(Error::Indeterminate)
    ));
    let reservations = owner
        .history_reservations()
        .fixture("charged interrupted directory");
    assert_eq!(reservations.len(), 1);
    let directory = &reservations.values().next().fixture("reservation").2;
    assert_eq!(
        fs::read(directory.join(PENDING_FILE)).fixture("real partial"),
        &bytes[..bytes.len() / 2]
    );
    assert!(!directory.join(HISTORY_FILE).exists());
    drop(owner);

    let owner = open(root.path());
    assert!(
        owner
            .publication_history(&original.operation_id)
            .fixture("lookup")
            .is_none()
    );
    assert!(
        owner
            .recovery_required_operations()
            .fixture("no transaction invented")
            .is_empty()
    );
    owner
        .retain_publication_history(&original, bytes)
        .fixture("same owner retry");
    assert!(!directory.join(PENDING_FILE).exists());
    let saved = owner
        .publication_history(&original.operation_id)
        .fixture("read")
        .fixture("material");
    assert_eq!(saved.binding(), &original);
    assert_eq!(saved.bytes(), bytes);
    assert!(matches!(
        owner.retain_publication_history(&original, b"different"),
        Err(Error::IdentityConflict)
    ));
    let mut different = original.clone();
    different.policy_id = Sha256Digest::for_bytes(b"other policy");
    assert!(matches!(
        owner.retain_publication_history(&different, bytes),
        Err(Error::IdentityConflict)
    ));
    assert_eq!(
        fs::read(directory.join(HISTORY_FILE)).fixture("immutable final"),
        bytes
    );
}

#[cfg(unix)]
#[test]
fn complete_staging_alias_is_reclaimed_only_after_exact_final_readback() {
    let root = artifact_test_dir();
    let owner = open(root.path());
    let binding = binding("alias");
    let bytes = b"original complete bytes";
    owner
        .retain_publication_history(&binding, bytes)
        .fixture("original material");
    let reservations = owner.history_reservations().fixture("reservation");
    let directory = &reservations.values().next().fixture("one").2;
    fs::hard_link(directory.join(HISTORY_FILE), directory.join(PENDING_FILE))
        .fixture("link/unlink crash window");
    assert!(matches!(
        owner.retain_publication_history(&binding, b"different"),
        Err(Error::IdentityConflict)
    ));
    assert!(
        directory.join(PENDING_FILE).is_file(),
        "a conflicting retry mutates neither name"
    );
    owner
        .retain_publication_history(&binding, bytes)
        .fixture("exact retry");
    assert!(!directory.join(PENDING_FILE).exists());
    assert_eq!(
        fs::read(directory.join(HISTORY_FILE)).fixture("same complete final"),
        bytes
    );
}

#[test]
fn history_checkpoint_and_registry_share_one_operation_ceiling() {
    let root = artifact_test_dir();
    let owner = open(root.path());
    let key = signer();
    let scope = withdrawal_scope();
    let scope_digest = scope.digest();
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope);
    let admission = admit_manifest_at_withdrawal_head_v3(
        &withdrawals,
        withdrawals.head_digest(),
        manifest(),
        20,
    )
    .fixture("original admission");
    let mut registry = ArtifactRegistry::new();
    let mut transaction = owner
        .begin_publication(
            id("operation"),
            admission,
            &withdrawals,
            &registry,
            Digest32::ZERO,
            20,
        )
        .fixture("original Prepared");
    owner
        .stage_compatibility_registration(&transaction, &mut registry, 20)
        .fixture("Register");
    owner
        .ensure_payload_durable(&mut transaction, &registry, b"payload", 20)
        .fixture("payload");
    owner
        .ensure_registry_durable(
            &mut transaction,
            &registry,
            &withdrawals,
            digest("binding"),
            20,
        )
        .fixture("registry");
    let head = signed_head(&key, scope_digest, registry.snapshot().head_digest);
    owner
        .ensure_witness_durable(&mut transaction, &head, &withdrawals, 20)
        .fixture("witness");
    owner
        .acknowledge(&mut transaction, &withdrawals, 20)
        .fixture("real ACK");
    owner
        .retain_publication_history(&binding("operation"), b"original material")
        .fixture("same operation");

    let original = binding("operation");
    let history_root = root.path().join(HISTORY_DIRECTORY);
    for index in 1..MAX_DURABLE_ARTIFACT_RECORDS {
        let operation = id(&format!("pending-{index}"));
        fs::create_dir(history_root.join(format!(
            "{}--{}--{}",
            operation_digest(&operation),
            original.agent_id.as_str(),
            original.policy_id.as_str(),
        )))
        .fixture("crash-left empty reservation");
    }
    assert!(
        owner
            .recovery_required_operations()
            .fixture("ACK and history are not unresolved transactions")
            .is_empty()
    );
    owner
        .require_publication_capacity(&registry, None)
        .fixture("exactly 4096 union entries");
    owner
        .require_publication_capacity(&registry, Some(&id("operation")))
        .fixture("same operation is free");
    assert!(matches!(
        owner.require_publication_capacity(&registry, Some(&id("one-more"))),
        Err(Error::Capacity)
    ));
    let before_unrelated = registry.clone();
    let mut unrelated = registry.records()[0].event.clone();
    let ArtifactEvent::Register { event_id, manifest } = &mut unrelated else {
        panic!("original Register");
    };
    *event_id = id("unrelated-register");
    manifest.artifact_id = id("unrelated-artifact");
    registry
        .append(unrelated)
        .fixture("ordinary unrelated registry event");
    assert!(matches!(
        owner.require_publication_capacity(&registry, None),
        Err(Error::Capacity)
    ));
    let marker = |operation: &str| {
        root.path().join("transactions").join(format!(
            "{}.pft-contract-v1",
            operation_digest(&id(operation))
        ))
    };
    // An interrupted original marker is a reservation, not a valid contract.
    fs::write(marker("pending-1"), []).fixture("partial marker for an existing reservation");
    owner
        .require_publication_capacity(&before_unrelated, None)
        .fixture("same op marker is one slot");
    fs::write(marker("marker-only"), []).fixture("marker before checkpoint or history");
    assert!(
        owner
            .recovery_required_operations()
            .fixture("no invented checkpoint")
            .is_empty()
    );
    assert!(matches!(
        owner.require_publication_capacity(&before_unrelated, None),
        Err(Error::Capacity)
    ));
}
