//! Empty-output transport fixture only. It cannot provide native acceptance or
//! a verified endpoint; actual live qualification uses the pinned ordinary CLI.

use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;

use codex_hepta_agent_protocol::MAX_PON_NATIVE_LIVE_CONTROL_FRAME_BYTES;
use codex_hepta_agent_protocol::MAX_PON_NATIVE_LIVE_PACKET_BYTES;
use codex_hepta_contracts::Sha256Digest;

use super::config::PonLiveProfileV1;
use crate::automation_effect_pon::DEVELOPMENT_GENESIS;
use crate::automation_effect_pon::DEVELOPMENT_NETWORK;
use crate::automation_effect_pon::DEVELOPMENT_PARAMETERS;
use crate::automation_effect_pon::hex;

pub(super) fn configuration(root: &Path) -> anyhow::Result<PonLiveProfileV1> {
    let executable = root.join("empty-live-output-transport-fixture");
    fs::copy(Path::new("/bin/true").canonicalize()?, &executable)?;
    fs::set_permissions(&executable, fs::Permissions::from_mode(0o700))?;
    let client_secret_file = root.join("public-test-fixture.secret");
    fs::write(&client_secret_file, hex(&[17; 32]))?;
    fs::set_permissions(&client_secret_file, fs::Permissions::from_mode(0o600))?;
    let public = hex(&ed25519_dalek::SigningKey::from_bytes(&[17; 32])
        .verifying_key()
        .to_bytes());
    Ok(PonLiveProfileV1 {
        profile: "native-live-owner".to_string(),
        executable_sha256: Sha256Digest::for_bytes(&fs::read(&executable)?),
        executable,
        peer: "127.0.0.1:9".parse()?,
        server_public: public.clone(),
        resource_profile_sha256: Sha256Digest::for_bytes(b"transport-fixture-only"),
        client_secret_file,
        client_public: public,
        network: Sha256Digest::parse(DEVELOPMENT_NETWORK).map_err(anyhow::Error::msg)?,
        parameters: Sha256Digest::parse(DEVELOPMENT_PARAMETERS).map_err(anyhow::Error::msg)?,
        genesis: Sha256Digest::parse(DEVELOPMENT_GENESIS).map_err(anyhow::Error::msg)?,
        genesis_time_ms: 1,
        admission_bits: 8,
        admission_ttl_ms: 2_000,
        packet_max_bytes: MAX_PON_NATIVE_LIVE_PACKET_BYTES,
        control_frame_max_bytes: MAX_PON_NATIVE_LIVE_CONTROL_FRAME_BYTES,
        timeout_ms: 2_000,
    })
}
