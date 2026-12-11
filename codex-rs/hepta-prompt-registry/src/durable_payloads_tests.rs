//! Physical storage regression tests; fixture admissions are not product authority.
use std::io::Seek;
use std::io::SeekFrom;
use std::os::unix::fs::MetadataExt;

use super::*;
use crate::TestMust;

fn id(value: &str) -> StableId {
    StableId::new(value).must("test identity")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn factor(index: usize) -> PromptFactor {
    PromptFactor {
        factor_id: id(&format!("factor:{index}")),
        proposer_id: id("proposer:test"),
        semantic_version: id("v1"),
        semantic_purpose: "payload storage test".into(),
        authority_class: "registered_prompt_factor".into(),
        eligible_objective_dimensions: vec![id("dimension:quality")],
        content_digest: digest(&format!("factor-content:{index}")),
        source: FactorSource::GovernedInternal,
        lifecycle: Lifecycle::Draft,
    }
}

fn add_payload(core: &mut PromptRegistry, index: usize) -> Result<RegistryReceipt, Error> {
    let factor = factor(index);
    let factor_id = factor.factor_id.clone();
    core.register_factor(factor)?;
    core.admit_factor(&factor_id, &id("reviewer:test"), digest("review-evidence"))?;
    let payload = vec![65 + (index % 26) as u8; 16 * 1024];
    core.register_realization_payload_v2(
        PromptRealizationBindingV2 {
            realization_id: id(&format!("realization:{index}")),
            factor_id,
            model_id: id("model:test"),
            model_version: "v1".into(),
            model_digest: digest("model"),
            tokenizer_digest: digest("tokenizer"),
            template_digest: digest("template"),
            tool_schema_digest: digest("tools"),
            context_profile_digest: digest("context"),
            locale_id: id("en-US"),
            role: PromptRoleV2::DeveloperInstruction,
            payload_digest: Digest32::of_bytes(&payload),
            token_cost: 4096,
            expires_unix_ms: None,
        },
        payload,
        None,
    )
}

#[test]
fn metadata_changes_never_rewrite_old_payloads_and_reopen_never_rewrites_manifest() {
    let temp = tempfile::tempdir().must("temp");
    let path = temp.path().join("owner");
    let mut owner = DurablePromptRegistry::open_state_dir(&path, 512).must("owner");
    owner
        .commit(|core| {
            for index in 0..64 {
                add_payload(core, index)?;
            }
            Ok(core.receipt(crate::MutationDisposition::Inserted))
        })
        .must("seed actual payload bytes");
    let payload_file = path.join(payloads::FILE_NAME);
    let before = std::fs::metadata(&payload_file).must("payload metadata");
    let legacy_bytes = serde_json::to_vec(&stored_v2(owner.registry().must("registry")))
        .must("legacy serialization")
        .len();
    owner
        .register_factor(factor(65))
        .must("small metadata mutation");
    owner
        .retire_factor(&id("factor:0"), &id("operator:test"), digest("retirement"))
        .must("metadata-only retirement preserves historical payloads");
    let after = std::fs::metadata(&payload_file).must("payload metadata");
    assert_eq!(
        (
            before.len(),
            before.ino(),
            before.mtime(),
            before.mtime_nsec()
        ),
        (after.len(), after.ino(), after.mtime(), after.mtime_nsec())
    );
    let manifest = path.join("registry.json");
    let metadata_bytes = std::fs::metadata(&manifest).must("manifest").len();
    assert!(metadata_bytes < legacy_bytes as u64 / 4);
    let expected = owner.registry().must("registry").clone();
    let payload_id = id("realization:0");
    assert!(std::sync::Arc::ptr_eq(
        expected
            .realization_payloads
            .get(&payload_id)
            .must("snapshot payload"),
        owner
            .registry()
            .must("registry")
            .realization_payloads
            .get(&payload_id)
            .must("owner payload"),
    ));
    let manifest_inode = std::fs::metadata(&manifest).must("manifest").ino();
    drop(owner);
    let reopened = DurablePromptRegistry::open_state_dir(&path, 512).must("reopen");
    assert_eq!(reopened.registry().must("registry"), &expected);
    assert_eq!(
        std::fs::metadata(&manifest).must("manifest").ino(),
        manifest_inode
    );
    eprintln!(
        "PREG_V3_GROWTH payloads=64 raw_bytes={} legacy_snapshot_bytes={legacy_bytes} metadata_commit_bytes={metadata_bytes} old_payload_bytes_rewritten=0",
        64 * 16 * 1024
    );
}

#[test]
fn incomplete_unselected_payload_tail_is_discarded_only_after_semantic_validation() {
    let temp = tempfile::tempdir().must("temp");
    let path = temp.path().join("owner");
    let mut owner = DurablePromptRegistry::open_state_dir(&path, 64).must("owner");
    owner
        .commit(|core| add_payload(core, 0))
        .must("initial payload");
    let expected = owner.registry().must("registry").clone();
    let file_path = path.join(payloads::FILE_NAME);
    let committed_length = std::fs::metadata(&file_path).must("metadata").len();
    // Simulate bytes written before any selecting metadata rename.
    let mut file =
        open_private(&owner.store.root, payloads::FILE_NAME, Access::Create).must("payload");
    file.seek(SeekFrom::End(0)).must("tail");
    file.write_all(b"unselected incomplete next payload")
        .must("orphan tail");
    file.sync_all().must("tail sync");
    drop(owner);
    assert!(matches!(
        DurablePromptRegistry::open_state_dir(&path, 65),
        Err(DurableRegistryError::ConfigurationMismatch)
    ));
    assert!(std::fs::metadata(&file_path).must("metadata").len() > committed_length);
    let reopened = DurablePromptRegistry::open_state_dir(&path, 64).must("reopen");
    assert_eq!(reopened.registry().must("registry"), &expected);
    assert_eq!(
        std::fs::metadata(file_path).must("metadata").len(),
        committed_length
    );
}

#[test]
fn post_rename_unknown_commit_keeps_new_payload_and_requires_reopen() {
    let temp = tempfile::tempdir().must("temp");
    let path = temp.path().join("owner");
    let mut owner = DurablePromptRegistry::open_state_dir(&path, 64).must("owner");
    owner.fail_directory_sync_after_rename_once();
    assert!(matches!(
        owner.commit(|core| add_payload(core, 1)),
        Err(DurableRegistryError::IndeterminateDurability)
    ));
    assert!(owner.requires_reopen());
    assert!(matches!(
        owner.registry(),
        Err(DurableRegistryError::ReopenRequired)
    ));
    drop(owner);
    let reopened =
        DurablePromptRegistry::open_state_dir(&path, 64).must("reconcile selected snapshot");
    assert!(
        reopened
            .registry()
            .must("registry")
            .realization_payloads
            .contains_key(&id("realization:1"))
    );
}

#[test]
fn missing_truncated_or_modified_committed_payload_is_never_repaired() {
    for fault in ["missing", "truncated", "modified"] {
        let temp = tempfile::tempdir().must("temp");
        let path = temp.path().join("owner");
        let mut owner = DurablePromptRegistry::open_state_dir(&path, 64).must("owner");
        owner.commit(|core| add_payload(core, 1)).must("payload");
        let file_path = path.join(payloads::FILE_NAME);
        let metadata = std::fs::read(path.join("registry.json")).must("snapshot");
        drop(owner);
        match fault {
            "missing" => std::fs::remove_file(&file_path).must("remove"),
            "truncated" => std::fs::OpenOptions::new()
                .write(true)
                .open(&file_path)
                .must("payload")
                .set_len(32)
                .must("truncate"),
            "modified" => {
                let mut file = std::fs::OpenOptions::new()
                    .write(true)
                    .open(&file_path)
                    .must("payload");
                file.seek(SeekFrom::Start(64)).must("position");
                file.write_all(b"corrupted").must("modify");
            }
            _ => unreachable!(),
        }
        assert!(
            DurablePromptRegistry::open_state_dir(&path, 64).is_err(),
            "{fault}"
        );
        assert_eq!(
            std::fs::read(path.join("registry.json")).must("snapshot"),
            metadata
        );
    }
}

#[test]
fn v2_migration_preserves_payloads_frontiers_and_semantic_identity() {
    let temp = tempfile::tempdir().must("temp");
    let path = temp.path().join("owner");
    let directory = prepare_directory(&path).must("directory");
    let mut core = PromptRegistry::new(64).must("core");
    add_payload(&mut core, 0).must("legacy payload");
    let bytes = serde_json::to_vec(&stored_v2(&core)).must("legacy snapshot");
    let mut file = open_private(&directory, "registry.json", Access::Create).must("legacy file");
    file.write_all(&bytes).must("legacy bytes");
    file.sync_all().must("legacy sync");
    directory.sync_all().must("legacy directory sync");
    let owner = DurablePromptRegistry::open_state_dir(&path, 64).must("migration");
    assert_eq!(owner.registry().must("registry"), &core);
    let manifest: serde_json::Value =
        serde_json::from_slice(&std::fs::read(path.join("registry.json")).must("manifest"))
            .must("json");
    assert_eq!(manifest["schema"], 3);
    assert_eq!(manifest["state"]["payloads"], serde_json::json!([]));
    assert!(path.join(payloads::FILE_NAME).is_file());
}

#[test]
fn failed_manifest_publication_never_selects_new_payload_bytes() {
    let temp = tempfile::tempdir().must("temp");
    let path = temp.path().join("owner");
    let mut owner = DurablePromptRegistry::open_state_dir(&path, 64).must("owner");
    owner.commit(|core| add_payload(core, 0)).must("initial");
    let expected = owner.registry().must("registry").clone();
    let payload_file = path.join(payloads::FILE_NAME);
    let committed_end = std::fs::metadata(&payload_file).must("metadata").len();
    std::fs::create_dir(path.join("registry.next")).must("block manifest staging");
    assert!(owner.commit(|core| add_payload(core, 1)).is_err());
    assert_eq!(owner.registry().must("unchanged registry"), &expected);
    assert!(std::fs::metadata(&payload_file).must("metadata").len() > committed_end);
    drop(owner);
    let reopened = DurablePromptRegistry::open_state_dir(&path, 64).must("reopen predecessor");
    assert_eq!(reopened.registry().must("registry"), &expected);
    assert_eq!(
        std::fs::metadata(payload_file).must("metadata").len(),
        committed_end
    );
}

#[test]
fn metadata_mutation_rejects_a_missing_committed_extent_file() {
    let temp = tempfile::tempdir().must("temp");
    let path = temp.path().join("owner");
    let mut owner = DurablePromptRegistry::open_state_dir(&path, 64).must("owner");
    let before = std::fs::read(path.join("registry.json")).must("snapshot");
    std::fs::remove_file(path.join(payloads::FILE_NAME)).must("remove extent file");
    assert!(owner.register_factor(factor(0)).is_err());
    assert_eq!(
        std::fs::read(path.join("registry.json")).must("snapshot"),
        before
    );
}

#[test]
fn legacy_relation_manifests_reopen_the_selected_extent_and_reject_corruption() {
    for (outer_schema, state_schema, slot) in [
        (4, 2, None),
        (4, 4, None),
        (5, 4, Some("primary")),
        (5, 4, Some("alternate")),
    ] {
        let temp = tempfile::tempdir().must("temp");
        let path = temp.path().join("owner");
        let mut owner = DurablePromptRegistry::open_state_dir(&path, 64).must("owner");
        owner
            .commit(|core| add_payload(core, 0))
            .must("left payload");
        owner
            .commit(|core| add_payload(core, 1))
            .must("right payload");
        let relation = PromptFactorRelation {
            relation_id: id("relation:legacy"),
            left_factor_id: id("factor:0"),
            right_factor_id: id("factor:1"),
            kind: PromptFactorRelationKind::Conflicts,
            evidence_digest: digest("old relation evidence"),
        };
        owner
            .commit(|core| core.register_factor_relation(relation.clone()))
            .must("relation");
        let previous = owner.registry().must("registry").snapshot_digest();
        drop(owner);

        let manifest = path.join("registry.json");
        let primary = path.join(payloads::FILE_NAME);
        let mut value: serde_json::Value =
            serde_json::from_slice(&std::fs::read(&manifest).must("manifest")).must("JSON");
        value["schema"] = outer_schema.into();
        value["state"]["schema"] = state_schema.into();
        if let Some(slot) = slot {
            value["payload_slot"] = slot.into();
        }
        let mut selected = primary.clone();
        if slot == Some("alternate") {
            selected = path.join("registry.payloads.alternate");
            std::fs::rename(&primary, &selected).must("select alternate legacy extent");
        }
        std::fs::write(&manifest, serde_json::to_vec(&value).must("encode"))
            .must("legacy manifest");
        let initial_payload = std::fs::read(&selected).must("selected extent");
        let mut owner =
            DurablePromptRegistry::open_state_dir(&path, 64).must("open legacy manifest");
        assert_eq!(
            owner.registry().must("registry").snapshot_digest(),
            previous
        );
        assert_eq!(
            owner
                .registry()
                .must("registry")
                .relations
                .get(&relation.relation_id),
            Some(&relation)
        );
        owner
            .register_factor(factor(2))
            .must("publish metadata after reopening");
        let after = owner.registry().must("registry").snapshot_digest();
        drop(owner);
        let reopened =
            DurablePromptRegistry::open_state_dir(&path, 64).must("open updated manifest");
        assert_eq!(
            reopened.registry().must("registry").snapshot_digest(),
            after
        );
        assert_eq!(
            std::fs::read(&selected).must("unchanged extent"),
            initial_payload
        );
        if slot == Some("alternate") {
            assert!(
                !primary.exists(),
                "must not initialize an unselected extent"
            );
        }
        drop(reopened);

        let mut value: serde_json::Value =
            serde_json::from_slice(&std::fs::read(&manifest).must("manifest")).must("JSON");
        value["state"]["relations"][0]["evidence_digest"] =
            serde_json::to_value([0_u8; 32]).must("zero evidence");
        let corrupt = serde_json::to_vec(&value).must("encode corrupt relation");
        std::fs::write(&manifest, &corrupt).must("corrupt relation");
        assert!(matches!(
            DurablePromptRegistry::open_state_dir(&path, 64),
            Err(DurableRegistryError::Corrupt)
        ));
        assert_eq!(std::fs::read(&manifest).must("unchanged manifest"), corrupt);
        assert_eq!(
            std::fs::read(&selected).must("unchanged extent"),
            initial_payload
        );
    }
}

#[test]
fn malformed_extent_manifests_cannot_reinterpret_or_trim_committed_bytes() {
    for fault in [
        "overlap",
        "oversize",
        "duplicate",
        "inline-payload",
        "schema",
    ] {
        let temp = tempfile::tempdir().must("temp");
        let path = temp.path().join("owner");
        let mut owner = DurablePromptRegistry::open_state_dir(&path, 64).must("owner");
        owner.commit(|core| add_payload(core, 0)).must("payload");
        drop(owner);
        let manifest = path.join("registry.json");
        let mut value: serde_json::Value =
            serde_json::from_slice(&std::fs::read(&manifest).must("manifest")).must("JSON");
        match fault {
            "overlap" => value["payload_references"][0]["offset"] = 0.into(),
            "oversize" => value["payload_references"][0]["length"] = u64::MAX.into(),
            "duplicate" => {
                let repeated = value["payload_references"][0].clone();
                value["payload_references"]
                    .as_array_mut()
                    .must("references")
                    .push(repeated);
            }
            "inline-payload" => {
                value["state"]["payloads"] = serde_json::json!([
                    {"realization_id": "realization:0", "payload": [1]}
                ])
            }
            "schema" => value["schema"] = 6.into(),
            _ => unreachable!(),
        }
        std::fs::write(&manifest, serde_json::to_vec(&value).must("encode")).must("mutate");
        let payload_path = path.join(payloads::FILE_NAME);
        let before = std::fs::read(&payload_path).must("payload file");
        assert!(
            DurablePromptRegistry::open_state_dir(&path, 64).is_err(),
            "{fault}"
        );
        assert_eq!(
            std::fs::read(&payload_path).must("unchanged payload"),
            before
        );
    }
}
