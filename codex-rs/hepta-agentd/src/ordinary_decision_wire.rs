//! Private, bounded preservation of original signed Decision inputs.
use codex_hepta_learning_ledger::CandidateSetCompletenessReceiptV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::ProductionDecisionV2;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use super::Error;
use super::Intent;
use super::Result;

pub(super) const LIMIT: usize = 256 * 1024;
const DOMAIN: &str = "hepta.agentd.private-decision-attempt.v1";

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct ExactDecision {
    domain: String,
    operation: [u8; 32],
    ledger: [u8; 32],
    predecessor: [u8; 32],
    record: String,
    episode: String,
    run: [u8; 32],
    objective: [u8; 32],
    policy: [u8; 32],
    candidates: Vec<String>,
    selected: String,
    propensity: u64,
    set: String,
    state: [u8; 32],
    generator: String,
    generator_code: [u8; 32],
    grammar: [u8; 32],
    filter: [u8; 32],
    truncation: [u8; 32],
    candidates_digest: [u8; 32],
    candidate_count: u32,
    omitted_count_bound: u32,
    order: [u8; 32],
    complete: bool,
    support: [u8; 32],
    evidence: String,
    principal: String,
    role: String,
    trust: [u8; 32],
    scope: [u8; 32],
    evidence_objective: [u8; 32],
    epoch: u64,
    issued: u64,
    expires: u64,
    payload: [u8; 32],
    signature: Vec<u8>,
}

fn id(s: String) -> Result<StableId> {
    StableId::new(s).map_err(|_| Error::Malformed)
}

pub(super) fn encode(ledger: Digest32, operation: Digest32, intent: &Intent) -> Result<Vec<u8>> {
    let d = &intent.decision;
    let c = &d.completeness;
    let e = &intent.evidence;
    if operation.is_zero()
        || ledger.is_zero()
        || d.run_snapshot_digest.is_zero()
        || !(1..=128).contains(&d.candidate_ids.len())
        || e.role != LearningEvidenceRoleV1::Generator
        || e.principal_id != c.generator_id
        || e.objective_digest != d.objective_digest
        || Digest32::of_bytes(&decision_signing_payload_v2(d).map_err(|_| Error::Malformed)?)
            != e.payload_digest
    {
        return Err(Error::Malformed);
    }
    let raw = ExactDecision {
        domain: DOMAIN.to_owned(),
        operation: operation.into_array(),
        ledger: ledger.into_array(),
        predecessor: intent.predecessor.into_array(),
        record: d.record_id.to_string(),
        episode: d.episode_id.to_string(),
        run: d.run_snapshot_digest.into_array(),
        objective: d.objective_digest.into_array(),
        policy: d.policy_digest.into_array(),
        candidates: d.candidate_ids.iter().map(ToString::to_string).collect(),
        selected: d.selected_candidate_id.to_string(),
        propensity: d.selected_propensity.raw(),
        set: c.set_id.to_string(),
        state: c.state_digest.into_array(),
        generator: c.generator_id.to_string(),
        generator_code: c.generator_code_digest.into_array(),
        grammar: c.grammar_digest.into_array(),
        filter: c.hard_filter_digest.into_array(),
        truncation: c.truncation_digest.into_array(),
        candidates_digest: c.candidates_digest.into_array(),
        candidate_count: c.candidate_count,
        omitted_count_bound: c.omitted_count_bound,
        order: c.canonical_order_digest.into_array(),
        complete: c.complete_for_generator,
        support: d.support_digest.into_array(),
        evidence: e.evidence_id.to_string(),
        principal: e.principal_id.to_string(),
        role: "generator".to_owned(),
        trust: e.trust_digest.into_array(),
        scope: e.scope_digest.into_array(),
        evidence_objective: e.objective_digest.into_array(),
        epoch: e.authority_epoch,
        issued: e.issued_at,
        expires: e.expires_at,
        payload: e.payload_digest.into_array(),
        signature: e.signature.to_vec(),
    };
    let bytes = serde_json::to_vec(&raw).map_err(|_| Error::Malformed)?;
    if bytes.len() > LIMIT {
        return Err(Error::Malformed);
    }
    Ok(bytes)
}

pub(super) fn decode(ledger: Digest32, operation: Digest32, raw: &[u8]) -> Result<Intent> {
    if raw.len() > LIMIT {
        return Err(Error::Malformed);
    }
    let a: ExactDecision = serde_json::from_slice(raw).map_err(|_| Error::Malformed)?;
    if a.domain != DOMAIN
        || a.role != "generator"
        || a.ledger != ledger.into_array()
        || a.operation != operation.into_array()
        || !(1..=128).contains(&a.candidates.len())
    {
        return Err(Error::Malformed);
    }
    let decision = ProductionDecisionV2 {
        record_id: id(a.record)?,
        episode_id: id(a.episode)?,
        run_snapshot_digest: Digest32::from_array(a.run),
        objective_digest: Digest32::from_array(a.objective),
        policy_digest: Digest32::from_array(a.policy),
        candidate_ids: a.candidates.into_iter().map(id).collect::<Result<_>>()?,
        selected_candidate_id: id(a.selected)?,
        selected_propensity: ProbabilityQ32::from_raw(a.propensity)
            .map_err(|_| Error::Malformed)?,
        completeness: CandidateSetCompletenessReceiptV1 {
            set_id: id(a.set)?,
            state_digest: Digest32::from_array(a.state),
            generator_id: id(a.generator)?,
            generator_code_digest: Digest32::from_array(a.generator_code),
            grammar_digest: Digest32::from_array(a.grammar),
            hard_filter_digest: Digest32::from_array(a.filter),
            truncation_digest: Digest32::from_array(a.truncation),
            candidates_digest: Digest32::from_array(a.candidates_digest),
            candidate_count: a.candidate_count,
            omitted_count_bound: a.omitted_count_bound,
            canonical_order_digest: Digest32::from_array(a.order),
            complete_for_generator: a.complete,
        },
        support_digest: Digest32::from_array(a.support),
    };
    let evidence = SignedLearningEvidenceV1 {
        evidence_id: id(a.evidence)?,
        principal_id: id(a.principal)?,
        role: LearningEvidenceRoleV1::Generator,
        trust_digest: Digest32::from_array(a.trust),
        scope_digest: Digest32::from_array(a.scope),
        objective_digest: Digest32::from_array(a.evidence_objective),
        authority_epoch: a.epoch,
        issued_at: a.issued,
        expires_at: a.expires,
        payload_digest: Digest32::from_array(a.payload),
        signature: a.signature.try_into().map_err(|_| Error::Malformed)?,
    };
    let intent = Intent {
        predecessor: Digest32::from_array(a.predecessor),
        decision,
        evidence,
    };
    if encode(ledger, operation, &intent)? != raw {
        return Err(Error::Malformed);
    }
    Ok(intent)
}
