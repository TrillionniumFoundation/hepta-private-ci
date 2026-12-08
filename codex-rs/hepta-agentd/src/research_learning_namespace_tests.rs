//! Normal initializer/reopen API with actual OS keys, clocks and file owners.
//! These authority fixtures do not execute a task, train a model or qualify one.
use super::*;
use crate::RegisteredSoftwareObserverV1;
use std::time::Duration;

fn policy() -> HostAuthorityClockPolicyV1 {
    HostAuthorityClockPolicyV1 {
        maximum_anchor_age: Duration::from_secs(300),
        maximum_wall_clock_skew: Duration::from_secs(5),
    }
}
#[test]
fn real_research_enrollment_reopens_only_with_original_external_pin_and_witness() -> Result<()> {
    let temporary = tempfile::tempdir()?;
    let base = std::fs::canonicalize(temporary.path())?;
    let paths = ResearchLearningPathsV1 {
        data_directory: base.join("data"),
        custody_directory: base.join("custody"),
    };
    let namespace = ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 {
        paths: paths.clone(),
        namespace: "research:normal-entry-test".into(),
        purpose_digest: Digest32::of_bytes(b"explicit independent authority mechanics"),
        objective_digest: Digest32::of_bytes(b"no task execution"),
        authority_lifetime_ms: 300_000,
        clock_policy: policy(),
    })?;
    let pin = namespace.pin().clone();
    let first = namespace.observer(60_000)?.principal();
    namespace.learning()?;
    assert_eq!(first.principal_id.as_str(), "research:normal-entry-test:observer");
    assert!(ResearchLearningNamespaceV1::open(paths.clone(), pin.clone(), policy()).is_err());
    let original = std::fs::read(paths.data_directory.join("IDENTITY.json"))?;
    drop(namespace);
    let mut wrong = pin.clone();
    wrong.root_public_key[0] ^= 1;
    assert!(ResearchLearningNamespaceV1::open(paths.clone(), wrong, policy()).is_err());
    let reopened = ResearchLearningNamespaceV1::open(paths.clone(), pin.clone(), policy())?;
    assert_eq!(
        (reopened.pin(), reopened.observer(60_000)?.principal()),
        (&pin, first)
    );
    reopened.learning()?;
    drop(reopened);
    std::fs::write(
        paths.data_directory.join("IDENTITY.json"),
        [original.as_slice(), b" "].concat(),
    )?;
    assert!(ResearchLearningNamespaceV1::open(paths.clone(), pin.clone(), policy()).is_err());
    std::fs::write(paths.data_directory.join("IDENTITY.json"), original)?;
    let witness = paths.custody_directory.join("ledger-witness/witness.v1");
    std::fs::rename(&witness, witness.with_extension("retained-original"))?;
    assert!(ResearchLearningNamespaceV1::open(paths, pin, policy()).is_err());
    assert!(!witness.exists());
    Ok(())
}

#[test]
fn actual_namespace_root_replacement_permanently_fences_the_open_owner_without_reissue()
-> Result<()> {
    for replaced in ["data", "custody"] {
        let temporary = tempfile::tempdir()?;
        let base = std::fs::canonicalize(temporary.path())?;
        let paths = ResearchLearningPathsV1 {
            data_directory: base.join("data"),
            custody_directory: base.join("custody"),
        };
        let namespace = ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 {
            paths: paths.clone(),
            namespace: "research:root-fence-test".into(),
            purpose_digest: Digest32::of_bytes(b"actual live root identity mechanics"),
            objective_digest: Digest32::of_bytes(b"no task or training"),
            authority_lifetime_ms: 300_000,
            clock_policy: policy(),
        })?;
        let pin = namespace.pin().clone();
        let original_identity = std::fs::read(paths.data_directory.join("IDENTITY.json"))?;
        let path = base.join(replaced);
        let original = base.join("retained-original");
        std::fs::rename(&path, &original)?;
        files::create_root(&path)?;
        let error = namespace.learning().err().ok_or("replaced root accepted")?;
        assert!(error.to_string().contains("root was replaced"));
        assert_eq!(std::fs::read_dir(&path)?.count(), 0);
        std::fs::rename(&path, base.join("retained-replacement"))?;
        std::fs::rename(&original, &path)?;
        let error = namespace
            .learning()
            .err()
            .ok_or("fenced owner became live again")?;
        assert!(
            error
                .to_string()
                .contains("is fenced after root uncertainty")
        );
        assert_eq!(
            std::fs::read(paths.data_directory.join("IDENTITY.json"))?,
            original_identity
        );
        drop(namespace);
        let reopened = ResearchLearningNamespaceV1::open(paths, pin.clone(), policy())?;
        assert_eq!(reopened.pin(), &pin);
    }
    Ok(())
}
