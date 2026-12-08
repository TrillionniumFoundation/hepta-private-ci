//! Verify original signatures and the real historical acknowledgement.
//! Current Dataset eligibility remains a separate learning-owner decision.
use super::*;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_memory::MemoryRevisionRecord;
use serde_json::Value;

#[path="registered_learned_reception.rs"]
mod learned;

pub(super) fn authenticate(
    owner: &RegisteredSoftwareOutcomeOwnerV1,
    request: &RegisteredSoftwareActionRequestV1,
    receipt: &RegisteredSoftwareOutcomeReceiptV1,
    memory: &MemoryRevisionRecord,
    sources: &[SourceCitationRecord],
) -> SemanticPredictionResultV1<Vec<u8>> {
    if sources.len() != 3
        || memory.citations.len() != 3
        || memory.lifecycle != MemoryLifecycleState::Active
        || memory.verification != MemoryVerification::Verified
        || sources[0].id != receipt.semantic_source
        || sources[1].id != receipt.outcome_source
        || sources
            .iter()
            .zip(&memory.citations)
            .any(|(source, id)| &source.id != id || source.content.len() > 1024 * 1024)
    {
        return Err("exact active original semantic/program/signed source triple required".into());
    }
    let append = receipt
        .append
        .as_ref()
        .ok_or("original acknowledged Outcome required")?;
    let index: Value = serde_json::from_str(&memory.content)?;
    let request_bytes =
        crate::cell_semantic_wire::public_canonical_bytes(&serde_json::to_value(request)?)?;
    if index["schema"] != "hepta.registered-program.observed-feedback-index.v1"
        || index["authority"] != "descriptive-original-source-only"
        || index["request_sha256"] != Digest32::of_bytes(&request_bytes).to_string()
        || index["relation_sha256"] != receipt.relation_digest.to_string()
        || index["outcome_event_sha256"] != append.event_digest.to_string()
        || index["outcome_chain_sha256"] != append.chain_digest.to_string()
        || index["outcome_sequence"].as_u64() != Some(append.sequence.get())
    {
        return Err(
            "native feedback index differs from the actual request or acknowledgement".into(),
        );
    }
    for (name, source) in [
        "semantic_source_sha256",
        "outcome_source_sha256",
        "signed_source_sha256",
    ]
    .into_iter()
    .zip(sources)
    {
        let digest = Digest32::of_bytes(&source.content).to_string();
        if index[name] != digest || source.content_sha256.as_str() != digest {
            return Err("complete native feedback source bytes changed".into());
        }
    }
    let independent_domain=b"hepta.agentd.independently-verified-registered-program-observation.v1";
    let independent=sources[1].content.starts_with(independent_domain);
    let learned_domain=b"hepta.agentd.learned-research-registered-program-observation.v1";
    let learned=sources[1].content.starts_with(learned_domain);
    let domain:&[u8]=if independent { independent_domain } else if learned {learned_domain} else { b"hepta.agentd.selected-registered-program-observation.v1" };
    let framed = sources[1].content.strip_prefix(domain)
        .ok_or("exact canonical or explicit independent software source domain required")?;
    let length = framed.get(..8).ok_or("missing original request frame")?;
    if usize::try_from(u64::from_le_bytes(length.try_into()?))? != request_bytes.len()
        || framed.get(8..8 + request_bytes.len()) != Some(request_bytes.as_slice())
    {
        return Err("original executed request differs from native reception".into());
    }
    let envelope: Value = serde_json::from_slice(&sources[2].content)?;
    if envelope["schema"] != "hepta.registered-program.original-signed-outcome.v1" {
        return Err("native original signed Outcome source required".into());
    }
    let signed =
        serde_json::from_value::<NativeTerminalSignedOutcomeWireV1>(envelope["signed"].clone())?
            .into_signed()?;
    let relation = &envelope["relation"];
    if independent && (relation["controller_source"]!="explicit-independent-registered-verification"
        || !relation["canonical_observation_sha256"].is_null()) {
        return Err("independent program source cannot claim canonical selected-policy custody".into());
    }
    if learned != (relation["controller_source"]=="explicit-uncalibrated-learned-research-program")
        || learned && (relation["controller_source"]!="explicit-uncalibrated-learned-research-program"
        || relation["learning_target_recipe"]!="learned research selected-only actual software outcome; no fitting or qualification authority"
        || !relation["canonical_observation_sha256"].is_null()) {
        return Err("learned research program cannot claim fixed or qualified selected-policy custody".into());
    }
    let relation_bytes = serde_json::to_vec(relation)?;
    let descriptor = serde_json::to_value(request)?;
    for name in [
        "run_id",
        "action_id",
        "candidate_id",
        "public_evidence_sha256",
    ] {
        if relation[name] != descriptor[name] {
            return Err("Observer relation belongs to another actual program".into());
        }
    }
    if relation["schema"] != "hepta.actual-selected-program-outcome-relation.v1"
        || relation["counterfactual"] != false
        || relation["semantic_source_sha256"] != index["semantic_source_sha256"]
        || relation["outcome_source_sha256"] != index["outcome_source_sha256"]
        || relation["memory_citations"] != serde_json::to_value(&memory.citations[..2])?
        || relation["decision_event_sha256"] != index["decision_event_sha256"]
        || Digest32::of_bytes(&relation_bytes) != receipt.relation_digest
        || signed.outcome.support_digest != receipt.relation_digest
        || signed.outcome.episode_id.as_str() != request.run_id
    {
        return Err("original native Observer relation or source binding differs".into());
    }
    let mut relation_payload = b"hepta.agentd.registered-program.signed-outcome-join.v1".to_vec();
    relation_payload.extend_from_slice(&u64::try_from(relation_bytes.len())?.to_le_bytes());
    relation_payload.extend_from_slice(&relation_bytes);
    relation_payload.extend_from_slice(&outcome_signing_payload_v2(&signed.outcome));
    if envelope["relation_payload_sha256"] != Digest32::of_bytes(&relation_payload).to_string() {
        return Err("original signed native join bytes differ".into());
    }
    owner.learning.try_with_writer(|writer| -> SemanticPredictionResultV1<_> {
        let now = owner.clock.now_unix_ms()?;
        let records = writer.records()?;
        let record = records.iter().find(|r| r.event_digest == append.event_digest).ok_or("original Outcome missing from real ledger")?;
        let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &record.event else { return Err("original native Outcome type differs".into()); };
        let decision_record = records.iter().find(|r| r.event_digest.to_string() == relation["decision_event_sha256"])
            .ok_or("original Decision missing from real ledger")?;
        let LedgerEvent::AuthenticatedDecisionV2(decision) = &decision_record.event else { return Err("original native Decision type differs".into()); };
        if learned {learned::authenticate(&sources[0].content,request,decision)?;}
        if decision.record_id.as_str() != relation["decision_record_id"] || decision.selected_candidate_id.as_str() != request.candidate_id
            || decision.episode_id != outcome.episode_id || decision_record.sequence >= record.sequence
            || decision.generator_id == outcome.observer_id || decision.generator_controller_id == outcome.observer_controller_id {
            return Err("native original independent Observer and Decision join differs".into());
        }
        let history = writer.historical_outcome_receipt(record.predecessor_chain_digest, &signed.outcome, &signed.outcome_evidence)?
            .ok_or("original Outcome acknowledgement missing")?;
        if history.state != HistoricalAppendStateV1::WitnessAcknowledged || history.append.sequence != append.sequence
            || history.append.event_digest != append.event_digest || history.append.chain_digest != append.chain_digest
            || history.ledger_binding_digest.to_string() != relation["ledger_binding_sha256"] {
            return Err("original independent Outcome acknowledgement changed".into());
        }
        let verifier = writer.verifier();
        let observer = verifier.verify(LearningEvidenceRoleV1::Observer, &signed.outcome_evidence, &outcome_signing_payload_v2(&signed.outcome), now)?;
        let relation_observer = verifier.verify(LearningEvidenceRoleV1::Observer, &signed.relation_evidence, &relation_payload, now)?;
        if observer.principal() != relation_observer.principal() || observer.controller_id() != relation_observer.controller_id()
            || observer.principal().principal_id != outcome.observer_id || observer.controller_id() != &outcome.observer_controller_id {
            return Err("native source signatures require the original enrolled Observer".into());
        }
        Ok(serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.native-program-reception-authentication.v1", "fact":"received-and-checked-original-native-feedback",
            "received_at_unix_ms":now, "trust_distribution_sha256":writer.trust_distribution_digest().to_string(),
            "trust_generation":writer.trust_generation(), "ledger_binding_sha256":history.ledger_binding_digest.to_string(),
            "historical_outcome_event_sha256":history.append.event_digest.to_string(), "source_count":sources.len(),
            "dataset_eligibility_checked":false, "authority":"no Dataset, Replay, ModelUpdate or adoption",
        }))?)
    })?
}
