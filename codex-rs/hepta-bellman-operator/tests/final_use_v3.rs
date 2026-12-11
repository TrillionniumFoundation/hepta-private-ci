use std::fs::File;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_bellman_operator::FinalUseError;
use codex_hepta_bellman_operator::RuntimeLimitsV1;
use codex_hepta_bellman_operator::TabularOperatorSampleV1;
use codex_hepta_bellman_operator::TrainingProfileV1;
use codex_hepta_bellman_operator::UnboundTabularOperatorPlanV3;
use codex_hepta_bellman_operator::UnboundWorldModelDatasetV3;
use codex_hepta_bellman_operator::WorkControlError;
use codex_hepta_bellman_operator::WorldModelProfileV1;
use codex_hepta_bellman_operator::WorldModelSampleV1;
use codex_hepta_bellman_operator::fit_tabular_operator_verified_v3;
use codex_hepta_bellman_operator::fit_transition_model_verified_v3;
use codex_hepta_bellman_operator::revalidate_tabular_candidate_for_publication_v3;
use codex_hepta_bellman_operator::revalidate_world_model_candidate_for_publication_v3;
use codex_hepta_bellman_operator::verify_tabular_operator_plan_v3;
use codex_hepta_bellman_operator::verify_world_model_dataset_v3;
use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::CandidateSetCompletenessReceiptV1;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::LearningTrustDistributionV1;
use codex_hepta_learning_ledger::LearningTrustRootV1;
use codex_hepta_learning_ledger::LedgerWitnessStore;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::ProductionDecisionV2;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::SignedLearningTrustDistributionV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use codex_hepta_learning_ledger::activate_learning_trust;
use codex_hepta_learning_ledger::candidate_ids_digest_v2;
use codex_hepta_learning_ledger::candidate_order_digest_v2;
use codex_hepta_learning_ledger::dataset_freeze_signing_payload_v2;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

const NOW: u64 = 50;
static NEXT_FIXTURE: AtomicU64 = AtomicU64::new(/*v*/ 1);
static NEXT_EVIDENCE: AtomicU64 = AtomicU64::new(/*v*/ 1);

fn id(value: impl AsRef<str>) -> StableId {
    StableId::new(value.as_ref()).unwrap()
}

fn digest(value: impl AsRef<[u8]>) -> Digest32 {
    Digest32::of_bytes(value.as_ref())
}

fn key(seed: u8) -> SigningKey {
    SigningKey::from_bytes(&[seed; 32])
}

fn trusted(
    name: &str,
    controller: &str,
    seed: u8,
    role: LearningEvidenceRoleV1,
) -> TrustedLearningSignerV1 {
    let signing = key(seed);
    TrustedLearningSignerV1 {
        principal: AuthenticatedPrincipalV1 {
            principal_id: id(name),
            credential_chain_digest: digest(format!("{name}-credential")),
            signing_key_digest: Digest32::of_bytes(&signing.verifying_key().to_bytes()),
            scope_digest: digest("scope"),
            authority_epoch: 7,
            authenticated_at: 10,
            expires_at: 100,
        },
        controller_id: id(controller),
        verifying_key: signing.verifying_key().to_bytes(),
        roles: vec![role],
        revoked_at: None,
    }
}

fn trust() -> LearningEvidenceTrustV1 {
    LearningEvidenceTrustV1 {
        scope_digest: digest("scope"),
        objective_digest: digest("objective"),
        authority_epoch: 7,
        signers: vec![
            trusted(
                "generator",
                "generator-controller",
                /*seed*/ 1,
                LearningEvidenceRoleV1::Generator,
            ),
            trusted(
                "observer",
                "observer-controller",
                /*seed*/ 2,
                LearningEvidenceRoleV1::Observer,
            ),
            trusted(
                "evaluator",
                "evaluator-controller",
                /*seed*/ 3,
                LearningEvidenceRoleV1::Evaluator,
            ),
        ],
    }
}

fn principal(name: &str) -> AuthenticatedPrincipalV1 {
    trust()
        .signers
        .into_iter()
        .find(|signer| signer.principal.principal_id == id(name))
        .expect("fixture principal is root-authorized")
        .principal
}

fn activated_trust() -> ActivatedLearningTrustV1 {
    let signing = key(/*seed*/ 99);
    let root = LearningTrustRootV1 {
        root_id: id("learning-root"),
        scope_digest: digest("scope"),
        verifying_key: signing.verifying_key().to_bytes(),
        valid_from: 1,
        expires_at: 200,
        revoked_at: None,
    };
    let mut signed = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("trust-distribution"),
            generation: 1,
            effective_at: 20,
            trust: trust(),
        },
        root_id: root.root_id.clone(),
        issued_at: 15,
        expires_at: 90,
        signature: [0; 64],
    };
    signed.signature = signing.sign(&signed.signing_bytes().unwrap()).to_bytes();
    activate_learning_trust(&root, signed, /*previous*/ None, NOW).unwrap()
}

fn sign(
    verifier: &LearningEvidenceVerifierV1,
    name: &str,
    role: LearningEvidenceRoleV1,
    payload: &[u8],
) -> SignedLearningEvidenceV1 {
    let seed = match name {
        "generator" => 1,
        "observer" => 2,
        "evaluator" => 3,
        _ => panic!("unknown fixture principal"),
    };
    let nonce = NEXT_EVIDENCE.fetch_add(/*val*/ 1, Ordering::Relaxed);
    let mut evidence = SignedLearningEvidenceV1 {
        evidence_id: id(format!("evidence-{name}-{nonce}")),
        principal_id: id(name),
        role,
        trust_digest: verifier.trust_digest(),
        scope_digest: digest("scope"),
        objective_digest: digest("objective"),
        authority_epoch: 7,
        issued_at: 20,
        expires_at: 90,
        payload_digest: Digest32::of_bytes(payload),
        signature: [0; 64],
    };
    evidence.signature = key(seed).sign(&evidence.signing_bytes()).to_bytes();
    evidence
}

struct Fixture {
    root: PathBuf,
}

impl Fixture {
    fn new() -> Self {
        for _ in 0..64 {
            let suffix = NEXT_FIXTURE.fetch_add(/*val*/ 1, Ordering::Relaxed);
            let root = std::env::temp_dir().join(format!(
                "hepta-bellman-final-use-v3-{}-{suffix}",
                std::process::id()
            ));
            let mut builder = std::fs::DirBuilder::new();
            builder.recursive(/*recursive*/ false);
            #[cfg(unix)]
            {
                use std::os::unix::fs::DirBuilderExt;
                builder.mode(/*mode*/ 0o700);
            }
            match builder.create(&root) {
                Ok(()) => return Self { root },
                Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => continue,
                Err(error) => panic!("cannot create owned fixture directory: {error}"),
            }
        }
        panic!("cannot allocate a fresh fixture directory");
    }

    fn create_file(&self, name: &str) -> File {
        let mut options = File::options();
        options
            .read(/*read*/ true)
            .write(/*write*/ true)
            .create_new(/*create_new*/ true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            options.mode(/*mode*/ 0o600);
        }
        options.open(self.root.join(name)).unwrap()
    }

    fn directory(&self) -> File {
        #[cfg(windows)]
        {
            use std::os::windows::fs::OpenOptionsExt;
            File::options()
                .read(/*read*/ true)
                .write(/*write*/ true)
                .custom_flags(/*flags*/ 0x0200_0000)
                .open(&self.root)
                .unwrap()
        }
        #[cfg(not(windows))]
        {
            File::open(&self.root).unwrap()
        }
    }

    fn writer(&self) -> LedgerWriter {
        let binding = digest("final-use-v3-ledger-binding");
        let ledger =
            DurableLedger::create(self.create_file("ledger"), binding, /*max_records*/ 64).unwrap();
        let witness = LedgerWitnessStore::create(self.create_file("witness"), binding).unwrap();
        let ledger_directory = self.directory();
        let witness_directory = self.directory();
        LedgerWriter::from_durable(
            ledger,
            witness,
            activated_trust(),
            &ledger_directory,
            &witness_directory,
        )
        .unwrap()
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.root);
    }
}

fn decision(prefix: &str) -> ProductionDecisionV2 {
    let selected = id(format!("{prefix}.selected"));
    let candidates = vec![selected.clone(), id(format!("{prefix}.abstain"))];
    ProductionDecisionV2 {
        record_id: id(format!("{prefix}.decision-record")),
        episode_id: id(format!("{prefix}.episode")),
        run_snapshot_digest: digest(format!("{prefix}.run-snapshot")),
        objective_digest: digest("objective"),
        policy_digest: digest("policy"),
        candidate_ids: candidates.clone(),
        selected_candidate_id: selected,
        selected_propensity: ProbabilityQ32::ONE,
        completeness: CandidateSetCompletenessReceiptV1 {
            set_id: id(format!("{prefix}.candidate-set")),
            state_digest: digest(format!("{prefix}.state")),
            generator_id: id("generator"),
            generator_code_digest: digest("generator-code"),
            grammar_digest: digest("grammar"),
            hard_filter_digest: digest("hard-filter"),
            truncation_digest: digest("truncation"),
            candidates_digest: candidate_ids_digest_v2(&candidates),
            candidate_count: 2,
            omitted_count_bound: 0,
            canonical_order_digest: candidate_order_digest_v2(&candidates),
            complete_for_generator: true,
        },
        support_digest: digest(format!("{prefix}.support")),
    }
}

fn outcome(
    record_id: &str,
    outcome_id: &str,
    predecessor: Option<&str>,
    episode_id: &str,
    value: i64,
) -> AuthenticatedOutcomeV1 {
    AuthenticatedOutcomeV1 {
        record_id: id(record_id),
        outcome_id: id(outcome_id),
        episode_id: id(episode_id),
        observer: principal("observer"),
        observed_at: Some(40),
        value: Some(FixedQ32::from_raw(value)),
        unit_profile_digest: digest("reward-units"),
        support_digest: digest(format!("support-{record_id}")),
        watermark: OutcomeWatermarkV1 {
            latest_observable_at: 45,
            expected_delay_profile_digest: digest("delay-profile"),
            terminality: OutcomeTerminalityV1::Terminal,
            censoring_reason: None,
            correction_predecessor: predecessor.map(id),
            finalized_at: Some(46),
        },
    }
}

fn collect(owner: &mut LedgerWriter, prefix: &str, value: i64) -> StableId {
    let decision = decision(prefix);
    let signed = sign(
        owner.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&decision).unwrap(),
    );
    let head = owner.witness_frontier().unwrap().anchor.chain_digest;
    owner.append_decision(head, decision, &signed, NOW).unwrap();

    let outcome_id = id(format!("{prefix}.result"));
    let outcome = outcome(
        &format!("{prefix}.outcome-record"),
        outcome_id.as_str(),
        /*predecessor*/ None,
        &format!("{prefix}.episode"),
        value,
    );
    let signed = sign(
        owner.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&outcome),
    );
    let head = owner.witness_frontier().unwrap().anchor.chain_digest;
    owner.append_outcome(head, outcome, &signed, NOW).unwrap();
    outcome_id
}

fn qualified_dataset() -> (Fixture, LedgerWriter, DatasetSnapshotReceiptV3, StableId) {
    let fixture = Fixture::new();
    let mut owner = fixture.writer();
    let first_outcome = collect(&mut owner, "first", /*value*/ 0);
    collect(&mut owner, "second", FixedQ32::ONE.raw());
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("dataset"),
        objective_digest: digest("objective"),
        inclusion_policy_digest: digest("inclusion-policy"),
    };
    let payload = dataset_freeze_signing_payload_v2(&owner.snapshot().unwrap(), &plan).unwrap();
    let evidence = sign(
        owner.verifier(),
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        &payload,
    );
    let receipt = owner.freeze_dataset(plan, &evidence, NOW).unwrap();
    assert_eq!(receipt.snapshot.source_record_digests.len(), 4);
    assert_eq!(receipt.snapshot.pending_outcomes, 0);
    assert_eq!(receipt.snapshot.censored_outcomes, 0);
    owner.revalidate_dataset_snapshot(&receipt, NOW).unwrap();
    (fixture, owner, receipt, first_outcome)
}

fn runtime() -> RuntimeLimitsV1 {
    RuntimeLimitsV1::new(
        /*max_duration_millis*/ 10_000, /*max_operations*/ 1_000_000,
    )
    .unwrap()
}

fn training_profile(
    receipt: &DatasetSnapshotReceiptV3,
    maximum_absolute_error: FixedQ32,
) -> TrainingProfileV1 {
    TrainingProfileV1::new(
        Generation::new(/*value*/ 1).unwrap(),
        receipt.snapshot.objective_digest,
        digest("sensor-core"),
        receipt.snapshot.eligible_frontier,
        /*minimum_samples_per_cell*/ 1,
        maximum_absolute_error,
        runtime(),
    )
    .unwrap()
}

fn tabular_input(
    receipt: &DatasetSnapshotReceiptV3,
    varying_targets: bool,
) -> UnboundTabularOperatorPlanV3 {
    let sensor = id("sensor");
    let action = id("action");
    let samples = receipt
        .snapshot
        .source_record_digests
        .iter()
        .enumerate()
        .map(|(index, evidence_digest)| TabularOperatorSampleV1 {
            sample_id: id(format!("sample-{index}")),
            sensor_id: sensor.clone(),
            action_id: action.clone(),
            target: if varying_targets {
                FixedQ32::from_raw(i64::try_from(index).unwrap())
            } else {
                FixedQ32::ZERO
            },
            evidence_digest: *evidence_digest,
        })
        .collect();
    UnboundTabularOperatorPlanV3 {
        artifact_id: id("artifact"),
        producer_id: id("producer"),
        sensor_ids: vec![sensor],
        action_ids: vec![action],
        samples,
    }
}

fn append_correction(owner: &mut LedgerWriter, predecessor: &StableId) {
    let correction = outcome(
        "correction.record",
        "correction.result",
        Some(predecessor.as_str()),
        "first.episode",
        FixedQ32::ONE.raw(),
    );
    let signed = sign(
        owner.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&correction),
    );
    let head = owner.witness_frontier().unwrap().anchor.chain_digest;
    owner
        .append_outcome(head, correction, &signed, NOW)
        .unwrap();
}

fn world_input(
    receipt: &DatasetSnapshotReceiptV3,
    split_next_states: bool,
) -> UnboundWorldModelDatasetV3 {
    let samples = receipt
        .snapshot
        .source_record_digests
        .iter()
        .enumerate()
        .map(|(index, evidence_digest)| WorldModelSampleV1 {
            sample_id: id(format!("world-sample-{index}")),
            state_id: id("state"),
            action_id: id("action"),
            next_state_id: if split_next_states && index % 2 == 1 {
                id("next-b")
            } else {
                id("next-a")
            },
            outcome: FixedQ32::ZERO,
            evidence_digest: *evidence_digest,
        })
        .collect();
    UnboundWorldModelDatasetV3 {
        model_id: id("world-model"),
        samples,
    }
}

fn world_profile(receipt: &DatasetSnapshotReceiptV3) -> WorldModelProfileV1 {
    WorldModelProfileV1::new(
        Generation::new(/*value*/ 1).unwrap(),
        receipt.snapshot.objective_digest,
        digest("sensor-core"),
        receipt.snapshot.eligible_frontier,
        /*minimum_support_per_state_action*/ 1,
        FixedQ32::ZERO,
        runtime(),
    )
    .unwrap()
}

#[test]
fn tabular_v3_uses_profile_control_and_only_hands_off_pinned_payload() {
    let (_fixture, owner, receipt, _) = qualified_dataset();
    let profile = training_profile(&receipt, FixedQ32::ONE);
    let (verified, cancellation) = verify_tabular_operator_plan_v3(
        &owner,
        tabular_input(&receipt, /*varying_targets*/ false),
        &profile,
        receipt,
        NOW,
    )
    .unwrap();
    assert!(!cancellation.is_cancelled());
    let fitted = fit_tabular_operator_verified_v3(&owner, verified, NOW).unwrap();
    let ready = revalidate_tabular_candidate_for_publication_v3(&owner, fitted, NOW).unwrap();
    let prepared = ready.prepare_pinned_payload(&owner, NOW).unwrap();
    assert!(!prepared.pin().payload_digest.is_zero());
    let loaded = prepared.into_loaded(&owner, NOW).unwrap();
    let prediction = loaded.predict(&id("sensor"), &id("action")).unwrap();
    assert_eq!(prediction.value, FixedQ32::ZERO);
    assert!(!prediction.authority.grants_any());
}

#[test]
fn tabular_v3_observes_cancellation_and_fit_time_currentness() {
    let (_fixture, mut owner, receipt, predecessor) = qualified_dataset();
    let profile = training_profile(&receipt, FixedQ32::ONE);
    let (verified, cancellation) = verify_tabular_operator_plan_v3(
        &owner,
        tabular_input(&receipt, /*varying_targets*/ false),
        &profile,
        receipt.clone(),
        NOW,
    )
    .unwrap();
    cancellation.cancel();
    assert!(matches!(
        fit_tabular_operator_verified_v3(&owner, verified, NOW),
        Err(FinalUseError::WorkControl(WorkControlError::Cancelled))
    ));

    let (verified, _) = verify_tabular_operator_plan_v3(
        &owner,
        tabular_input(&receipt, /*varying_targets*/ false),
        &profile,
        receipt,
        NOW,
    )
    .unwrap();
    append_correction(&mut owner, &predecessor);
    assert!(matches!(
        fit_tabular_operator_verified_v3(&owner, verified, NOW),
        Err(FinalUseError::Ledger(_))
    ));
}

#[test]
fn tabular_v3_revalidates_again_before_publication() {
    let (_fixture, mut owner, receipt, predecessor) = qualified_dataset();
    let profile = training_profile(&receipt, FixedQ32::ONE);
    let (verified, _) = verify_tabular_operator_plan_v3(
        &owner,
        tabular_input(&receipt, /*varying_targets*/ false),
        &profile,
        receipt,
        NOW,
    )
    .unwrap();
    let fitted = fit_tabular_operator_verified_v3(&owner, verified, NOW).unwrap();
    append_correction(&mut owner, &predecessor);
    assert!(matches!(
        revalidate_tabular_candidate_for_publication_v3(&owner, fitted, NOW),
        Err(FinalUseError::Ledger(_))
    ));
}

#[test]
fn canonical_error_budget_is_an_admission_condition() {
    let (_fixture, owner, receipt, _) = qualified_dataset();
    let profile = training_profile(&receipt, FixedQ32::ZERO);
    let (verified, _) = verify_tabular_operator_plan_v3(
        &owner,
        tabular_input(&receipt, /*varying_targets*/ true),
        &profile,
        receipt,
        NOW,
    )
    .unwrap();
    assert!(matches!(
        fit_tabular_operator_verified_v3(&owner, verified, NOW),
        Err(FinalUseError::Binding("tabular error budget"))
    ));
}

#[test]
fn world_v3_enforces_uncertainty_and_keeps_raw_model_private() {
    let (_fixture, owner, receipt, _) = qualified_dataset();
    let profile = world_profile(&receipt);
    let (verified, cancellation) = verify_world_model_dataset_v3(
        &owner,
        world_input(&receipt, /*split_next_states*/ false),
        &profile,
        receipt.clone(),
        NOW,
    )
    .unwrap();
    assert!(!cancellation.is_cancelled());
    let fitted = fit_transition_model_verified_v3(&owner, verified, NOW).unwrap();
    let ready = revalidate_world_model_candidate_for_publication_v3(&owner, fitted, NOW).unwrap();
    assert!(!ready.model_digest().is_zero());
    assert_eq!(ready.dataset_digest(), receipt.snapshot.dataset_digest);
    assert_eq!(ready.profile_digest(), profile.digest());

    let (verified, _) = verify_world_model_dataset_v3(
        &owner,
        world_input(&receipt, /*split_next_states*/ true),
        &profile,
        receipt,
        NOW,
    )
    .unwrap();
    assert!(matches!(
        fit_transition_model_verified_v3(&owner, verified, NOW),
        Err(FinalUseError::Binding("world uncertainty budget"))
    ));
}

#[test]
fn tabular_v3_revalidates_after_ready_before_preparation() {
    let (_fixture, mut owner, receipt, predecessor) = qualified_dataset();
    let profile = training_profile(&receipt, FixedQ32::ONE);
    let (verified, _) = verify_tabular_operator_plan_v3(
        &owner,
        tabular_input(&receipt, /*varying_targets*/ false),
        &profile,
        receipt,
        NOW,
    )
    .unwrap();
    let fitted = fit_tabular_operator_verified_v3(&owner, verified, NOW).unwrap();
    let ready = revalidate_tabular_candidate_for_publication_v3(&owner, fitted, NOW).unwrap();
    append_correction(&mut owner, &predecessor);
    assert!(matches!(
        ready.prepare_pinned_payload(&owner, NOW),
        Err(FinalUseError::Ledger(_))
    ));
}

#[test]
fn tabular_v3_revalidates_prepared_payload_before_load() {
    let (_fixture, mut owner, receipt, predecessor) = qualified_dataset();
    let profile = training_profile(&receipt, FixedQ32::ONE);
    let (verified, _) = verify_tabular_operator_plan_v3(
        &owner,
        tabular_input(&receipt, /*varying_targets*/ false),
        &profile,
        receipt,
        NOW,
    )
    .unwrap();
    let fitted = fit_tabular_operator_verified_v3(&owner, verified, NOW).unwrap();
    let ready = revalidate_tabular_candidate_for_publication_v3(&owner, fitted, NOW).unwrap();
    let prepared = ready.prepare_pinned_payload(&owner, NOW).unwrap();
    append_correction(&mut owner, &predecessor);
    assert!(matches!(
        prepared.into_loaded(&owner, NOW),
        Err(FinalUseError::Ledger(_))
    ));
}

#[test]
fn tabular_v3_cancellation_remains_effective_during_final_handoff() {
    let (_fixture, owner, receipt, _) = qualified_dataset();
    let profile = training_profile(&receipt, FixedQ32::ONE);
    let (verified, cancellation) = verify_tabular_operator_plan_v3(
        &owner,
        tabular_input(&receipt, /*varying_targets*/ false),
        &profile,
        receipt.clone(),
        NOW,
    )
    .unwrap();
    let fitted = fit_tabular_operator_verified_v3(&owner, verified, NOW).unwrap();
    let ready = revalidate_tabular_candidate_for_publication_v3(&owner, fitted, NOW).unwrap();
    cancellation.cancel();
    assert!(matches!(
        ready.prepare_pinned_payload(&owner, NOW),
        Err(FinalUseError::WorkControl(WorkControlError::Cancelled))
    ));

    let (verified, cancellation) = verify_tabular_operator_plan_v3(
        &owner,
        tabular_input(&receipt, /*varying_targets*/ false),
        &profile,
        receipt,
        NOW,
    )
    .unwrap();
    let fitted = fit_tabular_operator_verified_v3(&owner, verified, NOW).unwrap();
    let ready = revalidate_tabular_candidate_for_publication_v3(&owner, fitted, NOW).unwrap();
    let prepared = ready.prepare_pinned_payload(&owner, NOW).unwrap();
    cancellation.cancel();
    assert!(matches!(
        prepared.into_loaded(&owner, NOW),
        Err(FinalUseError::WorkControl(WorkControlError::Cancelled))
    ));
}

#[test]
fn v3_admission_rejects_empty_input_before_membership_work() {
    let (_fixture, owner, receipt, _) = qualified_dataset();
    let profile = training_profile(&receipt, FixedQ32::ONE);
    let mut input = tabular_input(&receipt, /*varying_targets*/ false);
    input.samples.clear();
    assert!(matches!(
        verify_tabular_operator_plan_v3(&owner, input, &profile, receipt.clone(), NOW),
        Err(FinalUseError::Learned(
            codex_hepta_bellman_operator::StrictLearnedOperatorError::Learned(
                codex_hepta_bellman_operator::LearnedOperatorError::SampleLimit
            )
        ))
    ));

    let profile = world_profile(&receipt);
    let mut input = world_input(&receipt, /*split_next_states*/ false);
    input.samples.clear();
    assert!(matches!(
        verify_world_model_dataset_v3(&owner, input, &profile, receipt, NOW),
        Err(FinalUseError::WorldModel(
            codex_hepta_bellman_operator::WorldModelError::EmptyDataset
        ))
    ));
}
