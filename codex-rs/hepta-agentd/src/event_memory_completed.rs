//! Descriptive completion of the pinned count backend. This grants no authority.
use crate::EventMemoryProcessConfigV1;
use crate::cell_semantic_wire::SemanticPredictionResultV1 as Result;
use crate::event_memory_process::CapturedEventMemoryUpdateV1;
use crate::source_memory_raw::RawObject;
use codex_hepta_types::Digest32;

pub(crate) struct CompletedEventMemoryUpdateV1 {
    checkpoint: Vec<u8>,
    checkpoint_digest: Digest32,
    request_digest: Digest32,
}
impl CompletedEventMemoryUpdateV1 {
    pub(crate) fn checkpoint(&self) -> &[u8] {
        &self.checkpoint
    }
    pub(crate) fn checkpoint_digest(&self) -> Digest32 {
        self.checkpoint_digest
    }
    pub(crate) fn request_digest(&self) -> Digest32 {
        self.request_digest
    }
}

impl CapturedEventMemoryUpdateV1 {
    pub(crate) fn completed(
        &self,
        config: &EventMemoryProcessConfigV1,
    ) -> Result<CompletedEventMemoryUpdateV1> {
        let terminal = self.check_transport(config)?;
        if terminal.exit_code != Some(0)
            || terminal.signal.is_some()
            || terminal.refusal.is_some()
            || terminal.input_bytes_sent != self.request.len() as u64 + 65
        {
            return Err(
                "exact complete successful process required; interrupted work cannot be replayed"
                    .into(),
            );
        }
        let request = RawObject::parse(&self.request)?;
        request.fields("schema transaction_id mode legacy_checkpoint_sha256 expected_source_identity prior_checkpoint sources operations")?;
        let identity = request.object("expected_source_identity")?;
        identity.fields("sources runtime")?;
        if request.text("schema")? != "hepta.event-memory-live-import-request.v1"
            || identity.hash("sources")? != Digest32::of_bytes(&config.manifest_bytes()?)
            || identity.hash("runtime")? != config.runtime_sha256
        {
            return Err("completed request must retain the actual implementation epoch".into());
        }
        let response = RawObject::parse(&self.stdout)?;
        response.fields("schema status transaction_id request_sha256 pid current_source_identity read_manifest operations before after checkpoint_utf8 checkpoint_sha256 checkpoint_content_sha256 wall_ns_before_serialization cpu_ns_before_serialization executed_source_programs model_forwards independent_science_n qualified_risk native_authority adoption_status")?;
        if response.text("schema")? != "hepta.event-memory-live-import-result.v1"
            || response.text("status")? != "COMPLETED_UNANCHORED"
            || response.text("transaction_id")? != request.text("transaction_id")?
            || response.digest("request_sha256")? != Digest32::of_bytes(&self.request)
            || response.count("pid")? != u64::from(terminal.child_pid)
            || response.hash("current_source_identity")?
                != request.hash("expected_source_identity")?
            || response.count("wall_ns_before_serialization")? == 0
            || response.count("cpu_ns_before_serialization")? == 0
        {
            return Err(
                "completed response differs from actual request, process or implementation".into(),
            );
        }
        for name in [
            "executed_source_programs",
            "model_forwards",
            "independent_science_n",
        ] {
            response.require_literal(name, "0")?;
        }
        response.require_literal("qualified_risk", "null")?;
        response.require_literal("native_authority", "false")?;
        if response.text("adoption_status")? != "NO_ADOPTION" {
            return Err("process result cannot award adoption".into());
        }
        check_manifest(&request, &response)?;
        let checkpoint = response.text("checkpoint_utf8")?.into_bytes();
        let content = checkpoint
            .strip_suffix(b"\n")
            .ok_or("complete canonical checkpoint newline missing")?;
        let checkpoint_digest = Digest32::of_bytes(&checkpoint);
        if checkpoint_digest != response.digest("checkpoint_sha256")?
            || Digest32::of_bytes(content) != response.digest("checkpoint_content_sha256")?
        {
            return Err("complete checkpoint bytes differ from process result".into());
        }
        let state = RawObject::parse(content)?;
        state.fields("schema mode source_identity legacy_namespace journal derived qualified_risk native_authority adoption_status")?;
        if state.text("schema")? != "hepta.event-scoped-memory.v1"
            || state.text("mode")? != request.text("mode")?
            || state.hash("source_identity")? != request.hash("expected_source_identity")?
            || state.hash("derived")? != response.hash("after")?
        {
            return Err("checkpoint state differs from actual update".into());
        }
        state.require_literal("qualified_risk", "null")?;
        state.require_literal("native_authority", "false")?;
        if state.text("adoption_status")? != "NO_ADOPTION" {
            return Err("count state cannot award adoption".into());
        }
        let legacy = state.object("legacy_namespace")?;
        legacy.fields("checkpoint_sha256 event_status copied_labels calibration_reused")?;
        if legacy.digest("checkpoint_sha256")? != request.digest("legacy_checkpoint_sha256")?
            || legacy.text("event_status")? != "UNBOUND"
        {
            return Err("legacy namespace was rebound".into());
        }
        legacy.require_literal("copied_labels", "0")?;
        legacy.require_literal("calibration_reused", "false")?;
        let before = if request.raw("prior_checkpoint")? == "null" {
            Digest32::of_bytes(b"{\"cells\":{},\"conflicted_operations\":[],\"priors\":{},\"recorded_operations\":0,\"withdrawn_operations\":[]}")
        } else {
            let prior = request.object("prior_checkpoint")?;
            prior.fields("utf8 sha256")?;
            let bytes = prior.text("utf8")?.into_bytes();
            if Digest32::of_bytes(&bytes) != prior.digest("sha256")? {
                return Err("original prior checkpoint bytes differ".into());
            }
            RawObject::parse(&bytes)?.hash("derived")?
        };
        if before != response.hash("before")? {
            return Err("update does not start from the actual prior state".into());
        }
        Ok(CompletedEventMemoryUpdateV1 {
            checkpoint,
            checkpoint_digest,
            request_digest: Digest32::of_bytes(&self.request),
        })
    }
}

fn check_manifest(request: &RawObject, response: &RawObject) -> Result<()> {
    let sources: Vec<RawObject> = serde_json::from_str(request.raw("sources")?)?;
    let manifest: Vec<RawObject> = serde_json::from_str(response.raw("read_manifest")?)?;
    if sources.is_empty() || sources.len() > 64 || sources.len() != manifest.len() {
        return Err("complete bounded source manifest required".into());
    }
    for (source, read) in sources.iter().zip(&manifest) {
        source.fields("source_id body_utf8 body_sha256")?;
        let body = source.text("body_utf8")?.into_bytes();
        if body.is_empty()
            || body.len() > 65536
            || Digest32::of_bytes(&body) != source.digest("body_sha256")?
            || source.text("source_id")? != read.text("source_id")?
            || read.count("body_bytes")? != body.len() as u64
            || read.digest("body_sha256")? != source.digest("body_sha256")?
        {
            return Err("read manifest changed actual live-source bytes".into());
        }
        read.require_literal("native_signatures_verified_by_child", "false")?;
        let envelope = RawObject::parse(&body)?;
        envelope.fields("schema source_body reception_payload observer_evidence")?;
        if envelope.text("schema")? != "hepta.native-received-external-observation.v1"
            || Digest32::of_bytes(envelope.text("source_body")?.as_bytes())
                != read.digest("source_body_sha256")?
            || Digest32::of_bytes(envelope.text("reception_payload")?.as_bytes())
                != read.digest("reception_payload_sha256")?
            || observer_content_digest(&envelope.object("observer_evidence")?)?
                != read.digest("observer_evidence_content_sha256")?
        {
            return Err("read manifest changed original reception envelope".into());
        }
        let original = RawObject::parse(envelope.text("source_body")?.as_bytes())?;
        match read.text("kind")?.as_str() {
            "observe" => {
                read.fields("source_id body_sha256 body_bytes source_body_sha256 reception_payload_sha256 observer_evidence_content_sha256 native_signatures_verified_by_child kind operation_id original_file_sha256 event_sha256 receipt_content_sha256 suite_result historical_source_manifest_sha256 historical_runtime_semantics_sha256")?;
                let files = read.object("original_file_sha256")?;
                files.fields("plan attempt execution observation")?;
                for name in ["plan", "attempt", "execution", "observation"] {
                    if Digest32::of_bytes(original.text(&format!("original_{name}"))?.as_bytes())
                        != files.digest(name)?
                    {
                        return Err("read manifest changed complete original evidence".into());
                    }
                }
                let plan = RawObject::parse(original.text("original_plan")?.as_bytes())?;
                if read.digest("operation_id")? != original.digest("operation_sha256")?
                    || read.digest("event_sha256")? != original.digest("event_sha256")?
                    || read.digest("receipt_content_sha256")?
                        != original.digest("receipt_content_sha256")?
                    || read.text("suite_result")? != original.text("suite_result")?
                    || read.digest("historical_source_manifest_sha256")? != plan.hash("sources")?
                    || read.digest("historical_runtime_semantics_sha256")?
                        != plan.hash("runtime")?
                {
                    return Err("read manifest changed the original finite event".into());
                }
            }
            "retract" => {
                read.fields("source_id body_sha256 body_bytes source_body_sha256 reception_payload_sha256 observer_evidence_content_sha256 native_signatures_verified_by_child kind operation_id original_withdrawal_sha256")?;
                let original = original.text("original_withdrawal")?;
                if Digest32::of_bytes(original.as_bytes())
                    != read.digest("original_withdrawal_sha256")?
                    || RawObject::parse(original.as_bytes())?.digest("operation_id")?
                        != read.digest("operation_id")?
                {
                    return Err("read manifest changed the original research retraction".into());
                }
            }
            _ => return Err("unregistered count source operation".into()),
        }
    }
    let wanted: Vec<RawObject> = serde_json::from_str(request.raw("operations")?)?;
    let actual: Vec<RawObject> = serde_json::from_str(response.raw("operations")?)?;
    if wanted.is_empty() || wanted.len() > 128 || wanted.len() != actual.len() {
        return Err("complete bounded update operations required".into());
    }
    for (expected, observed) in wanted.iter().zip(&actual) {
        expected.fields("kind source_index")?;
        observed.fields("kind source_index status operation_id")?;
        let index = usize::try_from(expected.count("source_index")?)?;
        let source = manifest.get(index).ok_or("operation source index absent")?;
        if observed.count("source_index")? != index as u64
            || observed.text("kind")? != expected.text("kind")?
            || observed.text("kind")? != source.text("kind")?
            || observed.digest("operation_id")? != source.digest("operation_id")?
        {
            return Err("operation results differ from exact actual source order".into());
        }
        let status = observed.text("status")?;
        if (observed.text("kind")? == "retract" && status != "RESEARCH_STATE_RETRACTED")
            || (observed.text("kind")? == "observe"
                && ![
                    "IDEMPOTENT",
                    "RETRACTED",
                    "CONFLICT_QUARANTINED",
                    "RECORDED_UNANCHORED",
                ]
                .contains(&status.as_str()))
        {
            return Err("unregistered original update status".into());
        }
    }
    Ok(())
}

// The reception stores a Rust struct in declaration order; the child reports
// the canonical content digest. Bind that separate domain without f64 parsing.
fn observer_content_digest(evidence: &RawObject) -> Result<Digest32> {
    evidence.fields("evidence_id principal_id role trust_digest scope_digest objective_digest authority_epoch issued_at expires_at payload_digest signature")?;
    let mut values = std::collections::BTreeMap::new();
    for key in [
        "evidence_id",
        "principal_id",
        "role",
        "trust_digest",
        "scope_digest",
        "objective_digest",
        "payload_digest",
    ] {
        let value = evidence.text(key)?;
        if !value.is_ascii() {
            return Err("registered count reception requires ASCII Observer identifiers".into());
        }
        values.insert(key, serde_json::Value::String(value));
    }
    for key in ["authority_epoch", "issued_at", "expires_at"] {
        values.insert(key, serde_json::Value::from(evidence.count(key)?));
    }
    let signature: Vec<u8> = serde_json::from_str(evidence.raw("signature")?)?;
    if signature.len() != 64 || evidence.text("role")? != "observer" {
        return Err("complete original Observer claim required".into());
    }
    values.insert("signature", serde_json::to_value(signature)?);
    Ok(Digest32::of_bytes(&serde_json::to_vec(&values)?))
}
