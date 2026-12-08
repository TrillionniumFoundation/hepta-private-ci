//! Original b73 authentication and point IPS replay. Explicitly NOT CURRENT,
//! a new task/fold/window, a new model/program run, or adoption evidence.
#[path = "support/prospective_archive.rs"]
mod archive;
use archive::*;
use codex_hepta_intelligence_eval::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use serde_json::Value;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

#[test]
#[ignore = "requires exact retained b73 original bytes; no model or program execution"]
fn original_signed_history_has_zero_paired_ips_and_is_not_current() -> Result<()> {
    let root = PathBuf::from(std::env::var("HEPTA_B73_ORIGINALS")?);
    let trust = original_trust(&root)?;
    let originals = signatures(&root)?;
    let now = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
    assert!(trust.verifier().require_current(now).is_err());
    let mut time_digests = Vec::new();
    for original in &originals {
        let signed = &original.signed;
        let receipt = VerifiedUnixMillisecondTimeReceiptV1::verify_original(
            signed.role,
            signed,
            &original.payload,
            trust.verifier(),
            UnixMillisecondsV1(signed.issued_at),
        )?;
        assert_eq!(receipt.original(), signed);
        assert_eq!(receipt.original_payload(), original.payload);
        assert_eq!(
            receipt.issued_at(),
            UnixMicrosecondsV1(signed.issued_at.checked_mul(1000).unwrap())
        );
        assert!(
            receipt
                .revalidate_current(trust.verifier(), UnixMillisecondsV1(now))
                .is_err()
        );
        let mut changed = signed.clone();
        changed.issued_at = changed.issued_at.checked_mul(1000).unwrap();
        assert!(
            trust
                .verifier()
                .verify(signed.role, &changed, &original.payload, signed.issued_at)
                .is_err()
        );
        time_digests.push(receipt.digest().to_string());
    }
    // Native recovery can reconcile file tails. Only fresh byte-identical
    // temporary copies are writable; the original archive is never opened RW.
    let temp = tempfile::tempdir()?;
    for (name, sha) in [
        (
            "events",
            "f392d081c4e6363275efc1d7550c523773c3f09526b002dd995eebac0703d038",
        ),
        (
            "witness",
            "738b9dfa4e7ed358889898fa395f19ddeeb45923e41a113d2722f6b8d90e4d72",
        ),
    ] {
        std::fs::write(
            temp.path().join(name),
            pinned(&root, &format!("realm/separate-control/ledger/{name}"), sha)?,
        )?;
    }
    let file = |name| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(temp.path().join(name))
    };
    let binding = digest("observed-test-ledger");
    let witness = LedgerWitnessStore::recover(file("witness")?, binding)?;
    let ledger = DurableLedger::recover(
        file("events")?,
        binding,
        64,
        LedgerRecovery::Acknowledged(witness.frontier()?.anchor),
    )?;
    let directory = File::open(temp.path())?;
    let writer = LedgerWriter::from_durable(ledger, witness, trust, &directory, &directory)?;
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("actual-prospective-owner-snapshot"),
        objective_digest: digest("observed-test-objective"),
        inclusion_policy_digest: digest(
            "original complete active objective projection; separately materialize exact prospective Decision/Outcome; no fold claims.v1",
        ),
    };
    let payload = dataset_freeze_signing_payload_v2(&writer.snapshot()?, &plan)?;
    let evaluator = originals
        .iter()
        .find(|s| s.signed.role == LearningEvidenceRoleV1::Evaluator && s.payload == payload)
        .ok_or("original Evaluator signature")?;
    let archived_at = evaluator.signed.issued_at;
    let dataset = writer.freeze_dataset(plan, &evaluator.signed, archived_at)?;
    assert_eq!(
        dataset.snapshot.dataset_digest.to_string(),
        "151395996dfd8bc2bbbccf1059ec87dbc9b6368b3fa8099b1d352d15306bb4eb"
    );
    assert!(writer.revalidate_dataset_snapshot(&dataset, now).is_err());
    assert!(writer.read_dataset_records(&dataset, now).is_err());
    let records = writer.read_dataset_records(&dataset, archived_at)?;
    assert_eq!(records.len(), dataset.snapshot.source_record_digests.len());
    assert_eq!(dataset.snapshot.authority, AuthorityPosture::DENY_ALL);
    let (support, envelope, policy) = original_source(&root)?;
    let context = originals
        .iter()
        .find(|s| {
            s.signed.role == LearningEvidenceRoleV1::Generator
                && serde_json::from_slice::<Value>(&s.payload)
                    .is_ok_and(|v| v == envelope["payload"])
        })
        .ok_or("original signed context")?;
    assert_eq!(
        serde_json::from_slice::<Value>(&context.payload)?["policy_pair"],
        policy
    );
    let decision_record = records.iter().find(|r| matches!(&r.event, LedgerEvent::AuthenticatedDecisionV2(d) if d.support_digest == support)).ok_or("original Decision")?;
    let LedgerEvent::AuthenticatedDecisionV2(d) = &decision_record.event else {
        unreachable!()
    };
    let ids = vec![id("program.left"), id("program.right"), id("abstain")];
    let half = ProbabilityQ32::from_raw(1_u64 << 31)?;
    let decision = ProductionDecisionV2 {
        record_id: d.record_id.clone(),
        episode_id: d.episode_id.clone(),
        run_snapshot_digest: d.run_snapshot_digest,
        objective_digest: d.objective_digest,
        policy_digest: d.policy_digest,
        candidate_ids: ids.clone(),
        selected_candidate_id: d.selected_candidate_id.clone(),
        selected_propensity: half,
        support_digest: support,
        completeness: CandidateSetCompletenessReceiptV1 {
            set_id: id(&format!("prospective-set:{support}")),
            state_digest: policy["semantic_source_sha256"].as_str().unwrap().parse()?,
            generator_id: d.generator_id.clone(),
            generator_code_digest: d.policy_digest,
            grammar_digest: digest(
                "two exact registered public candidates and abstain; Bernoulli .5/.5/0",
            ),
            hard_filter_digest: envelope["payload"]["workload_sha256"]
                .as_str()
                .unwrap()
                .parse()?,
            truncation_digest: digest("no truncation"),
            candidates_digest: candidate_ids_digest_v2(&ids),
            candidate_count: 3,
            omitted_count_bound: 0,
            canonical_order_digest: candidate_order_digest_v2(&ids),
            complete_for_generator: true,
        },
    };
    let generator = originals
        .iter()
        .find(|s| s.payload == decision_signing_payload_v2(&decision).unwrap())
        .ok_or("original signed complete candidates")?;
    let history = writer
        .historical_decision_receipt(
            decision_record.predecessor_chain_digest,
            &decision,
            &generator.signed,
        )?
        .ok_or("Decision not retained")?;
    assert_eq!(history.state, HistoricalAppendStateV1::WitnessAcknowledged);
    assert_eq!(generator.authentication_digest(), d.authentication_digest);
    let outcome_record = records.iter().find(|r| matches!(&r.event, LedgerEvent::AuthenticatedOutcomeV2(o) if o.episode_id == d.episode_id)).ok_or("original Outcome")?;
    let LedgerEvent::AuthenticatedOutcomeV2(o) = &outcome_record.event else {
        unreachable!()
    };
    let observer = originals
        .iter()
        .find(|s| s.authentication_digest() == o.authentication_digest)
        .ok_or("original signed Outcome")?;
    let principal = writer.verifier().verify(
        LearningEvidenceRoleV1::Observer,
        &observer.signed,
        &observer.payload,
        observer.signed.issued_at,
    )?;
    let outcome = AuthenticatedOutcomeV1 {
        record_id: o.record_id.clone(),
        outcome_id: o.outcome_id.clone(),
        episode_id: o.episode_id.clone(),
        observer: principal.principal().clone(),
        observed_at: o.observed_at,
        value: o.value,
        unit_profile_digest: o.unit_profile_digest,
        support_digest: o.support_digest,
        watermark: OutcomeWatermarkV1 {
            latest_observable_at: o.latest_observable_at,
            expected_delay_profile_digest: o.expected_delay_profile_digest,
            terminality: OutcomeTerminalityV1::Terminal,
            censoring_reason: o.censoring_reason.clone(),
            correction_predecessor: o.correction_predecessor.clone(),
            finalized_at: o.finalized_at,
        },
    };
    assert_eq!(outcome_signing_payload_v2(&outcome), observer.payload);
    assert_eq!(
        writer
            .historical_outcome_receipt(
                outcome_record.predecessor_chain_digest,
                &outcome,
                &observer.signed
            )?
            .ok_or("Outcome not retained")?
            .state,
        HistoricalAppendStateV1::WitnessAcknowledged
    );
    let mut sources = Vec::new();
    let mut baseline = Vec::new();
    let mut candidate = Vec::new();
    for (index, action_id) in ids.iter().enumerate() {
        let mu = if index == 2 {
            ProbabilityQ32::ZERO
        } else {
            half
        };
        let probability = |role: &str| -> Result<ProbabilityQ32> {
            if index == 2 {
                return Ok(ProbabilityQ32::ZERO);
            }
            let values = &policy[format!("{role}_probabilities")];
            let p = values[index].as_f64().ok_or("original pi")?;
            let raw = p * (1_u64 << 32) as f64;
            if !raw.is_finite()
                || raw.fract() != 0.0
                || !(0.0..=(1_u64 << 32) as f64).contains(&raw)
            {
                return Err("nonexact pi".into());
            }
            Ok(ProbabilityQ32::from_raw(raw as u64)?)
        };
        let b = probability("baseline")?;
        let c = probability("candidate")?;
        sources.push(DoublyRobustActionMassV1 {
            action_id: action_id.clone(),
            behavior: mu,
            baseline: b,
            candidate: c,
        });
        baseline.push(OpeAction {
            action_id: action_id.clone(),
            behavior_probability: mu,
            evaluation_probability: b,
            predicted_outcome: FixedQ32::ZERO,
        });
        candidate.push(OpeAction {
            action_id: action_id.clone(),
            behavior_probability: mu,
            evaluation_probability: c,
            predicted_outcome: FixedQ32::ZERO,
        });
    }
    let source = DoublyRobustPolicySourceV1 {
        decision_id: d.record_id.clone(),
        original_source_digest: support,
        complete_candidates: true,
        actions: sources,
    };
    let row = |actions| OpeRow {
        decision_id: d.record_id.clone(),
        chosen_action: d.selected_candidate_id.clone(),
        complete_candidates: true,
        actions,
        finalized_outcome: o.value,
        outcome_observed_at: o.observed_at.unwrap(),
        outcome_evidence: outcome_record.event_digest,
        outcome_model_evidence: Digest32::ZERO,
    };
    let plan = OpePlan {
        plan_digest: digest(
            "archival-only b73 original IPS point; no policy isolation or qualification.v1",
        ),
        outcome_watermark: dataset.snapshot.outcome_watermark,
        minimum_rows: 1,
        minimum_ess: FixedQ32::ONE,
        maximum_weight: FixedQ32::from_raw(2_i64 << 32),
    };
    let contract = IpsOnlyDatasetIndependentV1::freeze(std::slice::from_ref(&source))?;
    // Re-read the original native projection. This is historical numeric
    // validation only: real-current admission above has explicitly FAILED.
    assert_eq!(writer.read_dataset_records(&dataset, archived_at)?, records);
    let b = contract.evaluate(
        EvaluationPolicySideV1::Baseline,
        &plan,
        &[row(baseline)],
        std::slice::from_ref(&source),
    )?;
    let c = contract.evaluate(
        EvaluationPolicySideV1::Candidate,
        &plan,
        &[row(candidate)],
        std::slice::from_ref(&source),
    )?;
    assert_eq!(
        (b.ips(), c.ips(), b.snips(), c.snips()),
        (
            FixedQ32::ZERO,
            FixedQ32::ZERO,
            FixedQ32::ZERO,
            FixedQ32::ZERO
        )
    );
    assert_eq!(
        (b.authority(), c.authority()),
        (AuthorityPosture::DENY_ALL, AuthorityPosture::DENY_ALL)
    );
    println!(
        "{}",
        serde_json::json!({"schema":"hepta.b73.archival-original-ips.v1", "original_signatures":originals.len(),
        "original_dataset_sha256":dataset.snapshot.dataset_digest.to_string(), "derived_time_receipts":time_digests,
        "ips_schema":format!("{:?}", b.schema()), "baseline_ips_q32":b.ips().raw(), "candidate_ips_q32":c.ips().raw(),
        "paired_difference_q32":c.ips().raw()-b.ips().raw(), "new_model_forwards":0, "new_programs":0, "new_scientific_cases":0,
        "authority":"DENY_ALL", "current_admission":"HOLD_EXPIRED_ORIGINAL_TRUST", "candidate_adopted":false})
    );
    Ok(())
}
