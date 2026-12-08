//! Actual OS key/signature/create-only-file mechanics. This fixture has no
//! model, live source, FinalUse claim or program execution authority.
use super::*;
use codex_hepta_contracts::FinalUseBinding;
use ed25519_dalek::Signature;
use pretty_assertions::assert_eq;

#[test]
fn original_effect_signature_survives_create_only_archive_failure() -> Result<()> {
    let temporary=tempfile::tempdir()?;
    let parent=std::fs::canonicalize(temporary.path())?;
    let custody=files::create_root(&parent.join("private-custody"))?;
    let key=files::new_key(&custody,"actual-mechanism-issuer")?;
    files::write_new(&custody,"GRANT.json",b"original occupied archive; never overwrite")?;
    let grant=FinalUseGrant {schema_version:1,signer_id:"research:signature-mechanism".into(),authority_epoch:1,
        grant_id:"authored-capture-fixture".into(),nonce:Digest32::of_bytes(b"authored mechanism nonce, not a draw").into_array(),
        binding:FinalUseBinding {subject_id:"authored-subject".into(),destination_id:"no-program-execution".into(),
            request_sha256:Digest32::of_bytes(b"authored request").into_array(),
            scope_sha256:Digest32::of_bytes(b"authored scope").into_array(),payload_sha256:Digest32::of_bytes(b"authored payload").into_array()},
        not_before_unix_ms:1,expires_at_unix_ms:2};
    let captured=OriginalSignedEffect::sign(&key,grant.clone(),&custody)?;
    assert!(captured.archive.is_err());
    assert_eq!(captured.original.grant,grant);
    key.verifying_key().verify_strict(&grant.signing_bytes()?,&Signature::from_slice(&captured.original.signature)?)?;
    assert_eq!(files::read(&custody,"GRANT.json",1024)?,b"original occupied archive; never overwrite");
    Ok(())
}

#[test]
fn original_root_enrollment_signature_survives_archive_failure_without_resigning() -> Result<()> {
    let temporary=tempfile::tempdir()?;let parent=std::fs::canonicalize(temporary.path())?;
    let custody=files::create_root(&parent.join("private-enrollment"))?;
    let key=files::new_key(&custody,"actual-enrollment-mechanism-root")?;
    let occupied=b"original occupied enrollment; never overwrite";
    files::write_new(&custody,"ROOT-ENROLLMENT.json",occupied)?;
    let body=b"authored root enrollment capture fixture; no runtime authority".to_vec();
    let mut original=None;let encoded=capture_root_enrollment(&key,body.clone(),&mut original)?;
    assert!(files::write_new(&custody,"ROOT-ENROLLMENT.json",&encoded).is_err());
    let captured=original.as_ref().ok_or("signed original lost")?;
    assert_eq!(captured.body,body);
    let mut signing=b"hepta.research-learned-program-effect-root-enrollment.v1\0".to_vec();signing.extend_from_slice(&body);
    key.verifying_key().verify_strict(&signing,&Signature::from_bytes(&captured.signature))?;
    assert_eq!(captured.encode()?,encoded);
    assert!(capture_root_enrollment(&key,b"replacement".to_vec(),&mut original).is_err());
    assert_eq!(original.as_ref().ok_or("original missing after refused replacement")?.encode()?,encoded);
    assert_eq!(files::read(&custody,"ROOT-ENROLLMENT.json",1024)?,occupied);
    Ok(())
}
