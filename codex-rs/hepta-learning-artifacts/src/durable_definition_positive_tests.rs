//! Ordinary publication and reopen control on a filesystem with Unix directory sync.
//!
//! This fixture owns one private temporary directory and drops its sole writer
//! before reopening. It does not supply or test a product authorization lease.

use std::fs;
use std::os::unix::fs::PermissionsExt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::CellDefinitionV2;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellUpdateModeV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::IdentityError;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use crate::DefinitionPublicationDispositionV1;
use crate::DurableCellDefinitionOwnerV1;

fn id(value: &str) -> Result<StableId, IdentityError> {
    StableId::new(value)
}

fn definition(generation: u64) -> Result<CellDefinitionV2, IdentityError> {
    let digest = Digest32::of_bytes(&[generation as u8]);
    Ok(CellDefinitionV2 {
        cell_id: id("cell.definition.positive")?,
        generation: Generation::new(generation)?,
        scope_digest: digest,
        lineage_digest: Digest32::of_bytes(b"lineage"),
        role: CellRoleV1::Representation,
        capability_profile: CellCapabilityProfileV1 {
            role: CellRoleV1::Representation,
            observation_schema_digest: digest,
            output_schema_digest: digest,
            state_schema_digest: digest,
            input_port_digest: digest,
            output_port_digest: digest,
            termination_port_digest: digest,
            owner_module: id("hepta.neuron")?,
            persistence_class: CellPersistenceClassV1::Checkpointed,
            update_mode: CellUpdateModeV1::InferenceOnly,
            fallback_role: None,
            objective_digest: digest,
            resource_budget_digest: digest,
            evaluation_profile_digest: digest,
            authority: AuthorityPosture::DENY_ALL,
        },
        parameter_bundle_digest: digest,
        state_schema_digest: digest,
        port_abi_digest: digest,
        owner_module: id("hepta.neuron")?,
        objective_digest: digest,
        fallback_role: None,
        evidence_owner: id("hepta.observer")?,
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[test]
fn normal_publication_replay_and_reopen_preserve_snapshot() -> Result<(), IdentityError> {
    let directory = tempfile::Builder::new()
        .permissions(fs::Permissions::from_mode(/*mode*/ 0o700))
        .tempdir()
        .expect("private temporary directory");
    assert_eq!(
        fs::metadata(directory.path())
            .expect("directory metadata")
            .permissions()
            .mode()
            & 0o777,
        0o700
    );
    let path = directory.path().join("definitions.bin");
    let mut owner = DurableCellDefinitionOwnerV1::open(&path).expect("open registry");
    assert_eq!(owner.head_digest(), Digest32::ZERO);

    let first_definition = definition(/*generation*/ 1)?;
    let first = owner
        .publish_if_head(first_definition.clone(), Digest32::ZERO)
        .expect("append first definition");
    assert_eq!(
        first.disposition,
        DefinitionPublicationDispositionV1::Appended
    );
    assert_eq!(first.sequence.get(), 1);
    assert_eq!(first.predecessor_head_digest, Digest32::ZERO);
    assert_eq!(first.authority, AuthorityPosture::DENY_ALL);
    let first_bytes = fs::read(&path).expect("read first committed snapshot");

    let replay = owner
        .publish(first_definition)
        .expect("replay same definition");
    assert_eq!(
        replay.disposition,
        DefinitionPublicationDispositionV1::IdempotentReplay
    );
    assert_eq!(replay.sequence, first.sequence);
    assert_eq!(replay.head_digest, first.head_digest);
    assert_eq!(replay.receipt_digest, first.receipt_digest);
    assert_eq!(
        fs::read(&path).expect("read replayed snapshot"),
        first_bytes
    );

    let second_definition = definition(/*generation*/ 2)?;
    let second = owner
        .publish_if_head(second_definition.clone(), first.head_digest)
        .expect("append successor");
    assert_eq!(
        second.disposition,
        DefinitionPublicationDispositionV1::Appended
    );
    assert_eq!(second.sequence.get(), 2);
    assert_eq!(second.predecessor_head_digest, first.head_digest);
    assert_eq!(second.authority, AuthorityPosture::DENY_ALL);
    let confirmed = owner.snapshot();
    assert_eq!(confirmed.records.len(), 2);
    let second_bytes = fs::read(&path).expect("read second committed snapshot");
    drop(owner);

    let mut reopened = DurableCellDefinitionOwnerV1::open(&path).expect("reopen registry");
    assert_eq!(reopened.snapshot(), confirmed);
    assert_eq!(
        reopened.latest(&id("cell.definition.positive")?),
        Some(&second_definition)
    );
    assert!(!reopened.recovery_required());
    let replay_after_reopen = reopened
        .publish(second_definition)
        .expect("replay after reopen");
    assert_eq!(
        replay_after_reopen.disposition,
        DefinitionPublicationDispositionV1::IdempotentReplay
    );
    assert_eq!(replay_after_reopen.head_digest, second.head_digest);
    assert_eq!(replay_after_reopen.receipt_digest, second.receipt_digest);
    assert_eq!(reopened.snapshot(), confirmed);
    assert_eq!(
        fs::read(&path).expect("read unchanged reopened snapshot"),
        second_bytes
    );
    drop(reopened);
    directory.close().expect("remove owned temporary directory");
    Ok(())
}
