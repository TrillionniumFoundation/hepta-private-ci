//! Ordinary signed facts using actual existing durable owners.
use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;

use codex_hepta_learning_ledger::*;
use codex_hepta_types::ProbabilityQ32;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

fn now_ms() -> TestResult<u64> {
    Ok(u64::try_from(
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)?
            .as_millis(),
    )?)
}

fn id(value: &str) -> TestResult<StableId> {
    Ok(StableId::new(value)?)
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

#[cfg(windows)]
#[path = "witness_failure_test_support.rs"]
mod witness_failure;

enum WitnessMode {
    Writable,
    // Preserve the existing fixture selector. Unix recovers a read-only handle;
    // Windows injects the post-initialization witness length fault below.
    ReadOnly,
}

struct Signing {
    pub now: u64,
    pub verifier: Arc<LearningEvidenceVerifierV1>,
    pub principals: Vec<AuthenticatedPrincipalV1>,
    keys: [SigningKey; 3],
    #[cfg(windows)]
    witness_fault: Option<witness_failure::WitnessTailFault>,
}

impl Signing {
    pub fn sign(
        &self,
        role: LearningEvidenceRoleV1,
        payload: &[u8],
    ) -> TestResult<SignedLearningEvidenceV1> {
        self.sign_until(role, payload, self.now + 30_000)
    }

    pub fn sign_until(
        &self,
        role: LearningEvidenceRoleV1,
        payload: &[u8],
        expires_at: u64,
    ) -> TestResult<SignedLearningEvidenceV1> {
        let index = match role {
            LearningEvidenceRoleV1::Generator => 0,
            LearningEvidenceRoleV1::Observer => 1,
            LearningEvidenceRoleV1::Evaluator => 2,
            _ => return Err("unsupported test role".into()),
        };
        let principal = &self.principals[index];
        let mut evidence = SignedLearningEvidenceV1 {
            evidence_id: id(&format!("native-evidence-{role:?}"))?,
            principal_id: principal.principal_id.clone(),
            role,
            trust_digest: self.verifier.trust_digest(),
            scope_digest: principal.scope_digest,
            objective_digest: self.verifier.objective_digest(),
            authority_epoch: principal.authority_epoch,
            issued_at: self.now - 50,
            expires_at,
            payload_digest: Digest32::of_bytes(payload),
            signature: [0; 64],
        };
        evidence.signature = self.keys[index].sign(&evidence.signing_bytes()).to_bytes();
        Ok(evidence)
    }
}

fn open_directory(path: &Path) -> std::io::Result<File> {
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;
        OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(0x0200_0000 | 0x0020_0000)
            .open(path)
    }
    #[cfg(not(windows))]
    {
        File::open(path)
    }
}

fn learning(path: &Path, mode: WitnessMode, now: u64) -> TestResult<(LedgerWriter, Signing)> {
    std::fs::create_dir(path)?;
    let keys = [
        SigningKey::from_bytes(&[11; 32]),
        SigningKey::from_bytes(&[22; 32]),
        SigningKey::from_bytes(&[33; 32]),
    ];
    let names = ["generator", "observer", "evaluator"];
    let roles = [
        LearningEvidenceRoleV1::Generator,
        LearningEvidenceRoleV1::Observer,
        LearningEvidenceRoleV1::Evaluator,
    ];
    let principals: Vec<_> = names
        .iter()
        .zip(&keys)
        .map(|(name, key)| {
            Ok(AuthenticatedPrincipalV1 {
                principal_id: id(name)?,
                credential_chain_digest: digest(&format!("{name}-credential")),
                signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
                scope_digest: digest("native-scope"),
                authority_epoch: 7,
                authenticated_at: now - 1_000,
                expires_at: now + 60_000,
            })
        })
        .collect::<TestResult<Vec<_>>>()?;
    let trust = LearningEvidenceTrustV1 {
        scope_digest: digest("native-scope"),
        objective_digest: digest("native-objective"),
        authority_epoch: 7,
        signers: principals
            .iter()
            .zip(&keys)
            .zip(roles)
            .map(|((principal, key), role)| {
                Ok(TrustedLearningSignerV1 {
                    principal: principal.clone(),
                    controller_id: id(&format!("{}-controller", principal.principal_id.as_str()))?,
                    verifying_key: key.verifying_key().to_bytes(),
                    roles: vec![role],
                    revoked_at: None,
                })
            })
            .collect::<TestResult<Vec<_>>>()?,
    };
    let root_key = SigningKey::from_bytes(&[99; 32]);
    let root = LearningTrustRootV1 {
        root_id: id("native-learning-root")?,
        scope_digest: digest("native-scope"),
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: now - 10_000,
        expires_at: now + 120_000,
        revoked_at: None,
    };
    let mut distribution = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("native-learning-distribution")?,
            generation: 1,
            effective_at: now - 500,
            trust,
        },
        root_id: root.root_id.clone(),
        issued_at: now - 600,
        expires_at: now + 60_000,
        signature: [0; 64],
    };
    distribution.signature = root_key.sign(&distribution.signing_bytes()?).to_bytes();
    let activated = activate_learning_trust(&root, distribution, /*previous*/ None, now)?;
    let verifier = Arc::new(activated.verifier().clone());
    let create = |name: &str| {
        OpenOptions::new()
            .create_new(true)
            .read(true)
            .write(true)
            .open(path.join(name))
    };
    let binding = digest("native-ledger-binding");
    let ledger = DurableLedger::create(create("ledger")?, binding, /*max_records*/ 64)?;
    #[cfg(not(windows))]
    let writable = LedgerWitnessStore::create(create("witness")?, binding)?;
    #[cfg(not(windows))]
    let witness = match mode {
        WitnessMode::Writable => writable,
        WitnessMode::ReadOnly => {
            drop(writable);
            LedgerWitnessStore::recover(File::open(path.join("witness"))?, binding)?
        }
    };
    #[cfg(windows)]
    let (witness, witness_fault) = match mode {
        WitnessMode::Writable => (
            LedgerWitnessStore::create(create("witness")?, binding)?,
            None,
        ),
        WitnessMode::ReadOnly => {
            let file = create("witness")?;
            let writable = LedgerWitnessStore::create(file.try_clone()?, binding)?;
            let fault = witness_failure::WitnessTailFault::capture(file)?;
            (writable, Some(fault))
        }
    };
    let parent = open_directory(path)?;
    let writer = LedgerWriter::from_durable(ledger, witness, activated, &parent, &parent)?;
    #[cfg(windows)]
    if let Some(fault) = &witness_fault {
        fault.arm()?;
    }
    Ok((
        writer,
        Signing {
            now,
            verifier,
            principals,
            keys,
            #[cfg(windows)]
            witness_fault,
        },
    ))
}

fn decision(name: &str) -> TestResult<ProductionDecisionV2> {
    let candidates = vec![id("read")?, id("abstain")?];
    Ok(ProductionDecisionV2 {
        record_id: id(&format!("{name}.decision"))?,
        episode_id: id(&format!("{name}.episode"))?,
        run_snapshot_digest: digest("native-run-snapshot"),
        objective_digest: digest("native-objective"),
        policy_digest: digest("native-policy"),
        candidate_ids: candidates.clone(),
        selected_candidate_id: id("read")?,
        selected_propensity: ProbabilityQ32::ONE,
        completeness: CandidateSetCompletenessReceiptV1 {
            set_id: id(&format!("{name}.candidate-set"))?,
            state_digest: digest("native-state"),
            generator_id: id("generator")?,
            generator_code_digest: digest("native-generator-code"),
            grammar_digest: digest("native-grammar"),
            hard_filter_digest: digest("native-hard-filter"),
            truncation_digest: digest("native-truncation"),
            candidates_digest: candidate_ids_digest_v2(&candidates),
            candidate_count: 2,
            omitted_count_bound: 0,
            canonical_order_digest: candidate_order_digest_v2(&candidates),
            complete_for_generator: true,
        },
        support_digest: digest("original-production-support"),
    })
}

use super::*;
use crate::AgentdIntuitionPolicyPinsV2;
use codex_hepta_contracts::AgentId;
use codex_hepta_types::FixedQ32;
use pretty_assertions::assert_eq;

struct Fixture {
    host: AgentdIntelligenceLearningHostV1,
    learning: Arc<IntuitionPolicyLearningSink>,
    policy: AgentdIntuitionPolicyHostV1,
    signing: Signing,
    root: tempfile::TempDir,
}

impl Fixture {
    fn new(mode: WitnessMode) -> TestResult<Self> {
        let root = tempfile::tempdir()?;
        let (writer, signing) = learning(&root.path().join("learning"), mode, now_ms()?)?;
        let learning = Arc::new(IntuitionPolicyLearningSink::new(writer));
        let policy = AgentdIntuitionPolicyHostV1::new_product(
            AgentId::parse("00000000-0000-4000-8000-000000000032")?,
            /*spawn_generation*/ 1,
            Arc::clone(&signing.verifier),
            AgentdIntuitionPolicyPinsV2 {
                policy_profile_digest: digest("native-policy-profile"),
                policy_digest: digest("native-policy"),
                policy_generation: codex_hepta_intuition::PolicyGeneration::new(/*value*/ 1)?,
                objective_class_digest: digest("native-objective-class"),
                model_artifact_digest: digest("native-model"),
                scorer_contract_digest: digest("native-scorer"),
                calibration_artifact_digest: digest("native-calibration"),
                ood_artifact_digest: digest("native-ood"),
                risk_rule_digest: digest("native-risk-rule"),
                rng_owner_digest: None,
            },
            Arc::clone(&learning),
        )?;
        let file = OpenOptions::new()
            .create_new(true)
            .read(true)
            .write(true)
            .open(root.path().join("outbox"))?;
        let outbox = Outbox::from_owned_file(file, &open_directory(root.path())?)?;
        let host = AgentdIntelligenceLearningHostV1::new(&policy, Arc::clone(&learning), outbox)?;
        Ok(Self {
            host,
            learning,
            policy,
            signing,
            root,
        })
    }

    fn decision_request(&self, name: &str) -> TestResult<AgentdIntelligenceDecisionAppendV1> {
        let decision = decision(name)?;
        let evidence = self.signing.sign(
            LearningEvidenceRoleV1::Generator,
            &decision_signing_payload_v2(&decision)?,
        )?;
        Ok(AgentdIntelligenceDecisionAppendV1 {
            expected_predecessor: Digest32::ZERO,
            run_id: decision.record_id.clone(),
            run_snapshot_digest: decision.run_snapshot_digest,
            decision_digest: decision.support_digest,
            decision,
            evidence,
        })
    }

    fn outcome_request(
        &self,
        decision: &AgentdIntelligenceDecisionAppendV1,
        predecessor: Digest32,
    ) -> TestResult<AgentdIntelligenceOutcomeAppendV1> {
        let now = self.signing.now;
        let outcome = AuthenticatedOutcomeV1 {
            record_id: id("independently-signed-outcome-record")?,
            outcome_id: id("observed-outcome")?,
            episode_id: decision.decision.episode_id.clone(),
            observer: self.signing.principals[1].clone(),
            observed_at: Some(now - 10),
            value: Some(FixedQ32::from_raw(/*raw*/ 1234)),
            unit_profile_digest: digest("units"),
            support_digest: digest("observation-support"),
            watermark: OutcomeWatermarkV1 {
                latest_observable_at: now - 5,
                expected_delay_profile_digest: digest("delay"),
                terminality: OutcomeTerminalityV1::Terminal,
                censoring_reason: None,
                correction_predecessor: None,
                finalized_at: Some(now - 2),
            },
        };
        let evidence = self.signing.sign(
            LearningEvidenceRoleV1::Observer,
            &outcome_signing_payload_v2(&outcome),
        )?;
        Ok(AgentdIntelligenceOutcomeAppendV1 {
            expected_predecessor: predecessor,
            run_id: decision.run_id.clone(),
            run_snapshot_digest: decision.run_snapshot_digest,
            decision_digest: decision.decision_digest,
            selected_candidate_id: decision.decision.selected_candidate_id.clone(),
            outcome,
            evidence,
        })
    }

    fn record_count(&self) -> TestResult<usize> {
        Ok(self
            .learning
            .with_writer(|w| w.records().map(|r| r.len()))??)
    }
}

#[test]
fn genesis_decision_and_distinct_signed_outcome_use_the_shared_owner() -> TestResult<()> {
    let fixture = Fixture::new(WitnessMode::Writable)?;
    let request = fixture.decision_request("ordinary-run")?;
    let original_decision = request.clone();
    let receipt = fixture.host.append_decision(request.clone())?;
    assert_eq!(receipt.disposition, Disposition::Acknowledged);
    let Knowledge::Acknowledged(decision_receipt) = receipt.knowledge else {
        return Err("new Decision did not return its actual writer receipt".into());
    };
    let outcome = fixture.outcome_request(&request, decision_receipt.chain_digest)?;
    assert_ne!(outcome.outcome.record_id, outcome.run_id);
    let original_outcome = outcome.clone();
    let receipt = fixture.host.append_outcome(outcome.clone())?;
    assert_eq!(receipt.disposition, Disposition::Acknowledged);
    assert!(matches!(receipt.knowledge, Knowledge::Acknowledged(_)));
    assert_eq!(request, original_decision);
    assert_eq!(outcome, original_outcome);
    assert_eq!(fixture.record_count()?, 2);
    assert_eq!(fixture.host.backlog()?, 0);
    let again = fixture.host.append_outcome(outcome)?;
    assert!(matches!(
        again.knowledge,
        Knowledge::Historical(HistoricalAppendReceiptV1 {
            state: HistoricalAppendStateV1::WitnessAcknowledged,
            ..
        })
    ));
    assert_eq!(fixture.record_count()?, 2);
    Ok(())
}

#[test]
fn genesis_input_does_not_bypass_the_current_chain_head() -> TestResult<()> {
    let fixture = Fixture::new(WitnessMode::Writable)?;
    let first = fixture
        .host
        .append_decision(fixture.decision_request("first")?)?;
    assert_eq!(first.disposition, Disposition::Acknowledged);
    let rejected = fixture
        .host
        .append_decision(fixture.decision_request("second")?)?;
    assert_eq!(rejected.disposition, Disposition::Rejected);
    assert_eq!(rejected.knowledge, Knowledge::NotAppended);
    assert_eq!(fixture.record_count()?, 1);
    Ok(())
}

#[test]
fn historical_ack_survives_expiry_without_authorizing_a_new_append() -> TestResult<()> {
    let fixture = Fixture::new(WitnessMode::Writable)?;
    let first = fixture.decision_request("already-recorded")?;
    let receipt = fixture.host.append_decision(first.clone())?;
    let Knowledge::Acknowledged(committed) = receipt.knowledge else {
        return Err("Decision was not acknowledged".into());
    };
    let future = fixture.signing.now + 90_000;
    let replay = fixture
        .host
        .append_command(Command::Decision(Box::new(first)), || Ok(future))?;
    let Knowledge::Historical(history) = replay.knowledge else {
        return Err("exact replay did not retain historical evidence".into());
    };
    assert_eq!(history.state, HistoricalAppendStateV1::WitnessAcknowledged);
    assert_eq!(history.append.chain_digest, committed.chain_digest);
    let mut fresh = fixture.decision_request("fresh-expired-request")?;
    fresh.expected_predecessor = committed.chain_digest;
    let rejected = fixture
        .host
        .append_command(Command::Decision(Box::new(fresh)), || Ok(future))?;
    assert_eq!(rejected.disposition, Disposition::Rejected);
    assert_eq!(rejected.knowledge, Knowledge::NotAppended);
    assert_eq!(fixture.record_count()?, 1);
    Ok(())
}

#[test]
fn unknown_physical_commit_is_not_classified_as_a_terminal_refusal() -> TestResult<()> {
    let intent = id("unknown-physical-append")?;
    let resolved = classify_append(
        &intent,
        /*historical*/ None,
        Err(ProductionLedgerError::Durable(
            DurableLedgerError::Indeterminate,
        )),
    )?;
    assert_eq!(resolved.state, State::Indeterminate);
    assert_eq!(resolved.receipt.disposition, Disposition::Indeterminate);
    assert_eq!(resolved.receipt.knowledge, Knowledge::PhysicalCommitUnknown);
    Ok(())
}

#[test]
fn committed_unacknowledged_fact_survives_a_poisoned_witness_and_expiry() -> TestResult<()> {
    let fixture = Fixture::new(WitnessMode::ReadOnly)?;
    let receipt = fixture
        .host
        .append_decision(fixture.decision_request("witness-pending")?)?;
    assert_eq!(receipt.disposition, Disposition::Indeterminate);
    let Knowledge::LedgerCommittedUnacknowledged(committed) = receipt.knowledge else {
        return Err("committed ledger fact was lost with the witness failure".into());
    };
    #[cfg(windows)]
    fixture
        .signing
        .witness_fault
        .as_ref()
        .ok_or("missing witness fault")?
        .remove_injected_tail()?;
    let stored = fixture
        .host
        .outbox
        .lock()
        .map_err(|_| "outbox mutex poisoned")?
        .record(&receipt.intent_id)
        .ok_or("missing pending record")?;
    assert_eq!(stored.state, State::CommittedUnacknowledged);
    assert_eq!(
        stored.terminal_evidence_digest,
        Some(committed.chain_digest)
    );
    assert_eq!(fixture.record_count()?, 1);
    assert_eq!(fixture.host.backlog()?, 1);
    let bytes = fixture.host.outbox_bytes_for_test()?;
    let future = fixture.signing.now + 90_000;
    assert!(matches!(
        fixture.host.reconcile_with_clock(|| Ok(future)),
        Err(Error::Ledger(ProductionLedgerError::Durable(
            DurableLedgerError::Poisoned
        )))
    ));
    assert_eq!(fixture.host.outbox_bytes_for_test()?, bytes);
    assert_eq!(
        fixture
            .host
            .outbox
            .lock()
            .map_err(|_| "outbox mutex poisoned")?
            .record(&receipt.intent_id),
        Some(stored)
    );
    assert_eq!(fixture.record_count()?, 1);
    Ok(())
}

#[test]
fn known_commit_without_matching_recovered_history_is_not_rejected_or_reappended() -> TestResult<()>
{
    let first = Fixture::new(WitnessMode::ReadOnly)?;
    let receipt = first
        .host
        .append_decision(first.decision_request("retained-known-commit")?)?;
    assert!(matches!(
        receipt.knowledge,
        Knowledge::LedgerCommittedUnacknowledged(_)
    ));
    #[cfg(windows)]
    first
        .signing
        .witness_fault
        .as_ref()
        .ok_or("missing witness fault")?
        .remove_injected_tail()?;
    let intent_id = receipt.intent_id;
    let Fixture {
        host,
        learning,
        policy,
        signing: _,
        root,
    } = first;
    drop(host);
    drop(policy);
    drop(learning);
    let path = root.path().join("outbox");
    let before = std::fs::read(&path)?;
    let outbox = Outbox::from_owned_file(
        OpenOptions::new().read(true).write(true).open(&path)?,
        &open_directory(root.path())?,
    )?;
    let original = outbox
        .record(&intent_id)
        .ok_or("retained known commit disappeared")?;
    assert_eq!(original.state, State::CommittedUnacknowledged);
    let recovered_without_original_history = Fixture::new(WitnessMode::Writable)?;
    let host = AgentdIntelligenceLearningHostV1::new(
        &recovered_without_original_history.policy,
        Arc::clone(&recovered_without_original_history.learning),
        outbox,
    )?;
    assert!(matches!(
        host.reconcile(),
        Err(Error::HistoricalStateMismatch)
    ));
    assert_eq!(
        host.outbox
            .lock()
            .map_err(|_| "outbox mutex poisoned")?
            .record(&intent_id),
        Some(original)
    );
    assert_eq!(host.outbox_bytes_for_test()?, before);
    assert_eq!(recovered_without_original_history.record_count()?, 0);
    Ok(())
}

#[test]
fn post_commit_outbox_io_failure_retains_the_actual_ack_and_fences_retry() -> TestResult<()> {
    let fixture = Fixture::new(WitnessMode::Writable)?;
    let request = fixture.decision_request("ack-before-outbox-update")?;
    let intent = Command::Decision(Box::new(request.clone())).intent()?;
    fixture
        .host
        .outbox
        .lock()
        .map_err(|_| "outbox mutex poisoned")?
        .prepare(intent)?;
    // A controlled backing-file lifecycle fault after Prepared, before ledger commit.
    fixture
        .host
        .outbox
        .lock()
        .map_err(|_| "outbox mutex poisoned")?
        .truncate_for_test()?;
    let error = fixture.host.append_decision(request);
    let Err(Error::RecoveryRequired {
        receipt,
        source: OutboxError::Corrupt,
    }) = error
    else {
        return Err("outbox failure did not retain the completed writer result".into());
    };
    assert_eq!(receipt.disposition, Disposition::Acknowledged);
    assert!(matches!(receipt.knowledge, Knowledge::Acknowledged(_)));
    assert_eq!(fixture.record_count()?, 1);
    assert!(matches!(
        fixture.host.reconcile(),
        Err(Error::Outbox(OutboxError::WriterFenced))
    ));
    assert_eq!(fixture.record_count()?, 1);
    assert!(fixture.host.outbox_bytes_for_test()?.is_empty());
    Ok(())
}

#[test]
fn constructor_requires_the_exact_existing_product_writer_arc() -> TestResult<()> {
    let first = Fixture::new(WitnessMode::Writable)?;
    let second = Fixture::new(WitnessMode::Writable)?;
    let file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(first.root.path().join("unbound-outbox"))?;
    let outbox = Outbox::from_owned_file(file, &open_directory(first.root.path())?)?;
    assert!(matches!(
        AgentdIntelligenceLearningHostV1::new(&first.policy, Arc::clone(&second.learning), outbox,),
        Err(Error::Owner(_))
    ));
    assert_eq!(first.record_count()?, 0);
    assert_eq!(second.record_count()?, 0);
    Ok(())
}

#[test]
fn outcome_relationships_are_checked_without_rewriting_signed_record_identity() -> TestResult<()> {
    let fixture = Fixture::new(WitnessMode::Writable)?;
    let decision = fixture.decision_request("relationship-run")?;
    let receipt = fixture.host.append_decision(decision.clone())?;
    let Knowledge::Acknowledged(committed) = receipt.knowledge else {
        return Err("Decision was not acknowledged".into());
    };
    let valid = fixture.outcome_request(&decision, committed.chain_digest)?;
    let mut wrong_run = valid.clone();
    wrong_run.run_id = id("different-decision")?;
    let mut wrong_snapshot = valid.clone();
    wrong_snapshot.run_snapshot_digest = digest("different-snapshot");
    let mut wrong_selection = valid.clone();
    wrong_selection.selected_candidate_id = id("abstain")?;
    let mut wrong_decision = valid.clone();
    wrong_decision.decision_digest = digest("different-support");
    for request in [wrong_run, wrong_snapshot, wrong_selection, wrong_decision] {
        assert_eq!(request.outcome, valid.outcome);
        assert_eq!(request.evidence, valid.evidence);
        let receipt = fixture.host.append_outcome(request)?;
        assert_eq!(receipt.disposition, Disposition::Rejected);
        assert_eq!(receipt.knowledge, Knowledge::NotAppended);
        assert_eq!(fixture.record_count()?, 1);
    }
    let receipt = fixture.host.append_outcome(valid)?;
    assert_eq!(receipt.disposition, Disposition::Acknowledged);
    assert_eq!(fixture.record_count()?, 2);
    Ok(())
}

#[test]
fn exact_outcome_codec_retains_stable_id_watermark_fields() -> TestResult<()> {
    let fixture = Fixture::new(WitnessMode::Writable)?;
    let decision = fixture.decision_request("codec-run")?;
    let mut request = fixture.outcome_request(&decision, digest("codec-predecessor"))?;
    request.outcome.watermark.correction_predecessor = Some(id("original-outcome-stable-id")?);
    request.outcome.watermark.censoring_reason = Some(id("observer-censored")?);
    request.outcome.watermark.terminality = OutcomeTerminalityV1::Censored;
    request.outcome.observed_at = None;
    request.outcome.value = None;
    request.evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&request.outcome),
    )?;
    let original = request.clone();
    let intent = Command::Outcome(Box::new(request)).intent()?;
    let Command::Outcome(decoded) = Command::decode(&intent)? else {
        return Err("outcome codec changed the command kind".into());
    };
    assert_eq!(*decoded, original);
    assert_eq!(fixture.record_count()?, 0);
    Ok(())
}

#[test]
fn unknown_physical_commit_is_preserved_after_expired_admission() -> TestResult<()> {
    let fixture = Fixture::new(WitnessMode::Writable)?;
    let request = fixture.decision_request("retained-unknown-commit")?;
    let intent = Command::Decision(Box::new(request)).intent()?;
    let stored = {
        let mut outbox = fixture
            .host
            .outbox
            .lock()
            .map_err(|_| "outbox mutex poisoned")?;
        let prepared = outbox.prepare(intent)?;
        // Model the persisted result of an ambiguous previous append, without
        // manufacturing a committed receipt or adding an actual ledger fact.
        outbox.transition(
            &prepared.intent.intent_id,
            prepared.revision,
            State::Indeterminate,
            digest("original-unknown-append-result"),
        )?
    };
    let before = fixture.host.outbox_bytes_for_test()?;
    let future = fixture.signing.now + 90_000;
    let summary = fixture.host.reconcile_with_clock(|| Ok(future))?;
    assert_eq!(summary.indeterminate, 1);
    assert_eq!(summary.acknowledged, 0);
    assert_eq!(summary.rejected, 0);
    assert_eq!(summary.revoked, 0);
    assert_eq!(
        fixture
            .host
            .outbox
            .lock()
            .map_err(|_| "outbox mutex poisoned")?
            .record(&stored.intent.intent_id),
        Some(stored),
    );
    assert_eq!(fixture.host.outbox_bytes_for_test()?, before);
    assert_eq!(fixture.record_count()?, 0);
    Ok(())
}

#[test]
fn operational_ledger_failures_preserve_the_prepared_outbox() -> TestResult<()> {
    let fixture = Fixture::new(WitnessMode::Writable)?;
    let request = fixture.decision_request("owner-failure-is-not-request-rejection")?;
    let intent = Command::Decision(Box::new(request)).intent()?;
    let prepared = fixture
        .host
        .outbox
        .lock()
        .map_err(|_| "outbox mutex poisoned")?
        .prepare(intent)?;
    let before = fixture.host.outbox_bytes_for_test()?;
    for error in [
        LedgerError::InternalInvariant,
        LedgerError::RecordLimitExceeded,
        LedgerError::SequenceOverflow,
        LedgerError::Arithmetic,
        LedgerError::SnapshotHeadMismatch,
        LedgerError::SnapshotRecordMismatch(1),
    ] {
        for failure in [
            ProductionLedgerError::Ledger(error.clone()),
            ProductionLedgerError::Durable(DurableLedgerError::Semantic(error.clone())),
        ] {
            let result = classify_append(
                &prepared.intent.intent_id,
                /*historical*/ None,
                Err(failure),
            );
            let Err(Error::Ledger(actual)) = result else {
                return Err("operational failure became a terminal outbox result".into());
            };
            let actual = match actual {
                ProductionLedgerError::Ledger(actual)
                | ProductionLedgerError::Durable(DurableLedgerError::Semantic(actual)) => actual,
                _ => return Err("the original typed ledger error was changed".into()),
            };
            assert_eq!(actual, error);
        }
    }
    assert_eq!(
        fixture
            .host
            .outbox
            .lock()
            .map_err(|_| "outbox mutex poisoned")?
            .record(&prepared.intent.intent_id),
        Some(prepared),
    );
    assert_eq!(fixture.host.outbox_bytes_for_test()?, before);
    assert_eq!(fixture.record_count()?, 0);
    assert_eq!(fixture.host.backlog()?, 1);
    Ok(())
}

#[test]
fn shared_recording_observes_an_existing_outcome_without_appending_again() -> TestResult<()> {
    let fixture = Fixture::new(WitnessMode::Writable)?;
    let decision = fixture.decision_request("physical-observed-decision")?;
    let receipt = fixture.host.append_decision(decision.clone())?;
    let Knowledge::Acknowledged(decision_ack) = receipt.knowledge else {
        return Err("Decision was not acknowledged".into());
    };
    let outcome = fixture.outcome_request(&decision, decision_ack.chain_digest)?;
    let command = Command::Outcome(Box::new(outcome));
    let intent = command.intent()?;
    fixture
        .host
        .outbox
        .lock()
        .map_err(|_| "outbox mutex poisoned")?
        .prepare(intent.clone())?;
    // The actual sole writer committed while its outbox acknowledgement was
    // unavailable. Reconciliation may inspect only this exact stored fact.
    fixture
        .learning
        .with_writer(|writer| command.append(writer, fixture.signing.now))??;
    assert_eq!(fixture.record_count()?, 2);
    let observed = fixture.host.observe_recorded_history()?;
    assert_eq!(observed.acknowledged, 1);
    assert_eq!(observed.indeterminate, 0);
    assert_eq!(fixture.record_count()?, 2);
    let row = fixture
        .host
        .outbox
        .lock()
        .map_err(|_| "outbox mutex poisoned")?
        .record(&intent.intent_id)
        .ok_or("Outcome row disappeared")?;
    assert_eq!(row.state, State::Acknowledged);
    assert_eq!(row.intent, intent);
    let again = fixture.host.observe_recorded_history()?;
    assert_eq!(again, AgentdIntelligenceReconciliationSummaryV1::default());
    assert_eq!(fixture.record_count()?, 2);
    Ok(())
}

#[test]
fn shared_recording_observation_cannot_append_an_uncommitted_outcome() -> TestResult<()> {
    let fixture = Fixture::new(WitnessMode::Writable)?;
    let decision = fixture.decision_request("physical-uncommitted-decision")?;
    let receipt = fixture.host.append_decision(decision.clone())?;
    let Knowledge::Acknowledged(decision_ack) = receipt.knowledge else {
        return Err("Decision was not acknowledged".into());
    };
    let command = Command::Outcome(Box::new(
        fixture.outcome_request(&decision, decision_ack.chain_digest)?,
    ));
    let intent = command.intent()?;
    fixture
        .host
        .outbox
        .lock()
        .map_err(|_| "outbox mutex poisoned")?
        .prepare(intent.clone())?;
    let before = fixture.host.outbox_bytes_for_test()?;
    assert!(matches!(
        fixture.host.observe_recorded_history(),
        Err(Error::Binding)
    ));
    assert_eq!(fixture.record_count()?, 1);
    assert_eq!(fixture.host.outbox_bytes_for_test()?, before);
    let row = fixture
        .host
        .outbox
        .lock()
        .map_err(|_| "outbox mutex poisoned")?
        .record(&intent.intent_id)
        .ok_or("Outcome row disappeared")?;
    assert_eq!(row.state, State::Prepared);
    assert_eq!(row.intent, intent);
    Ok(())
}
