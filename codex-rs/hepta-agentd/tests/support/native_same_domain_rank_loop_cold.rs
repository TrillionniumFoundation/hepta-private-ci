//! Cold process transport contains claims and original signed inputs only.
//! The parent passes independently retained trust/owner anchors by exact hash.
//! No signing key or opaque token crosses this boundary. The original normal
//! Agentd owners reopen only after retirement; Ledger/CAS/Artifacts stay read-only.
use std::fs::File;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use std::sync::Arc;

use codex_hepta_contracts::AgentId;
use codex_hepta_intelligence_eval::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;

use super::TestResult;
use super::evaluation;
use super::evaluation_owners;
use super::registry;
use super::reopen;
use super::wire;
use super::wire::Wire;
use codex_hepta_agentd::CognitiveContextItem;
use codex_hepta_agentd::CognitiveRankEvaluationContextV1;
use codex_hepta_agentd::cognitive_rank_context_digest_v1;

pub(super) const CHILD: &str = "same_domain_candidate_loop::cold_child_reopens_admitted_host_and_revalidates_original_selection";

pub(super) struct Handoff {
    pub input: PathBuf,
    pub input_digest: Digest32,
    pub trusted: PathBuf,
    pub trusted_digest: Digest32,
    pub output: PathBuf,
}

#[allow(clippy::too_many_arguments)]
pub(super) fn persist(
    output: &Path,
    result: &evaluation::Evaluation,
    dataset: &DatasetSnapshotReceiptV3,
    signing: &evaluation_owners::Signing,
    publication: &registry::Published,
    owner: &AgentId,
    query: &str,
    items: &[CognitiveContextItem],
    ledger_binding: Digest32,
    ledger_anchor: LedgerAnchor,
    original_context: &codex_hepta_memory::RetrievalExecutionContextV1,
    original_body: u64,
) -> TestResult<Handoff> {
    std::fs::create_dir(output)?;
    let selection_payload = selection_signing_payload_v1(result.selected.receipt())?;
    let selection_current = output.join("selection-current.json");
    let selection_current_digest = wire::save(&selection_current, &signing.distribution.wire())?;
    let context = CognitiveRankEvaluationContextV1 {
        decision_id: result.request.selection_id.clone(),
        query: query.into(),
        items: items.to_vec(),
    };
    let packet = json!({
        "schema":"qualification.same-domain-cold-claims.v1", "bundle":wire::bundle(&result.bundle), "roles":result.roles.wire(),
        "evaluation_evidence":result.evidence.wire(),"timing":result.timing.wire(),"policy":result.policy.wire(),"request":result.request.wire(),"selector":result.selector.wire(),"dataset":dataset.wire(),
        "distribution":signing.distribution.wire(),"publication":publication.wire(),"owner":owner.as_str(),"query":query,"items":items,"decision_id":context.decision_id.as_str(),"retrieval_context":wire::retrieval_context(original_context)?
    });
    let trusted = json!({
        "schema":"qualification.same-domain-host-owned-trust.v1", "root":signing.root.wire(),
        "registry_trust":publication.trust.wire(),"ledger_binding":ledger_binding.wire(),"ledger_anchor":ledger_anchor.wire(),
        "holdout_binding":evaluation_owners::digest("same-domain-original-final-holdout-owner").wire(),"holdout_anchor":result.holdout_anchor.wire(),
        "confirmed_holdout_sequence":1,"selection_payload_digest":Digest32::of_bytes(&selection_payload).wire(),
        "exact_context_digest":cognitive_rank_context_digest_v1(&[context])?.wire(),"expected_top_action":codex_hepta_agentd::cognitive_action_id(&items[0])?.as_str(),
        "model_generation":result.request.candidate_generation.get(),"original_fleet_generation":original_body,
        "original_retrieval_binding":original_context.binding_digest().wire(),
        "selection_current_digest":selection_current_digest.wire()
    });
    let input = output.join("claims.json");
    let trusted_path = output.join("host-trust.json");
    let input_digest = wire::save(&input, &packet)?;
    let trusted_digest = wire::save(&trusted_path, &trusted)?;
    Ok(Handoff {
        input,
        input_digest,
        trusted: trusted_path,
        trusted_digest,
        output: output.join("cold-result.json"),
    })
}

pub(super) fn run(original_root: &Path, handoff: &Handoff) -> TestResult<Value> {
    let observed = Command::new(std::env::current_exe()?)
        .args([
            "--exact",
            CHILD,
            "--ignored",
            "--test-threads=1",
            "--nocapture",
        ])
        .env("HEPTA_SAME_DOMAIN_COLD_ROOT", original_root)
        .env("HEPTA_SAME_DOMAIN_COLD_INPUT", &handoff.input)
        .env(
            "HEPTA_SAME_DOMAIN_COLD_INPUT_SHA",
            handoff.input_digest.to_string(),
        )
        .env("HEPTA_SAME_DOMAIN_COLD_TRUST", &handoff.trusted)
        .env(
            "HEPTA_SAME_DOMAIN_COLD_TRUST_SHA",
            handoff.trusted_digest.to_string(),
        )
        .env("HEPTA_SAME_DOMAIN_COLD_OUTPUT", &handoff.output)
        .output()?;
    std::fs::write(handoff.output.with_extension("stdout"), &observed.stdout)?;
    std::fs::write(handoff.output.with_extension("stderr"), &observed.stderr)?;
    if !observed.status.success() {
        return Err(format!(
            "original integration-ELF cold child failed: {}; stdout={}; stderr={}",
            observed.status,
            String::from_utf8_lossy(&observed.stdout),
            String::from_utf8_lossy(&observed.stderr)
        )
        .into());
    }
    Ok(serde_json::from_slice(&std::fs::read(&handoff.output)?)?)
}

fn variable(name: &str) -> TestResult<String> {
    Ok(std::env::var(name)?)
}

pub(super) async fn child() -> TestResult<()> {
    let root = PathBuf::from(variable("HEPTA_SAME_DOMAIN_COLD_ROOT")?);
    let claims = wire::read_pinned(
        Path::new(&variable("HEPTA_SAME_DOMAIN_COLD_INPUT")?),
        variable("HEPTA_SAME_DOMAIN_COLD_INPUT_SHA")?.parse()?,
    )?;
    let trust = wire::read_pinned(
        Path::new(&variable("HEPTA_SAME_DOMAIN_COLD_TRUST")?),
        variable("HEPTA_SAME_DOMAIN_COLD_TRUST_SHA")?.parse()?,
    )?;
    let c = wire::exact(
        &claims,
        &[
            "schema",
            "bundle",
            "roles",
            "evaluation_evidence",
            "timing",
            "policy",
            "request",
            "selector",
            "dataset",
            "distribution",
            "publication",
            "owner",
            "query",
            "items",
            "decision_id",
            "retrieval_context",
        ],
    )?;
    let t = wire::exact(
        &trust,
        &[
            "schema",
            "root",
            "registry_trust",
            "ledger_binding",
            "ledger_anchor",
            "holdout_binding",
            "holdout_anchor",
            "confirmed_holdout_sequence",
            "selection_payload_digest",
            "exact_context_digest",
            "expected_top_action",
            "model_generation",
            "original_fleet_generation",
            "original_retrieval_binding",
            "selection_current_digest",
        ],
    )?;
    assert_eq!(c["schema"], "qualification.same-domain-cold-claims.v1");
    assert_eq!(t["schema"], "qualification.same-domain-host-owned-trust.v1");
    let ledger_path = root.join("learning/ledger");
    let holdout_path = root.join("next-independent-evaluation/original-final-holdout-cas");
    let before_ledger = std::fs::read(&ledger_path)?;
    let before_holdout = std::fs::read(&holdout_path)?;
    let snapshot = inspect_ledger(
        File::open(&ledger_path)?,
        Digest32::read(&t["ledger_binding"])?,
        64,
        LedgerAnchor::read(&t["ledger_anchor"])?,
    )?;
    let holdout = inspect_locked_file_final_holdout_v1(
        File::open(&holdout_path)?,
        Digest32::read(&t["holdout_binding"])?,
        FinalHoldoutCasAnchorV1::read(&t["holdout_anchor"])?,
    )?;
    let confirmed_sequence = u64::read(&t["confirmed_holdout_sequence"])?;
    let retained = holdout
        .records
        .iter()
        .find(|record| record.sequence == confirmed_sequence)
        .ok_or("confirmed holdout record missing")?;
    if confirmed_sequence == 0
        || confirmed_sequence > FinalHoldoutCasAnchorV1::read(&t["holdout_anchor"])?.record_count
    {
        return Err("unconfirmed holdout tail".into());
    }
    let bundle = wire::read_bundle(&c["bundle"], retained)?;
    let clock = evaluation::clock()?;
    let root_trust = LearningTrustRootV1::read(&t["root"])?;
    let active = activate_learning_trust(
        &root_trust,
        SignedLearningTrustDistributionV1::read(&c["distribution"])?,
        None,
        clock.evidence_unix_micros(),
    )?;
    let dataset = DatasetSnapshotReceiptV3::read(&c["dataset"])?;
    verify_dataset_snapshot_receipt_against_ledger_v3(
        &dataset,
        &snapshot,
        clock.ledger_unix_millis(),
    )?;
    let roles = Vec::<MetricRoleContractV2>::read(&c["roles"])?;
    let evidence = SignedEvaluationEvidenceV1::read(&c["evaluation_evidence"])?;
    let timing = LongitudinalTimeEvidenceV1::read(&c["timing"])?;
    let policy = SelfEvolutionSelectionPolicyV1::read(&c["policy"])?;
    let request = SelfEvolutionSelectionRequestV1::read(&c["request"])?;
    let prepared = prepare_self_evolution_selection_for_native_ledger_v1(
        &policy,
        request.clone(),
        bundle.clone(),
        roles.clone(),
        &evidence,
        &timing,
        &dataset,
        &snapshot,
        active.verifier(),
        clock,
    )?;
    assert_eq!(
        Digest32::of_bytes(&selection_signing_payload_v1(prepared.receipt())?),
        Digest32::read(&t["selection_payload_digest"])?
    );
    let selector = SignedLearningEvidenceV1::read(&c["selector"])?;
    let mut corrupted_selector = selector.clone();
    corrupted_selector.signature[0] ^= 1;
    assert!(
        admit_self_evolution_selection_v1(
            prepared.clone(),
            &corrupted_selector,
            active.verifier(),
            clock.evidence_unix_micros()
        )
        .is_err()
    );
    // The incompatible single-clock legacy call must not silently admit native
    // millisecond producer metadata as microseconds.
    assert!(
        prepare_self_evolution_selection_v1(
            &policy,
            request.clone(),
            bundle,
            roles,
            &evidence,
            &timing,
            &dataset,
            &snapshot,
            active.verifier(),
            clock.evidence_unix_micros()
        )
        .is_err()
    );
    let selected = admit_self_evolution_selection_v1(
        prepared,
        &selector,
        active.verifier(),
        clock.evidence_unix_micros(),
    )?;
    selected.revalidate_current(
        active.verifier(),
        evaluation::clock()?.evidence_unix_micros(),
    )?;
    assert_eq!(selected.receipt().authority, AuthorityPosture::DENY_ALL);
    let publication = registry::Published::read(&c["publication"])?;
    assert_eq!(publication.trust.wire(), t["registry_trust"]);
    let owner = AgentId::parse(&String::read(&c["owner"])?)?;
    let generation = u64::read(&t["model_generation"])?;
    let query = String::read(&c["query"])?;
    let items: Vec<CognitiveContextItem> = serde_json::from_value(c["items"].clone())?;
    if items.len() != 2 {
        return Err("complete original context required".into());
    }
    let context = CognitiveRankEvaluationContextV1 {
        decision_id: codex_hepta_types::StableId::read(&c["decision_id"])?,
        query: query.clone(),
        items: items.clone(),
    };
    assert_eq!(
        cognitive_rank_context_digest_v1(&[context])?,
        Digest32::read(&t["exact_context_digest"])?
    );
    let original_context = wire::read_retrieval_context(
        &c["retrieval_context"],
        Digest32::read(&t["original_retrieval_binding"])?,
    )?;
    let trusted_path = PathBuf::from(variable("HEPTA_SAME_DOMAIN_COLD_TRUST")?);
    let selection_current = Arc::new(reopen::SelectionCurrent {
        path: trusted_path
            .parent()
            .ok_or("host trust parent")?
            .join("selection-current.json"),
        expected: Digest32::read(&t["selection_current_digest"])?,
        root: root_trust,
    });
    let public_context = reopen::query(
        &root,
        &owner,
        &publication,
        &selected,
        selection_current,
        original_context,
        u64::read(&t["original_fleet_generation"])?,
        &query,
        &items,
    )
    .await?;
    let observed_items: Vec<CognitiveContextItem> =
        serde_json::from_value(public_context["observed_items"].clone())?;
    assert_eq!(observed_items, items);
    assert_eq!(
        codex_hepta_agentd::cognitive_action_id(&observed_items[0])?.as_str(),
        String::read(&t["expected_top_action"])?
    );
    assert_eq!(std::fs::read(&ledger_path)?, before_ledger);
    assert_eq!(std::fs::read(&holdout_path)?, before_holdout);
    let result = json!({"schema":"qualification.same-domain-cold-result.v2",
        "process_id":std::process::id(),"original_selection_reverified":true,"original_current_reverified":true,
        "original_holdout_replayed_read_only":true,"model_payload_digest":publication.pin.payload_digest.to_string(),
        "model_generation":generation,"query":query,"first_action":codex_hepta_agentd::cognitive_action_id(&observed_items[0])?.as_str(),
        "corrupt_selector_rejected":true,"wrong_clock_domain_rejected":true,
        "public_context":public_context,"physical_requests_replayed":0,
        "ledger_and_holdout_bytes_unchanged":true});
    wire::save(
        Path::new(&variable("HEPTA_SAME_DOMAIN_COLD_OUTPUT")?),
        &result,
    )?;
    Ok(())
}
