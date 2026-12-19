//! Real signed durable-ledger fixtures; local test keys grant no runtime authority.
#![allow(
    clippy::unwrap_used,
    reason = "fixture setup and assertions must fail immediately"
)]

use super::*;
use crate::TerminalCellProfileV1;
use crate::freeze_terminal_cell_from_owner_v1;
use codex_hepta_learning_ledger::*;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

#[path = "owner_terminal_numeric_tests.rs"]
mod numeric;

#[path = "owner_terminal_controlled_tests.rs"]
mod controlled;

#[path = "owner_terminal_observed_tests.rs"]
mod observed;

static NEXT: AtomicU64 = AtomicU64::new(0);

fn id(value: &str) -> StableId {
    StableId::new(value.to_owned()).unwrap()
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn trust() -> LearningEvidenceTrustV1 {
    let signers = [
        ("generator", 1, LearningEvidenceRoleV1::Generator),
        ("observer", 2, LearningEvidenceRoleV1::Observer),
        ("evaluator", 4, LearningEvidenceRoleV1::Evaluator),
    ]
    .into_iter()
    .map(|(name, seed, role)| {
        let key = SigningKey::from_bytes(&[seed; 32]);
        TrustedLearningSignerV1 {
            principal: AuthenticatedPrincipalV1 {
                principal_id: id(name),
                credential_chain_digest: digest(&format!("{name}-credential")),
                signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
                scope_digest: digest("scope"),
                authority_epoch: 7,
                authenticated_at: 10,
                expires_at: 100,
            },
            controller_id: id(&format!("{name}-controller")),
            verifying_key: key.verifying_key().to_bytes(),
            roles: vec![role],
            revoked_at: None,
        }
    })
    .collect();
    LearningEvidenceTrustV1 {
        scope_digest: digest("scope"),
        objective_digest: digest("objective"),
        authority_epoch: 7,
        signers,
    }
}

fn activated_trust() -> ActivatedLearningTrustV1 {
    let root_key = SigningKey::from_bytes(&[99; 32]);
    let root = LearningTrustRootV1 {
        root_id: id("test-root"),
        scope_digest: digest("scope"),
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: 1,
        expires_at: 200,
        revoked_at: None,
    };
    let mut signed = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("test-distribution"),
            generation: 1,
            effective_at: 20,
            trust: trust(),
        },
        root_id: root.root_id.clone(),
        issued_at: 15,
        expires_at: 90,
        signature: [0; 64],
    };
    signed.signature = root_key.sign(&signed.signing_bytes().unwrap()).to_bytes();
    activate_learning_trust(&root, signed, /*previous*/ None, /*now*/ 50).unwrap()
}

fn sign(
    owner: &LedgerWriter,
    name: &str,
    role: LearningEvidenceRoleV1,
    payload: &[u8],
) -> SignedLearningEvidenceV1 {
    let seed = match name {
        "generator" => 1,
        "observer" => 2,
        "evaluator" => 4,
        _ => panic!("fixture signer"),
    };
    let mut evidence = SignedLearningEvidenceV1 {
        evidence_id: id(&format!("evidence-{name}")),
        principal_id: id(name),
        role,
        trust_digest: owner.verifier().trust_digest(),
        scope_digest: digest("scope"),
        objective_digest: digest("objective"),
        authority_epoch: 7,
        issued_at: 20,
        expires_at: 90,
        payload_digest: Digest32::of_bytes(payload),
        signature: [0; 64],
    };
    evidence.signature = SigningKey::from_bytes(&[seed; 32])
        .sign(&evidence.signing_bytes())
        .to_bytes();
    evidence
}

struct Fixture {
    root: PathBuf,
}
impl Fixture {
    fn new() -> Self {
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let root = std::env::temp_dir().join(format!(
            "hepta-owner-terminal-joint-{}-{serial}",
            std::process::id()
        ));
        fs::create_dir(&root).unwrap();
        Self { root }
    }
    fn directory(&self) -> File {
        #[cfg(windows)]
        {
            use std::os::windows::fs::OpenOptionsExt;
            OpenOptions::new()
                .read(true)
                .write(true)
                .custom_flags(0x0200_0000 | 0x0020_0000)
                .open(&self.root)
                .unwrap()
        }
        #[cfg(not(windows))]
        File::open(&self.root).unwrap()
    }
    fn writer(&self) -> LedgerWriter {
        let file = |name| {
            OpenOptions::new()
                .read(true)
                .write(true)
                .create_new(true)
                .open(self.root.join(name))
                .unwrap()
        };
        let max_records = 64;
        let ledger = DurableLedger::create(file("ledger"), digest("binding"), max_records).unwrap();
        let witness = LedgerWitnessStore::create(file("witness"), digest("binding")).unwrap();
        LedgerWriter::from_durable(
            ledger,
            witness,
            activated_trust(),
            &self.directory(),
            &self.directory(),
        )
        .unwrap()
    }
}
impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.root);
    }
}

fn append_decision(owner: &mut LedgerWriter, prefix: &str, selected: &str) -> Digest32 {
    let candidates = vec![id("read"), id("abstain")];
    let request = ProductionDecisionV2 {
        record_id: id(&format!("{prefix}.decision")),
        episode_id: id(&format!("{prefix}.episode")),
        run_snapshot_digest: digest("run-snapshot"),
        objective_digest: digest("objective"),
        policy_digest: digest("policy"),
        candidate_ids: candidates.clone(),
        selected_candidate_id: id(selected),
        selected_propensity: ProbabilityQ32::ONE,
        completeness: CandidateSetCompletenessReceiptV1 {
            set_id: id("candidate-set"),
            state_digest: digest("state"),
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
        support_digest: digest("decision-support"),
    };
    let signed = sign(
        owner,
        "generator",
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&request).unwrap(),
    );
    let head = owner.witness_frontier().unwrap().anchor.chain_digest;
    owner
        .append_decision(head, request, &signed, /*now*/ 50)
        .unwrap()
        .event_digest
}

fn observation(
    record: &str,
    episode: &str,
    raw: i64,
    predecessor: Option<&str>,
) -> AuthenticatedOutcomeV1 {
    AuthenticatedOutcomeV1 {
        record_id: id(&format!("{record}.outcome-record")),
        outcome_id: id(&format!("{record}.outcome")),
        episode_id: id(&format!("{episode}.episode")),
        observer: trust()
            .signers
            .into_iter()
            .find(|s| s.principal.principal_id == id("observer"))
            .unwrap()
            .principal,
        observed_at: Some(40),
        value: Some(FixedQ32::from_raw(raw)),
        unit_profile_digest: digest("reward-units"),
        support_digest: digest("outcome-support"),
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

fn append_outcome(owner: &mut LedgerWriter, value: AuthenticatedOutcomeV1) -> Digest32 {
    let signed = sign(
        owner,
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&value),
    );
    let head = owner.witness_frontier().unwrap().anchor.chain_digest;
    owner
        .append_outcome(head, value, &signed, /*now*/ 50)
        .unwrap()
        .event_digest
}

fn collect(owner: &mut LedgerWriter, prefix: &str, action: &str, raw: i64) {
    append_decision(owner, prefix, action);
    append_outcome(
        owner,
        observation(prefix, prefix, raw, /*predecessor*/ None),
    );
}

fn dataset(owner: &LedgerWriter, name: &str) -> DatasetSnapshotReceiptV3 {
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id(name),
        objective_digest: digest("objective"),
        inclusion_policy_digest: digest("all-active-owner-episodes"),
    };
    let signed = sign(
        owner,
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        &dataset_freeze_signing_payload_v2(&owner.snapshot().unwrap(), &plan).unwrap(),
    );
    owner.freeze_dataset(plan, &signed, /*now*/ 50).unwrap()
}

fn profile(minimum: usize) -> TerminalCellProfileV1 {
    TerminalCellProfileV1 {
        artifact_id: id("observed-terminal-model"),
        producer_id: id("owner-test-producer"),
        generation: Generation::new(/*value*/ 1).unwrap(),
        sensor_id: id("constant-profile-state"),
        objective_digest: digest("objective"),
        run_snapshot_digest: digest("run-snapshot"),
        unit_profile_digest: digest("reward-units"),
        action_ids: vec![id("read"), id("abstain")],
        minimum_samples_per_action: minimum,
    }
}

fn control() -> WorkControlV1 {
    WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 10_000,
    )
    .unwrap()
    .0
}

fn freeze(owner: &LedgerWriter, name: &str, minimum: usize) -> FrozenTerminalCellV1 {
    freeze_terminal_cell_from_owner_v1(
        owner,
        &dataset(owner, name),
        profile(minimum),
        /*now*/ 50,
    )
    .unwrap()
}

#[test]
fn actual_owner_pairs_survive_reverse_outcome_order_and_change_risk_ranking() {
    let fixture = Fixture::new();
    let mut owner = fixture.writer();
    let one = FixedQ32::ONE.raw();
    let rows = [
        ("r-low", "read", -one),
        ("r-high-a", "read", one),
        ("r-high-b", "read", one),
        ("s-a", "abstain", 0),
        ("s-b", "abstain", 0),
    ];
    let mut decisions = BTreeMap::new();
    for (name, action, _) in &rows {
        decisions.insert(name.to_string(), append_decision(&mut owner, name, action));
    }
    let mut expected_pairs = Vec::new();
    for (name, action, raw) in rows.iter().rev() {
        let outcome_digest = append_outcome(
            &mut owner,
            observation(name, name, *raw, /*predecessor*/ None),
        );
        if *action == "read" {
            expected_pairs.push(OwnerTerminalPairV1 {
                episode_id: id(&format!("{name}.episode")),
                decision_record_id: id(&format!("{name}.decision")),
                decision_event_digest: decisions[*name],
                outcome_record_id: id(&format!("{name}.outcome-record")),
                outcome_event_digest: outcome_digest,
            });
        }
    }
    expected_pairs.sort_by(|a, b| a.outcome_record_id.cmp(&b.outcome_record_id));
    let frozen = freeze(&owner, "paired-dataset", /*minimum*/ 2);
    let mean = crate::fit_terminal_cell_from_owner_v1(&owner, frozen.clone(), /*now*/ 50).unwrap();
    let candidate = fit_terminal_joint_from_owner_v1(
        &owner,
        frozen,
        /*eta*/ 1.0,
        /*now*/ 50,
        &control(),
    )
    .unwrap();
    let read = evaluate_terminal_joint_from_owner_v1(
        &owner,
        &candidate,
        &id("read"),
        /*now*/ 50,
        &control(),
    )
    .unwrap();
    let abstain = evaluate_terminal_joint_from_owner_v1(
        &owner,
        &candidate,
        &id("abstain"),
        /*now*/ 50,
        &control(),
    )
    .unwrap();
    assert_eq!(read.source_pairs, expected_pairs);
    assert_eq!(
        read.estimate
            .source
            .atoms
            .iter()
            .map(|atom| (atom.outcome.raw(), atom.count))
            .collect::<Vec<_>>(),
        vec![(-one, 1), (one, 2)]
    );
    assert!(
        read.estimate
            .source
            .atoms
            .iter()
            .all(|atom| atom.next_state_id == read.terminal_boundary_id)
    );
    assert!(
        mean.cells
            .iter()
            .find(|cell| cell.action_id == id("read"))
            .unwrap()
            .mean_target
            > FixedQ32::ZERO
    );
    assert!(read.estimate.value_f64 < 0.0);
    assert_eq!(abstain.estimate.value_f64, 0.0);
    assert_eq!(
        (
            read.estimate.numerical_error_bound,
            read.estimate.population_error_bound
        ),
        (None, None)
    );
    assert!(!read.estimate.authority.grants_any());
    assert!(!read.estimate.source.authority.grants_any());
}

#[test]
fn new_rows_do_not_enter_old_cut_but_real_correction_invalidates_fit_and_use() {
    let fixture = Fixture::new();
    let mut owner = fixture.writer();
    collect(&mut owner, "r", "read", FixedQ32::ONE.raw());
    collect(&mut owner, "s", "abstain", /*raw*/ 0);
    let frozen = freeze(&owner, "initial", /*minimum*/ 1);
    let candidate = fit_terminal_joint_from_owner_v1(
        &owner,
        frozen.clone(),
        /*eta*/ 1.0,
        /*now*/ 50,
        &control(),
    )
    .unwrap();
    let before = evaluate_terminal_joint_from_owner_v1(
        &owner,
        &candidate,
        &id("read"),
        /*now*/ 50,
        &control(),
    )
    .unwrap();
    collect(&mut owner, "later", "read", /*raw*/ 0);
    assert_eq!(
        evaluate_terminal_joint_from_owner_v1(
            &owner,
            &candidate,
            &id("read"),
            /*now*/ 50,
            &control()
        )
        .unwrap(),
        before
    );
    append_outcome(
        &mut owner,
        observation("corrected-r", "r", /*raw*/ 0, Some("r.outcome")),
    );
    assert!(matches!(
        fit_terminal_joint_from_owner_v1(
            &owner,
            frozen,
            /*eta*/ 1.0,
            /*now*/ 50,
            &control()
        ),
        Err(OwnerTerminalJointError::Ledger(_))
    ));
    assert!(matches!(
        evaluate_terminal_joint_from_owner_v1(
            &owner,
            &candidate,
            &id("read"),
            /*now*/ 50,
            &control()
        ),
        Err(OwnerTerminalJointError::Ledger(_))
    ));
}

#[test]
fn action_coverage_and_original_unit_raw_bounds_are_not_weakened() {
    let fixture = Fixture::new();
    let mut owner = fixture.writer();
    collect(&mut owner, "r-a", "read", /*raw*/ 0);
    collect(&mut owner, "r-b", "read", FixedQ32::ONE.raw());
    collect(&mut owner, "s", "abstain", /*raw*/ 0);
    let insufficient = freeze(&owner, "insufficient-action", /*minimum*/ 2);
    assert!(matches!(
        fit_terminal_joint_from_owner_v1(
            &owner,
            insufficient,
            /*eta*/ 1.0,
            /*now*/ 50,
            &control()
        ),
        Err(OwnerTerminalJointError::Unsupported(
            "minimum samples per action"
        ))
    ));
    collect(
        &mut owner,
        "outside-raw-domain",
        "read",
        FixedQ32::ONE.raw() + 1,
    );
    let out_of_range = freeze(&owner, "raw-domain", /*minimum*/ 1);
    assert!(matches!(
        fit_terminal_joint_from_owner_v1(
            &owner,
            out_of_range,
            /*eta*/ 1.0,
            /*now*/ 50,
            &control()
        ),
        Err(OwnerTerminalJointError::WorldModel(
            WorldModelError::InvalidOutcome
        ))
    ));
}

#[test]
fn actual_freeze_units_and_new_fit_use_clocks_cancellation_and_support_are_enforced() {
    let fixture = Fixture::new();
    let mut owner = fixture.writer();
    collect(&mut owner, "r", "read", /*raw*/ 0);
    collect(&mut owner, "s", "abstain", /*raw*/ 0);
    let data = dataset(&owner, "gates");
    let mut wrong_unit = profile(/*minimum*/ 1);
    wrong_unit.unit_profile_digest = digest("different-unit");
    assert!(
        crate::freeze_terminal_cell_from_owner_v1(&owner, &data, wrong_unit, /*now*/ 50).is_err()
    );
    let mut wrong_actions = profile(/*minimum*/ 1);
    wrong_actions.action_ids = vec![id("read")];
    assert!(
        crate::freeze_terminal_cell_from_owner_v1(&owner, &data, wrong_actions, /*now*/ 50)
            .is_err()
    );
    let frozen =
        freeze_terminal_cell_from_owner_v1(&owner, &data, profile(/*minimum*/ 1), /*now*/ 50)
            .unwrap();
    assert!(matches!(
        fit_terminal_joint_from_owner_v1(
            &owner,
            frozen.clone(),
            /*eta*/ 1.0,
            /*now*/ 49,
            &control()
        ),
        Err(OwnerTerminalJointError::Unsupported("fit predates freeze"))
    ));
    assert!(matches!(
        fit_terminal_joint_from_owner_v1(
            &owner,
            frozen.clone(),
            f64::NAN,
            /*now*/ 50,
            &control()
        ),
        Err(OwnerTerminalJointError::Entropic(
            JointEntropicError::InvalidEta
        ))
    ));
    let (tiny, _) = WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 1,
    )
    .unwrap();
    assert!(matches!(
        fit_terminal_joint_from_owner_v1(
            &owner,
            frozen.clone(),
            /*eta*/ 1.0,
            /*now*/ 50,
            &tiny
        ),
        Err(OwnerTerminalJointError::WorkControl(
            WorkControlError::OperationBudgetExceeded
        ))
    ));
    let (cancelled, cancellation) = WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 10_000,
    )
    .unwrap();
    cancellation.cancel();
    assert!(matches!(
        fit_terminal_joint_from_owner_v1(
            &owner,
            frozen.clone(),
            /*eta*/ 1.0,
            /*now*/ 50,
            &cancelled
        ),
        Err(OwnerTerminalJointError::WorkControl(
            WorkControlError::Cancelled
        ))
    ));
    let candidate = fit_terminal_joint_from_owner_v1(
        &owner,
        frozen,
        /*eta*/ 1.0,
        /*now*/ 50,
        &control(),
    )
    .unwrap();
    assert!(matches!(
        evaluate_terminal_joint_from_owner_v1(
            &owner,
            &candidate,
            &id("missing"),
            /*now*/ 50,
            &control()
        ),
        Err(OwnerTerminalJointError::Entropic(
            JointEntropicError::WorldModel(WorldModelError::UnsupportedStateAction)
        ))
    ));
    assert!(matches!(
        evaluate_terminal_joint_from_owner_v1(
            &owner,
            &candidate,
            &id("read"),
            /*now*/ 49,
            &control()
        ),
        Err(OwnerTerminalJointError::Unsupported(
            "evaluation predates fit"
        ))
    ));
    assert!(matches!(
        evaluate_terminal_joint_from_owner_v1(
            &owner,
            &candidate,
            &id("read"),
            /*now*/ 50,
            &cancelled
        ),
        Err(OwnerTerminalJointError::WorkControl(
            WorkControlError::Cancelled
        ))
    ));
}
