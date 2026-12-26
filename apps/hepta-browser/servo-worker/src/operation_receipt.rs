//! Retained operation observations bound to the original request and document.

use std::cell::RefCell;
use std::rc::Rc;

use serde_json::Value;
use serde_json::json;

use super::DocumentIdentity;
use super::MAX_SAFE_INTEGER;
use super::StoredOperation;
use super::failed;
use super::is_digest;
use super::sha256_hex;
use super::succeeded;
use super::terminal_outcome;

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct TerminalReceipt {
    status: String,
    outcome_digest: String,
    reason: String,
    observed_page_generation: u64,
    observed_document_digest: Option<String>,
}

#[derive(Clone)]
pub(super) struct PendingScript {
    pub(super) source: DocumentIdentity,
    pub(super) action: String,
    pub(super) result: Rc<RefCell<Option<Result<bool, String>>>>,
}

impl PendingScript {
    pub(super) fn observe(
        &self,
        document: Option<&DocumentIdentity>,
        outcome_digest: &str,
    ) -> Value {
        if document != Some(&self.source) {
            return json!({"terminalObserved": false});
        }
        match self.result.borrow().as_ref() {
            Some(Ok(true)) => succeeded(&self.action, outcome_digest),
            Some(Ok(false)) => failed(&self.action, "target_not_found_or_not_actionable"),
            Some(Err(_)) | None => json!({"terminalObserved": false}),
        }
    }
}

impl StoredOperation {
    pub(super) fn observe_terminal(
        &mut self,
        operation_id: &str,
        observation: &Value,
        page_generation: u64,
        document: Option<&DocumentIdentity>,
    ) -> Result<(), String> {
        if self.terminal.is_some() {
            return Ok(());
        }
        let Some((status, effect_digest)) = terminal_outcome(observation) else {
            return Ok(());
        };
        if !matches!(status.as_str(), "succeeded" | "failed") || !is_digest(&effect_digest) {
            return Err("terminal operation observation is invalid".to_string());
        }
        let reason = observation
            .get("terminalReason")
            .and_then(Value::as_str)
            .unwrap_or("terminal_observed")
            .to_string();
        let observed_document_digest = document.map(|value| value.digest.clone());
        // The canonical private request digest binds the complete admitted
        // source, destination, typed action and authority witness. Bind it
        // again here with the operation and the actually observed outcome.
        let outcome_digest = sha256_hex(
            format!(
                "hepta.browser.operation-outcome.v1\0{operation_id}\0{}\0{effect_digest}\0{status}\0{reason}\0{page_generation}\0{}",
                self.payload_digest,
                observed_document_digest.as_deref().unwrap_or("<none>"),
            )
            .as_bytes(),
        );
        self.terminal = Some(TerminalReceipt {
            status,
            outcome_digest,
            reason,
            observed_page_generation: page_generation,
            observed_document_digest,
        });
        self.pending_navigation = None;
        self.pending_script = None;
        Ok(())
    }
}

pub(super) fn operation_receipt(
    operation_id: &str,
    stored: &StoredOperation,
    page_generation: u64,
    document: Option<&DocumentIdentity>,
) -> Value {
    match &stored.terminal {
        Some(terminal) => json!({
            "terminalObserved": true,
            "status": terminal.status,
            "outcomeDigest": terminal.outcome_digest,
            "terminalReason": terminal.reason,
            "operationId": operation_id,
            "operationPayloadDigest": stored.payload_digest,
            "observedPageGeneration": terminal.observed_page_generation,
            "observedDocumentDigest": terminal.observed_document_digest,
        }),
        None => json!({
            "terminalObserved": false,
            "operationId": operation_id,
            "operationPayloadDigest": stored.payload_digest,
            "observedPageGeneration": page_generation,
            "observedDocumentDigest": document.map(|value| value.digest.clone()),
        }),
    }
}

pub(super) fn advance_page_generation(
    page_generation: u64,
    seen_load_revision: u64,
    load_revision: u64,
    reserved_load_revision: Option<u64>,
) -> Result<(u64, Option<u64>), String> {
    if load_revision < seen_load_revision || load_revision > MAX_SAFE_INTEGER {
        return Err("page load revision regressed or exhausted".to_string());
    }
    let consumed = reserved_load_revision
        .is_some_and(|revision| seen_load_revision < revision && revision <= load_revision);
    let delta = load_revision - seen_load_revision - u64::from(consumed);
    // The private about:blank bootstrap does not acquire a web-document
    // generation. An admitted navigation reserves its own first load once.
    let generation = if page_generation == 0 {
        0
    } else {
        page_generation
            .checked_add(delta)
            .filter(|value| *value <= MAX_SAFE_INTEGER)
            .ok_or_else(|| "page generation exhausted".to_string())?
    };
    Ok((generation, reserved_load_revision.filter(|_| !consumed)))
}
