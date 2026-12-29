//! Protocol faults over the actual retained MCP client; no device or authority claims.

use super::*;
use std::future::Future;
use std::io;
use std::pin::Pin;
use std::sync::atomic::AtomicUsize;

use codex_rmcp_client::InProcessTransportFactory;
use codex_rmcp_client::RmcpClient;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;
use tokio::io::AsyncBufReadExt;
use tokio::io::AsyncWriteExt;
use tokio::io::BufReader;
use tokio::io::DuplexStream;
use tokio::sync::Notify;

type TestResult = Result<(), Box<dyn std::error::Error>>;
const RECEIVER_BYTES: &str = "{\"fixture_only\":\"中文😀\"}\n";

#[derive(Clone, Copy, Debug)]
pub(crate) enum Fault {
    None,
    LostStart,
    LateStart,
    PausedStart,
    Nonzero,
    WrongJob,
    Partial,
    LossyOnly,
    InvalidUtf8,
    UnfinishedOutput,
    Truncated,
    LogError,
    MissingLogError,
    IsolatedBackend,
    MissingMode,
    WrongRequestDigest,
    UnauditedStart,
    PendingStartRecord,
    MissingLaunchAck,
}

#[derive(Default)]
pub(crate) struct Calls {
    pub(crate) requests: Mutex<Vec<Value>>,
    opens: AtomicUsize,
    start_seen: Notify,
    resume_start: Notify,
    server_failures: Mutex<Vec<String>>,
}

struct Factory {
    calls: Arc<Calls>,
    fault: Fault,
}

impl InProcessTransportFactory for Factory {
    fn open(&self) -> Pin<Box<dyn Future<Output = io::Result<DuplexStream>> + Send + 'static>> {
        let calls = Arc::clone(&self.calls);
        let fault = self.fault;
        Box::pin(async move {
            calls.opens.fetch_add(1, Ordering::SeqCst);
            let (client, server) = tokio::io::duplex(65536);
            let failures = Arc::clone(&calls);
            tokio::spawn(async move {
                if let Err(error) = serve(server, calls, fault).await {
                    let recorded = failures.server_failures.lock().map(|mut failures| {
                        failures.push(error.to_string());
                    });
                    assert!(recorded.is_ok(), "fixture server failure mutex is poisoned");
                }
            });
            Ok(client)
        })
    }
}

async fn serve(stream: DuplexStream, calls: Arc<Calls>, fault: Fault) -> io::Result<()> {
    let (read, mut write) = tokio::io::split(stream);
    let mut lines = BufReader::new(read).lines();
    let mut jobs = 0;
    while let Some(line) = lines.next_line().await? {
        let request: Value = serde_json::from_str(&line)?;
        let result = match request["method"].as_str() {
            Some("initialize") => {
                json!({"protocolVersion":"2025-06-18","capabilities":{"tools":{}},
                "serverInfo":{"name":"synthetic-original-runtime","version":"1"}})
            }
            Some("tools/call") => {
                let params = &request["params"];
                let arguments = &params["arguments"];
                calls
                    .requests
                    .lock()
                    .map_err(|_| io::Error::other("fixture calls mutex is poisoned"))?
                    .push(params.clone());
                let output = match params["name"].as_str() {
                    Some("process_start") => {
                        jobs += 1;
                        if matches!(fault, Fault::LostStart) {
                            return Ok(());
                        }
                        if matches!(fault, Fault::LateStart) {
                            tokio::time::sleep(Duration::from_secs(2)).await;
                        }
                        if matches!(fault, Fault::PausedStart) {
                            calls.start_seen.notify_one();
                            calls.resume_start.notified().await;
                        }
                        let mut binding = std::collections::BTreeMap::new();
                        for key in [
                            "host",
                            "executable",
                            "args",
                            "cwd",
                            "stdin",
                            "timeout_seconds",
                            "nice",
                            "cpu_quota_percent",
                            "memory_max_bytes",
                        ] {
                            binding.insert(key, arguments[key].clone());
                        }
                        binding.insert("env", json!({}));
                        let digest = Sha256Digest::for_bytes(&serde_json::to_vec(&binding)?);
                        let mut result = json!({"reused":false,
                            "audit_recorded":!matches!(fault, Fault::UnauditedStart),
                            "local_record_pending":matches!(fault, Fault::PendingStartRecord),
                            "launch":{"ok":!matches!(fault, Fault::MissingLaunchAck),"backend":"systemd"},
                            "job":{
                            "id":format!("fixture-job-{jobs}"),"host":arguments["host"],
                            "executable":arguments["executable"],"args":arguments["args"],
                            "cwd":null,"env_keys":[],"launch_state":"launched",
                            "system_jobctl":matches!(fault, Fault::IsolatedBackend),
                            "execution_mode":if matches!(fault, Fault::IsolatedBackend){"isolated"}else{"operator"},
                            "request_digest":if matches!(fault, Fault::WrongRequestDigest){"0".repeat(64)}else{digest.as_str().to_string()},
                            "idempotency_key":arguments["idempotency_key"]
                        }});
                        if matches!(fault, Fault::MissingMode) {
                            result["job"]
                                .as_object_mut()
                                .ok_or_else(|| io::Error::other("fixture job object is missing"))?
                                .remove("execution_mode");
                        }
                        result
                    }
                    Some("process_wait") => {
                        let mut status = json!({
                        "job_id":arguments["job_id"],
                        "state":if matches!(fault,Fault::Nonzero) { "failed" } else { "succeeded" },
                        "exit_code":if matches!(fault,Fault::Nonzero) { 1 } else { 0 },
                        "output_complete":!matches!(fault,Fault::UnfinishedOutput),
                        "cancelled":false,"timed_out":false,"audit_recorded":true,
                        "log_bytes":{"stdout":{"seen":if matches!(fault,Fault::InvalidUtf8){1}else{RECEIVER_BYTES.len()},
                            "stored":if matches!(fault,Fault::InvalidUtf8){1}else{RECEIVER_BYTES.len()}},
                            "stderr":{"seen":0,"stored":0}},
                        "log_truncated":{"stdout":matches!(fault,Fault::Truncated),"stderr":false},
                        "log_errors":{"stdout":if matches!(fault,Fault::LogError){json!("fixture log failure")}else{Value::Null},"stderr":null},
                        });
                        if matches!(fault, Fault::MissingLogError) {
                            status
                                .as_object_mut()
                                .ok_or_else(|| {
                                    io::Error::other("fixture status object is missing")
                                })?
                                .remove("log_errors");
                        }
                        status
                    }
                    Some("process_read") => {
                        let bytes = if matches!(fault, Fault::InvalidUtf8) {
                            &[0xff][..]
                        } else {
                            RECEIVER_BYTES.as_bytes()
                        };
                        let mut stdout = json!({"offset":0,"next_offset":bytes.len(),"size":bytes.len(),
                            "eof":!matches!(fault,Fault::Partial),"text":String::from_utf8_lossy(bytes),
                            "bytes_hex":bytes.iter().map(|b|format!("{b:02x}")).collect::<String>()});
                        if matches!(fault, Fault::LossyOnly) {
                            stdout
                                .as_object_mut()
                                .ok_or_else(|| {
                                    io::Error::other("fixture stdout object is missing")
                                })?
                                .remove("bytes_hex");
                        }
                        json!({"audit_recorded":true,"job_id":if matches!(fault, Fault::WrongJob) { json!("other-job") } else { arguments["job_id"].clone() },"stdout":stdout})
                    }
                    _ => panic!("unexpected process tool"),
                };
                json!({"content":[{"type":"text","text":serde_json::to_string(&output)?}],"isError":false})
            }
            _ if request["id"].is_null() => continue,
            _ => panic!("unexpected MCP method"),
        };
        let mut response =
            serde_json::to_vec(&json!({"jsonrpc":"2.0","id":request["id"],"result":result}))?;
        response.push(b'\n');
        write.write_all(&response).await?;
    }
    Ok(())
}

pub(crate) async fn inputs(
    fault: Fault,
    budget: Duration,
) -> Result<(AgentdAndroidRuntimeInputs, RmcpClient, Arc<Calls>), Box<dyn std::error::Error>> {
    let calls = Arc::new(Calls::default());
    let client = RmcpClient::new_in_process_client(Arc::new(Factory {
        calls: Arc::clone(&calls),
        fault,
    }))
    .await?;
    client
        .initialize(
            serde_json::from_value(json!({
                "protocolVersion":"2025-06-18","capabilities":{},
                "clientInfo":{"name":"android-protocol-test","version":"1"},
            }))?,
            Some(Duration::from_secs(2)),
            Box::new(|_, _| {
                Box::pin(async { anyhow::bail!("fixture never authorizes elicitation") })
            }),
        )
        .await?;
    let fixture: Value =
        serde_json::from_str(include_str!("../tests/fixtures/android-bound-text-v1.json"))?;
    Ok((
        AgentdAndroidRuntimeInputs {
            session: client.retain_tool_session().await?.into(),
            runtime: Handle::current(),
            payload_json: fixture["request_utf8"]
                .as_str()
                .ok_or_else(|| io::Error::other("golden UTF-8 is missing"))?
                .to_string(),
            deadline: Instant::now() + budget,
        },
        client,
        calls,
    ))
}

fn require_healthy_fixture(calls: &Calls) -> TestResult {
    let failures = calls
        .server_failures
        .lock()
        .map_err(|_| "fixture server failures poisoned")?;
    if !failures.is_empty() {
        return Err(format!("synthetic Runtime failed: {}", failures.join("; ")).into());
    }
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn android_runtime_fixed_helper_uses_original_bytes_then_independent_read_job() -> TestResult
{
    let (inputs, client, calls) = inputs(Fault::None, Duration::from_secs(2)).await?;
    let (device, _) = AgentdAndroidTextDevice::new(inputs)?;
    assert_eq!(
        device.apply(&device.apply_request)?,
        RECEIVER_BYTES.as_bytes()
    );
    assert_eq!(
        device.readback(&device.read_request)?,
        RECEIVER_BYTES.as_bytes()
    );
    assert!(device.apply(&device.apply_request).is_err());
    let requests = calls.requests.lock().expect("calls").clone();
    let starts = requests
        .iter()
        .filter(|r| r["name"] == "process_start")
        .collect::<Vec<_>>();
    assert_eq!(starts.len(), 2);
    assert_eq!(
        starts[0]["arguments"],
        json!({"host":"pocket4","executable":"/usr/bin/sudo",
        "args":["-n","/usr/local/libexec/android-digitalis-observe-helper"],
        "stdin":String::from_utf8(device.apply_request.clone())?,"timeout_seconds":1,
        "idempotency_key":device.idempotency_key})
    );
    assert_eq!(
        starts[1]["arguments"]["stdin"],
        String::from_utf8(device.read_request.clone())?
    );
    assert!(starts[1]["arguments"].get("idempotency_key").is_none());
    assert_eq!(
        device.attempt()?,
        AndroidRuntimeAttempt {
            operation_id: "fixture-original-android-op".to_string(),
            payload_sha256: Sha256Digest::parse(
                "69754c6cd929910f0d43cde0af0f1f3356ad7521ee79086bb5c95c1c7e1089f2"
            )?,
            start_attempted: true,
            job_id: Some("fixture-job-1".to_string()),
        }
    );
    assert_eq!(calls.opens.load(Ordering::SeqCst), 1);
    require_healthy_fixture(&calls)?;
    client.shutdown().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn android_runtime_unknown_start_and_lost_reply_never_repeat_effect_or_reconnect()
-> TestResult {
    // Enter synchronous FinalUse before creating the original deadline so its
    // runtime worker handoff does not consume the retained call's fault budget.
    tokio::task::block_in_place(|| {
        Handle::current().block_on(async {
            for fault in [Fault::LostStart, Fault::LateStart] {
                let (inputs, client, calls) = inputs(fault, Duration::from_millis(120)).await?;
                let original_deadline = inputs.deadline;
                let preparing_at = Instant::now();
                let (device, _) = AgentdAndroidTextDevice::new(inputs)?;
                let entering_at = Instant::now();
                let first_result = device.apply(&device.apply_request);
                let returned_at = Instant::now();
                assert!(first_result.is_err(), "{fault:?}: first call was accepted");
                let repeated_result = device.apply(&device.apply_request);
                assert!(repeated_result.is_err(), "{fault:?}: repeated call was accepted");
                let phase = || format!(
                    "{fault:?}: preparation={:?}, remaining_at_entry={:?}, first_call={:?}, first_result={first_result:?}, repeated_result={repeated_result:?}",
                    entering_at.saturating_duration_since(preparing_at),
                    original_deadline.saturating_duration_since(entering_at),
                    returned_at.saturating_duration_since(entering_at),
                );
                let attempt = device.attempt()?;
                assert_eq!((attempt.start_attempted, attempt.job_id), (true, None), "{}", phase());
                assert_eq!(
                    (
                        calls.requests.lock().expect("calls").len(),
                        calls.opens.load(Ordering::SeqCst)
                    ),
                    (1, 1),
                    "{}", phase()
                );
                require_healthy_fixture(&calls)?;
                client.shutdown().await;
            }
            Ok(())
        })
    })
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn android_runtime_invalidation_after_start_keeps_job_without_accepting_late_ack()
-> TestResult {
    let (inputs, client, calls) = inputs(Fault::PausedStart, Duration::from_secs(2)).await?;
    let (device, _) = AgentdAndroidTextDevice::new(inputs)?;
    let device = Arc::new(device);
    let worker_device = Arc::clone(&device);
    let result =
        tokio::task::spawn_blocking(move || worker_device.apply(&worker_device.apply_request));
    tokio::time::timeout(Duration::from_secs(1), calls.start_seen.notified()).await?;
    device.invalidate();
    calls.resume_start.notify_one();
    assert!(result.await?.is_err());
    assert!(device.apply(&device.apply_request).is_err());
    assert_eq!(device.attempt()?.job_id, Some("fixture-job-1".to_string()));
    let request_names = calls
        .requests
        .lock()
        .expect("calls")
        .iter()
        .map(|request| request["name"].clone())
        .collect::<Vec<_>>();
    assert_eq!(request_names, vec![json!("process_start")]);
    assert_eq!(calls.opens.load(Ordering::SeqCst), 1);
    require_healthy_fixture(&calls)?;
    client.shutdown().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn android_runtime_requires_terminal_success_complete_lossless_same_job_output() -> TestResult
{
    for fault in [
        Fault::Nonzero,
        Fault::WrongJob,
        Fault::Partial,
        Fault::LossyOnly,
        Fault::InvalidUtf8,
        Fault::UnfinishedOutput,
        Fault::Truncated,
        Fault::LogError,
        Fault::MissingLogError,
        Fault::IsolatedBackend,
        Fault::MissingMode,
        Fault::WrongRequestDigest,
        Fault::UnauditedStart,
        Fault::PendingStartRecord,
        Fault::MissingLaunchAck,
    ] {
        let (inputs, client, calls) = inputs(fault, Duration::from_secs(2)).await?;
        let (device, _) = AgentdAndroidTextDevice::new(inputs)?;
        assert!(device.apply(&device.apply_request).is_err());
        assert!(device.apply(&device.apply_request).is_err());
        assert_eq!(device.attempt()?.job_id, Some("fixture-job-1".to_string()));
        assert_eq!(
            calls
                .requests
                .lock()
                .expect("calls")
                .iter()
                .filter(|r| r["name"] == "process_start")
                .count(),
            1
        );
        require_healthy_fixture(&calls)?;
        client.shutdown().await;
    }
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn android_runtime_invalidation_allows_only_original_readback_and_payload_drift_sends_nothing()
-> TestResult {
    let (inputs, client, calls) = inputs(Fault::None, Duration::from_secs(2)).await?;
    let (device, _) = AgentdAndroidTextDevice::new(inputs)?;
    device.invalidate();
    assert!(device.apply(&device.apply_request).is_err());
    assert!(device.readback(b"{\"op\":\"organ-readback\"}").is_err());
    assert_eq!(
        device.readback(&device.read_request)?,
        RECEIVER_BYTES.as_bytes()
    );
    assert_eq!(
        calls
            .requests
            .lock()
            .expect("calls")
            .iter()
            .filter(|r| r["name"] == "process_start")
            .count(),
        1
    );
    assert!(!device.attempt()?.start_attempted);
    require_healthy_fixture(&calls)?;
    client.shutdown().await;
    Ok(())
}
