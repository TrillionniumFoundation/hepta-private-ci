use super::*;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocationUpdate;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseRevocationUpdate;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

fn key(id: &str, seed: u8) -> TrustKeyConfigV2 {
    let key = SigningKey::from_bytes(&[seed; 32])
        .verifying_key()
        .to_bytes();
    TrustKeyConfigV2 {
        key_id: id.into(),
        verifying_key_hex: key.iter().map(|byte| format!("{byte:02x}")).collect(),
        not_before_authority_epoch: 1,
        not_after_authority_epoch: 9,
    }
}
pub(crate) fn fixture() -> FleetProcessAdmissionProfileV2 {
    let path_root = if cfg!(windows) {
        PathBuf::from(r"C:\fixture")
    } else {
        PathBuf::from("/fixture")
    };
    let agent = AgentId::parse("00000000-0000-7000-8000-000000000001").expect("agent");
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "fixture-issuer".into(),
        authority_epoch: 7,
        grant_id: "fixture-effect".into(),
        nonce: [8; 32],
        binding: FinalUseBinding {
            subject_id: agent.to_string(),
            destination_id: "runtime.fleet.agent.spawn".into(),
            request_sha256: [1; 32],
            scope_sha256: [2; 32],
            payload_sha256: [3; 32],
        },
        not_before_unix_ms: 1_000,
        expires_at_unix_ms: 4_000,
    };
    let signature = SigningKey::from_bytes(&[41; 32])
        .sign(&grant.signing_bytes().expect("grant bytes"))
        .to_bytes()
        .to_vec();
    let update = FinalUseRevocationUpdate::new(
        "fixture-distributor".into(),
        FinalUseRevocations {
            authority_epoch: 7,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
        1_000,
        5_000,
    );
    let update_signature = SigningKey::from_bytes(&[42; 32])
        .sign(&update.signing_bytes().expect("update bytes"))
        .to_bytes()
        .to_vec();
    FleetProcessAdmissionProfileV2 {
        schema_version: 2,
        trust: FleetAdmissionTrustConfigV2 {
            node_id: "fixture-node".into(),
            distributor_id: "fixture-distributor".into(),
            distributor_keys: vec![key("feed-key", 42)],
            node_trust: vec![NodeTrustConfigV2 {
                node_id: "fixture-node".into(),
                keys: vec![key("node-key", 43)],
            }],
            convergence_sla_ms: 500,
            authority_directory: path_root.join("protected-authority"),
            clock_owner_id: "fixture-clock".into(),
            final_use_state_directory: path_root.join("final-use"),
            signer_id: "fixture-issuer".into(),
            issuer_keys: vec![key("issuer-key", 41)],
        },
        revocation_snapshot: FleetRevocationSnapshotV1 {
            schema_version: 1,
            convergence_sla_ms: 500,
            current_update: Some(SignedFinalUseRevocationUpdate {
                update,
                signature: update_signature,
            }),
            acknowledgements: Vec::new(),
        },
        assignments: vec![FleetProcessAssignmentV2 {
            kind: FleetEffectKindV1::AgentSpawn,
            agent_id: agent,
            agent_generation: 2,
            allocation_id: "allocation-one".into(),
            lease_generation: 1,
            host_id: "host-one".into(),
            host_generation: 1,
            semantic_digest: "1".repeat(64),
            signed_final_use_grant: SignedFinalUseGrant { grant, signature },
        }],
    }
}

#[test]
fn profile_requires_exact_effect_assignments_and_rejects_old_or_weak_trust() {
    validate_profile(fixture()).expect("shape validation is not effect authorization");
    for change in [
        "duplicate",
        "schema",
        "weak",
        "unknown-node",
        "wrong-signer",
        "clock-owner",
    ] {
        let mut profile = fixture();
        match change {
            "duplicate" => profile.assignments.push(profile.assignments[0].clone()),
            "schema" => profile.schema_version = 1,
            "weak" => profile.trust.issuer_keys[0].verifying_key_hex = "0".repeat(64),
            "unknown-node" => profile.trust.node_id = "not-pinned".into(),
            "wrong-signer" => {
                profile.assignments[0]
                    .signed_final_use_grant
                    .grant
                    .signer_id = "other-issuer".into()
            }
            "clock-owner" => profile.trust.clock_owner_id = profile.trust.signer_id.clone(),
            _ => unreachable!(),
        }
        assert!(validate_profile(profile).is_err(), "{change}");
    }
}

#[test]
fn refreshing_signed_input_cannot_change_the_pinned_trust_digest() {
    let original = fixture();
    let digest = original.trust.digest().expect("startup trust");
    let mut refreshed = original.clone();
    refreshed.assignments[0].signed_final_use_grant.grant.nonce = [9; 32];
    refreshed.revocation_snapshot.acknowledgements.clear();
    assert_eq!(refreshed.trust.digest().expect("same trust"), digest);
    for field in ["node", "sla", "root", "clock", "consumer", "issuer", "key"] {
        let mut changed = original.clone();
        match field {
            "node" => changed.trust.node_id = "other-node".into(),
            "sla" => changed.trust.convergence_sla_ms += 1,
            "root" => changed.trust.authority_directory = PathBuf::from("/other/protected"),
            "clock" => changed.trust.clock_owner_id = "other-clock".into(),
            "consumer" => {
                changed.trust.final_use_state_directory = PathBuf::from("/other/consumer")
            }
            "issuer" => changed.trust.signer_id = "other-issuer".into(),
            "key" => changed.trust.issuer_keys[0] = key("other-key", 44),
            _ => unreachable!(),
        }
        assert_ne!(
            changed.trust.digest().expect("changed trust"),
            digest,
            "{field}"
        );
    }
}
