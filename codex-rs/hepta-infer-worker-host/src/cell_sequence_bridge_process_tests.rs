//! Actual typed Worker recovery after SIGKILL in a separate producer process.
//! Consumer uses the same executable; power-loss and cross-build cases are outside this test.
use super::*;
use serde_json::Value;
use serde_json::json;
use std::io::Write;
use std::os::unix::process::ExitStatusExt;
use std::path::Path;
use std::process::Stdio;
use tokio::io::AsyncBufReadExt;
use tokio::io::BufReader;
use tokio::process::Command;

const PHASE_ENV: &str = "HEPTA_TYPED_WORKER_RECOVERY_PHASE";
const ROOT_ENV: &str = "HEPTA_TYPED_WORKER_RECOVERY_ROOT";
const READY: &str = "HEPTA_TYPED_PENDING_READY";

#[derive(Clone, Copy)]
enum KernelCase {
    TemporalV2,
    RoleMixed,
}
#[derive(Clone, Copy)]
enum Phase {
    Produce,
    Recover,
}

fn write_observation(root: &Path, name: &str, value: &Value) -> issuer::Result<()> {
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(root.join(name))?;
    file.write_all(&serde_json::to_vec(value)?)?;
    file.sync_all()?;
    File::open(root)?.sync_all()?;
    Ok(())
}

async fn worker_phase<K: CellKernelV1>(
    root: &Path,
    phase: Phase,
    build: impl FnOnce(&CellSequenceReaderV1<'_>) -> issuer::Result<Vec<CellJournalPartitionV1<K>>>,
    trace: fn(&K::Checkpoint) -> &[i128],
) -> issuer::Result<()> {
    let _runtime = runtime_profile();
    let fixture: Value = serde_json::from_slice(&fs::read(root.join("fixture.json"))?)?;
    let expiry = fixture["expiry"].as_u64().ok_or("fixture expiry")?;
    let mut host = Host {
        root: HostRoot::Retained(root.to_path_buf()),
        key: SigningKey::from_bytes(&[37; 32]),
        now: unix_ms()?,
        context: context(expiry),
    };
    let first = reader(expiry);
    let second = provider(
        sequence(
            identity(FeatureModalityV3::Text),
            vec![0, Q, Q, 0],
            vec![1, 1],
            vec![FeatureCoordinatesV3::default(); 2],
            expiry,
        ),
        /*cap*/ 3,
    );
    let readers = [&first, &second]
        .map(|base| {
            CellSequenceReaderV1::bind(
                base,
                CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
                d("source-frontier"),
            )
        })
        .into_iter()
        .collect::<Result<Vec<_>, _>>()?;
    let table = build(&readers[0])?;
    let make_input = |round: usize| CellStepInputV1 {
        operation_id: id(&format!("process-operation-{round}")),
        scope: table[0].scope.clone(),
        source_frontier: table[0].source_frontier,
        objective_digest: d("objective"),
        ndu_snapshot_digest: d("ndu"),
        monotonic_micros: 10 + round as u64 * 10,
        deadline_micros: 1_000_000,
        observation: readers[round].observation_bytes(),
        candidates: table[0]
            .definition
            .candidates
            .iter()
            .map(|candidate| CellCandidateMaskV1 {
                candidate_id: candidate.candidate_id.clone(),
                allowed: true,
            })
            .collect(),
    };
    let second_input = make_input(1);
    match phase {
        Phase::Produce => {
            let mut run = open_typed_run(&host, table.clone())?;
            dispatch_typed(
                &mut host,
                &mut run,
                &readers[0],
                make_input(0),
                /*round*/ 0,
                /*final_clock*/ 140,
            )
            .await??;
            let committed = run.snapshot(&second_input.scope)?;
            assert_eq!(
                dispatch_typed(
                    &mut host,
                    &mut run,
                    &readers[1],
                    second_input.clone(),
                    /*round*/ 1,
                    /*final_clock*/ 0
                )
                .await?,
                Err(CellSequenceBridgeErrorV1::Cell(
                    CellExecutionError::DeadlineExceeded
                ))
            );
            assert_eq!(run.snapshot(&second_input.scope)?, committed);
            assert_eq!(metrics(&host)?.completed_execution_count(), 2);
            write_observation(
                root,
                "producer.json",
                &json!({
                    "pid": std::process::id(), "request_id": host.context.request_id.to_string(),
                    "snapshot": format!("{committed:?}"), "versions": format!("{:?}",run.version_vector()),
                    "sibling": format!("{:?}",run.snapshot(&table[1].scope)?),
                    "control_sha256": Digest32::of_bytes(&fs::read(root.join("control"))?).to_string(),
                    "metrics_sha256": Digest32::of_bytes(&fs::read(root.join("metrics"))?).to_string(),
                    "completed_executions": 2,
                }),
            )?;
            println!("{READY}");
            std::io::stdout().flush()?;
            // Keep the Cell owner and its locks alive until the parent kills this process.
            std::future::pending::<()>().await;
            drop(run);
        }
        Phase::Recover => {
            for name in ["control", "metrics", "cell-journal", "cell-witness"] {
                assert!(root.join(name).is_file(), "missing durable file {name}");
            }
            let previous: Value = serde_json::from_slice(&fs::read(root.join("producer.json"))?)?;
            assert_ne!(previous["pid"], json!(std::process::id()));
            host.context.request_id =
                id(previous["request_id"].as_str().ok_or("request identity")?);
            host.context.reservation_id = id("typed-reservation-1");
            host.context.scope_digest = second_input.scope.digest();
            host.context.ndu_snapshot_digest = second_input.ndu_snapshot_digest;
            let control_before = fs::read(root.join("control"))?;
            let metrics_before = fs::read(root.join("metrics"))?;
            assert_eq!(
                previous["control_sha256"],
                json!(Digest32::of_bytes(&control_before).to_string())
            );
            assert_eq!(
                previous["metrics_sha256"],
                json!(Digest32::of_bytes(&metrics_before).to_string())
            );
            let (authorizer, listener) = issuer::endpoint(root).await?;
            let caller = open_host(authorizer, &host)?;
            let control = host.control();
            let mut run = open_typed_run(&host, table.clone())?;
            assert_eq!(
                previous["snapshot"],
                json!(format!("{:?}", run.snapshot(&second_input.scope)?))
            );
            assert_eq!(
                previous["versions"],
                json!(format!("{:?}", run.version_vector()))
            );
            let receipt = caller.recover_cell_step_with_kernel(
                &mut run,
                &readers[1],
                &host.context,
                &control,
                second_input.clone(),
                || 200,
            )?;
            assert_eq!(
                receipt.representation.drive_q24,
                vec![5_592_405, 0, 0, 0, 0]
            );
            assert_eq!(receipt.cost.queue_age_micros, 20);
            let saved = run.snapshot(&second_input.scope)?;
            let checkpoint = saved.checkpoint.as_ref().expect("typed checkpoint");
            let fraction = 1_i128 << 37;
            let expected = (86_400_000_000_i128 * 10_485_760 * fraction
                + 10_i128 * 5_592_405 * fraction)
                / (86_400_000_000_i128 + 10);
            assert_ne!(expected % fraction, 0);
            assert_eq!(trace(checkpoint), &[expected, 0, 0, 0, 0]);
            assert_eq!(checkpoint.sequence(), 2);
            assert_eq!(
                previous["sibling"],
                json!(format!("{:?}", run.snapshot(&table[1].scope)?))
            );
            assert_eq!(
                caller.recover_cell_step_with_kernel(
                    &mut run,
                    &readers[1],
                    &host.context,
                    &control,
                    second_input.clone(),
                    || panic!("completed retry must not sample the clock")
                )?,
                receipt
            );
            assert!(
                tokio::time::timeout(Duration::from_millis(50), listener.accept())
                    .await
                    .is_err()
            );
            drop(caller);
            drop(control);
            assert_eq!(fs::read(root.join("control"))?, control_before);
            assert_eq!(fs::read(root.join("metrics"))?, metrics_before);
            assert_eq!(metrics(&host)?.completed_execution_count(), 2);
            drop(run);
            let reopened = open_typed_run(&host, table)?;
            assert_eq!(reopened.snapshot(&second_input.scope)?, saved);
            write_observation(
                root,
                "consumer.json",
                &json!({
                    "pid":std::process::id(),"producer_pid":previous["pid"],"q61":expected.to_string(),
                    "q61_low_bits":(expected % fraction).to_string(),"sequence":2,"completed_executions":2,
                    "new_issuer_contacts":0,"control_bytes_unchanged":true,"metrics_bytes_unchanged":true,
                    "sibling_unchanged":true,
                }),
            )?;
        }
    }
    Ok(())
}

async fn process_case(kind: KernelCase, qualified_name: &str) -> issuer::Result<()> {
    if let Ok(phase) = std::env::var(PHASE_ENV) {
        let root = std::path::PathBuf::from(std::env::var(ROOT_ENV)?);
        let phase = match phase.as_str() {
            "produce" => Phase::Produce,
            "recover" => Phase::Recover,
            _ => return Err("unknown recovery phase".into()),
        };
        return match kind {
            KernelCase::TemporalV2 => {
                worker_phase(
                    &root,
                    phase,
                    |reader| Ok(temporal_table(reader)),
                    |state| state.trace_q61(),
                )
                .await
            }
            KernelCase::RoleMixed => {
                worker_phase(&root, phase, mixed_role_table, |state| {
                    let CellMixedCheckpointV1::TemporalV2(state) = state else {
                        panic!("expected Temporal V2");
                    };
                    state.trace_q61()
                })
                .await
            }
        };
    }
    let root = tempfile::tempdir()?;
    write_observation(
        root.path(),
        "fixture.json",
        &json!({"expiry":unix_ms()? + 300_000}),
    )?;
    let executable = std::env::current_exe()?;
    let (_, test_name) = qualified_name
        .split_once("::")
        .ok_or("qualified test name")?;
    let mut producer = Command::new(&executable)
        .args(["--exact", test_name, "--nocapture", "--test-threads=1"])
        .env(PHASE_ENV, "produce")
        .env(ROOT_ENV, root.path())
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .kill_on_drop(true)
        .spawn()?;
    let producer_pid = producer.id().ok_or("producer process identity")?;
    let mut lines = BufReader::new(producer.stdout.take().ok_or("producer stdout")?).lines();
    tokio::time::timeout(Duration::from_secs(30), async {
        while let Some(line) = lines.next_line().await? {
            if line.ends_with(READY) {
                return Ok::<(), std::io::Error>(());
            }
        }
        Err(std::io::Error::other(
            "producer exited before durable boundary",
        ))
    })
    .await??;
    let producer_bytes = fs::read(root.path().join("producer.json"))?;
    let observed: Value = serde_json::from_slice(&producer_bytes)?;
    assert_eq!(observed["pid"], json!(producer_pid));
    producer.kill().await?;
    assert_eq!(producer.wait().await?.signal(), Some(9));
    let consumer = Command::new(executable)
        .args(["--exact", test_name, "--nocapture", "--test-threads=1"])
        .env(PHASE_ENV, "recover")
        .env(ROOT_ENV, root.path())
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .kill_on_drop(true)
        .spawn()?;
    let consumer_pid = consumer.id().ok_or("consumer process identity")?;
    let output =
        tokio::time::timeout(Duration::from_secs(30), consumer.wait_with_output()).await??;
    assert!(
        output.status.success(),
        "consumer failed: stdout={} stderr={}",
        String::from_utf8_lossy(&output.stdout),
        String::from_utf8_lossy(&output.stderr)
    );
    let result: Value = serde_json::from_slice(&fs::read(root.path().join("consumer.json"))?)?;
    assert_eq!(result["pid"], json!(consumer_pid));
    assert_eq!(result["producer_pid"], json!(producer_pid));
    assert_ne!(producer_pid, consumer_pid);
    assert_ne!(consumer_pid, std::process::id());
    assert_eq!(fs::read(root.path().join("producer.json"))?, producer_bytes);
    println!("HEPTA_TYPED_PROCESS_RECOVERY={result}");
    Ok(())
}

#[tokio::test]
async fn temporal_v2_pending_result_recovers_after_sigkill() -> issuer::Result<()> {
    process_case(
        KernelCase::TemporalV2,
        concat!(
            module_path!(),
            "::temporal_v2_pending_result_recovers_after_sigkill"
        ),
    )
    .await
}

#[tokio::test]
async fn role_bound_mixed_v2_pending_result_recovers_after_sigkill() -> issuer::Result<()> {
    process_case(
        KernelCase::RoleMixed,
        concat!(
            module_path!(),
            "::role_bound_mixed_v2_pending_result_recovers_after_sigkill"
        ),
    )
    .await
}
