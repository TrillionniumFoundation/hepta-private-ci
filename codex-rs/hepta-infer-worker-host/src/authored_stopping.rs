//! Explicit caller for direct parameter publication and historical ACK lookup.
//! These operations never issue Generator or CURRENT signatures.
use codex_hepta_agentd::HcsnAuthoredStoppingIntentV1;
use codex_hepta_agentd::HcsnAuthoredStoppingReceiptV1;
use codex_hepta_agentd::HcsnAuthoredStoppingRequestV1;
use codex_hepta_agentd::SharedTerminalRuntimeErrorV1 as Error;
use codex_hepta_agentd::SharedTerminalRuntimeHandleV1;
use codex_hepta_agentd::SharedTerminalRuntimeReplyV1 as Reply;
use codex_hepta_agentd::SharedTerminalRuntimeRequestV1 as Request;

pub async fn publish_authored_stopping_v1(
    owner: &SharedTerminalRuntimeHandleV1,
    request: HcsnAuthoredStoppingRequestV1,
) -> Result<HcsnAuthoredStoppingReceiptV1, Error> {
    match owner
        .call(Request::PublishAuthoredStopping {
            request: Box::new(request),
        })
        .await?
    {
        Reply::AuthoredStoppingPublication(receipt) => Ok(*receipt),
        _ => Err(Error::Binding("authored publication reply")),
    }
}
pub async fn historical_authored_stopping_v1(
    owner: &SharedTerminalRuntimeHandleV1,
    intent: HcsnAuthoredStoppingIntentV1,
) -> Result<Option<HcsnAuthoredStoppingReceiptV1>, Error> {
    match owner
        .call(Request::HistoricalAuthoredStopping {
            intent: Box::new(intent),
        })
        .await?
    {
        Reply::HistoricalAuthoredStoppingPublication(receipt) => Ok(receipt.map(|r| *r)),
        _ => Err(Error::Binding("authored historical reply")),
    }
}

pub fn authored_stopping_receipt_json_v1(r: &HcsnAuthoredStoppingReceiptV1) -> serde_json::Value {
    let p = &r.publication;
    let d = &r.original_decision;
    serde_json::json!({
        "schema":"hepta.hcsn-authored-stopping-publication-result.v1",
        "candidate_artifact":r.candidate_artifact.as_str(),
        "candidate_generation":r.candidate_generation.get(),
        "candidate_manifest_digest":r.candidate_manifest_digest.to_string(),
        "candidate_digest":r.candidate_digest.to_string(),
        "baseline_artifact":r.baseline_artifact.as_str(),"baseline_digest":r.baseline_digest.to_string(),
        "proposal_digest":r.proposal_digest.to_string(),
        "decision_ack":{
            "ledger_binding_digest":d.ledger_binding_digest.to_string(),
            "sequence":d.append.sequence.get(),"event_digest":d.append.event_digest.to_string(),
            "chain_digest":d.append.chain_digest.to_string(),
        },
        "publication_ack":{
            "operation_id":p.operation_id.as_str(),"admission_digest":p.admission_digest.to_string(),
            "registry_head_digest":p.registry_head_digest.to_string(),"witness_digest":p.witness_digest.to_string(),
            "state_digest":p.state_digest.to_string(),"acknowledged_at_ms":p.acknowledged_at,
        },
        "provenance":"DatasetIndependent","effect":"publication_only","authority":"deny_all"
    })
}
