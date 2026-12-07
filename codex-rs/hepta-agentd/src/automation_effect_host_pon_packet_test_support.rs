//! A contact-counting native fixture; no Chain qualification is claimed here.
use super::super::super::pon_host_tests::LocalHost;
use super::super::super::pon_host_tests::configured_host_with_packet_root;
use super::*;
use codex_hepta_automation::TaskFlowRun;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::process::Command;

// Adapted from d4d89's original packet-file fixture. The optional submit gate
// makes the difference between frame and provider operation deadlines observable.
const CHILD: &str = r#"
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
int main(int argc, char **argv) {
    const char *root = NULL;
    for (int i = 2; i + 1 < argc; ++i)
        if (strcmp(argv[i], "--store") == 0) root = argv[i + 1];
    if (root == NULL) return 2;
    char path[4096], buffer[4096];
    int n = snprintf(path, sizeof path, "%s/last-payload", root);
    if (n <= 0 || (size_t)n >= sizeof path) return 3;
    FILE *file = fopen(path, "wb"); if (file == NULL) return 4;
    size_t count;
    while ((count = fread(buffer, 1, sizeof buffer, stdin)) > 0)
        if (fwrite(buffer, 1, count, file) != count) return 5;
    if (ferror(stdin) || fclose(file) != 0) return 6;
    int submit = strcmp(argv[1], "submit") == 0;
    n = snprintf(path, sizeof path, "%s/%s", root, submit ? "dispatches" : "lookups");
    if (n <= 0 || (size_t)n >= sizeof path) return 3;
    file = fopen(path, "ab"); if (file == NULL) return 4;
    if (fputc('x', file) == EOF || fclose(file) != 0) return 6;
    if (submit) {
        n = snprintf(path, sizeof path, "%s/submit.gated", root);
        if (n <= 0 || (size_t)n >= sizeof path) return 3;
        if (access(path, F_OK) == 0) {
            n = snprintf(path, sizeof path, "%s/submit.release", root);
            if (n <= 0 || (size_t)n >= sizeof path) return 3;
            while (access(path, F_OK) != 0) {
                struct timespec delay = { 0, 1000000 };
                while (nanosleep(&delay, &delay) != 0 && errno == EINTR) {}
            }
        }
        return 7;
    }
    n = snprintf(path, sizeof path, "%s/observation.json", root);
    if (n <= 0 || (size_t)n >= sizeof path) return 3;
    file = fopen(path, "rb"); if (file == NULL) return 7;
    while ((count = fread(buffer, 1, sizeof buffer, file)) > 0)
        if (fwrite(buffer, 1, count, stdout) != count) return 5;
    return ferror(file) || fclose(file) != 0;
}
"#;

pub(in crate::automation_effect_host) struct PacketFixture {
    pub base: Fixture,
    pub local: LocalHost,
    pub root: PathBuf,
    pub packet: crate::AutomationPonPacketV1,
    pub bytes: Vec<u8>,
    pub intent: AuthorizedEffectIntent,
    pub grant: SignedFinalUseGrant,
    pub prepared: TaskFlowRun,
}

/// Configured native fixture and owner state before a TaskFlow lease exists.
/// Start the control harness here before arming a short real lease.
pub(in crate::automation_effect_host) struct PacketFixtureSetup {
    pub base: Fixture,
    pub local: LocalHost,
    root: PathBuf,
    packet: crate::AutomationPonPacketV1,
    bytes: Vec<u8>,
    intent: AuthorizedEffectIntent,
}

impl PacketFixture {
    pub async fn new() -> anyhow::Result<Self> {
        Self::setup()
            .await?
            .prepare(/*remaining_lease_ms*/ 60_000)
            .await
    }

    pub async fn setup() -> anyhow::Result<PacketFixtureSetup> {
        let base = Fixture::new().await?;
        let native = tempfile::tempdir()?;
        let root = native.path().canonicalize()?;
        let source = root.join("packet-provider.c");
        let binary = root.join("packet-provider");
        fs::write(&source, CHILD)?;
        let output = Command::new("cc")
            .args(["-std=c11", "-O0", "-Wall", "-Wextra", "-Werror"])
            .arg(&source)
            .arg("-o")
            .arg(&binary)
            .output()?;
        anyhow::ensure!(
            output.status.success(),
            "compile packet fixture: {}",
            String::from_utf8_lossy(&output.stderr)
        );
        fs::set_permissions(&binary, fs::Permissions::from_mode(0o700))?;
        fs::write(root.join("native.sqlite"), b"packet-fixture-not-chain")?;
        let adapter = super::super::super::pon_provider::PonLocalProviderEffectAdapter {
            binary: binary.clone(),
            binary_sha256: Sha256Digest::for_bytes(&fs::read(&binary)?),
            store: root.clone(),
            state_backend: "authenticated-v1".to_string(),
            genesis_time: 1,
            evaluation_policy: "fixture".to_string(),
            task_profile: "fixture".to_string(),
            model_profile: "fixture".to_string(),
            workers: 1,
            min_confirmation_depth: 1,
            min_confirmation_work_depth_hex: format!("{}01", "00".repeat(63)),
            timeout: Duration::from_secs(5),
        };
        let scope = Sha256Digest::for_bytes(b"packet-fixture-scope");
        let bytes = vec![0xa5; 49_733];
        let mut intent = effect_intent(&scope);
        intent.payload_digest = Sha256Digest::for_bytes(&bytes);
        let local =
            configured_host_with_packet_root(&base, &scope, adapter, Some(native), Some(&root))?;
        let packet = crate::AutomationPonPacketV1 {
            relative_path: "accept.packet".to_string(),
            byte_length: bytes.len() as u64,
            payload_sha256: intent.payload_digest.clone(),
        };
        fs::write(root.join(&packet.relative_path), &bytes)?;
        fs::set_permissions(
            root.join(&packet.relative_path),
            fs::Permissions::from_mode(0o600),
        )?;
        Ok(PacketFixtureSetup {
            base,
            local,
            root,
            packet,
            bytes,
            intent,
        })
    }

    pub async fn start(&self) -> anyhow::Result<ControlHarness> {
        ControlHarness::start(&self.base, self.local.host.clone()).await
    }

    pub async fn resume(
        &self,
        control: &ControlHarness,
        packet: crate::AutomationPonPacketV1,
    ) -> Result<crate::AutomationEffectReconcileSnapshot, AgentdError> {
        control
            .client
            .automation_resume_pon_packet_v1(
                self.intent.clone(),
                packet,
                self.grant.clone(),
                "packet-command".to_string(),
            )
            .await
    }

    pub async fn no_dispatch(&self) -> anyhow::Result<()> {
        assert_eq!(self.local.host.authority.capacity()?.used_nonces, 0);
        assert_eq!(
            self.base.store.taskflow_run(&self.intent.run_id).await?,
            Some(self.prepared.clone())
        );
        assert!(
            self.base
                .store
                .authorized_taskflow_effect_attempt(
                    &self.intent.run_id,
                    &self.intent.step_id,
                    self.intent.attempt
                )
                .await?
                .is_none()
        );
        assert!(!self.root.join("last-payload").try_exists()?);
        Ok(())
    }

    pub fn config(&self) -> anyhow::Result<serde_json::Value> {
        Ok(serde_json::from_slice(&fs::read(&self.local.config_file)?)?)
    }

    pub fn write_signed_config(&self, mut value: serde_json::Value) -> anyhow::Result<()> {
        let config: super::super::super::pon_config::AutomationEffectHostFileV3 =
            serde_json::from_value(value.clone())?;
        let digest = super::super::super::pon_config::pon_contract_digest(&config)?;
        value["contract_sha256"] = serde_json::json!(digest.as_str());
        value["contract_signature_hex"] =
            serde_json::json!(hex(&SigningKey::from_bytes(&[43; 32])
                .sign(&HttpProviderEffectContractAttestation::statement_for(
                    "pon-fixture-contract",
                    &digest,
                    1
                ))
                .to_bytes()));
        fs::write(&self.local.config_file, serde_json::to_vec(&value)?)?;
        Ok(())
    }
}

impl PacketFixtureSetup {
    pub async fn prepare(self, remaining_lease_ms: u64) -> anyhow::Result<PacketFixture> {
        anyhow::ensure!((1..=60_000).contains(&remaining_lease_ms));
        let now = now_ms()?;
        // Host preparation is complete; handoff tests also start control first.
        // The normal owner API creates the new run and its real lease here;
        // no stored row is rewritten.
        let prepare_at = now
            .checked_sub(60_000 - remaining_lease_ms)
            .context("fixture lease history")?;
        prepare_effect(&self.base, prepare_at, &self.intent).await?;
        let prepared = self
            .base
            .store
            .taskflow_run(&self.intent.run_id)
            .await?
            .context("prepared run")?;
        let grant = signed_final_use(&self.intent, now, &self.local.final_use_signer)?;
        Ok(PacketFixture {
            base: self.base,
            local: self.local,
            root: self.root,
            packet: self.packet,
            bytes: self.bytes,
            intent: self.intent,
            grant,
            prepared,
        })
    }
}

pub(super) async fn rejected_raw(
    control: &ControlHarness,
    request: crate::AgentdRequest,
) -> anyhow::Result<()> {
    use tokio::io::AsyncBufReadExt;
    use tokio::io::AsyncWriteExt;
    let mut stream =
        codex_uds::UnixStream::connect(&control.state.identity().control_socket).await?;
    let mut frame = serde_json::to_vec(&request)?;
    frame.push(b'\n');
    anyhow::ensure!(
        frame.len() as u64 <= crate::MAX_CONTROL_FRAME_BYTES,
        "negative frame must reach decoder"
    );
    stream.write_all(&frame).await?;
    let mut response = String::new();
    tokio::time::timeout(
        Duration::from_secs(2),
        tokio::io::BufReader::new(stream).read_line(&mut response),
    )
    .await??;
    let response: crate::AgentdResponse = serde_json::from_str(&response)?;
    assert!(matches!(
        response.payload,
        crate::AgentdPayload::Error { .. }
    ));
    Ok(())
}

pub(super) fn confirmed_observation() -> serde_json::Value {
    serde_json::json!({"result": {
        "schema":"pon-native-exact-packet-observation-v3", "block":"01".repeat(32),
        "stored_exact":true,"block_height":5,"block_chainwork_hex":format!("{}01", "00".repeat(63)),
        "active_tip":"02".repeat(32),"active_tip_height":7,"active_tip_chainwork_hex":format!("{}03", "00".repeat(63)),
        "active_chain_member":true,"active_depth":2,"active_work_depth_hex":format!("{}02", "00".repeat(63)),
        "active_membership_sql_lookups":2,"active_membership_sql_budget":1024,"generation":3,
        "local_target_only":true,"global_absence_authority":false,"confirmation_authority":false,
        "finality_authority":false,"execution_authority":false,"production_activation":false
    }})
}
