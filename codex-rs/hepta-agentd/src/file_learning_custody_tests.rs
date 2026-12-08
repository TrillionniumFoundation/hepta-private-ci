//! Actual root enrollment plus original descriptor journals. Arbitrary fixture
//! payload signing uses this module's private method, never a product API.
use super::*;
use crate::research_learning_namespace::NewResearchLearningNamespaceV1;
use crate::research_learning_namespace::ResearchLearningNamespaceV1;
use crate::research_learning_namespace::ResearchLearningPathsV1;
use codex_hepta_contracts::HostAuthorityClockPolicyV1;
use std::os::unix::fs::DirBuilderExt;
use std::time::Duration;

#[test]
fn original_signatures_refuse_wrong_roles_partial_intent_and_replaced_journals() -> Result<()> {
    let temporary = tempfile::tempdir()?;
    let base = std::fs::canonicalize(temporary.path())?;
    let paths = ResearchLearningPathsV1 {
        data_directory: base.join("data"),
        custody_directory: base.join("custody"),
    };
    let namespace = ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 {
        paths: paths.clone(),
        namespace: "research:actual-signature-custody".into(),
        purpose_digest: Digest32::of_bytes(b"original-signature custody verification"),
        objective_digest: Digest32::of_bytes(b"authored fixture only"),
        authority_lifetime_ms: 300_000,
        clock_policy: HostAuthorityClockPolicyV1 {
            maximum_anchor_age: Duration::from_secs(300),
            maximum_wall_clock_skew: Duration::from_secs(5),
        },
    })?;
    let key_file = paths.custody_directory.join("observer.seed");
    let public = codex_hepta_supervisor::load_signing_key_from_path(&key_file)?
        .verifying_key()
        .to_bytes();
    let journal = paths.custody_directory.join("observer-journal");
    let config = || -> Result<_> {
        Ok(FileLearningSignerConfigV1 {
            key_file: key_file.clone(),
            expected_public_key: public,
            principal_id: StableId::new("research:actual-signature-custody:observer")?,
            signature_journal: journal.clone(),
            evidence_lifetime_ms: 60_000,
        })
    };
    assert!(
        FileLearningCustodyV1::open(
            config()?,
            Role::Evaluator,
            namespace.learning()?,
            namespace.clock()
        )
        .is_err()
    );
    let custody = FileLearningCustodyV1::open(
        config()?,
        Role::Observer,
        namespace.learning()?,
        namespace.clock(),
    )?;
    let payload = b"explicit authored authentication fixture; not an observed execution";
    let original = custody.sign(payload, |_| Ok(()))?;
    assert_eq!(custody.sign(payload, |_| Ok(()))?, original);
    let operation = original
        .evidence_id
        .as_str()
        .strip_prefix("custody-original:")
        .ok_or("actual operation identity")?;
    let directory = journal.join(operation);
    let signed = std::fs::read(directory.join("SIGNED.json"))?;
    let intent = std::fs::read(directory.join("INTENT.json"))?;
    std::fs::rename(
        directory.join("INTENT.json"),
        directory.join("ORIGINAL-INTENT.retained"),
    )?;
    assert!(custody.sign(payload, |_| Ok(())).is_err());
    assert_eq!(std::fs::read(directory.join("SIGNED.json"))?, signed);
    assert!(!directory.join("INTENT.json").exists());
    std::fs::rename(
        directory.join("ORIGINAL-INTENT.retained"),
        directory.join("INTENT.json"),
    )?;
    assert_eq!(std::fs::read(directory.join("INTENT.json"))?, intent);
    assert_eq!(custody.sign(payload, |_| Ok(()))?, original);
    drop(custody);
    let cold = FileLearningCustodyV1::open(
        config()?,
        Role::Observer,
        namespace.learning()?,
        namespace.clock(),
    )?;
    assert_eq!(cold.sign(payload, |_| Ok(()))?, original);
    let retained = paths.custody_directory.join("original-observer-journal");
    std::fs::rename(&journal, &retained)?;
    std::fs::DirBuilder::new().mode(0o700).create(&journal)?;
    assert!(cold.sign(b"another authored fixture", |_| Ok(())).is_err());
    assert_eq!(std::fs::read_dir(&journal)?.count(), 0);
    std::fs::remove_dir(&journal)?;
    std::fs::rename(&retained, &journal)?;
    assert!(cold.sign(payload, |_| Ok(())).is_err());
    assert_eq!(std::fs::read(directory.join("SIGNED.json"))?, signed);
    Ok(())
}

#[test]
fn retained_signer_and_ledger_arc_share_the_original_namespace_permanent_root_gate() -> Result<()> {
    let temporary = tempfile::tempdir()?;
    let base = std::fs::canonicalize(temporary.path())?;
    let paths = ResearchLearningPathsV1 {
        data_directory: base.join("data"),
        custody_directory: base.join("custody"),
    };
    let policy = || HostAuthorityClockPolicyV1 {
        maximum_anchor_age: Duration::from_secs(300),
        maximum_wall_clock_skew: Duration::from_secs(5),
    };
    let namespace = ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 {
        paths: paths.clone(),
        namespace: "research:retained-custody-gate".into(),
        purpose_digest: Digest32::of_bytes(b"retained real owner gate"),
        objective_digest: Digest32::of_bytes(b"authored signature only"),
        authority_lifetime_ms: 300_000,
        clock_policy: policy(),
    })?;
    let pin = namespace.pin().clone();
    let learning = namespace.learning()?;
    let key_file = paths.custody_directory.join("observer.seed");
    let public = codex_hepta_supervisor::load_signing_key_from_path(&key_file)?
        .verifying_key()
        .to_bytes();
    let journal = paths.custody_directory.join("observer-journal");
    let custody = FileLearningCustodyV1::open(
        FileLearningSignerConfigV1 {
            key_file,
            expected_public_key: public,
            principal_id: StableId::new("research:retained-custody-gate:observer")?,
            signature_journal: journal.clone(),
            evidence_lifetime_ms: 60_000,
        },
        Role::Observer,
        learning.clone(),
        namespace.clock(),
    )?;
    let payload = b"retained actual signer fixture; no observed execution";
    let signed = custody.sign(payload, |_| Ok(()))?;
    let original_record = journal
        .join(
            signed
                .evidence_id
                .as_str()
                .strip_prefix("custody-original:")
                .ok_or("original operation")?,
        )
        .join("SIGNED.json");
    let original_bytes = std::fs::read(&original_record)?;
    let original_ledger = std::fs::read(paths.data_directory.join("ledger/events.v1"))?;
    drop(namespace); // Only pre-existing concrete signer and sink handles remain.
    let retained = base.join("retained-data");
    std::fs::rename(&paths.data_directory, &retained)?;
    std::fs::DirBuilder::new()
        .mode(0o700)
        .create(&paths.data_directory)?;
    let error = custody
        .sign(b"new forbidden signature", |_| Ok(()))
        .err()
        .ok_or("retained signer ignored original root change")?;
    assert!(matches!(
        error.downcast_ref::<crate::AgentdIntuitionPolicyError>(),
        Some(crate::AgentdIntuitionPolicyError::ResearchNamespaceFenced)
    ));
    let entered = std::cell::Cell::new(false);
    assert!(matches!(
        learning.try_with_writer(|_| entered.set(true)),
        Err(crate::AgentdIntuitionPolicyError::ResearchNamespaceFenced)
    ));
    assert!(!entered.get());
    assert_eq!(std::fs::read_dir(&paths.data_directory)?.count(), 0);
    std::fs::rename(
        &paths.data_directory,
        base.join("retained-empty-replacement"),
    )?;
    std::fs::rename(&retained, &paths.data_directory)?;
    assert!(matches!(
        learning.with_writer(|_| entered.set(true)),
        Err(crate::AgentdIntuitionPolicyError::ResearchNamespaceFenced)
    ));
    assert!(custody.sign(payload, |_| Ok(())).is_err());
    assert_eq!(std::fs::read(&original_record)?, original_bytes);
    assert_eq!(
        std::fs::read(paths.data_directory.join("ledger/events.v1"))?,
        original_ledger
    );
    drop(custody);
    drop(learning);
    let reopened = ResearchLearningNamespaceV1::open(paths, pin.clone(), policy())?;
    assert_eq!(reopened.pin(), &pin);
    Ok(())
}

#[test]
fn scoped_signature_uses_only_the_actual_held_writer_and_preserves_legacy_original_bytes()
-> Result<()> {
    let temporary = tempfile::tempdir()?;
    let base = std::fs::canonicalize(temporary.path())?;
    let create = |label: &str| {
        ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 {
            paths: ResearchLearningPathsV1 {
                data_directory: base.join(format!("{label}-data")),
                custody_directory: base.join(format!("{label}-custody")),
            },
            namespace: format!("research:scoped-signature-{label}"),
            purpose_digest: Digest32::of_bytes(b"actual held writer identity"),
            objective_digest: Digest32::of_bytes(b"authored signature mechanism only"),
            authority_lifetime_ms: 300_000,
            clock_policy: HostAuthorityClockPolicyV1 {
                maximum_anchor_age: Duration::from_secs(300),
                maximum_wall_clock_skew: Duration::from_secs(5),
            },
        })
    };
    let first = create("first")?;
    let other = create("other")?;
    let learning = first.learning()?;
    let different = other.learning()?;
    let key_file = base.join("first-custody/observer.seed");
    let key = codex_hepta_supervisor::load_signing_key_from_path(&key_file)?;
    let custody = FileLearningCustodyV1::open(
        FileLearningSignerConfigV1 {
            key_file,
            expected_public_key: key.verifying_key().to_bytes(),
            principal_id: StableId::new("research:scoped-signature-first:observer")?,
            signature_journal: base.join("first-custody/observer-journal"),
            evidence_lifetime_ms: 60_000,
        },
        Role::Observer,
        learning.clone(),
        first.clock(),
    )?;
    let entered = std::cell::Cell::new(false);
    let payload = b"authored exact-writer fixture; no execution claim";
    let captured = custody.sign_captured_in_writer_scope(payload, |scope| {
        assert!(scope.writer_for(&learning).is_ok());
        assert!(scope.writer_for(&different).is_err());
        first.check_current_in_learning_scope(scope)?;
        assert!(other.check_current_in_learning_scope(scope).is_err());
        entered.set(true);
        Ok(())
    })?;
    captured.current?;
    assert!(entered.get());
    assert_eq!(custody.sign(payload, |_| Ok(()))?, captured.original);
    assert!(first.learning().is_ok());
    assert!(other.learning().is_ok());
    Ok(())
}
