//! Real subprocess and authority-boundary tests with an explicitly fake reader.
//! The separate ignored test uses a pinned pretrained checkpoint in hosted CI.
use super::*;
use anyhow::Context;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::collections::BTreeSet;

const READER: &str = r#"
import hashlib, json, sys
from pathlib import Path
raw = Path(sys.argv[1]).read_bytes()
j = json.loads(raw)
payload = (Path(sys.argv[2]) / 'adapter.safetensors').read_bytes()
assert hashlib.sha256(payload).hexdigest() == j['payload_digest']
answer = 'fixture prediction, not a pretrained answer'
out = dict(schema='hepta.memory-serving.observation.v1', job_digest=hashlib.sha256(raw).hexdigest(),
    payload_digest=j['payload_digest'], selection_digest=j['selection_digest'],
    qualification_digest=j['qualification_digest'], scope_digest=j['scope_digest'],
    base_digest=j['base_digest'], base_unchanged=True, answer=answer,
    answer_digest=hashlib.sha256(answer.encode()).hexdigest(), input_tokens=12, output_tokens=8,
    prompt_digest=hashlib.sha256(b'fixture prompt').hexdigest())
(Path(sys.argv[2]) / 'observation.json').write_text(json.dumps(out))
"#;

fn digest(name: &str) -> String {
    Digest32::of_bytes(name.as_bytes()).to_string()
}
fn job(process: &MemoryServingProcessV1) -> anyhow::Result<MemoryServingJobV1> {
    Ok(MemoryServingJobV1 {
        schema: "hepta.memory-serving.job.v1",
        request_id: "request.1".into(),
        subject_id: "agent.1".into(),
        destination_id: "node.1".into(),
        route_generation: 7,
        base_digest: digest("base"),
        encoder_digest: digest("encoder"),
        payload_digest: digest("adapter"),
        scope_digest: digest("scope"),
        selection_digest: digest("selected"),
        qualification_digest: digest("qualified"),
        source_support_digest: digest("source"),
        training_job_digest: digest("training-job"),
        trainer_digest: digest("trainer"),
        runtime_digest: process.runtime_digest().to_string(),
        interpreter_digest: process.interpreter_digest().to_string(),
        question: "What was learned?".into(),
        question_time: "2026-10-09T00:00:00Z".into(),
        deadline_unix_millis: now_ms().map_err(anyhow::Error::msg).context("clock")? + 30_000,
    })
}
struct Fixture {
    root: tempfile::TempDir,
    process: MemoryServingProcessV1,
    authority: FinalUseAuthority,
    signed: SignedFinalUseGrant,
    job: MemoryServingJobV1,
}
fn fixture(script: &str) -> anyhow::Result<Fixture> {
    // PATH discovery is confined to test setup, never the product consumer.
    let python = Command::new("python3")
        .args([
            "-c",
            "import os,sys;print(os.path.realpath(sys.executable))",
        ])
        .output()
        .context("Python test prerequisite")?;
    assert!(python.status.success());
    let python = PathBuf::from(
        String::from_utf8(python.stdout)
            .context("Python path")?
            .trim(),
    );
    let root = tempfile::tempdir().context("fixture directory")?;
    for name in [
        "native.py",
        "pretrained.py",
        "requirements.txt",
        "sessions.py",
        "tensor_contract.py",
    ] {
        fs::write(root.path().join(name), b"# fixture only\n").context("fixture source")?;
    }
    let program = root.path().join("serving_worker.py");
    fs::write(&program, script).context("fixture reader")?;
    let scratch = root.path().join("scratch");
    fs::create_dir(&scratch).context("scratch root")?;
    let process = MemoryServingProcessV1::new(MemoryServingProcessConfigV1 {
        interpreter_digest: Digest32::of_bytes(&fs::read(&python).context("interpreter")?),
        python_executable: python,
        code_digest: MemoryServingProcessV1::code_digest(&program)
            .map_err(anyhow::Error::msg)
            .context("code identity")?,
        program,
        model_directory: root.path().to_owned(),
        scratch_root: scratch,
    })
    .map_err(anyhow::Error::msg)
    .context("admitted fixture installation")?;
    let job = job(&process)?;
    let key = SigningKey::from_bytes(&[93; 32]);
    let authority_dir = root.path().join("authority");
    fs::create_dir(&authority_dir).context("authority directory")?;
    use std::os::unix::fs::PermissionsExt;
    fs::set_permissions(&authority_dir, fs::Permissions::from_mode(0o700))
        .context("authority privacy")?;
    let authority = FinalUseAuthority::open_state_dir(
        &authority_dir,
        "fixture-issuer".into(),
        key.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 1,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )
    .context("fixture authority")?;
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "fixture-issuer".into(),
        authority_epoch: 1,
        grant_id: "use.1".into(),
        nonce: [12; 32],
        binding: job
            .binding()
            .map_err(anyhow::Error::msg)
            .context("binding")?,
        not_before_unix_ms: now_ms().map_err(anyhow::Error::msg).context("clock")? - 1,
        expires_at_unix_ms: job.deadline_unix_millis,
    };
    let signature = key
        .sign(&grant.signing_bytes().context("grant bytes")?)
        .to_bytes()
        .to_vec();
    Ok(Fixture {
        root,
        process,
        authority,
        signed: SignedFinalUseGrant { grant, signature },
        job,
    })
}

#[test]
fn actual_subprocess_requires_single_use_and_matching_observation() -> anyhow::Result<()> {
    let f = fixture(READER)?;
    let token = f
        .authority
        .claim(&f.signed, &f.signed.grant.binding)
        .expect("fixture token");
    let result = f
        .process
        .execute(f.job, b"adapter".to_vec(), token, CancellationToken::new())
        .expect("bounded execution");
    assert_eq!(
        result.answer(),
        "fixture prediction, not a pretrained answer"
    );
    assert_eq!(result.usage(), (12, 8));
    assert!(
        f.authority
            .claim(&f.signed, &f.signed.grant.binding)
            .is_err()
    );
    assert_eq!(
        fs::read_dir(f.root.path().join("scratch"))
            .expect("scratch")
            .count(),
        0
    );
    Ok(())
}

#[test]
fn revocation_between_claim_and_spawn_prevents_effect() -> anyhow::Result<()> {
    let f = fixture(READER)?;
    let token = f
        .authority
        .claim(&f.signed, &f.signed.grant.binding)
        .expect("fixture token");
    f.authority
        .update_revocations(FinalUseRevocations {
            authority_epoch: 1,
            revision: 2,
            revoked_grant_ids: BTreeSet::from([f.signed.grant.grant_id.clone()]),
        })
        .expect("current revoke");
    assert!(
        f.process
            .execute(f.job, b"adapter".to_vec(), token, CancellationToken::new())
            .is_err()
    );
    assert_eq!(
        fs::read_dir(f.root.path().join("scratch"))
            .expect("scratch")
            .count(),
        0
    );
    Ok(())
}

#[test]
fn wrong_node_generation_or_selection_cannot_reuse_grant() -> anyhow::Result<()> {
    for field in ["node", "generation", "selection", "question"] {
        let mut f = fixture(READER)?;
        let token = f
            .authority
            .claim(&f.signed, &f.signed.grant.binding)
            .expect("fixture token");
        match field {
            "node" => f.job.destination_id = "node.2".into(),
            "generation" => f.job.route_generation += 1,
            "selection" => f.job.selection_digest = digest("other-selection"),
            "question" => f.job.question = "A different request".into(),
            _ => unreachable!(),
        }
        assert!(
            f.process
                .execute(f.job, b"adapter".to_vec(), token, CancellationToken::new())
                .is_err()
        );
    }
    Ok(())
}

#[test]
fn cancellation_reaps_child_and_missing_completion_cannot_be_success() -> anyhow::Result<()> {
    let f = fixture("import time\ntime.sleep(30)\n")?;
    let token = f
        .authority
        .claim(&f.signed, &f.signed.grant.binding)
        .expect("fixture token");
    let cancel = CancellationToken::new();
    let other = cancel.clone();
    let killer = std::thread::spawn(move || {
        std::thread::sleep(Duration::from_millis(50));
        other.cancel();
    });
    assert!(
        f.process
            .execute(f.job, b"adapter".to_vec(), token, cancel)
            .is_err()
    );
    killer.join().expect("canceller");
    assert_eq!(
        fs::read_dir(f.root.path().join("scratch"))
            .expect("scratch")
            .count(),
        0
    );
    let f = fixture("pass\n")?;
    let token = f
        .authority
        .claim(&f.signed, &f.signed.grant.binding)
        .expect("fixture token");
    assert!(
        f.process
            .execute(f.job, b"adapter".to_vec(), token, CancellationToken::new())
            .is_err()
    );
    Ok(())
}

#[test]
fn changed_dependency_or_payload_rejects_before_execution() -> anyhow::Result<()> {
    let f = fixture(READER)?;
    let token = f
        .authority
        .claim(&f.signed, &f.signed.grant.binding)
        .expect("fixture token");
    fs::write(f.root.path().join("tensor_contract.py"), b"# changed\n").expect("fixture drift");
    assert!(
        f.process
            .execute(f.job, b"adapter".to_vec(), token, CancellationToken::new())
            .is_err()
    );
    let f = fixture(READER)?;
    let token = f
        .authority
        .claim(&f.signed, &f.signed.grant.binding)
        .expect("fixture token");
    assert!(
        f.process
            .execute(
                f.job,
                b"different adapter".to_vec(),
                token,
                CancellationToken::new()
            )
            .is_err()
    );
    Ok(())
}

#[cfg(target_os = "linux")]
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn runtime_retirement_waits_for_the_actual_child_and_rejects_old_generation()
-> anyhow::Result<()> {
    use crate::AgentdError;
    use crate::RuntimeTasks;
    use codex_hepta_types::Generation;

    let f = fixture(
        "import os,sys,time\nfrom pathlib import Path\n(Path(sys.argv[2])/'child-started').write_text(str(os.getpid()))\ntime.sleep(30)\n",
    )?;
    let token = f
        .authority
        .claim(&f.signed, &f.signed.grant.binding)
        .expect("fixture token");
    let cancellation = CancellationToken::new();
    let mut tasks = RuntimeTasks::new(cancellation, Duration::from_secs(2)).expect("runtime host");
    let process = f.process.clone();
    let generation = Generation::new(1).expect("generation");
    let job = f.job;
    tasks
        .spawn_optional_service_generation(
            "memory.serving.fixture",
            generation,
            None,
            move |stop| async move {
                let child_stop = stop.child_token();
                let value = tokio::task::spawn_blocking(move || {
                    process.execute(job, b"adapter".to_vec(), token, child_stop)
                })
                .await
                .map_err(|error| AgentdError::Protocol(error.to_string()))?;
                if stop.is_cancelled() {
                    Ok(())
                } else {
                    value.map(|_| ()).map_err(AgentdError::Protocol)
                }
            },
            || Ok(()),
            || Ok(()),
        )
        .expect("admitted test service");
    let started = Instant::now();
    let pid = loop {
        let marker = fs::read_dir(f.root.path().join("scratch"))
            .expect("scratch")
            .filter_map(Result::ok)
            .map(|entry| entry.path().join("child-started"))
            .find(|path| path.is_file());
        if let Some(marker) = marker {
            break fs::read_to_string(marker).expect("child PID");
        }
        assert!(
            started.elapsed() < Duration::from_secs(5),
            "child did not start"
        );
        tokio::time::sleep(Duration::from_millis(10)).await;
    };
    assert!(Path::new("/proc").join(pid.trim()).exists());
    tasks
        .retire_optional_generation("memory.serving.fixture", generation)
        .await
        .expect("ack after reap");
    assert!(
        !Path::new("/proc").join(pid.trim()).exists(),
        "retirement left a live child"
    );
    assert_eq!(
        fs::read_dir(f.root.path().join("scratch"))
            .expect("scratch")
            .count(),
        0
    );
    assert_eq!(tasks.active_count(), 0);
    assert!(
        tasks
            .spawn_optional_service_generation(
                "memory.serving.fixture",
                generation,
                Some(generation),
                |_| async { Ok(()) },
                || Ok(()),
                || Ok(()),
            )
            .is_err()
    );
    Ok(())
}

#[test]
fn actual_blocking_worker_keeps_the_same_writer_until_child_terminality() -> anyhow::Result<()> {
    use std::fs::OpenOptions;

    let program = format!(
        "import sys, time\nfrom pathlib import Path\ncontrol = Path(sys.argv[1]).parent.parent\n(control / 'writer-ready').write_text('ready')\nwhile not (control / 'writer-release').exists(): time.sleep(0.01)\n{READER}"
    );
    let f = fixture(&program)?;
    let writer_path = f.root.path().join("process-writer.lock");
    let writer = Arc::new(
        OpenOptions::new()
            .create_new(true)
            .read(true)
            .write(true)
            .open(&writer_path)?,
    );
    writer.lock()?;
    let observer = OpenOptions::new()
        .read(true)
        .write(true)
        .open(&writer_path)?;
    let original = Arc::downgrade(&writer);
    let mut process = f.process;
    process
        .retain_process_writer(Arc::clone(&writer))
        .map_err(anyhow::Error::msg)?;
    process
        .retain_process_writer(Arc::clone(&writer))
        .map_err(anyhow::Error::msg)?;
    // Even reopening the same named inode is not the original locked File.
    assert!(
        process
            .retain_process_writer(Arc::new(
                OpenOptions::new()
                    .read(true)
                    .write(true)
                    .open(&writer_path)?
            ))
            .is_err()
    );
    let queued = process.clone();
    let scratch_root = process.config.scratch_root.clone();
    let token = f.authority.claim(&f.signed, &f.signed.grant.binding)?;
    drop(process);
    drop(writer);
    assert!(original.upgrade().is_some());
    assert!(observer.try_lock().is_err());
    let cancel = CancellationToken::new();
    std::thread::scope(|scope| -> anyhow::Result<()> {
        let worker_cancel = cancel.clone();
        let _cancel_on_drop = cancel.clone().drop_guard();
        let worker =
            scope.spawn(move || queued.execute(f.job, b"adapter".to_vec(), token, worker_cancel));
        let end = Instant::now() + Duration::from_secs(/*secs*/ 5);
        while !scratch_root.join("writer-ready").is_file() {
            anyhow::ensure!(Instant::now() < end, "original fixture child did not enter");
            std::thread::sleep(Duration::from_millis(/*millis*/ 5));
        }
        assert!(original.upgrade().is_some());
        assert!(observer.try_lock().is_err());
        fs::write(scratch_root.join("writer-release"), b"release")?;
        let result = worker
            .join()
            .map_err(|_| anyhow::anyhow!("blocking worker panicked"))?
            .map_err(anyhow::Error::msg)?;
        assert_eq!(
            result.answer(),
            "fixture prediction, not a pretrained answer"
        );
        Ok(())
    })?;
    assert!(original.upgrade().is_none());
    observer.try_lock()?;
    Ok(())
}
