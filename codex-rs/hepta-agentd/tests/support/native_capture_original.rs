//! Public signed Decision handoff in the disposable native driver test directory.
//! No signer, endpoint, question, answer or model payload is encoded.
use std::fs::File;
use std::io::Read;
use std::io::Write;
use std::path::Path;

use codex_hepta_agentd::NativeTerminalDecisionV1;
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

use super::TestResult;
use super::owners;

const LIMIT: u64 = 128 * 1024;

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Original {
    physical: String,
    predecessor: String,
    record: String,
    episode: String,
    snapshot: String,
    objective: String,
    policy: String,
    candidates: Vec<String>,
    selected: String,
    propensity: u64,
    support: String,
    set: String,
    state: String,
    generator: String,
    code: String,
    grammar: String,
    filter: String,
    truncation: String,
    members: String,
    count: u32,
    omitted: u32,
    order: String,
    complete: bool,
    evidence: String,
    principal: String,
    trust: String,
    scope: String,
    signing_objective: String,
    epoch: u64,
    issued: u64,
    expires: u64,
    payload: String,
    signature: Vec<u8>,
}

pub(super) fn freeze(
    path: &Path,
    physical: &str,
    intent: &NativeTerminalDecisionV1,
) -> TestResult<Digest32> {
    let d = &intent.decision;
    let c = &d.completeness;
    let e = &intent.evidence;
    assert_eq!(e.role, LearningEvidenceRoleV1::Generator);
    let record = Original {
        physical: physical.to_owned(),
        predecessor: intent.predecessor.to_string(),
        record: d.record_id.to_string(),
        episode: d.episode_id.to_string(),
        snapshot: d.run_snapshot_digest.to_string(),
        objective: d.objective_digest.to_string(),
        policy: d.policy_digest.to_string(),
        candidates: d.candidate_ids.iter().map(ToString::to_string).collect(),
        selected: d.selected_candidate_id.to_string(),
        propensity: d.selected_propensity.raw(),
        support: d.support_digest.to_string(),
        set: c.set_id.to_string(),
        state: c.state_digest.to_string(),
        generator: c.generator_id.to_string(),
        code: c.generator_code_digest.to_string(),
        grammar: c.grammar_digest.to_string(),
        filter: c.hard_filter_digest.to_string(),
        truncation: c.truncation_digest.to_string(),
        members: c.candidates_digest.to_string(),
        count: c.candidate_count,
        omitted: c.omitted_count_bound,
        order: c.canonical_order_digest.to_string(),
        complete: c.complete_for_generator,
        evidence: e.evidence_id.to_string(),
        principal: e.principal_id.to_string(),
        trust: e.trust_digest.to_string(),
        scope: e.scope_digest.to_string(),
        signing_objective: e.objective_digest.to_string(),
        epoch: e.authority_epoch,
        issued: e.issued_at,
        expires: e.expires_at,
        payload: e.payload_digest.to_string(),
        signature: e.signature.to_vec(),
    };
    let bytes = serde_json::to_vec(&record)?;
    assert!(u64::try_from(bytes.len())? <= LIMIT);
    let mut file = File::create_new(path)?;
    file.write_all(&bytes)?;
    file.sync_all()?;
    drop(file);
    owners::open_directory(path.parent().ok_or("parent")?)?.sync_all()?;
    let pin = Digest32::of_bytes(&bytes);
    assert!(
        read(path, physical, pin)? == *intent,
        "original intent changed"
    );
    Ok(pin)
}

pub(super) fn read(
    path: &Path,
    physical: &str,
    pin: Digest32,
) -> TestResult<NativeTerminalDecisionV1> {
    let mut raw = Vec::new();
    File::open(path)?.take(LIMIT + 1).read_to_end(&mut raw)?;
    if u64::try_from(raw.len())? > LIMIT || pin != Digest32::of_bytes(&raw) {
        return Err("Decision handoff pin mismatch".into());
    }
    let r: Original = serde_json::from_slice(&raw)?;
    if r.physical != physical || r.candidates.len() > 128 {
        return Err("physical request or candidate bounds".into());
    }
    let decision = ProductionDecisionV2 {
        record_id: StableId::new(r.record)?,
        episode_id: StableId::new(r.episode)?,
        run_snapshot_digest: r.snapshot.parse()?,
        objective_digest: r.objective.parse()?,
        policy_digest: r.policy.parse()?,
        candidate_ids: r
            .candidates
            .into_iter()
            .map(StableId::new)
            .collect::<Result<Vec<_>, _>>()?,
        selected_candidate_id: StableId::new(r.selected)?,
        selected_propensity: ProbabilityQ32::from_raw(r.propensity)?,
        support_digest: r.support.parse()?,
        completeness: CandidateSetCompletenessReceiptV1 {
            set_id: StableId::new(r.set)?,
            state_digest: r.state.parse()?,
            generator_id: StableId::new(r.generator)?,
            generator_code_digest: r.code.parse()?,
            grammar_digest: r.grammar.parse()?,
            hard_filter_digest: r.filter.parse()?,
            truncation_digest: r.truncation.parse()?,
            candidates_digest: r.members.parse()?,
            candidate_count: r.count,
            omitted_count_bound: r.omitted,
            canonical_order_digest: r.order.parse()?,
            complete_for_generator: r.complete,
        },
    };
    let evidence = SignedLearningEvidenceV1 {
        evidence_id: StableId::new(r.evidence)?,
        principal_id: StableId::new(r.principal)?,
        role: LearningEvidenceRoleV1::Generator,
        trust_digest: r.trust.parse()?,
        scope_digest: r.scope.parse()?,
        objective_digest: r.signing_objective.parse()?,
        authority_epoch: r.epoch,
        issued_at: r.issued,
        expires_at: r.expires,
        payload_digest: r.payload.parse()?,
        signature: r.signature.as_slice().try_into()?,
    };
    assert_eq!(
        evidence.payload_digest,
        Digest32::of_bytes(&decision_signing_payload_v2(&decision)?)
    );
    Ok(NativeTerminalDecisionV1 {
        predecessor: r.predecessor.parse()?,
        decision,
        evidence,
    })
}
