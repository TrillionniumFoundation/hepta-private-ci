//! Normal policy commit, persistence, and current-admission boundary fixtures.
use crate as codex_hepta_agentd;
include!("../tests/support/intuition_policy_v3_fixture.rs");

use crate::AgentdError;
use crate::AgentdIntelligenceAppendKnowledgeV1 as Knowledge;
use crate::AgentdIntelligenceLearningErrorV1 as RecordingError;
use crate::IntelligenceLearningOutboxStateV1 as OutboxState;
use crate::IntelligenceLearningOutboxV1 as Outbox;
use crate::PreparedAgentdIntuitionDecisionV3;
use codex_hepta_learning_ledger::DurableLedgerError;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::ProductionLedgerError;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;

#[cfg(windows)]
#[path = "witness_failure_test_support.rs"]
mod witness_failure;

enum WitnessMode {
    Writable,
    // Preserve the existing fixture selector. Unix recovers a read-only handle;
    // Windows injects the post-initialization witness length fault below.
    ReadOnly,
}

struct Fixture {
    host: Option<AgentdIntuitionPolicyHostV1>,
    learning: Arc<IntuitionPolicyLearningSink>,
    verifier: Arc<LearningEvidenceVerifierV1>,
    pins: AgentdIntuitionPolicyPinsV2,
    prepared: PreparedAgentdIntuitionDecisionV3,
    evidence: SignedLearningEvidenceV1,
    agent: AgentId,
    binding: Digest32,
    #[cfg(windows)]
    witness_fault: Option<witness_failure::WitnessTailFault>,
    root: tempfile::TempDir,
}

impl Fixture {
    fn new(mode: WitnessMode) -> Result<Self> {
        Self::new_for_snapshot(mode, digest("snapshot:policy-recording"))
    }

    fn new_for_snapshot(mode: WitnessMode, run_snapshot_digest: Digest32) -> Result<Self> {
        let root = tempdir()?;
        let agent = AgentId::parse("019153a4-3088-7e03-a56a-9b1964f75dde")?;
        let (request, profile) = request_and_profile()?;
        let (scoring, assignment) = commitments(&request, &profile)?;
        let (activated, verifier, keys, principals) = trust_material()?;
        let binding = digest("binding:policy-recording");
        for name in ["ledger", "witness", "outbox"] {
            File::create(root.path().join(name))?;
        }
        let ledger = DurableLedger::create(
            open_rw(&root.path().join("ledger"))?,
            binding,
            /*max_records*/ 64,
        )?;
        #[cfg(not(windows))]
        let writable = LedgerWitnessStore::create(open_rw(&root.path().join("witness"))?, binding)?;
        #[cfg(not(windows))]
        let witness = match mode {
            WitnessMode::Writable => writable,
            WitnessMode::ReadOnly => {
                drop(writable);
                LedgerWitnessStore::recover(File::open(root.path().join("witness"))?, binding)?
            }
        };
        #[cfg(windows)]
        let (witness, witness_fault) = match mode {
            WitnessMode::Writable => (
                LedgerWitnessStore::create(open_rw(&root.path().join("witness"))?, binding)?,
                None,
            ),
            WitnessMode::ReadOnly => {
                let file = open_rw(&root.path().join("witness"))?;
                let writable = LedgerWitnessStore::create(file.try_clone()?, binding)?;
                let fault = witness_failure::WitnessTailFault::capture(file)?;
                (writable, Some(fault))
            }
        };
        let parent = open_directory_for_sync(root.path())?;
        let learning = Arc::new(IntuitionPolicyLearningSink::new(
            LedgerWriter::from_durable(ledger, witness, activated, &parent, &parent)?,
        ));
        let pins = AgentdIntuitionPolicyPinsV2 {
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
        };
        let host = AgentdIntuitionPolicyHostV1::new_product(
            agent.clone(),
            SPAWN_GENERATION,
            Arc::clone(&verifier),
            pins.clone(),
            Arc::clone(&learning),
        )?
        .with_learning_outbox(Outbox::from_owned_file(
            open_rw(&root.path().join("outbox"))?,
            &parent,
        )?)?;
        let completeness = sign_evidence(
            &verifier,
            &principals[0],
            &keys[0],
            LearningEvidenceRoleV1::Generator,
            /*evidence_id*/ "recording:completeness",
            &canonical_completeness_evidence_payload_v1(&request)?,
        )?;
        let profile_evidence = sign_evidence(
            &verifier,
            &principals[1],
            &keys[1],
            LearningEvidenceRoleV1::Evaluator,
            /*evidence_id*/ "recording:profile",
            &canonical_profile_qualification_payload_v1(&profile)?,
        )?;
        let runtime = sign_evidence(
            &verifier,
            &principals[2],
            &keys[2],
            LearningEvidenceRoleV1::Observer,
            /*evidence_id*/ "recording:runtime",
            &canonical_runtime_commitment_payload_v2(&request, &profile, &scoring, &assignment)?,
        )?;
        let prepared = host.prepare_v3(
            &agent,
            SPAWN_GENERATION,
            request,
            profile,
            scoring,
            assignment,
            IntuitionQualificationEvidenceV2 {
                completeness: &completeness,
                profile_qualification: &profile_evidence,
                runtime: &runtime,
            },
            id("episode:policy-recording")?,
            run_snapshot_digest,
            NOW,
        )?;
        assert!(matches!(
            prepared.decision().decision.disposition,
            ProductionDispositionV1::Selected(_)
        ));
        let payload = prepared
            .decision_signing_payload()?
            .ok_or_else(|| anyhow::anyhow!("selected payload"))?;
        let evidence = sign_evidence(
            &verifier,
            &principals[0],
            &keys[0],
            LearningEvidenceRoleV1::Generator,
            /*evidence_id*/ "recording:decision",
            &payload,
        )?;
        #[cfg(windows)]
        if let Some(fault) = &witness_fault {
            fault.arm()?;
        }
        Ok(Self {
            host: Some(host),
            learning,
            verifier,
            pins,
            prepared,
            evidence,
            agent,
            binding,
            #[cfg(windows)]
            witness_fault,
            root,
        })
    }

    fn host(&self) -> Result<&AgentdIntuitionPolicyHostV1> {
        self.host
            .as_ref()
            .ok_or_else(|| anyhow::anyhow!("policy host must be present"))
    }

    fn commit(
        &self,
        now: u64,
    ) -> Result<crate::AgentdIntuitionDecisionReceiptV2, AgentdIntuitionPolicyError> {
        self.host
            .as_ref()
            .ok_or(AgentdIntuitionPolicyError::ProductHostRequired)?
            .commit_v3(
                &self.agent,
                SPAWN_GENERATION,
                self.prepared.clone(),
                Digest32::ZERO,
                Some(self.evidence.clone()),
                now,
            )
    }

    fn journal_bytes(&self) -> Result<Vec<u8>> {
        let recording = self
            .host()?
            .product
            .as_ref()
            .and_then(|product| product.recording.as_ref())
            .ok_or_else(|| anyhow::anyhow!("policy recording must be present"))?;
        Ok(recording.outbox_bytes_for_test()?)
    }

    fn learning_bytes(&self) -> Result<(Vec<u8>, Vec<u8>)> {
        Ok(self.learning.with_writer(
            codex_hepta_learning_ledger::LedgerWriter::durable_file_bytes_for_qualification,
        )??)
    }

    fn rows(&self) -> Result<Vec<serde_json::Value>> {
        String::from_utf8(self.journal_bytes()?)?
            .lines()
            .map(|line| Ok(serde_json::from_str(line)?))
            .collect()
    }

    fn reopen_outbox(&mut self, change: impl FnOnce(&mut Outbox) -> Result<()>) -> Result<()> {
        drop(
            self.host
                .take()
                .ok_or_else(|| anyhow::anyhow!("old host"))?,
        );
        let parent = open_directory_for_sync(self.root.path())?;
        let mut outbox =
            Outbox::from_owned_file(open_rw(&self.root.path().join("outbox"))?, &parent)?;
        change(&mut outbox)?;
        self.host = Some(
            AgentdIntuitionPolicyHostV1::new_product(
                self.agent.clone(),
                SPAWN_GENERATION,
                Arc::clone(&self.verifier),
                self.pins.clone(),
                Arc::clone(&self.learning),
            )?
            .with_learning_outbox(outbox)?,
        );
        Ok(())
    }

    fn reopen_unacknowledged(self) -> Result<Self> {
        let Self {
            host,
            learning,
            verifier,
            pins,
            prepared,
            evidence,
            agent,
            binding,
            #[cfg(windows)]
            witness_fault,
            root,
        } = self;
        #[cfg(windows)]
        drop(witness_fault);
        drop(host);
        drop(learning);
        let parent = open_directory_for_sync(root.path())?;
        let ledger = DurableLedger::recover(
            open_rw(&root.path().join("ledger"))?,
            binding,
            /*max_records*/ 64,
            LedgerRecovery::Unacknowledged,
        )?;
        let witness = LedgerWitnessStore::recover(open_rw(&root.path().join("witness"))?, binding)?;
        let (trust, _, _, _) = trust_material()?;
        let learning = Arc::new(IntuitionPolicyLearningSink::new(
            LedgerWriter::from_durable(ledger, witness, trust, &parent, &parent)?,
        ));
        let host = AgentdIntuitionPolicyHostV1::new_product(
            agent.clone(),
            SPAWN_GENERATION,
            Arc::clone(&verifier),
            pins.clone(),
            Arc::clone(&learning),
        )?
        .with_learning_outbox(Outbox::from_owned_file(
            open_rw(&root.path().join("outbox"))?,
            &parent,
        )?)?;
        Ok(Self {
            host: Some(host),
            learning,
            verifier,
            pins,
            prepared,
            evidence,
            agent,
            binding,
            #[cfg(windows)]
            witness_fault: None,
            root,
        })
    }

    fn wait_until_prepared(&self) -> Result<()> {
        let deadline = Instant::now() + Duration::from_secs(/*secs*/ 5);
        while std::fs::metadata(self.root.path().join("outbox"))?.len() == 0 {
            anyhow::ensure!(Instant::now() < deadline, "policy outbox was not prepared");
            std::thread::sleep(Duration::from_millis(/*millis*/ 1));
        }
        Ok(())
    }
}

#[test]
fn configured_policy_records_original_payload_and_replays_one_durable_decision() -> Result<()> {
    let fixture = Fixture::new(WitnessMode::Writable)?;
    let first = fixture.commit(NOW)?;
    let original_journal = fixture.journal_bytes()?;
    let replay = fixture.commit(NOW)?;
    let first_append = first
        .learning
        .ok_or_else(|| anyhow::anyhow!("actual first append"))?;
    let replay_append = replay
        .learning
        .ok_or_else(|| anyhow::anyhow!("actual replay append"))?;
    assert_eq!(first_append.disposition, AppendDisposition::Appended);
    assert_eq!(
        replay_append.disposition,
        AppendDisposition::IdempotentReplay
    );
    assert_eq!(first_append.event_digest, replay_append.event_digest);
    assert_eq!(first_append.chain_digest, replay_append.chain_digest);
    assert_eq!(first_append.sequence, replay_append.sequence);
    assert_eq!(fixture.journal_bytes()?, original_journal);
    let rows = fixture.rows()?;
    assert_eq!(rows.len(), 2);
    assert_eq!(rows[0]["schema_version"], serde_json::json!(3));
    assert_eq!(rows[0]["kind"], serde_json::json!("policy_decision"));
    assert_eq!(rows[1]["state"], serde_json::json!("acknowledged"));
    let bytes: Vec<u8> = serde_json::from_value(rows[0]["payload"].clone())?;
    let payload: serde_json::Value = serde_json::from_slice(&bytes)?;
    assert_eq!(
        payload["prepared_digest"],
        serde_json::json!(fixture.prepared.prepared_digest().to_string())
    );
    assert_eq!(
        payload["evidence"]["signature"],
        serde_json::json!(fixture.evidence.signature.to_vec())
    );
    let Fixture {
        root,
        host,
        learning,
        binding,
        ..
    } = fixture;
    drop(host);
    drop(learning);
    let parent = open_directory_for_sync(root.path())?;
    let ledger = DurableLedger::recover(
        open_rw(&root.path().join("ledger"))?,
        binding,
        /*max_records*/ 64,
        LedgerRecovery::Acknowledged(LedgerAnchor {
            sequence: first_append.sequence.get(),
            chain_digest: first_append.chain_digest,
        }),
    )?;
    let witness = LedgerWitnessStore::recover(open_rw(&root.path().join("witness"))?, binding)?;
    let (trust, _, _, _) = trust_material()?;
    let recovered = LedgerWriter::from_durable(ledger, witness, trust, &parent, &parent)?;
    assert_eq!(recovered.records()?.len(), 1);
    assert_eq!(recovered.snapshot()?.records().len(), 1);
    Ok(())
}

#[test]
fn policy_qualification_expiry_is_checked_after_waiting_for_the_same_writer() -> Result<()> {
    let fixture = Fixture::new(WitnessMode::Writable)?;
    let clock = AtomicU64::new(NOW);
    let before = fixture.learning_bytes()?.0;
    let result = std::thread::scope(|scope| -> Result<_> {
        let guard = fixture
            .learning
            .writer
            .lock()
            .map_err(|_| anyhow::anyhow!("writer lock"))?;
        let worker = scope.spawn(|| {
            fixture
                .host()?
                .commit_v3_with_clock(
                    &fixture.agent,
                    SPAWN_GENERATION,
                    fixture.prepared.clone(),
                    Digest32::ZERO,
                    Some(fixture.evidence.clone()),
                    || Ok(clock.load(Ordering::Acquire)),
                )
                .map_err(anyhow::Error::from)
        });
        fixture.wait_until_prepared()?;
        clock.store(/*val*/ 200, Ordering::Release);
        drop(guard);
        worker
            .join()
            .map_err(|_| anyhow::anyhow!("commit thread panicked"))?
    });
    let error = result
        .err()
        .ok_or_else(|| anyhow::anyhow!("expired policy must be refused"))?;
    assert!(matches!(
        error.downcast_ref::<AgentdIntuitionPolicyError>(),
        Some(AgentdIntuitionPolicyError::PreparedEvidenceExpired)
    ));
    assert_eq!(
        fixture
            .rows()?
            .last()
            .ok_or_else(|| anyhow::anyhow!("prepared row"))?["state"],
        serde_json::json!("prepared")
    );
    assert_eq!(fixture.learning_bytes()?.0, before);
    Ok(())
}

#[test]
fn policy_current_admission_refusal_after_writer_wait_keeps_prepared_intent() -> Result<()> {
    let fixture = Fixture::new(WitnessMode::Writable)?;
    let admitted = AtomicBool::new(true);
    let result = std::thread::scope(|scope| -> Result<_> {
        let guard = fixture
            .learning
            .writer
            .lock()
            .map_err(|_| anyhow::anyhow!("writer lock"))?;
        let worker = scope.spawn(|| {
            fixture
                .host()?
                .commit_v3_with_clock(
                    &fixture.agent,
                    SPAWN_GENERATION,
                    fixture.prepared.clone(),
                    Digest32::ZERO,
                    Some(fixture.evidence.clone()),
                    || {
                        if admitted.load(Ordering::Acquire) {
                            Ok(NOW)
                        } else {
                            Err(AgentdIntuitionPolicyError::RunStartAdmission(
                                AgentdError::GenerationFenced(
                                    "normal owner lifecycle changed while queued".to_string(),
                                ),
                            ))
                        }
                    },
                )
                .map_err(anyhow::Error::from)
        });
        fixture.wait_until_prepared()?;
        admitted.store(/*val*/ false, Ordering::Release);
        drop(guard);
        worker
            .join()
            .map_err(|_| anyhow::anyhow!("commit thread panicked"))?
    });
    let error = result
        .err()
        .ok_or_else(|| anyhow::anyhow!("current admission must be refused"))?;
    assert!(matches!(
        error.downcast_ref::<AgentdIntuitionPolicyError>(),
        Some(AgentdIntuitionPolicyError::RunStartAdmission(
            AgentdError::GenerationFenced(_)
        ))
    ));
    assert_eq!(fixture.rows()?.len(), 1);
    assert_eq!(
        fixture
            .learning
            .with_writer(|writer| writer.records())??
            .len(),
        0
    );
    Ok(())
}

#[test]
fn acknowledged_policy_fact_survives_current_qualification_expiry() -> Result<()> {
    let fixture = Fixture::new(WitnessMode::Writable)?;
    let receipt = fixture
        .commit(NOW)?
        .learning
        .ok_or_else(|| anyhow::anyhow!("append"))?;
    let bytes = fixture.journal_bytes()?;
    let error = fixture
        .commit(/*now*/ 200)
        .err()
        .ok_or_else(|| anyhow::anyhow!("expired admission"))?;
    let AgentdIntuitionPolicyError::AdmissionWithRetainedLearning {
        knowledge, source, ..
    } = error
    else {
        anyhow::bail!("expected retained historical fact");
    };
    assert!(matches!(
        *source,
        AgentdIntuitionPolicyError::PreparedEvidenceExpired
    ));
    let Knowledge::Historical(history) = *knowledge else {
        anyhow::bail!("verified history required");
    };
    assert_eq!(history.state, HistoricalAppendStateV1::WitnessAcknowledged);
    assert_eq!(history.append.chain_digest, receipt.chain_digest);
    assert_eq!(fixture.journal_bytes()?, bytes);
    assert_eq!(
        fixture
            .learning
            .with_writer(|writer| writer.records())??
            .len(),
        1
    );
    Ok(())
}

#[test]
fn real_committed_unwitnessed_policy_stays_known_after_admission_expiry() -> Result<()> {
    let fixture = Fixture::new(WitnessMode::ReadOnly)?;
    let first = fixture
        .commit(NOW)
        .err()
        .ok_or_else(|| anyhow::anyhow!("faulted witness"))?;
    let AgentdIntuitionPolicyError::AdmissionWithRetainedLearning { knowledge, .. } = first else {
        anyhow::bail!("actual ledger commit must be retained");
    };
    let Knowledge::LedgerCommittedUnacknowledged(committed) = *knowledge else {
        anyhow::bail!("actual ledger receipt is required without a witness acknowledgement");
    };
    #[cfg(windows)]
    fixture
        .witness_fault
        .as_ref()
        .ok_or_else(|| anyhow::anyhow!("missing witness fault"))?
        .remove_injected_tail()?;
    let bytes = fixture.journal_bytes()?;
    let ledger_bytes = fixture.learning_bytes()?.0;
    let witness_bytes = fixture.learning_bytes()?.1;
    let poisoned = fixture
        .commit(/*now*/ 200)
        .err()
        .ok_or_else(|| anyhow::anyhow!("poisoned witness must require normal recovery"))?;
    assert!(matches!(
        poisoned,
        AgentdIntuitionPolicyError::LearningRecording(source)
            if matches!(*source, RecordingError::Ledger(ProductionLedgerError::Durable(
                DurableLedgerError::Poisoned
            )))
    ));
    assert_eq!(fixture.journal_bytes()?, bytes);
    assert_eq!(
        fixture
            .rows()?
            .last()
            .ok_or_else(|| anyhow::anyhow!("known state"))?["state"],
        serde_json::json!("committed_unacknowledged")
    );
    assert_eq!(fixture.learning_bytes()?.0, ledger_bytes);
    assert_eq!(fixture.learning_bytes()?.1, witness_bytes);

    // Reopen the actual owned files without claiming the failed witness append
    // was acknowledged. The normal writer verifies the one-record witness lag.
    let fixture = fixture.reopen_unacknowledged()?;
    let error = fixture
        .commit(/*now*/ 200)
        .err()
        .ok_or_else(|| anyhow::anyhow!("expired admission"))?;
    let AgentdIntuitionPolicyError::AdmissionWithRetainedLearning {
        knowledge, source, ..
    } = error
    else {
        anyhow::bail!("known commit must be retained");
    };
    assert!(matches!(
        *source,
        AgentdIntuitionPolicyError::PreparedEvidenceExpired
    ));
    let Knowledge::Historical(history) = *knowledge else {
        anyhow::bail!("verified recovered history is required");
    };
    assert_eq!(
        history.state,
        HistoricalAppendStateV1::LedgerCommittedUnacknowledged
    );
    assert_eq!(history.append.chain_digest, committed.chain_digest);
    assert_eq!(history.append.sequence, committed.sequence);
    assert_eq!(history.witness.anchor.sequence, 0);
    assert_eq!(fixture.journal_bytes()?, bytes);
    assert_eq!(fixture.learning_bytes()?.0, ledger_bytes);
    assert_eq!(fixture.learning_bytes()?.1, witness_bytes);
    let observed = fixture.host()?.observe_learning_recording()?;
    assert_eq!(observed.indeterminate, 1);
    assert_eq!(observed.acknowledged, 0);
    assert_eq!(
        fixture
            .learning
            .with_writer(|writer| writer.records())??
            .len(),
        1
    );
    Ok(())
}

#[test]
fn reopened_policy_without_complete_current_proof_only_reports_pending_admission() -> Result<()> {
    let mut fixture = Fixture::new(WitnessMode::Writable)?;
    assert!(matches!(
        fixture.commit(/*now*/ 200),
        Err(AgentdIntuitionPolicyError::PreparedEvidenceExpired)
    ));
    let bytes = fixture.journal_bytes()?;
    fixture.reopen_outbox(|_| Ok(()))?;
    let error = fixture
        .host()?
        .observe_learning_recording()
        .err()
        .ok_or_else(|| anyhow::anyhow!("pending proof"))?;
    assert!(
        matches!(error, AgentdIntuitionPolicyError::LearningRecording(source)
        if matches!(*source, RecordingError::CurrentPolicyAdmissionRequired { retained_state: OutboxState::Prepared, .. }))
    );
    assert_eq!(fixture.journal_bytes()?, bytes);
    assert_eq!(
        fixture
            .learning
            .with_writer(|writer| writer.records())??
            .len(),
        0
    );
    Ok(())
}

#[test]
fn old_unknown_policy_state_is_not_changed_to_terminal_rejection() -> Result<()> {
    let mut fixture = Fixture::new(WitnessMode::Writable)?;
    assert!(matches!(
        fixture.commit(/*now*/ 200),
        Err(AgentdIntuitionPolicyError::PreparedEvidenceExpired)
    ));
    let original_unknown = digest("ordinary retained unknown-result fixture");
    fixture.reopen_outbox(|outbox| {
        let record = outbox
            .reconcileable()
            .into_iter()
            .next()
            .ok_or_else(|| anyhow::anyhow!("prepared"))?;
        outbox.transition(
            &record.intent.intent_id,
            record.revision,
            OutboxState::Indeterminate,
            original_unknown,
        )?;
        Ok(())
    })?;
    let bytes = fixture.journal_bytes()?;
    let error = fixture
        .commit(/*now*/ 200)
        .err()
        .ok_or_else(|| anyhow::anyhow!("expired admission"))?;
    assert!(
        matches!(error, AgentdIntuitionPolicyError::AdmissionWithRetainedLearning { knowledge, source, .. }
        if matches!(*knowledge, Knowledge::PhysicalCommitUnknown)
            && matches!(*source, AgentdIntuitionPolicyError::PreparedEvidenceExpired))
    );
    assert_eq!(fixture.journal_bytes()?, bytes);
    assert_eq!(
        fixture
            .learning
            .with_writer(|writer| writer.records())??
            .len(),
        0
    );
    Ok(())
}

#[test]
fn original_run_start_bound_generator_decision_appends_once_and_keeps_signed_payload() -> Result<()>
{
    let original = crate::objective_runtime::test_run_start_record(
        "run.original-policy",
        /*sequence*/ 1,
        codex_hepta_learning_ledger::RunStartObjectiveDispositionV1::Compiled,
    );
    let canonical = digest("canonical snapshot stays unchanged");
    let bound = crate::agentd_intelligence_decision_snapshot_digest_v1(&original, canonical)?;
    assert_ne!(bound, canonical);
    let fixture = Fixture::new_for_snapshot(WitnessMode::Writable, bound)?;
    let original_evidence = fixture.evidence.clone();
    let payload = fixture
        .prepared
        .decision_signing_payload()?
        .ok_or_else(|| anyhow::anyhow!("original Generator payload"))?;
    let first = fixture
        .commit(NOW)?
        .learning
        .ok_or_else(|| anyhow::anyhow!("first durable receipt"))?;
    let replay = fixture
        .commit(NOW)?
        .learning
        .ok_or_else(|| anyhow::anyhow!("exact replay receipt"))?;
    assert_eq!(first.disposition, AppendDisposition::Appended);
    assert_eq!(replay.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(first.chain_digest, replay.chain_digest);
    assert_eq!(first.sequence, replay.sequence);
    assert_eq!(fixture.evidence, original_evidence);
    let records = fixture.learning.with_writer(|writer| writer.records())??;
    assert_eq!(records.len(), 1);
    let codex_hepta_learning_ledger::LedgerEvent::AuthenticatedDecisionV2(decision) =
        &records[0].event
    else {
        anyhow::bail!("signed production Decision expected");
    };
    assert_eq!(decision.run_snapshot_digest, bound);
    assert_eq!(
        fixture.evidence.payload_digest,
        Digest32::of_bytes(&payload)
    );
    let rows = fixture.rows()?;
    let bytes: Vec<u8> = serde_json::from_value(rows[0]["payload"].clone())?;
    let retained: serde_json::Value = serde_json::from_slice(&bytes)?;
    assert_eq!(
        retained["evidence"]["signature"],
        serde_json::json!(original_evidence.signature.to_vec())
    );
    assert_eq!(rows[1]["state"], serde_json::json!("acknowledged"));
    Ok(())
}

#[test]
fn generator_signature_for_unbound_snapshot_is_rejected_without_rewriting_it() -> Result<()> {
    let original = crate::objective_runtime::test_run_start_record(
        "run.original-policy",
        /*sequence*/ 1,
        codex_hepta_learning_ledger::RunStartObjectiveDispositionV1::Compiled,
    );
    let canonical = digest("canonical snapshot stays unchanged");
    let bound = crate::agentd_intelligence_decision_snapshot_digest_v1(&original, canonical)?;
    let old = Fixture::new_for_snapshot(WitnessMode::Writable, canonical)?;
    let mut fixture = Fixture::new_for_snapshot(WitnessMode::Writable, bound)?;
    fixture.evidence = old.evidence;
    let original_signature = fixture.evidence.signature;
    let ledger_before = fixture.learning_bytes()?.0;
    let witness_before = fixture.learning_bytes()?.1;
    assert!(matches!(
        fixture.commit(NOW),
        Err(AgentdIntuitionPolicyError::Learning(
            ProductionLedgerError::Evidence(_)
        ))
    ));
    assert_eq!(fixture.evidence.signature, original_signature);
    assert_eq!(fixture.learning_bytes()?.0, ledger_before);
    assert_eq!(fixture.learning_bytes()?.1, witness_before);
    assert_eq!(
        fixture
            .learning
            .with_writer(|writer| writer.records())??
            .len(),
        0
    );
    let rows = fixture.rows()?;
    assert_eq!(rows.len(), 1);
    assert_eq!(rows[0]["state"], serde_json::json!("prepared"));
    Ok(())
}

#[path = "intuition_policy_capability_tests.rs"]
mod capability_tests;
