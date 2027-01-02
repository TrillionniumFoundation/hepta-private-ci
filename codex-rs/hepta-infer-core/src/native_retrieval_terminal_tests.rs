use std::fs;
use std::fs::File;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use pretty_assertions::assert_eq;

use super::*;
use crate::durable_control::native::NativeDispatch;
use crate::durable_control::native::NativeRequest;
use crate::durable_control::native::NativeRunOutput;
use crate::durable_control::native::NativeRunStatus;
use crate::durable_control::tests::journal_bytes;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

struct Directory(PathBuf);

impl Directory {
    fn new() -> TestResult<Self> {
        static NEXT: AtomicU64 = AtomicU64::new(1);
        let pid = std::process::id();
        let sequence = NEXT.fetch_add(1, Ordering::Relaxed);
        let path = std::env::temp_dir().join(format!("hepta-retrieval-terminal-{pid}-{sequence}"));
        fs::create_dir(&path)?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            fs::set_permissions(&path, fs::Permissions::from_mode(0o700))?;
        }
        Ok(Self(path))
    }

    fn journal(&self) -> PathBuf {
        self.0.join("control.journal")
    }
}

impl Drop for Directory {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn request(id: &str) -> NativeRequest {
    NativeRequest {
        request_id: id.to_string(),
        principal_id: "fixture-agent".to_string(),
        worker_generation: 7,
        model: "fixture-model".to_string(),
        payload_digest: digest("payload").to_string(),
    }
}

fn dispatch() -> NativeDispatch {
    NativeDispatch {
        thread_id: "fixture-thread".to_string(),
        model_provider: "fixture-provider".to_string(),
        context_digest: digest("additional-context").to_string(),
        owner_context_digest: Some(digest("published-owner-context").to_string()),
        codex_payload_digest: Some(digest("turn-start").to_string()),
        codex_request_digest: Some(digest("codex-request").to_string()),
        app_server_version: Some("fixture-version".to_string()),
        protocol_id: Some("codex.app-server.v2".to_string()),
        codex_source_admission_digest: Some(digest("codex-source").to_string()),
        codex_home_digest: Some(digest("codex-home").to_string()),
        codex_connection_id: Some(7),
        codex_session_id: Some("fixture-session".to_string()),
        codex_deadline_ms: Some(10_000),
        codex_authority_epoch: Some(3),
        codex_revocation_revision: Some(1),
        codex_revocation_head_sha256: Some(digest("revocation-head").to_string()),
        codex_authority_witness_sha256: Some(digest("authority-witness").to_string()),
    }
}

fn output(status: NativeRunStatus) -> NativeRunOutput {
    NativeRunOutput {
        thread_id: "fixture-thread".to_string(),
        turn_id: "fixture-turn".to_string(),
        model: "fixture-model".to_string(),
        model_provider: "fixture-provider".to_string(),
        status,
        boundary_status: match status {
            NativeRunStatus::Completed => NativeBoundaryStatus::Succeeded,
            NativeRunStatus::Failed => NativeBoundaryStatus::Failed,
            NativeRunStatus::Interrupted => NativeBoundaryStatus::Interrupted,
            NativeRunStatus::Indeterminate => NativeBoundaryStatus::Indeterminate,
        },
        output: "locally observed output".to_string(),
        observed_output_tokens: None,
        terminal_observed: status != NativeRunStatus::Indeterminate,
        stop_reason: None,
        owner_authority: NativeOwnerAuthority::ObservedReady,
        codex_terminal_correlation_digest: (status != NativeRunStatus::Indeterminate)
            .then(|| digest("terminal-correlation").to_string()),
    }
}

fn start(owner: &mut DurableInferenceControl, id: &str) -> TestResult {
    owner.reserve_native(request(id), /*maximum_in_flight*/ 1)?;
    owner.dispatch_native(id, dispatch())?;
    owner.native_started(id, "fixture-turn".to_string())?;
    Ok(())
}

fn selector(owner: &DurableInferenceControl, id: &str) -> TestResult<Digest32> {
    Ok(native_capture_record_digest_v1(
        owner.native_record(id).ok_or("missing fixture record")?,
    )?)
}

#[test]
fn exact_owner_view_survives_reopen_without_appending_or_inventing_usage() -> TestResult {
    let directory = Directory::new()?;
    let path = directory.journal();
    let mut owner = DurableInferenceControl::open(&path, /*capacity*/ 4)?;
    start(&mut owner, "one")?;
    let record = owner.settle_native("one", output(NativeRunStatus::Completed))?;
    let selected = selector(&owner, "one")?;
    let original = journal_bytes(&owner.file)?;
    for _ in 0..2 {
        let view = owner.current_native_retrieval_terminal(
            "one",
            selected,
            digest("published-owner-context"),
        )?;
        assert_eq!(
            (
                view.record(),
                view.physical_record_digest(),
                view.owner_context_digest(),
                view.started_revision()
            ),
            (&record, selected, digest("published-owner-context"), 3)
        );
    }
    assert_eq!(journal_bytes(&owner.file)?, original);
    drop(owner);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 4)?;
    let view = reopened.current_native_retrieval_terminal(
        "one",
        selected,
        digest("published-owner-context"),
    )?;
    assert_eq!((view.record(), view.started_revision()), (&record, 3));
    assert_eq!(
        view.record()
            .observation
            .as_ref()
            .unwrap()
            .observed_output_tokens,
        None
    );
    assert_eq!(journal_bytes(&reopened.file)?, original);
    Ok(())
}

#[test]
fn terminal_backfilled_turn_id_does_not_invent_a_started_event() -> TestResult {
    let directory = Directory::new()?;
    let path = directory.journal();
    let mut owner = DurableInferenceControl::open(&path, /*capacity*/ 4)?;
    owner.reserve_native(request("one"), /*maximum_in_flight*/ 1)?;
    owner.dispatch_native("one", dispatch())?;
    let record = owner.settle_native("one", output(NativeRunStatus::Completed))?;
    assert_eq!(record.turn_id.as_deref(), Some("fixture-turn"));
    let selected = selector(&owner, "one")?;
    let original = journal_bytes(&owner.file)?;
    assert_eq!(
        owner
            .current_native_retrieval_terminal("one", selected, digest("published-owner-context"))
            .unwrap_err(),
        Error::TerminalObservationMissing
    );
    drop(owner);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 4)?;
    assert_eq!(
        reopened
            .current_native_retrieval_terminal("one", selected, digest("published-owner-context"))
            .unwrap_err(),
        Error::TerminalObservationMissing
    );
    assert_eq!(journal_bytes(&reopened.file)?, original);
    Ok(())
}

#[test]
fn stale_record_and_foreign_context_selectors_are_rejected_after_real_usage_refinement()
-> TestResult {
    let directory = Directory::new()?;
    let path = directory.journal();
    let mut owner = DurableInferenceControl::open(&path, /*capacity*/ 4)?;
    start(&mut owner, "one")?;
    owner.settle_native("one", output(NativeRunStatus::Completed))?;
    let prior = selector(&owner, "one")?;
    let mut refined = output(NativeRunStatus::Completed);
    refined.observed_output_tokens = Some(9);
    let current = owner.settle_native("one", refined)?;
    let selected = selector(&owner, "one")?;
    assert_ne!(prior, selected);
    let original = journal_bytes(&owner.file)?;
    assert_eq!(
        owner
            .current_native_retrieval_terminal("one", prior, digest("published-owner-context"))
            .unwrap_err(),
        Error::Conflict
    );
    assert_eq!(
        owner
            .current_native_retrieval_terminal("one", selected, digest("another-owner-context"))
            .unwrap_err(),
        Error::AssignmentMismatch
    );
    assert_eq!(
        owner
            .current_native_retrieval_terminal(
                "absent",
                selected,
                digest("published-owner-context")
            )
            .unwrap_err(),
        Error::RequestNotFound
    );
    assert_eq!(
        owner
            .current_native_retrieval_terminal("one", selected, digest("published-owner-context"))?
            .record(),
        &current
    );
    assert_eq!(journal_bytes(&owner.file)?, original);
    Ok(())
}

#[test]
fn missing_terminal_context_and_owner_authority_remain_ineligible() -> TestResult {
    for scenario in [
        "running",
        "indeterminate",
        "unverified",
        "lost",
        "missing-owner-context",
        "historical-frontier",
    ] {
        let directory = Directory::new()?;
        let path = directory.journal();
        let mut owner = DurableInferenceControl::open(&path, /*capacity*/ 4)?;
        owner.reserve_native(request("one"), /*maximum_in_flight*/ 1)?;
        let mut binding = dispatch();
        if scenario == "missing-owner-context" {
            binding.owner_context_digest = None;
        }
        if scenario == "historical-frontier" {
            binding.codex_authority_epoch = None;
            binding.codex_revocation_revision = None;
            binding.codex_revocation_head_sha256 = None;
        }
        owner.dispatch_native("one", binding)?;
        owner.native_started("one", "fixture-turn".to_string())?;
        if scenario != "running" {
            let mut observed = output(if scenario == "indeterminate" {
                NativeRunStatus::Indeterminate
            } else {
                NativeRunStatus::Completed
            });
            if scenario == "unverified" {
                observed.owner_authority = NativeOwnerAuthority::Unverified;
            }
            if scenario == "lost" {
                observed.owner_authority = NativeOwnerAuthority::Lost {
                    reason: "owner moved".to_string(),
                };
            }
            owner.settle_native("one", observed)?;
        }
        let original = journal_bytes(&owner.file)?;
        assert_eq!(
            owner
                .current_native_retrieval_terminal(
                    "one",
                    selector(&owner, "one")?,
                    digest("published-owner-context")
                )
                .unwrap_err(),
            Error::TerminalObservationMissing
        );
        assert_eq!(journal_bytes(&owner.file)?, original);
    }
    Ok(())
}

#[test]
fn failure_and_cancelled_completion_keep_their_actual_terminal_status() -> TestResult {
    for status in [NativeRunStatus::Failed, NativeRunStatus::Completed] {
        let directory = Directory::new()?;
        let mut owner = DurableInferenceControl::open(directory.journal(), /*capacity*/ 4)?;
        start(&mut owner, "one")?;
        if status == NativeRunStatus::Completed {
            owner.cancel_native("one")?;
        }
        let record = owner.settle_native("one", output(status))?;
        let view = owner.current_native_retrieval_terminal(
            "one",
            selector(&owner, "one")?,
            digest("published-owner-context"),
        )?;
        assert_eq!(view.record(), &record);
        let observed = view.record().observation.as_ref().unwrap();
        assert!(!observed.succeeded());
        assert_eq!(
            (observed.status, observed.observed_output_tokens),
            (status, None)
        );
    }
    Ok(())
}

#[test]
fn failed_started_append_never_publishes_the_derived_index_and_poisoned_reads_fail() -> TestResult {
    let directory = Directory::new()?;
    let path = directory.journal();
    let mut owner = DurableInferenceControl::open(&path, /*capacity*/ 4)?;
    start(&mut owner, "complete")?;
    owner.settle_native("complete", output(NativeRunStatus::Completed))?;
    let complete = selector(&owner, "complete")?;
    owner.reserve_native(request("pending"), /*maximum_in_flight*/ 1)?;
    owner.dispatch_native("pending", dispatch())?;
    let original = journal_bytes(&owner.file)?;
    // Keep the original exclusive descriptor alive while forcing a real write
    // failure through a read-only descriptor, without changing journal bytes.
    let writable = std::mem::replace(&mut owner.file, File::open(&path)?);
    assert!(matches!(
        owner.native_started("pending", "fixture-turn".to_string()),
        Err(Error::Io(_))
    ));
    assert_eq!(
        owner
            .current_native_retrieval_terminal(
                "complete",
                complete,
                digest("published-owner-context")
            )
            .unwrap_err(),
        Error::WriterUnavailable
    );
    assert!(!owner.native.started_revisions.contains_key("pending"));
    assert_eq!(journal_bytes(&writable)?, original);
    owner.file = writable;
    drop(owner);
    let mut reopened = DurableInferenceControl::open(&path, /*capacity*/ 4)?;
    reopened.settle_native("pending", output(NativeRunStatus::Completed))?;
    assert_eq!(
        reopened
            .current_native_retrieval_terminal(
                "pending",
                selector(&reopened, "pending")?,
                digest("published-owner-context")
            )
            .unwrap_err(),
        Error::TerminalObservationMissing
    );
    assert_eq!(
        reopened
            .current_native_retrieval_terminal(
                "complete",
                complete,
                digest("published-owner-context")
            )?
            .started_revision(),
        3
    );
    Ok(())
}

#[test]
fn both_checkpoint_formats_preserve_actual_started_proof_without_inventing_it() -> TestResult {
    for actually_started in [false, true] {
        let directory = Directory::new()?;
        let path = directory.journal();
        let mut owner = DurableInferenceControl::open(&path, /*capacity*/ 4)?;
        owner.append(&"\n".repeat(/*n*/ 8192))?;
        owner.reserve_native(request("one"), /*maximum_in_flight*/ 1)?;
        owner.dispatch_native("one", dispatch())?;
        if actually_started {
            owner.native_started("one", "fixture-turn".to_string())?;
        }
        let record = owner.settle_native("one", output(NativeRunStatus::Completed))?;
        let selected = selector(&owner, "one")?;
        for archive in [false, true] {
            if archive {
                owner.compact_native_journal()?;
            } else {
                owner.compact_journal()?;
            }
            drop(owner);
            owner = DurableInferenceControl::open(&path, /*capacity*/ 4)?;
            assert_eq!(owner.native_record("one"), Some(&record));
            let before = journal_bytes(&owner.file)?;
            assert_eq!(
                owner
                    .current_native_retrieval_terminal(
                        "one",
                        selected,
                        digest("published-owner-context"),
                    )
                    .map(|view| view.started_revision()),
                if actually_started {
                    Ok(3)
                } else {
                    Err(Error::TerminalObservationMissing)
                },
            );
            assert_eq!(journal_bytes(&owner.file)?, before);
        }
    }
    Ok(())
}
