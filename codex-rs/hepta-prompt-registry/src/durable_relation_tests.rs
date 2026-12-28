//! Authenticated relation persistence and exact legacy selected-extent recovery.
//! These fixture admissions do not grant product authority.

#![cfg(all(test, unix))]

use super::*;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use crate::PromptFactorRelation;
use crate::PromptFactorRelationKind;
use crate::final_use_register_relation_binding;

#[test]
fn durable_factor_relations_survive_reopen() {
    let temp = tempfile::tempdir().must("tempdir");
    let root = temp.path().join("registry");
    let mut durable =
        DurablePromptRegistry::open_state_dir(&root, /*maximum_records*/ 64).must("open registry");
    let left = id("factor:relation-left");
    let right = id("factor:relation-right");
    for factor_id in [&left, &right] {
        durable
            .register_factor(PromptFactor {
                factor_id: factor_id.clone(),
                proposer_id: id("proposer:relation"),
                semantic_version: id("v1"),
                semantic_purpose: "Relation fixture".to_owned(),
                authority_class: "registered_prompt_factor".to_owned(),
                eligible_objective_dimensions: vec![id("dimension:truth")],
                content_digest: digest(factor_id.as_str()),
                source: FactorSource::GovernedInternal,
                lifecycle: Lifecycle::Draft,
            })
            .must("register factor");
        durable
            .registry
            .admit_factor(
                factor_id,
                &id("reviewer:relation"),
                digest("admission evidence"),
            )
            .must("admit fixture factor");
    }
    let relation = PromptFactorRelation {
        relation_id: id("relation:left-right"),
        left_factor_id: left,
        right_factor_id: right,
        kind: PromptFactorRelationKind::Conflicts,
        evidence_digest: digest("verified fixture relation"),
    };
    let signing_key = SigningKey::from_bytes(&[43; 32]);
    let authority = FinalUseAuthority::open_state_dir(
        &temp.path().join("authority"),
        "security-owner".to_owned(),
        signing_key.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 7,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )
    .must("relation authority");
    let actor = id("reviewer:relation");
    let scope = digest("scope:relation");
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .must("clock")
        .as_millis() as u64;
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "security-owner".to_owned(),
        authority_epoch: 7,
        grant_id: "relation-final-use-1".to_owned(),
        nonce: [17; 32],
        binding: final_use_register_relation_binding(&relation, &actor, scope)
            .must("relation binding"),
        not_before_unix_ms: now.saturating_sub(/*rhs*/ 1_000),
        expires_at_unix_ms: now + 30_000,
    };
    let signed = SignedFinalUseGrant {
        signature: signing_key
            .sign(&grant.signing_bytes().must("signing bytes"))
            .to_bytes()
            .to_vec(),
        grant,
    };
    let mut changed = relation.clone();
    changed.kind = PromptFactorRelationKind::Substitutes;
    assert!(matches!(
        durable.register_factor_relation_final_use(&authority, &signed, &actor, scope, changed),
        Err(DurableRegistryError::Admission(_))
    ));
    durable
        .register_factor_relation_final_use(&authority, &signed, &actor, scope, relation.clone())
        .must("commit relation");
    assert!(matches!(
        durable.register_factor_relation_final_use(
            &authority,
            &signed,
            &actor,
            scope,
            relation.clone()
        ),
        Err(DurableRegistryError::Admission(AdmissionError::AlreadyUsed))
    ));
    let expected = durable.registry().must("after write").snapshot_digest();
    drop(durable);

    let mut reopened = DurablePromptRegistry::open_state_dir(&root, /*maximum_records*/ 64)
        .must("reopen relation");
    let current = reopened.registry().must("reopened registry");
    assert_eq!(current.snapshot_digest(), expected);
    assert_eq!(
        current.factor_graph_source_v1().relations(),
        std::slice::from_ref(&relation)
    );

    reopened
        .revoke_factor(
            &relation.right_factor_id,
            &actor,
            digest("revocation reason"),
            /*cutoff_unix_ms*/ 1,
        )
        .must("revoke relation endpoint");
    let revoked_digest = reopened
        .registry()
        .must("revoked registry")
        .snapshot_digest();
    drop(reopened);
    let reopened = DurablePromptRegistry::open_state_dir(&root, /*maximum_records*/ 64)
        .must("reopen revoked relation");
    let current = reopened.registry().must("reopened registry");
    assert_eq!(current.snapshot_digest(), revoked_digest);
    assert_eq!(
        current.relations.get(&relation.relation_id),
        Some(&relation)
    );
    assert!(current.factor_graph_source_v1().relations().is_empty());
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
        let mut owner =
            DurablePromptRegistry::open_state_dir(&path, /*maximum_records*/ 64).must("owner");
        owner
            .commit(|core| add_payload(core, /*index*/ 0))
            .must("left payload");
        owner
            .commit(|core| add_payload(core, /*index*/ 1))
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
        let mut owner = DurablePromptRegistry::open_state_dir(&path, /*maximum_records*/ 64)
            .must("open legacy manifest");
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
            .register_factor(factor(/*index*/ 2))
            .must("publish metadata after reopening");
        let after = owner.registry().must("registry").snapshot_digest();
        drop(owner);
        let reopened = DurablePromptRegistry::open_state_dir(&path, /*maximum_records*/ 64)
            .must("open updated manifest");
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
            DurablePromptRegistry::open_state_dir(&path, /*maximum_records*/ 64),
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
fn malformed_relation_envelopes_preserve_manifest_and_unselected_tail() {
    for fault in [
        "null-relations",
        "null-slot",
        "legacy-without-relations",
        "over-capacity",
        "duplicate-relation",
        "invalid-kind",
    ] {
        let temp = tempfile::tempdir().must("temp");
        let path = temp.path().join("owner");
        let mut owner =
            DurablePromptRegistry::open_state_dir(&path, /*maximum_records*/ 8).must("owner");
        owner
            .commit(|core| add_payload(core, /*index*/ 0))
            .must("left payload");
        owner
            .commit(|core| add_payload(core, /*index*/ 1))
            .must("right payload");
        owner
            .commit(|core| {
                core.register_factor_relation(PromptFactorRelation {
                    relation_id: id("relation:envelope"),
                    left_factor_id: id("factor:0"),
                    right_factor_id: id("factor:1"),
                    kind: PromptFactorRelationKind::Complements,
                    evidence_digest: digest("bound relation evidence"),
                })
            })
            .must("relation");
        drop(owner);

        let manifest = path.join("registry.json");
        let extent = path.join(payloads::FILE_NAME);
        let mut value: serde_json::Value =
            serde_json::from_slice(&std::fs::read(&manifest).must("manifest")).must("JSON");
        match fault {
            "null-relations" => value["state"]["relations"] = serde_json::Value::Null,
            "null-slot" => value["payload_slot"] = serde_json::Value::Null,
            "legacy-without-relations" => {
                value["schema"] = 4.into();
                value["state"]["schema"] = 4.into();
                let _ = value["state"]
                    .as_object_mut()
                    .must("state")
                    .remove("relations");
            }
            "over-capacity" => {
                let relation = value["state"]["relations"][0].clone();
                value["state"]["relations"] = serde_json::Value::Array(vec![relation; 5]);
            }
            "duplicate-relation" => {
                let relation = value["state"]["relations"][0].clone();
                value["state"]["relations"]
                    .as_array_mut()
                    .must("relations")
                    .push(relation);
            }
            "invalid-kind" => value["state"]["relations"][0]["kind"] = 255.into(),
            _ => unreachable!(),
        }
        let invalid = serde_json::to_vec(&value).must("encode");
        std::fs::write(&manifest, &invalid).must("invalid manifest");
        let mut payload = std::fs::OpenOptions::new()
            .append(/*append*/ true)
            .open(&extent)
            .must("append extent");
        payload
            .write_all(b"unselected tail must remain")
            .must("tail");
        payload.sync_all().must("sync tail");
        drop(payload);
        let physical = std::fs::read(&extent).must("extent before rejected open");

        assert!(
            DurablePromptRegistry::open_state_dir(&path, /*maximum_records*/ 8).is_err(),
            "{fault}"
        );
        assert_eq!(std::fs::read(&manifest).must("unchanged manifest"), invalid);
        assert_eq!(std::fs::read(&extent).must("unchanged extent"), physical);
    }
}
