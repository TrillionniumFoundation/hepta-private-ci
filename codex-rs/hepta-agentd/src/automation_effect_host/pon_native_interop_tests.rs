//! Explicit opt-in functional interoperability with a separately built native
//! Chain executable. Development identities and stores carry no monetary value.

use std::collections::BTreeSet;
use std::io::Read;
use std::os::unix::fs::PermissionsExt;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use ed25519_dalek::SigningKey;
use serde_json::json;
use sha2::Digest;
use sha2::Sha256;

use super::tests::Fixture;
use super::tests::effect_intent;
use super::tests::hex;
use super::tests::prepare_effect;
use super::tests::signed_final_use;
use super::*;

pub(crate) async fn native(
    binary: &Path,
    common: &[String],
    operation: &str,
    extra: &[String],
    input: Option<&[u8]>,
) -> anyhow::Result<Vec<u8>> {
    use tokio::io::AsyncWriteExt;
    let mut command = tokio::process::Command::new(binary);
    command
        .arg(operation)
        .args(common)
        .args(extra)
        .stdin(std::process::Stdio::piped())
        .stdout(std::process::Stdio::piped())
        .stderr(std::process::Stdio::piped())
        .kill_on_drop(false)
        .process_group(0);
    for (key, _) in std::env::vars_os() {
        let name = key.to_string_lossy();
        if name.starts_with("LD_") || name.starts_with("DYLD_") || name == "GLIBC_TUNABLES" {
            command.env_remove(key);
        }
    }
    let mut child = command.spawn()?;
    let mut group = pon_process_group::OwnedProcessGroup::from_child(&child)
        .ok_or_else(|| anyhow::anyhow!("missing native process owner"))?;
    let mut stdin = child
        .stdin
        .take()
        .ok_or_else(|| anyhow::anyhow!("missing stdin"))?;
    let stdout = child
        .stdout
        .take()
        .ok_or_else(|| anyhow::anyhow!("missing stdout"))?;
    let stderr = child
        .stderr
        .take()
        .ok_or_else(|| anyhow::anyhow!("missing stderr"))?;
    let transfer = async {
        let (_, stdout, stderr, ()) = tokio::try_join!(
            async move {
                if let Some(input) = input {
                    stdin.write_all(input).await?;
                }
                drop(stdin);
                Ok(())
            },
            pon::bounded_output(stdout),
            pon::bounded_output(stderr),
            group.wait_for_exit(),
        )?;
        Ok::<_, std::io::Error>((stdout, stderr))
    };
    let transferred = tokio::time::timeout(Duration::from_secs(45), transfer).await;
    let closed = group.terminate_before_reap();
    let status = tokio::time::timeout(Duration::from_secs(1), child.wait()).await??;
    let (stdout, stderr) = transferred??;
    anyhow::ensure!(
        closed && status.success(),
        "native {operation} failed: {}",
        String::from_utf8_lossy(&stderr)
    );
    anyhow::ensure!(stderr.is_empty(), "unexpected native error output");
    Ok(stdout)
}

pub(crate) fn native_binary() -> anyhow::Result<(PathBuf, String)> {
    let binary = PathBuf::from(std::env::var("HEPTA_PON_NATIVE_TEST_BINARY")?).canonicalize()?;
    let mut executable = fs::File::open(&binary)?;
    anyhow::ensure!(
        executable.metadata()?.len() <= 256 * 1_048_576,
        "native executable exceeds adapter bound"
    );
    let mut digest = Sha256::new();
    let mut buffer = [0_u8; 65_536];
    loop {
        let count = executable.read(&mut buffer)?;
        if count == 0 {
            break;
        }
        digest.update(&buffer[..count]);
    }
    let binary_digest = format!("{:x}", digest.finalize());
    Ok((binary, binary_digest))
}

pub(crate) fn native_effect_configuration(
    root: &Path,
    binary: &Path,
    binary_digest: &str,
    chain_store: &Path,
    scope: &Sha256Digest,
) -> anyhow::Result<(PathBuf, SigningKey)> {
    let signing_key = SigningKey::from_bytes(&[29; 32]);
    let revocations = root.join("real-native-revocations.json");
    fs::write(
        &revocations,
        serde_json::to_vec(&FinalUseRevocations {
            authority_epoch: 9,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        })?,
    )?;
    fs::set_permissions(&revocations, fs::Permissions::from_mode(0o600))?;
    let config = root.join("real-native-host.json");
    fs::write(
        &config,
        serde_json::to_vec(&json!({
            "schema_version":2,"provider_kind":"trillionnium-pon-local-v3",
            "provider_scope":"provider/real-native-interop-v1","destination_id":"provider:fixture",
            "final_use_scope_sha256":scope.as_str(),"final_use_signer_id":"automation-security-owner",
            "final_use_verifying_key_hex":hex(&signing_key.verifying_key().to_bytes()),
            "final_use_revocations_file":revocations,
            "native":{"profile":"closed-development-store-v1","binary":binary,"binary_sha256":binary_digest,
                "store":chain_store,"state_backend":"legacy-v2","genesis_time":1,
                "evaluation_policy":"legacy-first-two-v3","task_profile":"legacy-task-v1",
                "model_profile":"linear-expert-dev-v1","workers":1,"timeout_ms":30_000}
        }))?,
    )?;
    fs::set_permissions(&config, fs::Permissions::from_mode(0o600))?;
    Ok((config, signing_key))
}

pub(crate) fn require_native_stored_exact(bytes: &[u8]) -> anyhow::Result<()> {
    let observation = pon_observation::parse(bytes)
        .ok_or_else(|| anyhow::anyhow!("strict native v3/task1 observation rejected"))?;
    anyhow::ensure!(
        observation.stored_exact,
        "native packet was not stored exactly"
    );
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
#[ignore = "requires HEPTA_PON_NATIVE_TEST_BINARY from an independently built, identified Chain source"]
async fn native_cli_v3_roundtrip_uses_original_packet_and_terminal_replay() -> anyhow::Result<()> {
    let (binary, binary_digest) = native_binary()?;
    let mut fixture = Fixture::new().await?;
    let root = fixture.identity.layout.automation_root();
    let chain_store = root.join("real-native-development-store");
    let common = vec![
        "--development".to_string(),
        "--store".to_string(),
        chain_store.to_string_lossy().into_owned(),
        "--state-backend".to_string(),
        "legacy-v2".to_string(),
        "--genesis-time".to_string(),
        "1".to_string(),
        "--evaluation-policy".to_string(),
        "legacy-first-two-v3".to_string(),
        "--task-profile".to_string(),
        "legacy-task-v1".to_string(),
        "--model-profile".to_string(),
        "linear-expert-dev-v1".to_string(),
        "--workers".to_string(),
        "1".to_string(),
    ];
    native(&binary, &common, "status", &[], None).await?;
    let packet_file = root.join("real-native-packet.bin");
    let created = native(
        &binary,
        &common,
        "make",
        &[
            "--output".to_string(),
            packet_file.to_string_lossy().into_owned(),
            "--timestamp".to_string(),
            SystemTime::now()
                .duration_since(UNIX_EPOCH)?
                .as_secs()
                .to_string(),
        ],
        None,
    )
    .await?;
    let created: serde_json::Value = serde_json::from_slice(&created)?;
    let expected_block = created["result"]["block"]
        .as_str()
        .ok_or_else(|| anyhow::anyhow!("missing created block"))?
        .to_owned();
    let packet = fs::read(&packet_file)?;
    anyhow::ensure!(
        !packet.is_empty()
            && packet.len() <= codex_hepta_automation::MAX_AUTHORIZED_EFFECT_PUBLIC_PACKET_BYTES,
        "invalid native packet size"
    );
    let scope = Sha256Digest::for_bytes(b"real-native-development-interoperability");
    let (config, signing_key) =
        native_effect_configuration(root, &binary, &binary_digest, &chain_store, &scope)?;
    let now = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
    let mut intent = effect_intent(&scope);
    intent.payload_digest = Sha256Digest::for_bytes(&packet);
    prepare_effect(&fixture, now, &intent).await?;
    let grant = signed_final_use(&intent, now, &signing_key)?;
    let control = super::pon_control_tests::NativeControlFixture::start(&fixture, &config).await?;
    let request_started = Instant::now();
    let dispatched = control
        .client
        .automation_execute_effect(
            intent.clone(),
            &packet,
            grant.clone(),
            "real-native-record".to_string(),
        )
        .await;
    eprintln!(
        "real-native-control phase=execute elapsed_ms={} result={dispatched:?}",
        request_started.elapsed().as_millis()
    );
    let receipt = dispatched?;
    assert_eq!(
        receipt.observation,
        crate::AutomationEffectObservation::Succeeded
    );
    let observation = native(
        &binary,
        &common,
        "packet-status",
        &["--packet-stdin".to_string()],
        Some(&packet),
    )
    .await?;
    let observation = pon_observation::parse(&observation)
        .ok_or_else(|| anyhow::anyhow!("current v3 parser rejected real output"))?;
    assert!(observation.stored_exact);
    assert_eq!(observation.block, expected_block);
    control.close().await?;
    fixture.store.close().await;
    fixture.store = AutomationStore::open(&fixture.identity.layout).await?;
    let control = super::pon_control_tests::NativeControlFixture::start(&fixture, &config).await?;
    let replay_started = Instant::now();
    let replayed = control
        .client
        .automation_execute_effect(
            intent.clone(),
            &packet,
            grant,
            "real-native-record".to_string(),
        )
        .await;
    eprintln!(
        "real-native-control phase=cold-terminal-replay elapsed_ms={} result={replayed:?}",
        replay_started.elapsed().as_millis()
    );
    assert_eq!(replayed?, receipt);
    eprintln!(
        "real-native-interop binary_sha256={binary_digest} packet_bytes={} packet_sha256={} block={expected_block} public_control_socket=true production_activation=false",
        packet.len(),
        intent.payload_digest.as_str()
    );
    control.close().await?;
    fixture.store.close().await;
    Ok(())
}
