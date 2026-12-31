//! Read the original local effect owner's receipt; never insert a tool receipt.
use std::path::Path;

use codex_hepta_contracts::{ActionId, GOVERNANCE_SCHEMA_VERSION, GovernanceDecision,
    GovernanceMode, HandlerOutcome, PolicyPhase, ToolActionSource};
use codex_hepta_evidence::HeptaEvidenceStore;

use super::public::{PublicCall, bounded};

pub(super) async fn read_receipt(store: &HeptaEvidenceStore, home: &str,
    thread: &str, turn: &str, call: &PublicCall, maximum: usize)
    -> Result<(i64, GovernanceMode, Vec<u8>), &'static str>
{
    let home = Path::new(home).canonicalize().map_err(|_| "external App Server home is unavailable")?;
    let evidence_home = store.path().parent().ok_or("external evidence path has no owner home")?
        .canonicalize().map_err(|_| "external evidence owner home is unavailable")?;
    if home != evidence_home { return Err("external effect receipt is not from the actual App Server home"); }
    let action_id = ActionId::for_tool_call(thread, turn, &call.id);
    let stored = store.get_action_evidence(&action_id).await
        .map_err(|_| "external effect owner readback failed")?;
    let receipt = stored.receipt.ok_or("external effect has no acknowledged owner receipt")?;
    let authorization = receipt.receipt.authorization.as_ref()
        .ok_or("external effect has no original authorization phase")?;
    let admission = &receipt.receipt.admission;
    if receipt.seq <= 0 || receipt.receipt.action_id != action_id
        || !receipt.receipt.host_accepted
        || receipt.receipt.outcome != (HandlerOutcome::HandlerCompleted { reported_success: true })
        || stored.admission.as_ref() != Some(admission)
        || stored.authorization.as_ref() != Some(authorization)
        || admission.phase != PolicyPhase::Admission || authorization.phase != PolicyPhase::Authorization
        || admission.mode != authorization.mode
    { return Err("external effect receipt does not acknowledge the actual completed action"); }
    for decision in [admission, authorization] {
        let action = &decision.action;
        if action.schema_version != GOVERNANCE_SCHEMA_VERSION || action.action_id != action_id
            || action.thread_id != thread || action.turn_id != turn || action.call_id != call.id
            || action.tool_name != call.binding.governed_tool_name || action.source != ToolActionSource::Direct
            || matches!(decision.decision, GovernanceDecision::Block { .. })
        { return Err("external effect receipt original identity or policy binding"); }
    }
    // Do not reconstruct authorization payload bytes from parsed MCP arguments:
    // hook rewrites and JSON whitespace have separate original commitments.
    // Both actual phase commitments remain in the unchanged owner receipt.
    let bytes = bounded(&(receipt.seq, &receipt.receipt), maximum)?;
    Ok((receipt.seq, admission.mode, bytes))
}
