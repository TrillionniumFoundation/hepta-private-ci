use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use pretty_assertions::assert_eq;

use super::*;
use crate::durable_control::capture::native_capture_record_digest_v1;
use crate::durable_control::native::NativeBoundaryStatus;
use crate::durable_control::native::NativeDispatch;
use crate::durable_control::native::NativeOwnerAuthority;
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
        let path = std::env::temp_dir().join(format!("hepta-retrieval-selector-{pid}-{sequence}"));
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

fn ack_selector() -> NativeRetrievalAssignmentSelectorV1 {
    let owner = "fixture-agent";
    let publication = digest("owner-publication");
    let mut identity = b"hepta.agentd.retrieval-assignment.v2".to_vec();
    identity.extend_from_slice(&(owner.len() as u64).to_be_bytes());
    identity.extend_from_slice(owner.as_bytes());
    identity.extend_from_slice(&7_u64.to_be_bytes());
    identity.extend_from_slice(&3_u64.to_be_bytes());
    identity.extend_from_slice(publication.as_array());
    NativeRetrievalAssignmentSelectorV1 {
        schema_version: 1,
        owner_agent_id: owner.to_string(),
        owner_generation: 7,
        publication_id: publication.to_string(),
        original_request_id: 3,
        ledger_binding_digest: digest("original-retrieval-ledger").to_string(),
        record_id: format!("retrieval-assignment-v2:{}", Digest32::of_bytes(&identity)),
        episode_id: format!("retrieval-episode-v2:3:{publication}"),
        sequence: 1,
        event_digest: digest("assignment-event").to_string(),
        predecessor_chain_digest: Digest32::ZERO.to_string(),
        chain_digest: digest("assignment-chain").to_string(),
        context_exposed: true,
        published_context_digest: Some(digest("published-owner-context").to_string()),
    }
}

fn prepare(owner: &mut DurableInferenceControl, id: &str) -> TestResult<NativePreEffectAbortToken> {
    owner.reserve_native(request(id), 1)?;
    Ok(owner
        .dispatch_native_with_pre_effect_abort(id, dispatch())?
        .1)
}

fn physical(owner: &DurableInferenceControl, id: &str) -> TestResult<Digest32> {
    Ok(native_capture_record_digest_v1(
        owner.native_record(id).ok_or("missing request")?,
    )?)
}

#[test]
fn original_selector_and_real_started_terminal_survive_reopen_without_writes() -> TestResult {
    let directory = Directory::new()?;
    let path = directory.journal();
    let mut owner = DurableInferenceControl::open(&path, 4)?;
    let token = prepare(&mut owner, "one")?;
    let binding = owner.retain_native_retrieval_selector(&token, ack_selector())?;
    assert_eq!(owner.native_record("one").ok_or("missing")?.revision, 2);
    owner.native_started("one", "fixture-turn".to_string())?;
    owner.settle_native("one", output(NativeRunStatus::Completed))?;
    let record_digest = physical(&owner, "one")?;
    let original = journal_bytes(&owner.file)?;
    let view = owner.current_native_retrieval_assignment_terminal("one", record_digest, binding)?;
    assert_eq!(view.selector(), &ack_selector());
    assert_eq!(view.terminal().started_revision(), 3);
    assert_eq!(
        view.terminal()
            .record()
            .observation
            .as_ref()
            .ok_or("missing output")?
            .observed_output_tokens,
        None
    );
    assert_eq!(view.binding_digest(), binding);
    drop(view);
    drop(owner);
    let reopened = DurableInferenceControl::open(&path, 4)?;
    assert_eq!(
        reopened.native_retrieval_selector_binding_digest("one")?,
        binding
    );
    assert_eq!(
        reopened
            .current_native_retrieval_assignment_terminal("one", record_digest, binding)?
            .selector(),
        &ack_selector()
    );
    assert_eq!(journal_bytes(&reopened.file)?, original);
    Ok(())
}

#[test]
fn exact_binding_retry_is_read_only_different_selector_cannot_replace_it_and_abort_stays_valid()
-> TestResult {
    let directory = Directory::new()?;
    let path = directory.journal();
    let mut owner = DurableInferenceControl::open(&path, 4)?;
    let token = prepare(&mut owner, "one")?;
    let binding = owner.retain_native_retrieval_selector(&token, ack_selector())?;
    let original = journal_bytes(&owner.file)?;
    assert_eq!(
        owner.retain_native_retrieval_selector(&token, ack_selector())?,
        binding
    );
    let mut different = ack_selector();
    different.event_digest = digest("another-event").to_string();
    assert_eq!(
        owner
            .retain_native_retrieval_selector(&token, different)
            .unwrap_err(),
        Error::Conflict
    );
    assert_eq!(journal_bytes(&owner.file)?, original);
    let stopped =
        owner.abort_native_before_effect(token, "cancelled before model dispatch".to_string())?;
    assert_eq!(stopped.state, NativeReservationState::Released);
    assert_eq!(stopped.turn_id, None);
    assert!(
        owner
            .current_native_retrieval_assignment_terminal("one", physical(&owner, "one")?, binding)
            .is_err()
    );
    Ok(())
}

#[test]
fn two_real_journals_with_equal_request_and_revision_reject_each_others_live_token() -> TestResult {
    let first_directory = Directory::new()?;
    let second_directory = Directory::new()?;
    let mut first = DurableInferenceControl::open(first_directory.journal(), 4)?;
    let mut second = DurableInferenceControl::open(second_directory.journal(), 4)?;
    let first_token = prepare(&mut first, "same")?;
    let second_token = prepare(&mut second, "same")?;
    assert_eq!(first.native_record("same"), second.native_record("same"));
    let original = journal_bytes(&second.file)?;
    assert_eq!(
        second
            .retain_native_retrieval_selector(&first_token, ack_selector())
            .unwrap_err(),
        Error::InvalidTransition
    );
    first.retain_native_retrieval_selector(&first_token, ack_selector())?;
    assert_eq!(
        second
            .abort_native_before_effect(first_token, "foreign".to_string())
            .unwrap_err(),
        Error::InvalidTransition
    );
    assert_eq!(journal_bytes(&second.file)?, original);
    second.abort_native_before_effect(second_token, "same live owner".to_string())?;
    Ok(())
}

#[test]
fn reopening_never_revives_the_old_pre_effect_token_even_when_the_record_is_unchanged() -> TestResult
{
    let directory = Directory::new()?;
    let path = directory.journal();
    let mut owner = DurableInferenceControl::open(&path, 4)?;
    let token = prepare(&mut owner, "one")?;
    let original = journal_bytes(&owner.file)?;
    drop(owner);
    let mut reopened = DurableInferenceControl::open(&path, 4)?;
    assert_eq!(
        reopened
            .retain_native_retrieval_selector(&token, ack_selector())
            .unwrap_err(),
        Error::InvalidTransition
    );
    assert_eq!(
        reopened
            .abort_native_before_effect(token, "old process".to_string())
            .unwrap_err(),
        Error::InvalidTransition
    );
    assert_eq!(journal_bytes(&reopened.file)?, original);
    Ok(())
}

#[test]
fn wrong_owner_generation_publication_or_context_never_persists_a_selector() -> TestResult {
    let directory = Directory::new()?;
    let path = directory.journal();
    let mut owner = DurableInferenceControl::open(&path, 4)?;
    let token = prepare(&mut owner, "one")?;
    let original = journal_bytes(&owner.file)?;
    let mut variants = Vec::new();
    let mut value = ack_selector();
    value.owner_agent_id = "another-agent".to_string();
    variants.push(value);
    let mut value = ack_selector();
    value.owner_generation += 1;
    variants.push(value);
    let mut value = ack_selector();
    value.original_request_id += 1;
    variants.push(value);
    let mut value = ack_selector();
    value.published_context_digest = Some(digest("wrong-context").to_string());
    variants.push(value);
    let mut value = ack_selector();
    value.sequence = 2;
    variants.push(value);
    let mut value = ack_selector();
    value.schema_version = 2;
    variants.push(value);
    for value in variants {
        assert!(
            owner
                .retain_native_retrieval_selector(&token, value)
                .is_err()
        );
    }
    assert!(
        owner
            .native_retrieval_selector_binding_digest("one")
            .is_err()
    );
    assert_eq!(journal_bytes(&owner.file)?, original);
    Ok(())
}

#[test]
fn started_or_observed_records_cannot_acquire_a_late_selector_and_observe_does_not_prove_started()
-> TestResult {
    let directory = Directory::new()?;
    let mut owner = DurableInferenceControl::open(directory.journal(), 4)?;
    let token = prepare(&mut owner, "observed")?;
    let binding = owner.retain_native_retrieval_selector(&token, ack_selector())?;
    owner.settle_native("observed", output(NativeRunStatus::Completed))?;
    assert!(
        owner
            .retain_native_retrieval_selector(&token, ack_selector())
            .is_err()
    );
    assert_eq!(
        owner
            .current_native_retrieval_assignment_terminal(
                "observed",
                physical(&owner, "observed")?,
                binding
            )
            .unwrap_err(),
        Error::TerminalObservationMissing
    );
    let token = prepare(&mut owner, "started")?;
    owner.native_started("started", "fixture-turn".to_string())?;
    assert_eq!(
        owner
            .retain_native_retrieval_selector(&token, ack_selector())
            .unwrap_err(),
        Error::InvalidTransition
    );
    Ok(())
}

#[test]
fn failed_binding_append_poisons_writer_without_publishing_the_derived_index() -> TestResult {
    let directory = Directory::new()?;
    let path = directory.journal();
    let mut owner = DurableInferenceControl::open(&path, 4)?;
    let token = prepare(&mut owner, "one")?;
    let original = journal_bytes(&owner.file)?;
    let lock = owner.file.try_clone()?;
    owner.file = File::open(&path)?;
    assert!(
        owner
            .retain_native_retrieval_selector(&token, ack_selector())
            .is_err()
    );
    assert!(owner.poisoned);
    assert!(!owner.retrieval_selectors.records.contains_key("one"));
    assert_eq!(journal_bytes(&lock)?, original);
    drop(owner);
    drop(lock);
    let reopened = DurableInferenceControl::open(&path, 4)?;
    assert!(
        reopened
            .native_retrieval_selector_binding_digest("one")
            .is_err()
    );
    Ok(())
}

#[test]
fn replay_rejects_late_binding_and_explicit_new_codec_is_not_a_legacy_native_event() -> TestResult {
    let directory = Directory::new()?;
    let path = directory.journal();
    let mut owner = DurableInferenceControl::open(&path, 4)?;
    let _token = prepare(&mut owner, "one")?;
    let binding = NativeRetrievalBindingV1::new(
        owner.native_record("one").ok_or("missing")?,
        ack_selector(),
    )?;
    let json = serde_json::to_string(&binding)?;
    let line = format!("{JOURNAL_PREFIX}{json}\n");
    assert!(super::super::decode_event(line.trim_end()).is_err());
    owner.native_started("one", "fixture-turn".to_string())?;
    drop(owner);
    OpenOptions::new()
        .append(true)
        .open(&path)?
        .write_all(line.as_bytes())?;
    assert!(matches!(
        DurableInferenceControl::open(&path, 4),
        Err(Error::InvalidTransition)
    ));
    Ok(())
}

#[test]
fn empty_ack_remains_unexposed_and_stale_binding_or_physical_digest_is_rejected() -> TestResult {
    let directory = Directory::new()?;
    let mut owner = DurableInferenceControl::open(directory.journal(), 4)?;
    let token = prepare(&mut owner, "one")?;
    let mut empty = ack_selector();
    empty.context_exposed = false;
    empty.published_context_digest = None;
    let binding = owner.retain_native_retrieval_selector(&token, empty)?;
    owner.native_started("one", "fixture-turn".to_string())?;
    owner.settle_native("one", output(NativeRunStatus::Failed))?;
    let record = physical(&owner, "one")?;
    let view = owner.current_native_retrieval_assignment_terminal("one", record, binding)?;
    assert!(!view.selector().context_exposed);
    assert_eq!(view.selector().published_context_digest, None);
    assert_eq!(
        view.terminal()
            .record()
            .observation
            .as_ref()
            .ok_or("output")?
            .status,
        NativeRunStatus::Failed
    );
    assert!(
        owner
            .current_native_retrieval_assignment_terminal("one", digest("stale-record"), binding)
            .is_err()
    );
    assert!(
        owner
            .current_native_retrieval_assignment_terminal("one", record, digest("stale-binding"))
            .is_err()
    );
    Ok(())
}

#[test]
fn maximum_original_native_identity_and_integer_bounds_keep_exact_legacy_binding_bytes()
-> TestResult {
    let directory = Directory::new()?;
    let mut owner = DurableInferenceControl::open(directory.journal(), 4)?;
    let request_id = "r".repeat(128);
    let principal = "a".repeat(128);
    let mut native = request(&request_id);
    native.principal_id = principal.clone();
    native.worker_generation = u64::MAX;
    owner.reserve_native(native, 1)?;
    let token = owner
        .dispatch_native_with_pre_effect_abort(&request_id, dispatch())?
        .1;
    let mut selector = ack_selector();
    selector.owner_agent_id = principal.clone();
    selector.owner_generation = u64::MAX;
    selector.original_request_id = u64::MAX;
    selector.sequence = u64::MAX;
    selector.predecessor_chain_digest = digest("earlier-assignment-chain").to_string();
    selector.episode_id = format!(
        "retrieval-episode-v2:{}:{}",
        u64::MAX,
        selector.publication_id,
    );
    let publication: Digest32 = selector.publication_id.parse()?;
    let mut identity = b"hepta.agentd.retrieval-assignment.v2".to_vec();
    identity.extend_from_slice(&(principal.len() as u64).to_be_bytes());
    identity.extend_from_slice(principal.as_bytes());
    identity.extend_from_slice(&u64::MAX.to_be_bytes());
    identity.extend_from_slice(&u64::MAX.to_be_bytes());
    identity.extend_from_slice(publication.as_array());
    selector.record_id = format!("retrieval-assignment-v2:{}", Digest32::of_bytes(&identity));
    let binding = NativeRetrievalBindingV1::new(
        owner
            .native_record(&request_id)
            .ok_or("missing original request")?,
        selector.clone(),
    )?;
    let original_json = serde_json::to_vec(&binding)?;
    assert!(original_json.len() < 4096);
    let mut original_bytes = b"hepta.native.retrieval-selector-binding.v1\0".to_vec();
    original_bytes.extend_from_slice(&original_json);
    let expected = Digest32::of_bytes(&original_bytes);
    assert_eq!(binding.digest()?, expected);
    assert_eq!(
        owner.retain_native_retrieval_selector(&token, selector)?,
        expected
    );
    owner.abort_native_before_effect(token, "qualified original bound".to_string())?;
    Ok(())
}

#[test]
fn selector_dependency_cut_preserves_live_token_order_and_cold_terminal_readback() -> TestResult {
    let directory = Directory::new()?;
    let path = directory.journal();
    let mut owner = DurableInferenceControl::open(&path, /*capacity*/ 4)?;
    owner.append(&"\n".repeat(/*n*/ 8192))?;
    let token = prepare(&mut owner, "one")?;
    let binding = owner.retain_native_retrieval_selector(&token, ack_selector())?;
    let before = journal_bytes(&owner.file)?;
    let offset = before
        .windows(JOURNAL_PREFIX.len())
        .position(|bytes| bytes == JOURNAL_PREFIX.as_bytes())
        .ok_or("missing retained selector")?;
    let receipt = owner.compact_journal()?;
    assert!(receipt.after_bytes < receipt.before_bytes);
    assert!(journal_bytes(&owner.file)?.ends_with(&before[offset..]));
    let compacted = journal_bytes(&owner.file)?;
    assert_eq!(
        owner.retain_native_retrieval_selector(&token, ack_selector())?,
        binding
    );
    assert_eq!(journal_bytes(&owner.file)?, compacted);

    owner.native_started("one", "fixture-turn".to_string())?;
    let record = owner.settle_native("one", output(NativeRunStatus::Completed))?;
    let selected = physical(&owner, "one")?;
    owner.compact_journal()?;
    let before_archive = journal_bytes(&owner.file)?;
    let entries = fs::read_dir(&directory.0)?
        .map(|entry| entry.map(|entry| entry.file_name()))
        .collect::<Result<std::collections::BTreeSet<_>, _>>()?;
    assert_eq!(
        owner.compact_native_journal(),
        Err(Error::InvalidTransition)
    );
    assert_eq!(journal_bytes(&owner.file)?, before_archive);
    assert_eq!(
        fs::read_dir(&directory.0)?
            .map(|entry| entry.map(|entry| entry.file_name()))
            .collect::<Result<std::collections::BTreeSet<_>, _>>()?,
        entries,
    );
    drop(owner);

    let mut reopened = DurableInferenceControl::open(&path, /*capacity*/ 4)?;
    assert_eq!(reopened.native_record("one"), Some(&record));
    let view = reopened.current_native_retrieval_assignment_terminal("one", selected, binding)?;
    assert_eq!(view.selector(), &ack_selector());
    assert_eq!(view.terminal().started_revision(), 3);
    assert_eq!(view.binding_digest(), binding);
    drop(view);
    assert_eq!(
        reopened.retain_native_retrieval_selector(&token, ack_selector()),
        Err(Error::InvalidTransition),
    );
    assert_eq!(journal_bytes(&reopened.file)?, before_archive);
    Ok(())
}
