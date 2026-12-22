//! Compiled ELF fixtures exercise the real adapter's sealed-object and pipe path.
//! The fixture is not a Chain node or evidence of model/ledger/owner acceptance.
use super::super::PonInvocation;
use super::super::PonLocalProviderEffectAdapter;
use codex_hepta_contracts::ProviderEffectDispatch;
use codex_hepta_contracts::ProviderEffectIntent;
use codex_hepta_contracts::ProviderEffectKey;
use codex_hepta_contracts::Sha256Digest;
use std::fs;
use std::io;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::process::Command;
use std::time::Duration;
use std::time::Instant;

type TestResult = Result<(), Box<dyn std::error::Error>>;

const CHILD: &str = include_str!("../tests/fixtures/pon_pipe.c");
const PRELOAD: &str = include_str!("../tests/fixtures/pon_preload.c");

fn prepare_native_fixture(
    runfile_variable: &str,
    source: &str,
    binary: &Path,
    flags: &[&str],
) -> TestResult {
    if option_env!("BAZEL_PACKAGE").is_some() {
        let runfile = std::env::var_os(runfile_variable).ok_or_else(|| {
            io::Error::new(
                io::ErrorKind::NotFound,
                format!("missing declared Bazel fixture runfile: {runfile_variable}"),
            )
        })?;
        fs::copy(runfile, binary)?;
    } else {
        let source_path = binary.with_extension("c");
        fs::write(&source_path, source)?;
        let output = Command::new("cc")
            .args(flags)
            .arg(&source_path)
            .arg("-o")
            .arg(binary)
            .output()?;
        if !output.status.success() {
            return Err(
                io::Error::other(String::from_utf8_lossy(&output.stderr).into_owned()).into(),
            );
        }
    }
    Ok(())
}

fn fixture(
    timeout: Duration,
) -> Result<(tempfile::TempDir, PonLocalProviderEffectAdapter), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let binary = root.join("pipe_fixture");
    prepare_native_fixture(
        "HEPTA_PON_TEST_PIPE_FIXTURE",
        CHILD,
        &binary,
        &["-std=c11", "-O0", "-Wall", "-Wextra", "-Werror"],
    )?;
    fs::set_permissions(&binary, fs::Permissions::from_mode(0o700))?;
    let binary_sha256 = Sha256Digest::for_bytes(&fs::read(&binary)?);
    fs::write(root.join("native.sqlite"), b"fixture-not-a-ledger")?;
    let adapter = PonLocalProviderEffectAdapter {
        binary,
        binary_sha256,
        store: root,
        state_backend: "authenticated-v1".into(),
        genesis_time: 1,
        evaluation_policy: "fixture".into(),
        task_profile: "fixture".into(),
        model_profile: "fixture".into(),
        workers: 1,
        min_confirmation_depth: 1,
        min_confirmation_work_depth_hex: format!("{}01", "00".repeat(63)),
        timeout,
    };
    Ok((directory, adapter))
}

#[tokio::test]
async fn sealed_adapter_success_observes_full_payload_and_eof() -> TestResult {
    let (_directory, adapter) = fixture(Duration::from_secs(2))?;
    let result =
        tokio::task::spawn_blocking(move || adapter.invoke("packet-status", &vec![1; 1024 * 1024]))
            .await?;
    match result {
        PonInvocation::Value(value) => assert_eq!(value["bytes"], 1024 * 1024),
        _ => panic!("complete sealed ELF exchange failed"),
    }
    Ok(())
}

#[tokio::test]
async fn sealed_adapter_blocked_stdin_and_descendant_obey_deadline() -> TestResult {
    for operation in ["blocked-stdin", "descendant"] {
        let (_directory, adapter) = fixture(Duration::from_millis(500))?;
        let started = Instant::now();
        let result =
            tokio::task::spawn_blocking(move || adapter.invoke(operation, &vec![1; 1024 * 1024]))
                .await?;
        assert!(matches!(result, PonInvocation::Unknown));
        assert!(started.elapsed() < Duration::from_secs(2));
    }
    Ok(())
}

#[tokio::test]
async fn sealed_adapter_output_limits_nonzero_and_partial_are_unknown() -> TestResult {
    let (_directory, adapter) = fixture(Duration::from_secs(2))?;
    for operation in ["stdout-overrun", "stderr-overrun", "submit", "partial-json"] {
        let adapter = adapter.clone();
        let result =
            tokio::task::spawn_blocking(move || adapter.invoke(operation, b"packet")).await?;
        assert!(matches!(result, PonInvocation::Unknown));
    }
    Ok(())
}

#[tokio::test]
async fn sealed_adapter_dispatch_retains_preentry_versus_unknown() -> TestResult {
    let (_directory, adapter) = fixture(Duration::from_secs(2))?;
    let key = ProviderEffectKey::for_operation("pon-fixture", "run", "step")
        .map_err(|error| io::Error::other(format!("{error:?}")))?;
    let intent = ProviderEffectIntent::new(key, Sha256Digest::for_bytes(b"packet"));
    let current = adapter.clone();
    let accepted_intent = intent.clone();
    let outcome = tokio::task::spawn_blocking(move || {
        current.dispatch_blocking(accepted_intent, b"packet".to_vec())
    })
    .await?;
    assert!(matches!(outcome, ProviderEffectDispatch::Unknown));
    let outcome = tokio::task::spawn_blocking(move || {
        adapter.dispatch_blocking(intent, b"different-wire".to_vec())
    })
    .await?;
    assert!(matches!(
        outcome,
        ProviderEffectDispatch::NotDispatched { .. }
    ));
    Ok(())
}

#[tokio::test]
async fn sealed_adapter_child_environment_is_closed() -> TestResult {
    let (_directory, adapter) = fixture(Duration::from_secs(2))?;
    let result =
        tokio::task::spawn_blocking(move || adapter.invoke("environment", b"packet")).await?;
    match result {
        PonInvocation::Value(value) => {
            assert_eq!(value, serde_json::json!({"isolated": true, "bytes": 6}));
        }
        _ => panic!("sealed environment observation failed"),
    }
    Ok(())
}

#[tokio::test]
async fn sealed_exchange_strips_real_preload_before_execution() -> TestResult {
    let (directory, adapter) = fixture(Duration::from_secs(3))?;
    let library = directory.path().join("preload.so");
    let marker = directory.path().join("preload-entered");
    prepare_native_fixture(
        "HEPTA_PON_TEST_PRELOAD_FIXTURE",
        PRELOAD,
        &library,
        &[
            "-std=c11", "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror",
        ],
    )?;
    let executable = super::super::pon_executable::PinnedExecutable::prepare(
        &adapter.binary,
        adapter.binary_sha256.as_str(),
        Instant::now() + Duration::from_secs(3),
    )?;
    // Positive attack control: the exact sealed ELF still loads an ambient DSO
    // without the exchange boundary. This control never touches process-global
    // environment or another test's files.
    let mut unisolated = Command::new(executable.path());
    unisolated
        .arg("environment")
        .env_clear()
        .env("LD_PRELOAD", &library)
        .env("HEPTA_PON_TEST_MARKER", &marker);
    let control = unisolated.output()?;
    assert!(control.status.success());
    assert_eq!(fs::read(&marker)?, b"loaded");
    assert_eq!(
        serde_json::from_slice::<serde_json::Value>(&control.stdout)?,
        serde_json::json!({"isolated": false, "bytes": 0}),
    );
    fs::remove_file(&marker)?;
    let result = super::run(
        unisolated,
        b"packet",
        Instant::now() + Duration::from_secs(3),
        super::super::MAX_PON_PROCESS_OUTPUT_BYTES,
    )
    .await;
    match result {
        super::Outcome::Complete(stdout) => assert_eq!(
            serde_json::from_slice::<serde_json::Value>(&stdout)?,
            serde_json::json!({"isolated": true, "bytes": 6}),
        ),
        _ => panic!("isolated sealed exchange failed"),
    }
    assert!(!marker.try_exists()?);
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn current_chain_observation_requires_the_post_read_owner_boundary() -> TestResult {
    use super::super::AgentdError;
    use super::super::AgentdProviderEffectAdapter;
    use super::super::original_tests::Fixture;
    use super::super::original_tests::WIRE;
    use super::super::original_tests::effect_intent;
    use super::super::original_tests::open_http_effect_host;
    use super::super::original_tests::prepare_effect;
    use super::super::original_tests::signed_final_use;
    use std::sync::atomic::AtomicUsize;
    use std::sync::atomic::Ordering;
    use wiremock::Mock;
    use wiremock::MockServer;
    use wiremock::ResponseTemplate;
    use wiremock::matchers::body_bytes;
    use wiremock::matchers::method;
    use wiremock::matchers::path;

    let owner = Fixture::new().await?;
    let now = crate::authbus_ingress::now_ms()?;
    let scope = Sha256Digest::for_bytes(b"provider-fixture-scope");
    let intent = effect_intent(&scope);
    prepare_effect(&owner, now, &intent).await?;
    let server = MockServer::start().await;
    let key = ProviderEffectKey::for_taskflow_v2(
        "provider/fixture-v1",
        &owner.identity.agent_id,
        &intent.run_id,
        &intent.step_id,
    )
    .map_err(|error| io::Error::other(format!("fixture key: {error:?}")))?;
    Mock::given(method("POST")).and(path("/dispatch"))
        .and(body_bytes(WIRE.to_vec()))
        .respond_with(ResponseTemplate::new(/*status_code*/ 200).set_body_json(serde_json::json!({
            "effect_key": key.as_str(), "payload_sha256": intent.payload_digest.as_str(),
            "provider_operation_id_sha256": Sha256Digest::for_bytes(b"actual-loopback-accepted-operation"),
            "status": "accepted"
        }))).expect(1).mount(&server).await;
    let (mut host, signer, _) = open_http_effect_host(&owner, &server, &scope)?;
    let grant = signed_final_use(&intent, now, &signer)?;
    host.execute(
        &owner.store,
        &intent,
        WIRE,
        &grant,
        "chain-observation-admit",
        now + 5,
    )
    .await?;
    let pending = owner
        .store
        .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
        .await?
        .expect("actual admitted provider occurrence");
    assert!(pending.exact_recovery);
    let run = owner
        .store
        .taskflow_run(&intent.run_id)
        .await?
        .expect("original owner");
    let (_native, adapter) = fixture(Duration::from_secs(/*secs*/ 3))?;
    host.adapter = AgentdProviderEffectAdapter::Pon(adapter);
    let first = host
        .observe_chain_at_boundary(&pending, &|| Ok(()))
        .await
        .expect("the real sealed native read produces a bound observation");
    assert_eq!(first.provider_effect_key.as_deref(), Some(key.as_str()));
    assert_eq!(
        first.payload_sha256.as_deref(),
        Some(intent.payload_digest.as_str())
    );
    let calls = AtomicUsize::new(/*v*/ 0);
    let boundary = || {
        if calls.fetch_add(/*val*/ 1, Ordering::SeqCst) == 0 {
            Ok(())
        } else {
            Err(AgentdError::GenerationFenced(
                "owner changed during external read".into(),
            ))
        }
    };
    assert!(
        host.observe_chain_at_boundary(&pending, &boundary)
            .await
            .is_none()
    );
    assert_eq!(calls.load(Ordering::SeqCst), 2);
    assert_eq!(
        owner
            .store
            .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt,)
            .await?
            .expect("same original occurrence"),
        pending
    );
    assert_eq!(
        owner
            .store
            .taskflow_run(&intent.run_id)
            .await?
            .expect("same owner")
            .state_digest,
        run.state_digest
    );
    assert_eq!(
        server
            .received_requests()
            .await
            .expect("actual local requests")
            .len(),
        1
    );
    server.verify().await;
    owner.store.close().await;
    Ok(())
}

// The original non-exact occurrence is created only through the explicit
// legacy qualification fixture. Ordinary production PQ admission is unchanged.
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn legacy_pon_recovery_uses_retained_packet_after_reopen_and_checks_post_read_owner()
-> TestResult {
    use super::super::AgentdAutomationEffectReconcileOutcome;
    use super::super::AgentdError;
    use super::super::AgentdProviderEffectAdapter;
    use super::super::HttpAuthorizedEffectDriver;
    use super::super::original_tests::Fixture;
    use super::super::original_tests::WIRE;
    use super::super::original_tests::effect_intent;
    use super::super::original_tests::open_http_effect_host;
    use super::super::original_tests::prepare_effect;
    use super::super::original_tests::signed_final_use;
    use codex_hepta_automation::AuthorizedEffectExecutionRequest;
    use codex_hepta_automation::AutomationStore;
    use codex_hepta_automation::TaskFlowReconcileOutcome;
    use codex_hepta_automation::TaskFlowStepObservation;
    use std::sync::atomic::AtomicUsize;
    use std::sync::atomic::Ordering;
    use wiremock::MockServer;

    let owner = Fixture::new().await?;
    let now = crate::authbus_ingress::now_ms()?;
    let scope = Sha256Digest::for_bytes(b"provider-fixture-scope");
    let intent = effect_intent(&scope);
    let fence = prepare_effect(&owner, now, &intent).await?;
    let server = MockServer::start().await;
    let (mut host, signer, _) = open_http_effect_host(&owner, &server, &scope)?;
    let (_native, adapter) = fixture(Duration::from_secs(3))?;
    host.adapter = AgentdProviderEffectAdapter::Pon(adapter);
    let grant = signed_final_use(&intent, now, &signer)?;
    let binding = intent.final_use_binding()?;
    let key = ProviderEffectKey::for_operation(
        "provider/fixture-v1",
        &intent.run_id,
        &intent.step_id,
    )
    .map_err(|error| io::Error::other(format!("legacy fixture key: {error:?}")))?;
    let mut driver = HttpAuthorizedEffectDriver {
        adapter: host.adapter.clone(),
        provider_scope: host.provider_scope.clone(),
        destination_id: host.destination_id.clone(),
    };
    let dispatched = owner
        .store
        .execute_authorized_taskflow_effect_retaining_wire(
            &host.authority,
            &mut driver,
            AuthorizedEffectExecutionRequest {
                intent: &intent,
                wire_payload: WIRE,
                fence: &fence,
                command_id: "legacy-pon-original-wire",
                now_ms: now + 5,
            },
            &grant,
            &binding,
        )
        .await?;
    assert_eq!(
        dispatched.observation,
        Some(TaskFlowStepObservation::Indeterminate)
    );
    owner.store.close().await;
    let reopened = AutomationStore::open(&owner.identity.layout).await?;
    let pending = reopened
        .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
        .await?
        .expect("original legacy occurrence survives reopen");
    assert!(!pending.exact_recovery);
    assert_eq!(pending.provider_effect_key.as_ref(), Some(&key));
    assert_eq!(
        reopened
            .authorized_taskflow_effect_wire_payload(&pending)
            .await?
            .as_deref(),
        Some(WIRE)
    );
    let run = reopened
        .taskflow_run(&intent.run_id)
        .await?
        .expect("same original owner");
    let calls = AtomicUsize::new(0);
    let boundary = || {
        if calls.fetch_add(1, Ordering::SeqCst) == 0 {
            Ok(())
        } else {
            Err(AgentdError::GenerationFenced(
                "legacy owner changed during external read".into(),
            ))
        }
    };
    assert!(matches!(
        host.reconcile_at_boundary(
            &reopened,
            &intent.run_id,
            &intent.step_id,
            intent.attempt,
            now + 6,
            &boundary,
        )
        .await,
        Err(AgentdError::GenerationFenced(_))
    ));
    assert_eq!(calls.load(Ordering::SeqCst), 2);
    assert_eq!(
        reopened
            .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
            .await?
            .expect("same occurrence after refused observation"),
        pending
    );
    assert_eq!(
        reopened
            .taskflow_run(&intent.run_id)
            .await?
            .expect("same owner after refused observation")
            .state_digest,
        run.state_digest
    );

    let recovered = host
        .reconcile(
            &reopened,
            &intent.run_id,
            &intent.step_id,
            intent.attempt,
            now + 7,
        )
        .await?;
    let AgentdAutomationEffectReconcileOutcome::Observed { receipt, chain } = recovered else {
        panic!("retained original packet did not recover its existing occurrence");
    };
    assert_eq!(
        receipt.final_outcome,
        Some(TaskFlowReconcileOutcome::Succeeded)
    );
    let chain = chain.expect("current native read is bound to the retained packet");
    assert_eq!(chain.provider_effect_key.as_deref(), Some(key.as_str()));
    assert_eq!(
        chain.payload_sha256.as_deref(),
        Some(intent.payload_digest.as_str())
    );
    assert!(chain.accepted_task.is_none());
    let settled = reopened
        .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
        .await?
        .expect("same legacy occurrence after recovery");
    assert!(!settled.exact_recovery);
    assert_eq!(settled.owner_agent_id, pending.owner_agent_id);
    assert_eq!(settled.provider_effect_key, pending.provider_effect_key);
    assert_eq!(settled.payload_digest, pending.payload_digest);
    assert_eq!(
        reopened
            .authorized_taskflow_effect_wire_payload(&settled)
            .await?
            .as_deref(),
        Some(WIRE)
    );
    assert_eq!(host.authority.capacity().expect("capacity").used_nonces, 1);
    assert!(
        server
            .received_requests()
            .await
            .expect("unused HTTP fixture")
            .is_empty()
    );
    reopened.close().await;
    Ok(())
}
