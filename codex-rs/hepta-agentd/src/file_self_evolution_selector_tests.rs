//! Real OS keys/root activation/cold custody; no future intervals, selection
//! evaluation or model are fabricated to obtain a positive qualification.
use super::*;
use crate::{NewResearchLearningNamespaceV1,ResearchLearningNamespaceV1,ResearchLearningPathsV1};
use codex_hepta_contracts::HostAuthorityClockPolicyV1;
use pretty_assertions::assert_eq;
use std::os::unix::fs::DirBuilderExt;
use std::time::Duration;

#[test]
fn selector_is_explicit_new_root_role_and_retained_custody_obeys_the_shared_root_fence() -> Result<()> {
    let temporary=tempfile::tempdir()?;let base=std::fs::canonicalize(temporary.path())?;
    let policy=HostAuthorityClockPolicyV1 {maximum_anchor_age:Duration::from_secs(300),maximum_wall_clock_skew:Duration::from_secs(5)};
    let config=|suffix:&str| NewResearchLearningNamespaceV1 {paths:ResearchLearningPathsV1 {
        data_directory:base.join(format!("{suffix}-data")),custody_directory:base.join(format!("{suffix}-custody"))},
        namespace:format!("research:selector-{suffix}-mechanism"),purpose_digest:Digest32::of_bytes(b"explicit Selector custody mechanism"),
        objective_digest:Digest32::of_bytes(b"no evaluation or task executed"),authority_lifetime_ms:300_000,clock_policy:policy};
    let ordinary=ResearchLearningNamespaceV1::create(config("ordinary"))?;
    assert!(ordinary.selector(/*lifetime_ms*/30_000).is_err());
    assert!(!base.join("ordinary-custody/selector.seed").exists());
    drop(ordinary);
    let namespace=ResearchLearningNamespaceV1::create_with_independent_selector(config("selected"))?;
    let paths=config("selected").paths;let pin=namespace.pin().clone();
    let original=std::fs::read(paths.data_directory.join("IDENTITY.json"))?;
    let selector=namespace.selector(/*lifetime_ms*/30_000)?;
    let principal=selector.custody.principal.clone();
    assert_eq!(selector.custody.role.native(),LearningEvidenceRoleV1::Selector);
    assert_ne!(principal.signing_key_digest,crate::RegisteredSoftwareObserverV1::principal(&namespace.observer(/*lifetime_ms*/30_000)?).signing_key_digest);
    drop(namespace);
    let retained=paths.data_directory.with_extension("retained");
    std::fs::rename(&paths.data_directory,&retained)?;
    std::fs::DirBuilder::new().mode(0o700).create(&paths.data_directory)?;
    assert!(selector.custody.learning.try_with_writer(|writer|selector.custody.current(writer)).is_err());
    std::fs::rename(&paths.data_directory,paths.data_directory.with_extension("replacement"))?;
    std::fs::rename(&retained,&paths.data_directory)?;
    assert!(selector.custody.learning.try_with_writer(|writer|selector.custody.current(writer)).is_err());
    drop(selector);
    let reopened=ResearchLearningNamespaceV1::open(paths.clone(),pin,policy)?;
    let current=reopened.selector(/*lifetime_ms*/30_000)?;
    assert_eq!(current.custody.principal,principal);
    assert_eq!(std::fs::read(paths.data_directory.join("IDENTITY.json"))?,original);
    assert!(ResearchLearningNamespaceV1::create_with_independent_selector(config("selected")).is_err());
    Ok(())
}

fn replace_after_signature(path:&std::path::Path) -> Result<()> {
    std::fs::rename(path,path.with_extension("retained"))?;
    std::fs::DirBuilder::new().mode(0o700).create(path)?;Ok(())
}

#[test]
fn actual_signature_survives_post_signature_custody_failure_without_resigning_partial_operation() -> Result<()> {
    let temporary=tempfile::tempdir()?;let base=std::fs::canonicalize(temporary.path())?;
    let paths=ResearchLearningPathsV1 {data_directory:base.join("data"),custody_directory:base.join("custody")};
    let namespace=ResearchLearningNamespaceV1::create_with_independent_selector(NewResearchLearningNamespaceV1 {
        paths:paths.clone(),namespace:"research:selector-signature-capture".into(),
        purpose_digest:Digest32::of_bytes(b"post-sign custody mechanism"),objective_digest:Digest32::of_bytes(b"authored fixture; no evaluation"),
        authority_lifetime_ms:300_000,clock_policy:HostAuthorityClockPolicyV1 {maximum_anchor_age:Duration::from_secs(300),maximum_wall_clock_skew:Duration::from_secs(5)},
    })?;
    let mut selector=namespace.selector(/*lifetime_ms*/60_000)?;
    let journal=paths.custody_directory.join("selector-journal");
    selector.custody.after_signature=Some(SignatureHook {path:journal.clone(),run:replace_after_signature});
    // Private fixture payload: the public Selector still accepts only opaque
    // V4 prepared evidence and cannot sign this arbitrary byte string.
    let payload=b"actual key-sign return capture mechanism only";
    let captured=selector.custody.sign_captured(payload,|_|Ok(()))?;
    assert!(captured.current.is_err());
    let now=namespace.clock().now_unix_ms()?;
    namespace.learning()?.try_with_writer(|writer|writer.verifier().verify(LearningEvidenceRoleV1::Selector,
        &captured.original,payload,now))??;
    let operation=captured.original.evidence_id.as_str().strip_prefix("custody-original:").ok_or("operation id absent")?;
    let original=journal.with_extension("retained").join(operation);
    assert_eq!(std::fs::read(original.join("PAYLOAD.bin"))?,payload);
    assert!(original.join("INTENT.json").is_file());assert!(!original.join("SIGNED.json").exists());
    assert!(selector.custody.sign_captured(payload,|_|Ok(())).is_err());
    std::fs::rename(&journal,journal.with_extension("replacement"))?;
    std::fs::rename(journal.with_extension("retained"),&journal)?;
    drop(selector);
    let reopened=namespace.selector(/*lifetime_ms*/60_000)?;
    assert!(reopened.custody.sign_captured(payload,|_|Ok(())).is_err());
    assert!(!journal.join(operation).join("SIGNED.json").exists());
    Ok(())
}
