use super::Fixture;
use crate::cell_test_support::*;
use crate::*;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::CellDefinitionV2;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellRoleMetricProfileV1;
use codex_hepta_types::CellRoleMetricReceiptV1;
use codex_hepta_types::CellRoleMetricV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellUpdateModeV1;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
use std::collections::HashSet;

type Typed = CellDefinitionV1<CellRoleKernelV1<SparseConfig>>;
type Journal = CellOwnerJournalV1<FileAnchorWitnessStore, CellRoleKernelV1<SparseConfig>>;

const MAP: [(CellFamilyV1, CellRoleV1); 17] = [
    (CellFamilyV1::Perception, CellRoleV1::Representation),
    (CellFamilyV1::Memory, CellRoleV1::MemoryRead),
    (CellFamilyV1::Prediction, CellRoleV1::Predictor),
    (CellFamilyV1::Control, CellRoleV1::Value),
    (CellFamilyV1::Control, CellRoleV1::Decision),
    (CellFamilyV1::Control, CellRoleV1::Planner),
    (CellFamilyV1::Control, CellRoleV1::Router),
    (CellFamilyV1::Action, CellRoleV1::ActionProposal),
    (CellFamilyV1::Verification, CellRoleV1::Evaluator),
    (CellFamilyV1::Learning, CellRoleV1::Plasticity),
    (CellFamilyV1::Perception, CellRoleV1::Communication),
    (CellFamilyV1::Memory, CellRoleV1::Communication),
    (CellFamilyV1::Prediction, CellRoleV1::Communication),
    (CellFamilyV1::Control, CellRoleV1::Communication),
    (CellFamilyV1::Action, CellRoleV1::Communication),
    (CellFamilyV1::Verification, CellRoleV1::Communication),
    (CellFamilyV1::Learning, CellRoleV1::Communication),
];

pub(super) fn describe<K: CellKernelV1>(
    base: &CellDefinitionV1<K>,
    role: CellRoleV1,
) -> (CellDefinitionV2, CellRoleMetricProfileV1) {
    let profile = CellRoleMetricProfileV1::standard_for_role(
        role,
        d("objective"),
        d("unchanged"),
        d("comparison"),
        d("window"),
    );
    let cap = CellCapabilityProfileV1 {
        role,
        observation_schema_digest: d("observations"),
        output_schema_digest: d("out"),
        state_schema_digest: base.state_schema_digest,
        input_port_digest: d("inputs"),
        output_port_digest: d("outputs"),
        termination_port_digest: d("terminal"),
        owner_module: id("proposal"),
        persistence_class: CellPersistenceClassV1::Checkpointed,
        update_mode: CellUpdateModeV1::OutcomeProposal,
        fallback_role: None,
        objective_digest: profile.objective_digest,
        resource_budget_digest: d("budget"),
        evaluation_profile_digest: checked(profile.content_digest()),
        authority: AuthorityPosture::DENY_ALL,
    };
    let typed = CellDefinitionV2 {
        cell_id: base.cell_id.clone(),
        generation: base.runtime.generation,
        scope_digest: scope("run1").digest(),
        lineage_digest: d("lineage"),
        role,
        owner_module: cap.owner_module.clone(),
        capability_profile: cap,
        parameter_bundle_digest: base.bundle_digest,
        state_schema_digest: base.state_schema_digest,
        port_abi_digest: d("abi"),
        objective_digest: profile.objective_digest,
        fallback_role: None,
        evidence_owner: id("observer"),
        authority: AuthorityPosture::DENY_ALL,
    };
    (typed, profile)
}

fn bind(family: CellFamilyV1, role: CellRoleV1) -> Typed {
    let base = definition();
    let (desc, metrics) = describe(&base, role);
    checked(base.bind_role(family, &scope("run1"), desc, metrics))
}

fn open(fixture: &Fixture, config: &Typed) -> Result<Journal, CellExecutionError> {
    CellOwnerJournalV1::open(
        fixture.file("role"),
        fixture.witness(),
        vec![CellJournalPartitionV1 {
            scope: scope("run1"),
            definition: config.clone(),
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }],
        /*max_records*/ 64,
    )
}

fn measured(config: &Typed, evidence_digest: Digest32) -> CellRoleMetricReceiptV1 {
    let plan = config.native.metric_profile();
    let typed = config.native.role();
    CellRoleMetricReceiptV1 {
        cell_id: typed.cell_id.clone(),
        generation: typed.generation,
        role: typed.role,
        proposer_id: typed.owner_module.clone(),
        evaluator_id: typed.evidence_owner.clone(),
        profile_digest: checked(plan.content_digest()),
        baseline_digest: plan.no_change_baseline_digest,
        evaluation_window_digest: plan.future_window_digest,
        metrics: plan
            .required_metrics
            .iter()
            .map(|&kind| CellRoleMetricV1 {
                kind,
                unit: kind.unit(),
                value: 0,
                sample_count: 1,
                observation_digest: d("metric"),
            })
            .collect(),
        evidence_digest,
        authority: AuthorityPosture::DENY_ALL,
    }
}

#[test]
fn all_17_bindings_commit_and_replay_distinct_requests_and_measurements() {
    let mut ids = HashSet::new();
    let mut requests = HashSet::new();
    let mut observations = HashSet::new();
    let mut metrics = HashSet::new();
    let mut model = RecordedControl::new();
    let encoder = CellRoleEncoderV1(&Encoder);
    for (family, role) in MAP {
        let fixture = Fixture::new();
        let config = bind(family, role);
        assert_eq!(config.native.family(), family);
        assert_eq!(config.native.role().role, role);
        assert!(ids.insert(checked(config.semantic_digest())));
        let mut journal = checked(open(&fixture, &config));
        let step = input("run1");
        let artifact = d("observations-A");
        let prep = checked(prepare_cell_step(
            &config,
            &journal,
            &encoder,
            step.clone(),
            /*now_micros*/ 10,
        ));
        let inferred = checked(infer_cell(
            prep,
            &mut journal,
            &mut model,
            /*now_micros*/ 11,
        ));
        let proposed = checked(decide_cell(inferred, /*now_micros*/ 12));
        assert!(
            config
                .role_evidence_digest(&journal, &step, artifact)
                .is_err()
        );
        let record = checked(commit_cell_step(
            &mut journal,
            proposed,
            /*now_micros*/ 13,
        ));
        assert_eq!(record.selected_candidate, id("a"));
        assert_eq!(record.authority, AuthorityPosture::DENY_ALL);
        assert!(requests.insert(record.semantic_request_digest));
        let subject = checked(config.role_evidence_digest(&journal, &step, artifact));
        assert!(observations.insert(subject));
        let receipt = measured(&config, subject);
        let report = checked(config.check_role_metrics(&journal, &step, artifact, &receipt));
        assert!(metrics.insert(report));
        drop(journal);
        let cold = checked(open(&fixture, &config));
        let replay = checked(enter_cell_step(
            &config,
            &cold,
            &encoder,
            step.clone(),
            /*now_micros*/ 200,
        ));
        let CellStepEntryV1::Replayed(prior) = replay else {
            panic!("lost committed decision")
        };
        assert_eq!(*prior, record);
        assert_eq!(
            checked(config.check_role_metrics(&cold, &step, artifact, &receipt)),
            report
        );
        assert!(
            config
                .check_role_metrics(&cold, &step, d("other"), &receipt)
                .is_err()
        );
        for replace in 0..7 {
            let mut wrong = receipt.clone();
            match replace {
                0 => wrong.cell_id = id("replacement"),
                1 => wrong.evaluator_id = id("stranger"),
                2 => wrong.baseline_digest = d("new"),
                3 => wrong.evaluation_window_digest = d("leak"),
                4 => wrong.proposer_id = id("stranger"),
                5 => wrong.metrics.clear(),
                _ => wrong.generation = checked(Generation::new(/*value*/ 2)),
            }
            assert!(
                config
                    .check_role_metrics(&cold, &step, artifact, &wrong)
                    .is_err()
            );
        }
    }
    assert_eq!((model.executions, model.reads), (MAP.len(), 0));
}

#[test]
fn only_the_named_family_role_combinations_and_exact_input_contracts_join() {
    let roles = &MAP[..11];
    let families = &MAP[10..];
    let mut accepted = 0;
    for &(family, _) in families {
        for &(_, role) in roles {
            let base = definition();
            let (desc, metrics) = describe(&base, role);
            let ok = base
                .bind_role(family, &scope("run1"), desc, metrics)
                .is_ok();
            assert_eq!(ok, MAP.contains(&(family, role)));
            accepted += usize::from(ok);
        }
    }
    assert_eq!(accepted, 17);
    for change in 0..12 {
        let base = definition();
        let (mut desc, mut metrics) = describe(&base, CellRoleV1::Predictor);
        match change {
            0 => desc.scope_digest = scope("other").digest(),
            1 => desc.capability_profile.objective_digest = d("other"),
            2 => desc.cell_id = id("other"),
            3 => desc.generation = checked(Generation::new(/*value*/ 2)),
            4 => desc.parameter_bundle_digest = d("other"),
            5 => desc.evidence_owner = desc.owner_module.clone(),
            6 => metrics.future_window_digest = d("other"),
            7 => metrics.required_metrics.clear(),
            8 => desc.objective_digest = d("other"),
            9 => {
                desc.state_schema_digest = d("other");
                desc.capability_profile.state_schema_digest = d("other");
            }
            10 => desc.capability_profile.role = CellRoleV1::Planner,
            _ => desc.port_abi_digest = Digest32::ZERO,
        }
        assert!(
            base.bind_role(CellFamilyV1::Prediction, &scope("run1"), desc, metrics)
                .is_err()
        );
    }
}

#[test]
fn wrong_scope_objective_or_changed_definition_cannot_start_work() {
    struct NoRead;
    impl CellInputEncoderV1<CellRoleKernelV1<SparseConfig>> for NoRead {
        fn encode(
            &self,
            _: &CellEncodingRequestV1<'_, CellRoleKernelV1<SparseConfig>>,
        ) -> Result<CellEncodedInputV1, CellExecutionError> {
            panic!("reached encoder with invalid objective")
        }
    }
    let config = bind(CellFamilyV1::Prediction, CellRoleV1::Predictor);
    let mut owner = checked(CellPartitionOwnerV1::new(
        /*max_partitions*/ 2, /*max_receipts_per_partition*/ 2,
    ));
    assert_eq!(
        owner.admit(
            scope("other"),
            &config,
            d("frontier"),
            /*writer_epoch*/ 1
        ),
        Err(CellExecutionError::ScopeMismatch)
    );
    checked(owner.admit(
        scope("run1"),
        &config,
        d("frontier"),
        /*writer_epoch*/ 1,
    ));
    let mut step = input("run1");
    step.objective_digest = d("other");
    assert!(matches!(
        prepare_cell_step(&config, &owner, &NoRead, step, /*now_micros*/ 10),
        Err(CellExecutionError::StateTransitionRejected)
    ));
    assert!(checked(owner.pending_inference(&scope("run1"))).is_none());
    let (desc, profile) = describe(&config, CellRoleV1::Evaluator);
    assert!(
        config
            .clone()
            .bind_role(CellFamilyV1::Verification, &scope("run1"), desc, profile)
            .is_err()
    );
    for change in 0..5 {
        let mut altered = config.clone();
        match change {
            0 => altered.runtime.weights_digest = d("other"),
            1 => altered.bundle_digest = d("other"),
            2 => altered.state_schema_digest = d("other"),
            3 => altered.candidates.swap(0, 1),
            _ => altered.max_input_bytes -= 1,
        }
        assert!(altered.semantic_digest().is_err());
    }
}

#[test]
fn pending_recovery_cannot_change_the_communication_family_or_reissue() {
    let fixture = Fixture::new();
    let config = bind(CellFamilyV1::Memory, CellRoleV1::Communication);
    let altered = bind(CellFamilyV1::Learning, CellRoleV1::Communication);
    let mut owner = checked(open(&fixture, &config));
    let step = input("run1");
    let encoder = CellRoleEncoderV1(&Encoder);
    let mut model = RecordedControl::new();
    let prepared = checked(prepare_cell_step(
        &config,
        &owner,
        &encoder,
        step.clone(),
        /*now_micros*/ 10,
    ));
    let inferred = checked(infer_cell(
        prepared, &mut owner, &mut model, /*now_micros*/ 11,
    ));
    drop(inferred);
    drop(owner);
    let before = checked(std::fs::read(fixture.0.join("role")));
    assert!(open(&fixture, &altered).is_err());
    assert_eq!(checked(std::fs::read(fixture.0.join("role"))), before);
    let mut owner = checked(open(&fixture, &config));
    assert!(
        recover_cell_inference(
            &altered,
            &owner,
            &encoder,
            step.clone(),
            &mut model,
            /*now_micros*/ 99
        )
        .is_err()
    );
    assert_eq!((model.executions, model.reads), (1, 0));
    let recovered = checked(recover_cell_inference(
        &config,
        &owner,
        &encoder,
        step.clone(),
        &mut model,
        /*now_micros*/ 100,
    ));
    let proposal = checked(decide_cell(recovered, /*now_micros*/ 101));
    let committed = checked(commit_cell_step(
        &mut owner, proposal, /*now_micros*/ 102,
    ));
    assert!(committed.deadline_exceeded);
    assert_eq!(committed.selected_candidate, id("abstain"));
    assert_eq!((model.executions, model.reads), (1, 1));
    assert!(
        altered
            .role_evidence_digest(&owner, &step, d("external"))
            .is_err()
    );
    drop(owner);
    assert!(open(&fixture, &altered).is_err());
    let owner = checked(open(&fixture, &config));
    assert!(
        matches!(checked(enter_cell_step(&config,&owner,&encoder,step,/*now_micros*/ 110)),CellStepEntryV1::Replayed(r) if *r==committed)
    );
}

#[path = "cell_role_population_tests.rs"]
mod population;
