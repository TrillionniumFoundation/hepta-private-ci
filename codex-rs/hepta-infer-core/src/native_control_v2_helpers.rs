fn validate_native_request(request: &NativeRequest) -> Result<(), Error> {
    validate_identity(&request.request_id, "native request")?;
    validate_identity(&request.principal_id, "native principal")?;
    validate_digest(&request.payload_digest, "native payload")?;
    if request.worker_generation == 0 || request.model.is_empty() || request.model.len() > 256 {
        return Err(Error::InvalidIdentity("native worker/model"));
    }
    Ok(())
}

fn validate_execution_binding(
    record: &NativeRunRecord,
    binding: &NativeExecutionBinding,
) -> Result<(), Error> {
    if binding.authority_epoch == 0
        || binding.worker_generation != record.request.worker_generation
        || binding.model_id != record.request.model
        || binding.valid_until_unix_ms == 0
        || binding.maximum_input_tokens == 0
        || binding.maximum_output_tokens == 0
        || binding.maximum_cost_microunits == 0
    {
        return Err(Error::AssignmentMismatch);
    }
    for (value, field) in [
        (&binding.bundle_digest, "native authority bundle"),
        (&binding.manifest_digest, "native manifest"),
        (&binding.quota_lease_digest, "native quota lease"),
        (&binding.resource_lease_digest, "native resource lease"),
        (&binding.output_policy_digest, "native output policy"),
        (
            &binding.execution_binding_digest,
            "native execution binding",
        ),
        (&binding.model_digest, "native model"),
        (&binding.tokenizer_digest, "native tokenizer"),
        (&binding.template_digest, "native template"),
        (&binding.runtime_digest, "native runtime"),
        (&binding.adapter_digest, "native adapter"),
    ] {
        validate_digest(value, field)?;
    }
    for (value, field) in [
        (&binding.provider_id, "native provider"),
        (&binding.model_id, "native model id"),
        (&binding.model_revision, "native model revision"),
        (&binding.worker_id, "native worker"),
    ] {
        validate_identity(value, field)?;
    }
    Ok(())
}

fn validate_dispatch(dispatch: &NativeDispatch) -> Result<(), Error> {
    validate_identity(&dispatch.thread_id, "native thread")?;
    validate_identity(&dispatch.model_provider, "native provider")?;
    validate_digest(&dispatch.context_digest, "native context")?;
    if let Some(owner_context_digest) = &dispatch.owner_context_digest {
        validate_digest(owner_context_digest, "native owner context")?;
    }
    let codex_fields = [
        dispatch.codex_payload_digest.is_some(),
        dispatch.codex_request_digest.is_some(),
        dispatch.app_server_version.is_some(),
        dispatch.protocol_id.is_some(),
    ];
    if codex_fields.iter().any(|present| *present) && !codex_fields.iter().all(|present| *present) {
        return Err(Error::InvalidIdentity("native codex dispatch binding"));
    }
    let extended_codex_fields = [
        dispatch.codex_source_admission_digest.is_some(),
        dispatch.codex_home_digest.is_some(),
        dispatch.codex_connection_id.is_some(),
        dispatch.codex_session_id.is_some(),
        dispatch.codex_deadline_ms.is_some(),
        dispatch.codex_authority_witness_sha256.is_some(),
    ];
    if extended_codex_fields.iter().any(|present| *present)
        && (!codex_fields.iter().all(|present| *present)
            || !extended_codex_fields.iter().all(|present| *present))
    {
        return Err(Error::InvalidIdentity(
            "native codex extended dispatch binding",
        ));
    }
    let frontier_fields = [
        dispatch.codex_authority_epoch.is_some(),
        dispatch.codex_revocation_revision.is_some(),
        dispatch.codex_revocation_head_sha256.is_some(),
    ];
    if frontier_fields.iter().any(|present| *present)
        && (!extended_codex_fields.iter().all(|present| *present)
            || !frontier_fields.iter().all(|present| *present))
    {
        return Err(Error::InvalidIdentity(
            "native codex authority frontier binding",
        ));
    }
    if let Some(digest) = &dispatch.codex_payload_digest {
        validate_digest(digest, "native codex payload")?;
    }
    if let Some(digest) = &dispatch.codex_request_digest {
        validate_digest(digest, "native codex request")?;
    }
    if let Some(version) = &dispatch.app_server_version
        && (version.is_empty()
            || version.len() > 128
            || version.bytes().any(|byte| byte.is_ascii_control()))
    {
        return Err(Error::InvalidIdentity("native app server version"));
    }
    if let Some(protocol_id) = &dispatch.protocol_id {
        validate_identity(protocol_id, "native app server protocol")?;
    }
    if let Some(digest) = &dispatch.codex_source_admission_digest {
        validate_digest(digest, "native codex source admission")?;
    }
    if let Some(digest) = &dispatch.codex_home_digest {
        validate_digest(digest, "native codex home")?;
    }
    if dispatch.codex_connection_id == Some(0) {
        return Err(Error::InvalidIdentity("native codex connection"));
    }
    if let Some(session_id) = &dispatch.codex_session_id {
        validate_identity(session_id, "native codex session")?;
    }
    if dispatch.codex_deadline_ms == Some(0) {
        return Err(Error::InvalidIdentity("native codex deadline"));
    }
    if dispatch.codex_authority_epoch == Some(0) {
        return Err(Error::InvalidIdentity("native codex authority epoch"));
    }
    if dispatch.codex_revocation_revision == Some(0) {
        return Err(Error::InvalidIdentity("native codex revocation revision"));
    }
    if let Some(digest) = &dispatch.codex_revocation_head_sha256 {
        validate_digest(digest, "native codex revocation head")?;
    }
    if let Some(digest) = &dispatch.codex_authority_witness_sha256 {
        validate_digest(digest, "native codex authority witness")?;
    }
    Ok(())
}

fn apply_observation(
    record: &mut NativeRunRecord,
    mut output: NativeRunOutput,
) -> Result<(), Error> {
    let dispatch = record.dispatch.as_ref().ok_or(Error::AssignmentMismatch)?;
    if output.thread_id != dispatch.thread_id
        || output.model_provider != dispatch.model_provider
        || output.model != record.request.model
        || record
            .turn_id
            .as_ref()
            .is_some_and(|turn| turn != &output.turn_id)
    {
        return Err(Error::AssignmentMismatch);
    }
    if output.output.len() > 1024 * 1024
        || output
            .stop_reason
            .as_ref()
            .is_some_and(|reason| reason.len() > 4096)
    {
        return Err(Error::CapacityExceeded);
    }
    if let Some(digest) = &output.codex_terminal_correlation_digest {
        validate_digest(digest, "native codex terminal correlation")?;
    }
    let complete_frontier = dispatch.codex_authority_epoch.is_some()
        && dispatch.codex_revocation_revision.is_some()
        && dispatch.codex_revocation_head_sha256.is_some();
    if output.terminal_observed
        && output.boundary_status == NativeBoundaryStatus::Succeeded
        && dispatch.codex_request_digest.is_some()
        && !complete_frontier
    {
        output.boundary_status = NativeBoundaryStatus::Quarantined;
        output.stop_reason = Some(
            "historical runtime.codex dispatch lacks claim-time authority frontier; terminal truth retained but success qualification denied"
                .to_string(),
        );
    }
    if record.cancel_requested
        && output.terminal_observed
        && output.boundary_status == NativeBoundaryStatus::Succeeded
    {
        // The provider still finished and its usage can settle capacity, but
        // a finish after the durable cancellation cannot qualify as success.
        output.boundary_status = NativeBoundaryStatus::Cancelled;
        output.stop_reason.get_or_insert_with(|| {
            "durable cancellation was requested before terminal observation".to_string()
        });
    }
    if output.terminal_observed
        && dispatch.codex_request_digest.is_some()
        && (output.codex_terminal_correlation_digest.is_none()
            || output.boundary_status == NativeBoundaryStatus::Indeterminate)
    {
        return Err(Error::TerminalObservationMissing);
    }
    if let NativeOwnerAuthority::Lost { reason } = &output.owner_authority
        && (reason.is_empty() || reason.len() > 4096)
    {
        return Err(Error::InvalidIdentity("owner authority loss reason"));
    }
    if output.terminal_observed == (output.status == NativeRunStatus::Indeterminate)
        || (output.turn_id.is_empty()
            && (output.terminal_observed
                || output.observed_output_tokens.is_some()
                || !output.output.is_empty()))
    {
        return Err(Error::TerminalObservationMissing);
    }
    if let Some(previous) = &record.observation {
        // A late provider completion or usage refinement cannot erase a lost
        // owner, or retroactively authorize an unverified historical terminal.
        if (matches!(previous.owner_authority, NativeOwnerAuthority::Lost { .. })
            && previous.owner_authority != output.owner_authority)
            || (previous.terminal_observed
                && previous.owner_authority == NativeOwnerAuthority::Unverified
                && output.owner_authority == NativeOwnerAuthority::ObservedReady)
        {
            return Err(Error::Conflict);
        }
        if previous.terminal_observed
            && previous.stop_reason.is_some()
            && output.stop_reason.is_none()
        {
            return Err(Error::Conflict);
        }
        if previous.terminal_observed
            && (previous.status != output.status
                || previous.boundary_status != output.boundary_status
                || !output.terminal_observed
                || previous.output != output.output
                || previous.codex_terminal_correlation_digest
                    != output.codex_terminal_correlation_digest)
        {
            return Err(Error::Conflict);
        }
        if previous.observed_output_tokens.is_some_and(|tokens| {
            output
                .observed_output_tokens
                .is_none_or(|next| next < tokens)
        }) {
            return Err(Error::Conflict);
        }
    }
    if !output.turn_id.is_empty() {
        validate_identity(&output.turn_id, "native turn")?;
        record.turn_id = Some(output.turn_id.clone());
    }
    record.state = if output.terminal_observed {
        NativeReservationState::Released
    } else {
        NativeReservationState::Indeterminate
    };
    record.observation = Some(output);
    refresh_terminal_publication(record)?;
    Ok(())
}

fn validate_checkpoint_record(record: &NativeRunRecord) -> Result<(), Error> {
    validate_native_request(&record.request)?;
    validate_owner_state(record)?;
    validate_terminal_state(record)?;
    if record.revision == 0 {
        return Err(Error::CorruptJournal("native checkpoint revision"));
    }
    if let Some(binding) = &record.execution_binding {
        validate_execution_binding(record, binding)?;
    }
    if let Some(dispatch) = &record.dispatch {
        validate_dispatch(dispatch)?;
    }
    match record.state {
        NativeReservationState::Reserved => {
            if record.dispatch.is_some()
                || record.turn_id.is_some()
                || record.observation.is_some()
                || record.dispatch_rejection.is_some()
            {
                return Err(Error::CorruptJournal("native checkpoint reserved state"));
            }
        }
        NativeReservationState::Dispatching => {
            if record.dispatch.is_none()
                || record.turn_id.is_some()
                || record.observation.is_some()
                || record.dispatch_rejection.is_some()
            {
                return Err(Error::CorruptJournal("native checkpoint dispatching state"));
            }
        }
        NativeReservationState::Running => {
            if record.dispatch.is_none() || record.turn_id.is_none() {
                return Err(Error::CorruptJournal("native checkpoint running state"));
            }
        }
        NativeReservationState::Cancelling => {
            if record.dispatch.is_none() {
                return Err(Error::CorruptJournal("native checkpoint cancelling state"));
            }
        }
        NativeReservationState::Indeterminate => {
            if record.dispatch.is_none() {
                return Err(Error::CorruptJournal(
                    "native checkpoint indeterminate state",
                ));
            }
        }
        NativeReservationState::AbortPendingOwner => {
            // validate_owner_state above requires the complete retained negative outbox.
        }
        NativeReservationState::Released => {}
    }
    if let Some(output) = &record.observation
        && record.turn_id.as_deref()
            != (!output.turn_id.is_empty()).then_some(output.turn_id.as_str())
    {
        return Err(Error::CorruptJournal("native checkpoint observation turn"));
    }
    if record.retirement.is_some() && record.state != NativeReservationState::Released {
        return Err(Error::CorruptJournal("native checkpoint retirement state"));
    }
    Ok(())
}

fn native_dispatch_digest(dispatch: &NativeDispatch) -> Result<String, Error> {
    let bytes = serde_json::to_vec(dispatch)
        .map_err(|_| Error::CorruptJournal("native dispatch digest encode"))?;
    Ok(sha256_hex(
        b"hepta.inference-control.native-dispatch.v1\0",
        &bytes,
    ))
}

fn sha256_hex(domain: &[u8], payload: &[u8]) -> String {
    let mut hash = Sha256::new();
    hash.update(domain);
    hash.update((payload.len() as u64).to_be_bytes());
    hash.update(payload);
    format!("{:x}", hash.finalize())
}

fn legacy_journal_lines(bytes: &[u8]) -> Result<Vec<u8>, Error> {
    let mut output = Vec::new();
    for line in bytes.split_inclusive(|byte| *byte == b'\n') {
        if !line.ends_with(b"\n") {
            return Err(Error::CorruptJournal("incomplete line"));
        }
        let content = &line[..line.len() - 1];
        if !content.starts_with(JOURNAL_PREFIX.as_bytes()) {
            output.extend_from_slice(line);
        }
    }
    Ok(output)
}

fn absolute_parent(path: &Path) -> Result<PathBuf, Error> {
    let parent = path
        .parent()
        .filter(|parent| !parent.as_os_str().is_empty())
        .unwrap_or_else(|| Path::new("."));
    fs::canonicalize(parent).map_err(Error::from)
}

fn sibling_directory(path: &Path, suffix: &str) -> PathBuf {
    let mut value = OsString::from(path.as_os_str());
    value.push(format!(".{suffix}"));
    PathBuf::from(value)
}

fn temporary_generation_path(path: &Path, generation: u64, now_unix_ms: u64) -> PathBuf {
    let mut value = OsString::from(path.as_os_str());
    value.push(format!(
        ".compact.{generation}.{now_unix_ms}.{}",
        std::process::id()
    ));
    PathBuf::from(value)
}

// Read and validate the same descriptor, with a bound that also covers growth
// after metadata inspection. Unix opens reject final links and never wait for
// a FIFO writer. A trusted owner's concurrent writes still fail digest checks.
fn read_native_private_file(path: &Path, maximum_bytes: u64) -> Result<Vec<u8>, Error> {
    let mut options = OpenOptions::new();
    options.read(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK);
    }
    let mut file = options.open(path)?;
    read_native_private_handle(&mut file, maximum_bytes)
}

// Preserve the original cursor while inspecting the locked owner descriptor.
// The same type, private-mode and byte bounds apply to pathname and owner reads.
pub(super) fn read_native_private_handle(
    file: &mut std::fs::File,
    maximum_bytes: u64,
) -> Result<Vec<u8>, Error> {
    use std::io::Read;
    use std::io::Seek;
    use std::io::SeekFrom;

    let metadata = file.metadata()?;
    if !metadata.is_file() {
        return Err(Error::CorruptJournal("native private file type"));
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        if metadata.nlink() != 1 || metadata.mode() & 0o077 != 0 {
            return Err(Error::CorruptJournal("native private file permissions"));
        }
    }
    if metadata.len() > maximum_bytes {
        return Err(Error::CapacityExceeded);
    }
    let read_limit = maximum_bytes
        .checked_add(1)
        .ok_or(Error::ArithmeticOverflow)?;
    let original = file.stream_position()?;
    let read = (|| -> Result<Vec<u8>, Error> {
        file.seek(SeekFrom::Start(/*offset*/ 0))?;
        let mut bytes = Vec::new();
        (&mut *file).take(read_limit).read_to_end(&mut bytes)?;
        if bytes.len() as u64 > maximum_bytes {
            return Err(Error::CapacityExceeded);
        }
        Ok(bytes)
    })();
    let restored = file.seek(SeekFrom::Start(original));
    match (read, restored) {
        (_, Err(error)) => Err(Error::from(error)),
        (result, Ok(_)) => result,
    }
}

fn write_content_addressed(path: &Path, bytes: &[u8]) -> Result<(), Error> {
    if path.exists() {
        if read_native_private_file(path, super::MAX_JOURNAL_BYTES)? == bytes {
            return Ok(());
        }
        return Err(Error::CorruptJournal("content-address collision"));
    }
    let mut options = OpenOptions::new();
    options.create_new(true).write(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600);
    }
    let mut file = options.open(path)?;
    file.write_all(bytes)?;
    file.flush()?;
    file.sync_all()?;
    Ok(())
}

fn set_owner_only_directory(path: &Path) -> Result<(), Error> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        fs::set_permissions(path, fs::Permissions::from_mode(0o700))?;
    }
    #[cfg(not(unix))]
    let _ = path;
    Ok(())
}

fn sync_directory(path: &Path) -> Result<(), Error> {
    #[cfg(unix)]
    {
        File::open(path)?.sync_all()?;
    }
    #[cfg(not(unix))]
    let _ = path;
    Ok(())
}
