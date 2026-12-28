//! Adversarial prepare/commit tests using the existing signed, durable fixture.
//! These exercise the product host, not a live Agentd process or operator approval.
// Reuse the exact trust/ledger fixture and retain its crash/reopen regression.
include!("intuition_policy_product_v3.rs");

#[test]
fn prepared_decision_rejects_every_changed_host_pin_before_writing() -> Result<()> {
    let agent_id = AgentId::parse("019153a4-3088-7e03-a56a-9b1964f75dde").expect("agent");
    let (request, profile) = request_and_profile()?;
    let (scoring, assignment) = commitments(&request, &profile)?;
    let (activated, verifier, keys, principals) = trust_material()?;
    let directory = tempdir().expect("ledger directory");
    let ledger_path = directory.path().join("ledger");
    let witness_path = directory.path().join("witness");
    File::create(&ledger_path).expect("ledger file");
    File::create(&witness_path).expect("witness file");
    let binding = digest("binding:commit-boundary");
    let ledger = DurableLedger::create(open_rw(&ledger_path)?, binding, 64).expect("ledger");
    let witness = LedgerWitnessStore::create(open_rw(&witness_path)?, binding).expect("witness");
    let parent = open_directory_for_sync(directory.path())?;
    let writer =
        LedgerWriter::from_durable(ledger, witness, activated, &parent, &parent).expect("writer");
    let learning = Arc::new(IntuitionPolicyLearningSink::new(writer));
    let pins = AgentdIntuitionPolicyPinsV2 {
        policy_profile_digest: canonical_policy_profile_digest_v1(&profile).expect("profile"),
        policy_digest: profile.policy_digest,
        policy_generation: PolicyGeneration::new(GENERATION).expect("generation"),
        objective_class_digest: profile.objective_class_digest,
        model_artifact_digest: profile.scorer.model_digest,
        scorer_contract_digest: profile.scorer.scorer_contract_digest,
        calibration_artifact_digest: profile.calibration_artifact_digest,
        ood_artifact_digest: profile.ood_artifact_digest,
        risk_rule_digest: intuition_risk_rule_digest_v1(profile.risk_rule),
        rng_owner_digest: None,
    };
    let host = AgentdIntuitionPolicyHostV1::new_product(
        agent_id.clone(),
        SPAWN_GENERATION,
        verifier.clone(),
        pins.clone(),
        learning.clone(),
    )
    .expect("host");
    let completeness = sign_evidence(
        &verifier,
        &principals[0],
        &keys[0],
        LearningEvidenceRoleV1::Generator,
        "evidence:commit-boundary:completeness",
        &canonical_completeness_evidence_payload_v1(&request).expect("completeness"),
    )?;
    let profile_evidence = sign_evidence(
        &verifier,
        &principals[1],
        &keys[1],
        LearningEvidenceRoleV1::Evaluator,
        "evidence:commit-boundary:profile",
        &canonical_profile_qualification_payload_v1(&profile).expect("profile"),
    )?;
    let runtime_evidence = sign_evidence(
        &verifier,
        &principals[2],
        &keys[2],
        LearningEvidenceRoleV1::Observer,
        "evidence:commit-boundary:runtime",
        &canonical_runtime_commitment_payload_v2(&request, &profile, &scoring, &assignment)
            .expect("runtime"),
    )?;
    let prepared = host
        .prepare_v3(
            &agent_id,
            SPAWN_GENERATION,
            request,
            profile,
            scoring,
            assignment,
            IntuitionQualificationEvidenceV2 {
                completeness: &completeness,
                profile_qualification: &profile_evidence,
                runtime: &runtime_evidence,
            },
            id("episode:commit-boundary")?,
            digest("snapshot:commit-boundary"),
            NOW,
        )
        .expect("prepared");
    let payload = prepared
        .decision_signing_payload()
        .expect("payload")
        .expect("selected");
    let mut decision_evidence = sign_evidence(
        &verifier,
        &principals[0],
        &keys[0],
        LearningEvidenceRoleV1::Generator,
        "evidence:commit-boundary:decision",
        &payload,
    )?;
    // A later-valid Decision signature must not extend the original three-party
    // qualification, whose earliest expiry is 200.
    decision_evidence.expires_at = 400;
    decision_evidence.signature = keys[0].sign(&decision_evidence.signing_bytes()).to_bytes();

    for field in 0..10 {
        let mut changed = pins.clone();
        match field {
            0 => changed.policy_profile_digest = digest("changed:profile"),
            1 => changed.policy_digest = digest("changed:policy"),
            2 => changed.policy_generation = PolicyGeneration::new(5).expect("generation"),
            3 => changed.objective_class_digest = digest("changed:class"),
            4 => changed.model_artifact_digest = digest("changed:model"),
            5 => changed.scorer_contract_digest = digest("changed:scorer"),
            6 => changed.calibration_artifact_digest = digest("changed:calibration"),
            7 => changed.ood_artifact_digest = digest("changed:ood"),
            8 => changed.risk_rule_digest = digest("changed:risk"),
            9 => changed.rng_owner_digest = Some(digest("changed:rng")),
            _ => unreachable!(),
        }
        let other = AgentdIntuitionPolicyHostV1::new_product(
            agent_id.clone(),
            SPAWN_GENERATION,
            verifier.clone(),
            changed,
            learning.clone(),
        )
        .expect("other host with same identity, generation and trust");
        assert!(matches!(
            other.commit_v3(
                &agent_id,
                SPAWN_GENERATION,
                prepared.clone(),
                Digest32::ZERO,
                Some(decision_evidence.clone()),
                NOW,
            ),
            Err(AgentdIntuitionPolicyError::PreparedProfileMismatch)
        ));
    }
    assert!(matches!(
        host.commit_v3(
            &agent_id,
            SPAWN_GENERATION,
            prepared.clone(),
            Digest32::ZERO,
            Some(decision_evidence.clone()),
            NOW - 1,
        ),
        Err(AgentdIntuitionPolicyError::PreparedClockReversed)
    ));
    for now in [200, 201, 399] {
        assert!(matches!(
            host.commit_v3(
                &agent_id,
                SPAWN_GENERATION,
                prepared.clone(),
                Digest32::ZERO,
                Some(decision_evidence.clone()),
                now,
            ),
            Err(AgentdIntuitionPolicyError::PreparedEvidenceExpired)
        ));
    }
    // Missing/forged evidence and stale daemon generation are rejected before
    // any append. The final receipt's sequence below proves no rejected attempt
    // created a hidden Decision.
    assert!(matches!(
        host.commit_v3(
            &agent_id,
            SPAWN_GENERATION,
            prepared.clone(),
            Digest32::ZERO,
            None,
            NOW,
        ),
        Err(AgentdIntuitionPolicyError::MissingDecisionEvidence)
    ));
    assert!(matches!(
        host.commit_v3(
            &agent_id,
            SPAWN_GENERATION + 1,
            prepared.clone(),
            Digest32::ZERO,
            Some(decision_evidence.clone()),
            NOW,
        ),
        Err(AgentdIntuitionPolicyError::GenerationFence)
    ));
    let mut forged = decision_evidence.clone();
    forged.signature[0] ^= 1;
    assert!(matches!(
        host.commit_v3(
            &agent_id,
            SPAWN_GENERATION,
            prepared.clone(),
            Digest32::ZERO,
            Some(forged),
            NOW,
        ),
        Err(AgentdIntuitionPolicyError::Learning(_))
    ));
    let wrong_role = sign_evidence(
        &verifier,
        &principals[1],
        &keys[1],
        LearningEvidenceRoleV1::Evaluator,
        "evidence:commit-boundary:wrong-role",
        &payload,
    )?;
    assert!(matches!(
        host.commit_v3(
            &agent_id,
            SPAWN_GENERATION,
            prepared.clone(),
            Digest32::ZERO,
            Some(wrong_role),
            NOW,
        ),
        Err(AgentdIntuitionPolicyError::Learning(_))
    ));
    let replay_prepared = prepared.clone();
    let committed = host
        .commit_v3(
            &agent_id,
            SPAWN_GENERATION,
            prepared,
            Digest32::ZERO,
            Some(decision_evidence.clone()),
            199,
        )
        .expect("unchanged host and valid evidence lifetime");
    let first = committed.learning.expect("durable receipt");
    assert_eq!(
        first.sequence.get(),
        1,
        "a rejected prepare/commit attempt must not append a Decision"
    );
    let replay = host
        .commit_v3(
            &agent_id,
            SPAWN_GENERATION,
            replay_prepared,
            Digest32::ZERO,
            Some(decision_evidence),
            199,
        )
        .expect("exact retry after all rejected attempts");
    let replay = replay.learning.expect("replay receipt");
    assert_eq!(replay.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(replay.sequence, first.sequence);
    assert_eq!(replay.event_digest, first.event_digest);
    assert_eq!(replay.chain_digest, first.chain_digest);
    Ok(())
}

#[test]
fn journaled_product_preserves_the_original_and_cold_owner_receipt() -> Result<()> {
    use codex_hepta_agentd::NativeTerminalDecisionV1;
    use codex_hepta_agentd::OrdinaryDecisionFileV1;
    use codex_hepta_agentd::OrdinaryDecisionJournalV1;
    use codex_hepta_learning_ledger::HistoricalAppendStateV1;
    let agent_id = AgentId::parse("019153a4-3088-7e03-a56a-9b1964f75dde").expect("agent");
    let (request, profile) = request_and_profile()?;
    let (scoring, assignment) = commitments(&request, &profile)?;
    let (activated, verifier, keys, principals) = trust_material()?;
    let directory = tempdir().expect("ledger directory");
    let ledger_path = directory.path().join("ledger");
    let witness_path = directory.path().join("witness");
    File::create(&ledger_path).expect("ledger file");
    File::create(&witness_path).expect("witness file");
    let binding = digest("binding:commit-boundary");
    let ledger = DurableLedger::create(open_rw(&ledger_path)?, binding, 64).expect("ledger");
    let witness = LedgerWitnessStore::create(open_rw(&witness_path)?, binding).expect("witness");
    let parent = open_directory_for_sync(directory.path())?;
    let writer =
        LedgerWriter::from_durable(ledger, witness, activated, &parent, &parent).expect("writer");
    let journal = Arc::new(OrdinaryDecisionJournalV1::new(binding, 1)?);
    let learning = Arc::new(IntuitionPolicyLearningSink::with_decision_journal(
        writer,
        journal.clone(),
    )?);
    let pins = AgentdIntuitionPolicyPinsV2 {
        policy_profile_digest: canonical_policy_profile_digest_v1(&profile).expect("profile"),
        policy_digest: profile.policy_digest,
        policy_generation: PolicyGeneration::new(GENERATION).expect("generation"),
        objective_class_digest: profile.objective_class_digest,
        model_artifact_digest: profile.scorer.model_digest,
        scorer_contract_digest: profile.scorer.scorer_contract_digest,
        calibration_artifact_digest: profile.calibration_artifact_digest,
        ood_artifact_digest: profile.ood_artifact_digest,
        risk_rule_digest: intuition_risk_rule_digest_v1(profile.risk_rule),
        rng_owner_digest: None,
    };
    let host = AgentdIntuitionPolicyHostV1::new_product(
        agent_id.clone(),
        SPAWN_GENERATION,
        verifier.clone(),
        pins.clone(),
        learning.clone(),
    )
    .expect("host");
    let completeness = sign_evidence(
        &verifier,
        &principals[0],
        &keys[0],
        LearningEvidenceRoleV1::Generator,
        "evidence:commit-boundary:completeness",
        &canonical_completeness_evidence_payload_v1(&request).expect("completeness"),
    )?;
    let profile_evidence = sign_evidence(
        &verifier,
        &principals[1],
        &keys[1],
        LearningEvidenceRoleV1::Evaluator,
        "evidence:commit-boundary:profile",
        &canonical_profile_qualification_payload_v1(&profile).expect("profile"),
    )?;
    let runtime_evidence = sign_evidence(
        &verifier,
        &principals[2],
        &keys[2],
        LearningEvidenceRoleV1::Observer,
        "evidence:commit-boundary:runtime",
        &canonical_runtime_commitment_payload_v2(&request, &profile, &scoring, &assignment)
            .expect("runtime"),
    )?;
    let prepared = host
        .prepare_v3(
            &agent_id,
            SPAWN_GENERATION,
            request,
            profile,
            scoring,
            assignment,
            IntuitionQualificationEvidenceV2 {
                completeness: &completeness,
                profile_qualification: &profile_evidence,
                runtime: &runtime_evidence,
            },
            id("episode:commit-boundary")?,
            digest("snapshot:commit-boundary"),
            NOW,
        )
        .expect("prepared");
    let payload = prepared
        .decision_signing_payload()
        .expect("payload")
        .expect("selected");
    let decision_evidence = sign_evidence(
        &verifier,
        &principals[0],
        &keys[0],
        LearningEvidenceRoleV1::Generator,
        "evidence:commit-boundary:decision",
        &payload,
    )?;

    let original = NativeTerminalDecisionV1 {
        predecessor: Digest32::ZERO,
        decision: prepared
            .production_decision()
            .ok_or_else(|| anyhow::anyhow!("missing Decision"))?
            .clone(),
        evidence: decision_evidence.clone(),
    };
    let operation = digest("journal:host:request");
    let file = directory.path().join("attempt");
    let create = |name: &str| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(true)
            .open(directory.path().join(name))
    };
    let commit = |head, evidence| {
        host.commit_v3(
            &agent_id,
            SPAWN_GENERATION,
            prepared.clone(),
            head,
            Some(evidence),
            NOW,
        )
    };
    assert!(matches!(
        commit(Digest32::ZERO, decision_evidence.clone()),
        Err(AgentdIntuitionPolicyError::DecisionJournal)
    ));
    let abandoned = journal.reserve(create("cancel")?, &parent, operation, &original)?;
    assert!(
        journal
            .cancel(&original.decision.record_id, digest("other"))
            .is_err()
    );
    journal.cancel(&original.decision.record_id, abandoned)?;
    let pin = journal.reserve(create("attempt")?, &parent, operation, &original)?;
    assert_eq!(abandoned, pin);
    assert!(
        journal
            .reserve(create("duplicate")?, &parent, operation, &original)
            .is_err()
    );
    assert!(OrdinaryDecisionFileV1::reopen(open_rw(&file)?, binding, operation, pin).is_err());
    let mut changed = decision_evidence.clone();
    changed.signature[0] ^= 1;
    assert!(matches!(
        commit(Digest32::ZERO, changed),
        Err(AgentdIntuitionPolicyError::DecisionJournal)
    ));
    assert!(matches!(
        commit(digest("other"), decision_evidence.clone()),
        Err(AgentdIntuitionPolicyError::DecisionJournal)
    ));
    let committed = commit(Digest32::ZERO, decision_evidence.clone())?;
    let appended = committed
        .learning
        .as_ref()
        .ok_or_else(|| anyhow::anyhow!("missing receipt"))?;
    assert_eq!(appended.disposition, AppendDisposition::Appended);
    assert!(matches!(
        commit(Digest32::ZERO, decision_evidence),
        Err(AgentdIntuitionPolicyError::DecisionJournal)
    ));
    assert!(journal.cancel(&original.decision.record_id, pin).is_err());
    let anchor = LedgerAnchor {
        sequence: appended.sequence.get(),
        chain_digest: appended.chain_digest,
    };
    drop(host);
    drop(learning);
    drop(journal);
    let ledger = DurableLedger::recover(
        open_rw(&ledger_path)?,
        binding,
        64,
        LedgerRecovery::Acknowledged(anchor),
    )?;
    let witness = LedgerWitnessStore::recover(open_rw(&witness_path)?, binding)?;
    let (trust, _, _, _) = trust_material()?;
    let cold = LedgerWriter::from_durable(ledger, witness, trust, &parent, &parent)?;
    let current = std::fs::read(&file)?;
    assert!(
        OrdinaryDecisionFileV1::reopen(open_rw(&file)?, binding, digest("other"), pin).is_err()
    );
    assert!(
        OrdinaryDecisionFileV1::reopen(open_rw(&file)?, digest("other"), operation, pin).is_err()
    );
    assert!(
        OrdinaryDecisionFileV1::reopen(open_rw(&file)?, binding, operation, digest("other"))
            .is_err()
    );
    let ack = OrdinaryDecisionFileV1::reopen(open_rw(&file)?, binding, operation, pin)?;
    assert!(!ack.storage_uncertain());
    let fact = ack
        .inspect_owner(&cold)?
        .ok_or_else(|| anyhow::anyhow!("missing history"))?;
    assert_eq!(fact.state, HistoricalAppendStateV1::WitnessAcknowledged);
    assert_eq!(fact.append.event_digest, appended.event_digest);
    assert_eq!(fact.append.chain_digest, appended.chain_digest);
    assert_eq!(fact.append.sequence, appended.sequence);
    assert_eq!(std::fs::read(&file)?, current);
    let before = std::fs::read(directory.path().join("cancel"))?;
    assert!(current.starts_with(&before) && current.len() > before.len());
    for cut in [before.len(), before.len() + 1, current.len() - 1] {
        std::fs::write(&file, &current[..cut])?;
        let recovered = OrdinaryDecisionFileV1::reopen(open_rw(&file)?, binding, operation, pin)?;
        assert_eq!(recovered.storage_uncertain(), cut > before.len());
        assert_eq!(recovered.inspect_owner(&cold)?, Some(fact.clone()));
    }
    let mut bad = current;
    bad[10] ^= 1;
    std::fs::write(&file, bad)?;
    assert!(OrdinaryDecisionFileV1::reopen(open_rw(&file)?, binding, operation, pin).is_err());
    assert_eq!(cold.records()?.len(), 1);
    Ok(())
}
