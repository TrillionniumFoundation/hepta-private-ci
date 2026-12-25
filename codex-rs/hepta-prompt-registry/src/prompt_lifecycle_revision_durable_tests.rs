use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::path::Path;
use std::path::PathBuf;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_types::Digest32;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::refused;
use super::with_invoker;
use crate::AdmissionError;
use crate::DurablePromptRegistry;
use crate::DurableRegistryError;
use crate::Error;
use crate::TestMust;
use crate::revision_profile_tests::digest;
use crate::revision_profile_tests::factor;
use crate::revision_profile_tests::id;

fn files(root: &Path) -> BTreeMap<PathBuf, Vec<u8>> {
    fn visit(root: &Path, directory: &Path, result: &mut BTreeMap<PathBuf, Vec<u8>>) {
        for entry in std::fs::read_dir(directory).must("read registry directory") {
            let path = entry.must("directory entry").path();
            if path.is_dir() {
                visit(root, &path, result);
            } else {
                result.insert(
                    path.strip_prefix(root)
                        .must("registry relative path")
                        .to_path_buf(),
                    std::fs::read(&path).must("read registry file"),
                );
            }
        }
    }
    let mut result = BTreeMap::new();
    visit(root, root, &mut result);
    result
}

fn sign(key: &SigningKey, grant: FinalUseGrant) -> SignedFinalUseGrant {
    SignedFinalUseGrant {
        signature: key
            .sign(&grant.signing_bytes().must("signing bytes"))
            .to_bytes()
            .to_vec(),
        grant,
    }
}

#[test]
fn final_use_keeps_permission_precedence_and_failed_native_commit_has_no_registry_writes() {
    let directory = tempfile::tempdir().must("state directory");
    let registry_root = directory.path().join("registry");
    let authority_root = directory.path().join("authority");
    let key = SigningKey::from_bytes(&[61; 32]);
    let authority = FinalUseAuthority::open_state_dir(
        &authority_root,
        "security-owner:pure-revision".to_owned(),
        key.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 9,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )
    .must("authority");
    let mut durable = DurablePromptRegistry::open_state_dir(&registry_root, 64).must("registry");
    let original = factor();
    durable.register_factor(original.clone()).must("register");
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .must("clock")
        .as_millis() as u64;
    let actor = id("actor:pure-revision");
    let scope = digest("scope");
    let reason = digest("reason");

    // A draft cannot retire. A bad signature still fails before pure lifecycle
    // validation. Missing factors and binding shape retain their earlier order.
    let draft_binding =
        crate::final_use_retire_binding(&original, &actor, scope, reason).must("binding");
    let mut bad = sign(
        &key,
        FinalUseGrant {
            schema_version: 1,
            signer_id: "security-owner:pure-revision".to_owned(),
            authority_epoch: 9,
            grant_id: "grant:invalid-draft".to_owned(),
            nonce: [62; 32],
            binding: draft_binding,
            not_before_unix_ms: now.saturating_sub(1_000),
            expires_at_unix_ms: now + 30_000,
        },
    );
    bad.signature[0] ^= 1;
    let before = durable.registry().must("registry").clone();
    let disk = files(&registry_root);
    let (result, calls) = with_invoker(refused, || {
        durable.retire_factor_final_use(
            &authority,
            &bad,
            &original.factor_id,
            &actor,
            scope,
            reason,
        )
    });
    assert!(matches!(
        result,
        Err(DurableRegistryError::Admission(
            AdmissionError::InvalidGrant
        ))
    ));
    assert_eq!(calls, 0);
    let (result, calls) = with_invoker(refused, || {
        durable.revoke_factor_final_use(
            &authority,
            &bad,
            &id("factor:missing"),
            &actor,
            Digest32::ZERO,
            Digest32::ZERO,
            0,
        )
    });
    assert!(matches!(
        result,
        Err(DurableRegistryError::Core(Error::FactorNotFound(_)))
    ));
    assert_eq!(calls, 0);
    let (result, calls) = with_invoker(refused, || {
        durable.revoke_factor_final_use(
            &authority,
            &bad,
            &original.factor_id,
            &actor,
            Digest32::ZERO,
            Digest32::ZERO,
            0,
        )
    });
    assert!(matches!(
        result,
        Err(DurableRegistryError::Admission(
            AdmissionError::InvalidGrant
        ))
    ));
    assert_eq!(calls, 0);
    let (result, calls) = with_invoker(refused, || {
        durable.retire_factor_final_use(
            &authority,
            &bad,
            &original.factor_id,
            &actor,
            scope,
            Digest32::ZERO,
        )
    });
    assert!(matches!(
        result,
        Err(DurableRegistryError::Admission(
            AdmissionError::ScopeMismatch
        ))
    ));
    assert_eq!(calls, 0);
    assert_eq!(durable.registry().must("registry"), &before);
    assert_eq!(files(&registry_root), disk);

    let reviewer = id("reviewer:pure-revision");
    let evidence = digest("evidence");
    let admission = sign(
        &key,
        FinalUseGrant {
            schema_version: 1,
            signer_id: "security-owner:pure-revision".to_owned(),
            authority_epoch: 9,
            grant_id: "grant:admit".to_owned(),
            nonce: [63; 32],
            binding: crate::final_use_admission_binding(&original, &reviewer, scope, evidence)
                .must("admission binding"),
            not_before_unix_ms: now.saturating_sub(1_000),
            expires_at_unix_ms: now + 30_000,
        },
    );
    durable
        .admit_factor_final_use(&authority, &admission, &original.factor_id, scope, evidence)
        .must("admit");
    let admitted = durable
        .registry()
        .must("registry")
        .factor(&original.factor_id)
        .cloned()
        .must("factor");
    let before = durable.registry().must("registry").clone();
    let disk = files(&registry_root);
    for (revoke, nonce) in [(false, 64_u8), (true, 65_u8)] {
        let binding = if revoke {
            crate::final_use_revoke_binding(&admitted, &actor, scope, reason, 1)
                .must("revoke binding")
        } else {
            crate::final_use_retire_binding(&admitted, &actor, scope, reason).must("retire binding")
        };
        let signed = sign(
            &key,
            FinalUseGrant {
                schema_version: 1,
                signer_id: "security-owner:pure-revision".to_owned(),
                authority_epoch: 9,
                grant_id: format!("grant:pure:{nonce}"),
                nonce: [nonce; 32],
                binding,
                not_before_unix_ms: now.saturating_sub(1_000),
                expires_at_unix_ms: now + 30_000,
            },
        );
        let (result, calls) = with_invoker(refused, || {
            if revoke {
                durable.revoke_factor_final_use(
                    &authority,
                    &signed,
                    &original.factor_id,
                    &actor,
                    scope,
                    reason,
                    1,
                )
            } else {
                durable.retire_factor_final_use(
                    &authority,
                    &signed,
                    &original.factor_id,
                    &actor,
                    scope,
                    reason,
                )
            }
        });
        assert!(matches!(
            result,
            Err(DurableRegistryError::Core(Error::NativeBoundary))
        ));
        assert_eq!(calls, 1);
        assert_eq!(durable.registry().must("registry"), &before);
        assert_eq!(files(&registry_root), disk);
        assert!(!durable.requires_reopen());
    }
    // The authority owns its own claim records; the snapshot above is restricted
    // to the registry owner's files, whose commit callback failed before persist.
    drop(durable);
    let reopened = DurablePromptRegistry::open_state_dir(&registry_root, 64).must("reopen");
    assert_eq!(reopened.registry().must("registry"), &before);
    assert_eq!(files(&registry_root), disk);
}
