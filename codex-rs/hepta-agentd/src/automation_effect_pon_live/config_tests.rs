use super::*;
use std::fs;
use std::os::unix::fs::PermissionsExt;

#[test]
fn startup_pins_require_the_exact_files_context_and_explicit_bounds() -> anyhow::Result<()> {
    let directory = tempfile::tempdir()?;
    let config = super::super::test_support::configuration(&directory.path().canonicalize()?)?;
    let profile = LiveNativeProfile::open(config.clone())?;
    let mut bad = config.clone();
    bad.packet_max_bytes += 1;
    assert!(LiveNativeProfile::open(bad).is_err());
    let mut bad = config.clone();
    bad.control_frame_max_bytes += 1;
    assert!(LiveNativeProfile::open(bad).is_err());
    let mut bad = config.clone();
    bad.genesis = Sha256Digest::for_bytes(b"unverified-genesis-declaration");
    assert!(LiveNativeProfile::open(bad).is_err());
    let mut bad = config.clone();
    bad.executable_sha256 = Sha256Digest::for_bytes(b"different-ELF");
    assert!(LiveNativeProfile::open(bad).is_err());
    let mut bad = config.clone();
    bad.client_public = "00".repeat(32);
    assert!(LiveNativeProfile::open(bad).is_err());
    let mut unknown = serde_json::to_value(&config)?;
    unknown["namespace"] = serde_json::json!("no-cold-fallback");
    assert!(serde_json::from_value::<PonLiveProfileV1>(unknown).is_err());

    fs::set_permissions(
        &config.client_secret_file,
        fs::Permissions::from_mode(0o644),
    )?;
    assert!(profile.check_identity().is_err());
    assert!(LiveNativeProfile::open(config.clone()).is_err());
    fs::set_permissions(
        &config.client_secret_file,
        fs::Permissions::from_mode(0o600),
    )?;
    // Restoring permissions cannot restore the old metadata pin after mutation.
    assert!(profile.check_identity().is_err());
    Ok(())
}
