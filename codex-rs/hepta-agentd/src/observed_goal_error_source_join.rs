//! Rebind actual source bytes to the original signed selected-program fact.

use super::super::fit::ObservedGoalErrorRow;
use super::super::model::ObservedGoalErrorModelV1;
use super::super::model::WIDTH;
use crate::NativeTerminalSignedOutcomeWireV1;
use crate::RegisteredSoftwareActionRequestV1;
use crate::SemanticPredictionResultV1;
use crate::SignedNativeTerminalOutcomeV1;
use crate::SoftwareInferenceRequestV1;
use crate::SoftwarePredictionObservationV1;
use crate::cell_semantic_source::SemanticProcessSourceV1;
use crate::cell_semantic_source::SemanticSourceExpectationV1;
use crate::cell_semantic_wire::public_canonical_bytes;
use crate::cell_semantic_wire::require_digest;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerRecord;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_memory::MemoryRevisionRecord;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use serde_json::Value;

pub(super) struct Original {
    index: Value,
    relation: Value,
    relation_payload: Vec<u8>,
    signed: SignedNativeTerminalOutcomeV1,
    row: ObservedGoalErrorRow,
}

fn frames<'a>(
    source: &'a [u8],
    prefix: &[u8],
    tail: usize,
) -> SemanticPredictionResultV1<Vec<&'a [u8]>> {
    let mut cursor = source
        .strip_prefix(prefix)
        .ok_or("original feedback source domain changed")?;
    let mut parts = Vec::new();
    for _ in 0..6 {
        if cursor.len() < 8 {
            return Err("incomplete original feedback source frame".into());
        }
        let length = usize::try_from(u64::from_le_bytes(cursor[..8].try_into()?))?;
        cursor = &cursor[8..];
        if length > cursor.len() || length > 1024 * 1024 {
            return Err("invalid original feedback source bound".into());
        }
        parts.push(&cursor[..length]);
        cursor = &cursor[length..];
    }
    if cursor.len() != tail {
        return Err("unexpected original feedback trailing bytes".into());
    }
    Ok(parts)
}

pub(super) fn read_original(
    index: &MemoryRevisionRecord,
    citations: &[Vec<u8>],
    parent: &ObservedGoalErrorModelV1,
    checkpoint: &Value,
) -> SemanticPredictionResultV1<Original> {
    if citations.len() != 3 {
        return Err("actual semantic/outcome/signed triple required".into());
    }
    let index: Value = serde_json::from_str(&index.content)?;
    if index["schema"] != "hepta.registered-program.observed-feedback-index.v1"
        || index["authority"] != "descriptive-original-source-only"
    {
        return Err("original feedback index schema changed".into());
    }
    for (name, bytes) in [
        "semantic_source_sha256",
        "outcome_source_sha256",
        "signed_source_sha256",
    ]
    .into_iter()
    .zip(citations)
    {
        if require_digest(
            index[name]
                .as_str()
                .ok_or("original source digest missing")?,
        )? != Digest32::of_bytes(bytes)
        {
            return Err("actual original source citation changed".into());
        }
    }
    let envelope: Value = serde_json::from_slice(&citations[2])?;
    if envelope["schema"] != "hepta.registered-program.original-signed-outcome.v1" {
        return Err("original Observer source missing".into());
    }
    let signed =
        serde_json::from_value::<NativeTerminalSignedOutcomeWireV1>(envelope["signed"].clone())?
            .into_signed()?;
    let relation = envelope["relation"].clone();
    let relation_bytes = serde_json::to_vec(&relation)?;
    if relation["schema"] != "hepta.actual-selected-program-outcome-relation.v1"
        || relation["counterfactual"] != false
        || relation["semantic_source_sha256"] != index["semantic_source_sha256"]
        || relation["outcome_source_sha256"] != index["outcome_source_sha256"]
        || Digest32::of_bytes(&relation_bytes).to_string() != index["relation_sha256"]
        || signed.outcome.support_digest.to_string() != index["relation_sha256"]
    {
        return Err("actual observed relation, complete source or target scope changed".into());
    }
    let mut relation_payload = b"hepta.agentd.registered-program.signed-outcome-join.v1".to_vec();
    relation_payload.extend_from_slice(&(relation_bytes.len() as u64).to_le_bytes());
    relation_payload.extend_from_slice(&relation_bytes);
    relation_payload.extend_from_slice(&outcome_signing_payload_v2(&signed.outcome));
    if Digest32::of_bytes(&relation_payload).to_string() != envelope["relation_payload_sha256"] {
        return Err("original Observer relation payload changed".into());
    }
    let semantic = frames(
        &citations[0],
        b"hepta.agentd.complete-live-semantic-source.v2",
        0,
    )?;
    let request: SoftwareInferenceRequestV1 = serde_json::from_slice(semantic[0])?;
    let prediction = SoftwarePredictionObservationV1::from_completed_process(
        request,
        SemanticSourceExpectationV1 {
            encoder: parent.encoder(),
            checkpoint: parent.original_checkpoint()?,
            base: require_digest(&parent.base)?,
            width: WIDTH,
            implementation_manifest: semantic[4],
        },
        SemanticProcessSourceV1 {
            response: semantic[1],
            operations: semantic[2],
            plan: semantic[3],
            elapsed_nanos: u128::from_le_bytes(semantic[5].try_into()?),
        },
    )?;
    if prediction.source_bytes() != citations[0]
        || serde_json::to_value(prediction.encoder())? != checkpoint["encoder_identity"]
    {
        return Err("full original semantic prediction does not reproduce".into());
    }
    let independent_domain =
        b"hepta.agentd.independently-verified-registered-program-observation.v1";
    let independent = citations[1].starts_with(independent_domain);
    if independent
        && (relation["controller_source"] != "explicit-independent-registered-verification"
            || !relation["canonical_observation_sha256"].is_null())
    {
        return Err("independent verification cannot claim a canonical selected policy".into());
    }
    let domain: &[u8] = if independent {
        independent_domain
    } else {
        b"hepta.agentd.selected-registered-program-observation.v1"
    };
    let actual = frames(&citations[1], domain, 64)?;
    let descriptor: RegisteredSoftwareActionRequestV1 = serde_json::from_slice(actual[0])?;
    if public_canonical_bytes(&serde_json::to_value(&descriptor)?)? != actual[0] {
        return Err("original program descriptor changed".into());
    }
    let terminal: crate::registered_software_result::TerminalReceipt =
        serde_json::from_slice(actual[1])?;
    if terminal.schema != "hepta.agentd.registered-program-terminal.v1"
        || terminal.exit_code != Some(0)
        || terminal.interrupted
        || terminal.elapsed_nanos == 0
        || terminal.completed_unix_ms == 0
        || terminal.request_digest != Digest32::of_bytes(actual[0]).to_string()
        || terminal.stdout_digest != Digest32::of_bytes(actual[2]).to_string()
        || terminal.stderr_digest != Digest32::of_bytes(actual[3]).to_string()
        || terminal.witness_digest != Digest32::of_bytes(actual[4]).to_string()
        || terminal.grant_digest != Digest32::of_bytes(actual[5]).to_string()
    {
        return Err("original selected-program transport incomplete or changed".into());
    }
    let result: Value = serde_json::from_slice(actual[2])?;
    let descriptor_value = serde_json::to_value(&descriptor)?;
    for name in [
        "run_id",
        "action_id",
        "episode_id",
        "candidate_id",
        "public_evidence_sha256",
        "policy_receipt_sha256",
    ] {
        if result[name] != descriptor_value[name] {
            return Err("actual selected executable action changed".into());
        }
    }
    for name in [
        "run_id",
        "action_id",
        "candidate_id",
        "public_evidence_sha256",
    ] {
        if relation[name] != descriptor_value[name] {
            return Err("Observer relation changed executable program".into());
        }
    }
    let outcome = &result["outcome"];
    let goal_error = outcome["goal_error"]
        .as_bool()
        .ok_or("UNKNOWN or unobserved program has no training target")?;
    if result["schema"] != "hepta.registered-software-action-result.v1"
        || result["status"] != "COMPLETED"
        || result["child_attempts"] != 1
        || result["completed_observations"] != 1
        || result["verdict"] != if goal_error { "FAIL" } else { "PASS" }
        || outcome["schema"] != "hepta.software-outcome.v1"
        || outcome["evidence_sha256"] != descriptor.public_evidence_sha256
        || outcome["task_id"] != descriptor.public_evidence_sha256
        || outcome["operation_id"] != relation["operation_id"]
        || relation["goal_error"] != goal_error
        || relation["observed_at_ms"].as_u64() != Some(terminal.completed_unix_ms)
        || signed.outcome.observed_at != Some(terminal.completed_unix_ms)
        || signed.outcome.watermark.terminality != OutcomeTerminalityV1::Terminal
        || signed.outcome.watermark.correction_predecessor.is_some()
        || signed.outcome.unit_profile_digest
            != Digest32::of_bytes(
                b"hepta.registered-program.actual-selected-reference-success.v1:1-goal_error",
            )
        || signed.outcome.value
            != Some(if goal_error {
                FixedQ32::ZERO
            } else {
                FixedQ32::ONE
            })
        || signed.outcome.episode_id.as_str() != descriptor.run_id
        || prediction.request().request_id != descriptor.run_id
    {
        return Err("actual selected-program independent-reference target differs from original Observer fact".into());
    }
    let activation = prediction
        .activations()
        .iter()
        .find(|a| a.candidate_id() == descriptor.candidate_id)
        .ok_or("selected program has no original semantic activation")?;
    if activation.evidence_digest().to_string() != descriptor.public_evidence_sha256 {
        return Err("selected feature came from another program".into());
    }
    let row = ObservedGoalErrorRow {
        relation_sha256: signed.outcome.support_digest.to_string(),
        decision_event_sha256: relation["decision_event_sha256"]
            .as_str()
            .ok_or("original decision missing")?
            .into(),
        outcome_event_sha256: index["outcome_event_sha256"]
            .as_str()
            .ok_or("original outcome event missing")?
            .into(),
        selected_candidate_id: descriptor.candidate_id,
        feature_operation_id: activation.feature_operation_id().into(),
        outcome_operation_id: require_digest(
            outcome["operation_id"]
                .as_str()
                .ok_or("actual outcome operation absent")?,
        )?
        .to_string(),
        feature_f32le_sha256: activation.tensor_digest().to_string(),
        semantic_source_sha256: prediction.source_digest().to_string(),
        outcome_source_sha256: Digest32::of_bytes(&citations[1]).to_string(),
        signed_source_sha256: Digest32::of_bytes(&citations[2]).to_string(),
        features: activation.values().to_vec(),
        goal_error,
    };
    Ok(Original {
        index,
        relation,
        relation_payload,
        signed,
        row,
    })
}

pub(super) fn verify_original(
    writer: &LedgerWriter,
    records: &[&LedgerRecord],
    original: &Original,
    now: u64,
) -> SemanticPredictionResultV1<ObservedGoalErrorRow> {
    let decision_record = records
        .iter()
        .find(|r| r.event_digest.to_string() == original.row.decision_event_sha256)
        .ok_or("original selected Decision is not currently eligible")?;
    let outcome_record = records
        .iter()
        .find(|r| r.event_digest.to_string() == original.row.outcome_event_sha256)
        .ok_or("original actual Outcome is not currently eligible")?;
    let LedgerEvent::AuthenticatedDecisionV2(decision) = &decision_record.event else {
        return Err("original native Decision V2 required".into());
    };
    let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &outcome_record.event else {
        return Err("original actual Observer Outcome V2 required".into());
    };
    if decision.record_id.as_str() != original.relation["decision_record_id"]
        || decision.selected_candidate_id.as_str() != original.row.selected_candidate_id
        || decision.episode_id != outcome.episode_id
        || outcome.record_id != original.signed.outcome.record_id
        || decision.generator_id == outcome.observer_id
        || decision.generator_controller_id == outcome.observer_controller_id
        || decision_record.sequence >= outcome_record.sequence
        || original.index["outcome_sequence"].as_u64() != Some(outcome_record.sequence.get())
        || original.index["outcome_chain_sha256"] != outcome_record.chain_digest.to_string()
    {
        return Err("actual selected Decision/independent Observer ledger join changed".into());
    }
    let history = writer
        .historical_outcome_receipt(
            outcome_record.predecessor_chain_digest,
            &original.signed.outcome,
            &original.signed.outcome_evidence,
        )?
        .ok_or("original acknowledged outcome absent")?;
    if history.state != HistoricalAppendStateV1::WitnessAcknowledged
        || history.ledger_binding_digest.to_string() != original.relation["ledger_binding_sha256"]
    {
        return Err("original independent ledger acknowledgement changed".into());
    }
    let verifier = writer.verifier();
    let observer = verifier.verify(
        LearningEvidenceRoleV1::Observer,
        &original.signed.outcome_evidence,
        &outcome_signing_payload_v2(&original.signed.outcome),
        now,
    )?;
    let relation = verifier.verify(
        LearningEvidenceRoleV1::Observer,
        &original.signed.relation_evidence,
        &original.relation_payload,
        now,
    )?;
    if observer.principal() != relation.principal()
        || observer.controller_id() != relation.controller_id()
        || observer.principal().principal_id != outcome.observer_id
        || observer.controller_id() != &outcome.observer_controller_id
    {
        return Err(
            "original outcome and relation require the same actually enrolled Observer".into(),
        );
    }
    Ok(original.row.clone())
}
