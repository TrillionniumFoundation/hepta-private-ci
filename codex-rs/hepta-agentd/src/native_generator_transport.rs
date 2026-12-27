//! Fixed Linux/x86_64 private-consumer process; never a caller-selected backend.

use std::collections::BTreeMap;
use std::fs::File;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::DirBuilderExt;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;

use super::NativeGeneratorErrorV1 as E;
use super::NativeGeneratorPlanV1;

#[path = "native_generator_storage.rs"]
mod storage;
use storage::Fence;
use storage::new_file;
use storage::pinned;
use storage::private_directory;
use storage::read_owned;

const CONSUMER: &str = "0d482f405465bc42b7091f5b0f3b7ece8819dd43d86c3ddc4518162817d8c10b";
const IMAGE: &str = "89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099";
const MAX_OUTPUT: u64 = 131_072;

/// The deployed evidence owners must use this Unix clock domain. Relative or
/// caller-controlled logical clocks are unsupported by this opt-in profile.
#[derive(Clone, Copy, Debug)]
pub enum NativeGeneratorTimeUnitV1 {
    UnixSeconds,
    UnixMilliseconds,
}

/// Only deployment composition constructs this configuration. None of these
/// paths, hashes or limits comes from a proposal or model-generated request.
#[derive(Clone, Debug)]
pub struct NativeGeneratorConfigV1 {
    pub interpreter: PathBuf,
    pub interpreter_sha256: Digest32,
    pub consumer_script: PathBuf,
    pub operator_config: PathBuf,
    pub operator_config_sha256: Digest32,
    pub spool_root: PathBuf,
    /// Queue/configuration checks through observed direct-process exit.
    /// Not a hard deadline on all filesystem or journal I/O.
    pub maximum_wall: Duration,
    pub evidence_time_unit: NativeGeneratorTimeUnitV1,
}

/// An opt-in adapter with one exclusively owned, durable in-flight fence.
/// Opening unresolved state fails closed; there is no reset or retry API.
pub struct PrivateNativeGeneratorV1 {
    inner: Option<Inner>,
}

struct Inner {
    config: NativeGeneratorConfigV1,
    operator: Value,
    fence: Fence,
}

impl PrivateNativeGeneratorV1 {
    /// `fence_file` must be the same host-enrolled private file on restart.
    /// The host must durably enroll its directory entry before use.
    /// It must never be replaced to bypass an unresolved invocation.
    pub fn open(config: NativeGeneratorConfigV1, fence_file: File) -> Result<Self, E> {
        if config.maximum_wall.is_zero() || config.maximum_wall > Duration::from_secs(60) {
            return Err(E::Configuration("wall limit must be within 60 seconds"));
        }
        private_directory(&config.spool_root)?;
        let operator = validate_files(&config)?;
        let scope = Digest32::of_parts(&[
            b"hepta.native-generator.fence.v1\0",
            config.interpreter_sha256.as_array(),
            config.operator_config_sha256.as_array(),
            config.spool_root.as_os_str().as_bytes(),
            &config.maximum_wall.as_nanos().to_be_bytes(),
            &[match config.evidence_time_unit {
                NativeGeneratorTimeUnitV1::UnixSeconds => 0,
                NativeGeneratorTimeUnitV1::UnixMilliseconds => 1,
            }],
        ]);
        let fence = Fence::open(fence_file, scope)?;
        Ok(Self {
            inner: Some(Inner {
                config,
                operator,
                fence,
            }),
        })
    }

    pub(crate) fn evidence_now(&self) -> Result<u64, E> {
        let inner = self.inner.as_ref().ok_or(E::Unresolved)?;
        let elapsed = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| E::WorkerUnavailable)?;
        match inner.config.evidence_time_unit {
            NativeGeneratorTimeUnitV1::UnixSeconds => Ok(elapsed.as_secs()),
            NativeGeneratorTimeUnitV1::UnixMilliseconds => {
                u64::try_from(elapsed.as_millis()).map_err(|_| E::WorkerUnavailable)
            }
        }
    }

    pub(crate) async fn verify(&mut self, plan: NativeGeneratorPlanV1) -> Result<(), E> {
        let mut inner = self.inner.take().ok_or(E::Unresolved)?;
        let started = Instant::now();
        // The actual process and exclusive file remain owned by this task even
        // if the awaiting Agentd generation is cancelled. A lost worker never
        // fabricates completion or reuses an unconfirmed lease.
        let (returned, result) = tokio::task::spawn_blocking(move || {
            let result = inner.verify(&plan, started);
            (inner, result)
        })
        .await
        .map_err(|_| E::WorkerUnavailable)?;
        self.inner = Some(returned);
        result
    }
}

fn validate_files(config: &NativeGeneratorConfigV1) -> Result<Value, E> {
    pinned(
        &config.interpreter,
        config.interpreter_sha256,
        64 * 1024 * 1024,
    )?;
    pinned(
        &config.consumer_script,
        CONSUMER
            .parse()
            .map_err(|_| E::Configuration("consumer pin"))?,
        65_536,
    )?;
    let bytes = pinned(
        &config.operator_config,
        config.operator_config_sha256,
        32_768,
    )?;
    let operator: Value =
        serde_json::from_slice(&bytes).map_err(|_| E::Configuration("operator JSON"))?;
    let abi = json!({"plasticity_delta":{"params":vec!["i64";6],"returns":["i64"]},
        "q32_mul":{"params":vec!["i64";2],"returns":["i64"]}});
    if operator["schema"] != "hepta.q32.private-consumer-config.v1"
        || operator["enabled"] != true
        || operator["consumer_sha256"] != CONSUMER
        || operator["artifact"]["sha256"] != IMAGE
        || operator["abi"] != abi
        || operator["generation"].as_str().is_none()
        || operator["max_calls"]
            .as_u64()
            .is_none_or(|v| !(1..=64).contains(&v))
        || operator["max_wall_ms"]
            .as_u64()
            .is_none_or(|v| !(1..=60_000).contains(&v))
    {
        return Err(E::Configuration("fixed Q32 consumer configuration"));
    }
    Ok(operator)
}

impl Inner {
    fn verify(&mut self, plan: &NativeGeneratorPlanV1, started: Instant) -> Result<(), E> {
        if self.fence.pending {
            return Err(E::Unresolved);
        }
        if started.elapsed() >= self.config.maximum_wall {
            return Err(E::BudgetExceeded);
        }
        if validate_files(&self.config)? != self.operator {
            return Err(E::Configuration("configuration drift"));
        }
        if started.elapsed() >= self.config.maximum_wall {
            return Err(E::BudgetExceeded);
        }
        if plan.calls.len() as u64
            > self.operator["max_calls"]
                .as_u64()
                .ok_or(E::Configuration("call limit"))?
        {
            return Err(E::Configuration("call limit"));
        }
        // Empty signal/scale profiles have already passed production Rust and
        // owner/signature checks. No lease or native result is invented.
        if plan.calls.is_empty() {
            return Ok(());
        }
        let calls = plan
            .calls
            .iter()
            .map(|args| args.map(|v| v.to_string()))
            .collect::<Vec<_>>();
        let request = BTreeMap::from([
            ("calls", json!(calls)),
            ("profile_transport_sha256", json!(plan.binding.to_string())),
            (
                "request_id",
                json!(format!("native-generator/{}", plan.binding)),
            ),
            ("schema", json!("hepta.q32.private-consumer-request.v1")),
        ]);
        let raw = serde_json::to_vec(&request).map_err(|_| E::Configuration("request encoding"))?;
        if raw.len() > 65_536 {
            return Err(E::Configuration("request size"));
        }
        let digest = Digest32::of_bytes(&raw);
        let directory = self.config.spool_root.join(digest.to_string());
        if directory.exists() {
            private_directory(&directory)?;
            let saved = read_owned(&directory.join("REQUEST.json"), 65_536)?;
            let output = read_owned(&directory.join("STDOUT.json"), MAX_OUTPUT)?;
            let terminal: Value =
                serde_json::from_slice(&read_owned(&directory.join("COMPLETED.json"), 4096)?)
                    .map_err(|_| E::Unresolved)?;
            if saved != raw
                || terminal["request_sha256"] != digest.to_string()
                || terminal["stdout_sha256"] != Digest32::of_bytes(&output).to_string()
                || terminal["numerically_verified"] != true
            {
                return Err(E::Unresolved);
            }
            if started.elapsed() >= self.config.maximum_wall {
                return Err(E::BudgetExceeded);
            }
            // Historical observations are revalidated; this path performs no
            // process launch and is not a fresh native-execution receipt.
            return verify_observation(
                plan,
                &request,
                &self.operator,
                self.config.operator_config_sha256,
                &output,
            );
        }
        std::fs::DirBuilder::new().mode(0o700).create(&directory)?;
        File::open(&self.config.spool_root)?.sync_all()?;
        let input = new_file(&directory.join("REQUEST.json"), &raw)?;
        let stdout = new_file(&directory.join("STDOUT.json"), b"")?;
        let stderr = new_file(&directory.join("STDERR.txt"), b"")?;
        File::open(&directory)?.sync_all()?;
        if started.elapsed() >= self.config.maximum_wall {
            return Err(E::BudgetExceeded);
        }
        self.fence.record(digest, /*pending*/ true)?;
        let mut child = Command::new(&self.config.interpreter)
            .args(["-I", "-B"])
            .arg(&self.config.consumer_script)
            .arg("--admin-config")
            .arg(&self.config.operator_config)
            .arg("--expected-config-sha256")
            .arg(self.config.operator_config_sha256.to_string())
            .env_clear()
            .env("PATH", "/usr/bin:/bin")
            .env("LANG", "C.UTF-8")
            .current_dir(&directory)
            .stdin(Stdio::from(input))
            .stdout(Stdio::from(stdout.try_clone()?))
            .stderr(Stdio::from(stderr.try_clone()?))
            .spawn()?;
        let mut exceeded = false;
        let status = loop {
            if let Some(status) = child.try_wait()? {
                break status;
            }
            if started.elapsed() >= self.config.maximum_wall
                || stdout.metadata()?.len() > MAX_OUTPUT
                || stderr.metadata()?.len() > MAX_OUTPUT
            {
                exceeded = true;
                child.kill()?;
                break child.wait()?;
            }
            std::thread::sleep(Duration::from_millis(5));
        };
        stdout.sync_all()?;
        stderr.sync_all()?;
        let process = json!({"schema":"hepta.native-generator.process.v1", "request_sha256":digest.to_string(),
            "exit_code":status.code(), "successful_exit":status.success(), "watchdog_triggered":exceeded,
            "wall_ns":started.elapsed().as_nanos().to_string(), "child_cpu_available":false,
            "scope":"configuration verification through observed process exit; no lifecycle cost claim"});
        new_file(
            &directory.join("PROCESS.json"),
            &serde_json::to_vec(&process).map_err(|_| E::Unresolved)?,
        )?;
        if exceeded || started.elapsed() >= self.config.maximum_wall {
            return Err(E::BudgetExceeded);
        }
        if !status.success() {
            return Err(E::Unresolved);
        }
        let output = read_owned(&directory.join("STDOUT.json"), MAX_OUTPUT)?;
        verify_observation(
            plan,
            &request,
            &self.operator,
            self.config.operator_config_sha256,
            &output,
        )?;
        let completed = json!({"request_sha256":digest.to_string(), "stdout_sha256":Digest32::of_bytes(&output).to_string(),
            "numerically_verified":true, "native_call_observations":plan.calls.len(), "production_admission":false});
        new_file(
            &directory.join("COMPLETED.json"),
            &serde_json::to_vec(&completed).map_err(|_| E::Unresolved)?,
        )?;
        File::open(&directory)?.sync_all()?;
        self.fence.record(digest, /*pending*/ false)
    }
}

fn verify_observation(
    plan: &NativeGeneratorPlanV1,
    request: &BTreeMap<&str, Value>,
    operator: &Value,
    config: Digest32,
    raw: &[u8],
) -> Result<(), E> {
    let value: Value = serde_json::from_slice(raw).map_err(|_| E::Observation("response JSON"))?;
    let expected_request =
        serde_json::to_vec(request).map_err(|_| E::Observation("request JSON"))?;
    if value["schema"] != "hepta.q32.private-consumer-observation.v1"
        || value["scope"] != "numeric_observation_only"
        || value["request_id"] != request["request_id"]
        || value["profile_transport_sha256"] != request["profile_transport_sha256"]
        || value["request_sha256"] != Digest32::of_bytes(&expected_request).to_string()
        || value["config_sha256"] != config.to_string()
        || value["artifact"] != operator["artifact"]
        || value["generation"] != operator["generation"]
        || value["abi"] != operator["abi"]
        || value["outcome"] != "observed"
        || value["planned_calls_complete"] != true
        || value["release"]["released"] != true
        || value["release"]["generation"] != operator["generation"]
        || value["lease"]["slot"] != operator["slot"]
        || value["lease"]["generation"] != operator["generation"]
        || value["lease"]["artifact"] != operator["artifact"]
    {
        return Err(E::Observation("response binding or completion"));
    }
    let rows = value["calls"].as_array().ok_or(E::Observation("calls"))?;
    if rows.len() != plan.calls.len() || rows.len() != plan.expected.len() {
        return Err(E::Observation("call count"));
    }
    for (index, (row, expected)) in rows.iter().zip(&plan.expected).enumerate() {
        let expected_value = expected.to_string();
        if row["index"] != json!(index)
            || row["arguments"] != request["calls"][index]
            || row["status"] != "returned"
            || row["value"].as_str() != Some(expected_value.as_str())
        {
            return Err(E::Observation("ordered Rust/native value mismatch"));
        }
    }
    Ok(())
}

#[cfg(test)]
#[path = "native_generator_transport_tests.rs"]
mod tests;
