//! Actual Cell journal -> qualified host -> original sole LedgerWriter tests.
//! Existing signed evidence fixture is reused; no live-agent qualification.
include!("intuition_policy_product_v3.rs");

#[path = "support/intuition_cell_source.rs"]
mod cell_source;

use codex_hepta_agentd::AgentdCellIntuitionErrorV1;
use codex_hepta_agentd::CellIntuitionActionMappingV1;
use codex_hepta_neuron::CellExecutionError;

#[test]
fn cell_source_is_signed_before_append_and_survives_shared_head_and_cold_reopen() -> Result<()> {
    let agent_id = AgentId::parse("019153a4-3088-7e03-a56a-9b1964f75dde").expect("agent");
    let (mut request, profile) = request_and_profile()?;
    let mut second = request.candidates[0].clone();
    second.candidate_id = id("candidate:hold")?;
    second.utility = FixedQ32::from_raw(1);
    request.candidates.push(second);
    request
        .candidates
        .sort_by(|a, b| a.candidate_id.cmp(&b.candidate_id));
    request.completeness.candidate_count = 2;
    request.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&request.candidates)?;
    request.completeness.canonical_order_digest =
        canonical_candidate_order_digest_v1(&request.candidates)?;
    let (scoring, assignment) = commitments(&request, &profile)?;
    let (activated, verifier, keys, principals) = trust_material()?;
    let directory = tempdir()?;
    let ledger_path = directory.path().join("ledger");
    let witness_path = directory.path().join("ledger-witness");
    File::create(&ledger_path)?;
    File::create(&witness_path)?;
    let ledger_binding = digest("binding:cell-intuition");
    let ledger = DurableLedger::create(open_rw(&ledger_path)?, ledger_binding, 64).expect("ledger");
    let witness =
        LedgerWitnessStore::create(open_rw(&witness_path)?, ledger_binding).expect("witness");
    let parent = open_directory_for_sync(directory.path())?;
    let writer = LedgerWriter::from_durable(ledger, witness, activated, &parent, &parent)
        .expect("sole writer");
    let learning = Arc::new(IntuitionPolicyLearningSink::new(writer));
    let host = AgentdIntuitionPolicyHostV1::new_product(
        agent_id.clone(),
        SPAWN_GENERATION,
        verifier.clone(),
        AgentdIntuitionPolicyPinsV2 {
            policy_profile_digest: canonical_policy_profile_digest_v1(&profile)?,
            policy_digest: profile.policy_digest,
            policy_generation: PolicyGeneration::new(GENERATION)?,
            objective_class_digest: profile.objective_class_digest,
            model_artifact_digest: profile.scorer.model_digest,
            scorer_contract_digest: profile.scorer.scorer_contract_digest,
            calibration_artifact_digest: profile.calibration_artifact_digest,
            ood_artifact_digest: profile.ood_artifact_digest,
            risk_rule_digest: intuition_risk_rule_digest_v1(profile.risk_rule),
            rng_owner_digest: None,
        },
        learning.clone(),
    )?;
    let completeness = sign_evidence(
        &verifier,
        &principals[0],
        &keys[0],
        LearningEvidenceRoleV1::Generator,
        "cell:completeness",
        &canonical_completeness_evidence_payload_v1(&request)?,
    )?;
    let evaluation = sign_evidence(
        &verifier,
        &principals[1],
        &keys[1],
        LearningEvidenceRoleV1::Evaluator,
        "cell:profile",
        &canonical_profile_qualification_payload_v1(&profile)?,
    )?;
    let runtime = sign_evidence(
        &verifier,
        &principals[2],
        &keys[2],
        LearningEvidenceRoleV1::Observer,
        "cell:runtime",
        &canonical_runtime_commitment_payload_v2(&request, &profile, &scoring, &assignment)?,
    )?;
    let prepared = host.prepare_v3(
        &agent_id,
        SPAWN_GENERATION,
        request,
        profile,
        scoring,
        assignment,
        IntuitionQualificationEvidenceV2 {
            completeness: &completeness,
            profile_qualification: &evaluation,
            runtime: &runtime,
        },
        id("episode:cell-intuition")?,
        digest("run-snapshot:cell-intuition"),
        NOW,
    )?;
    let original_payload = prepared.decision_signing_payload()?.expect("selected");
    let mut run = cell_source::open(directory.path(), &agent_id.to_string());
    let input = cell_source::input(&agent_id.to_string(), "cell-a");
    let mut model = cell_source::Model {
        calls: 0,
        latency: 20,
    };
    let source_receipt = run.step(&cell_source::Encoder, &mut model, input.clone(), || 13)?;
    let mapping = vec![
        CellIntuitionActionMappingV1 {
            cell_candidate_id: id("a")?,
            decision_candidate_id: id("candidate:ship")?,
        },
        CellIntuitionActionMappingV1 {
            cell_candidate_id: id("b")?,
            decision_candidate_id: id("candidate:hold")?,
        },
        CellIntuitionActionMappingV1 {
            cell_candidate_id: id("abstain")?,
            decision_candidate_id: id("abstain")?,
        },
    ];
    let bound =
        host.bind_cell_decision_v1(&mut run, prepared.clone(), input.clone(), mapping.clone())?;
    assert_eq!(bound.source().receipt, source_receipt);
    assert_ne!(bound.decision_signing_payload()?, original_payload);
    let source_frame = bound.source().commit_frame_anchor;
    let source_digest = bound.source_binding_digest();
    for variant in 0..4 {
        let mut wrong = input.clone();
        match variant {
            0 => wrong.scope.agent_id = id("other-agent")?,
            1 => wrong.objective_digest = digest("other-objective"),
            2 => wrong.observation.push(1),
            3 => wrong.scope.cell_id = id("cell-b")?,
            _ => unreachable!(),
        }
        assert!(
            host.bind_cell_decision_v1(&mut run, prepared.clone(), wrong, mapping.clone())
                .is_err()
        );
    }
    let mut wrong_mapping = mapping.clone();
    wrong_mapping.swap(0, 1);
    wrong_mapping[0].decision_candidate_id = id("candidate:ship")?;
    wrong_mapping[1].decision_candidate_id = id("candidate:hold")?;
    assert!(matches!(
        host.bind_cell_decision_v1(&mut run, prepared.clone(), input.clone(), wrong_mapping),
        Err(AgentdCellIntuitionErrorV1::BindingMismatch)
    ));
    let mut wrong_abstain = mapping.clone();
    wrong_abstain[1].decision_candidate_id = id("abstain")?;
    wrong_abstain[2].decision_candidate_id = id("candidate:hold")?;
    for invalid in [
        wrong_abstain,
        vec![mapping[0].clone(), mapping[0].clone(), mapping[2].clone()],
        mapping[..2].to_vec(),
    ] {
        assert!(
            host.bind_cell_decision_v1(&mut run, prepared.clone(), input.clone(), invalid)
                .is_err()
        );
    }
    let old_signature = sign_evidence(
        &verifier,
        &principals[0],
        &keys[0],
        LearningEvidenceRoleV1::Generator,
        "cell:old-unbound-signature",
        &original_payload,
    )?;
    assert!(
        host.commit_cell_decision_v1(
            &agent_id,
            SPAWN_GENERATION,
            &mut run,
            bound.clone(),
            Digest32::ZERO,
            old_signature,
            NOW
        )
        .is_err()
    );
    let evidence = sign_evidence(
        &verifier,
        &principals[0],
        &keys[0],
        LearningEvidenceRoleV1::Generator,
        "cell:bound-decision",
        &bound.decision_signing_payload()?,
    )?;
    let _other = run.step(
        &cell_source::Encoder,
        &mut model,
        cell_source::input(&agent_id.to_string(), "cell-b"),
        || 13,
    )?;
    let current = run.witnessed_step_history(&input)?;
    assert_ne!(current.observed_current_head, source_frame);
    let first = host.commit_cell_decision_v1(
        &agent_id,
        SPAWN_GENERATION,
        &mut run,
        bound.clone(),
        Digest32::ZERO,
        evidence.clone(),
        NOW,
    )?;
    let first_append = first.learning.expect("durable append");
    assert_eq!(
        first_append.sequence.get(),
        1,
        "rejected bindings/signatures must not append"
    );
    drop(run);
    let mut reopened = cell_source::open(directory.path(), &agent_id.to_string());
    let mut reversed_mapping = mapping;
    reversed_mapping.reverse();
    let restored =
        host.bind_cell_decision_v1(&mut reopened, prepared, input.clone(), reversed_mapping)?;
    assert_eq!(restored.source_binding_digest(), source_digest);
    assert_eq!(restored.source().commit_frame_anchor, source_frame);
    assert_eq!(
        restored.decision_signing_payload()?,
        bound.decision_signing_payload()?
    );
    let replay = host
        .commit_cell_decision_v1(
            &agent_id,
            SPAWN_GENERATION,
            &mut reopened,
            restored,
            Digest32::ZERO,
            evidence.clone(),
            NOW,
        )?
        .learning
        .expect("replay");
    assert_eq!(replay.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(
        (replay.sequence, replay.event_digest, replay.chain_digest),
        (
            first_append.sequence,
            first_append.event_digest,
            first_append.chain_digest
        )
    );
    assert_eq!(
        model.calls, 2,
        "history and Decision replay must not dispatch inference"
    );
    reopened.reset_at_frontier(
        &input.scope,
        digest("revoked-source-frontier"),
        /*writer_epoch*/ 2,
    )?;
    assert!(matches!(
        host.commit_cell_decision_v1(
            &agent_id,
            SPAWN_GENERATION,
            &mut reopened,
            bound.clone(),
            Digest32::ZERO,
            evidence,
            NOW
        ),
        Err(AgentdCellIntuitionErrorV1::Source(
            CellExecutionError::StaleSource
        ))
    ));
    // Rejection of new use does not imply absence of the earlier committed record.
    let support = bound.production_decision()?.support_digest;
    drop(reopened);
    drop(host);
    drop(learning);
    let recovered = DurableLedger::recover(
        open_rw(&ledger_path)?,
        ledger_binding,
        64,
        LedgerRecovery::Acknowledged(LedgerAnchor {
            sequence: first_append.sequence.get(),
            chain_digest: first_append.chain_digest,
        }),
    )
    .expect("cold ledger");
    let witness =
        LedgerWitnessStore::recover(open_rw(&witness_path)?, ledger_binding).expect("cold witness");
    let (activated, _, _, _) = trust_material()?;
    let writer = LedgerWriter::from_durable(recovered, witness, activated, &parent, &parent)
        .expect("cold writer");
    let records = writer.records()?;
    assert_eq!(records.len(), 1);
    match &records[0].event {
        codex_hepta_learning_ledger::LedgerEvent::AuthenticatedDecisionV2(decision) => {
            assert_eq!(decision.support_digest, support)
        }
        _ => panic!("expected original authenticated Decision"),
    }
    Ok(())
}
