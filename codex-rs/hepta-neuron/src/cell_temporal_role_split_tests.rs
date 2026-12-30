use super::*;
use codex_hepta_types::CellRoleV1;
use pretty_assertions::assert_eq;

type RoleKernel = CellRoleKernelV1<TemporalTraceConfigV2>;
type RoleSpec = CellJournalPartitionV1<RoleKernel>;
type RoleRun = CellPopulationRunV1<FileAnchorWitnessStore, RoleKernel>;
type RoleChild = CellTemporalSplitChildV1<RoleKernel>;

fn bind(base: TraceSpec, family: CellFamilyV1, role: CellRoleV1) -> RoleSpec {
    let (mut description, metrics) =
        super::super::super::super::roles::describe(&base.definition, role);
    description.scope_digest = base.scope.digest();
    RoleSpec {
        definition: checked(
            base.definition
                .bind_role(family, &base.scope, description, metrics),
        ),
        scope: base.scope,
        source_frontier: base.source_frontier,
        writer_epoch: base.writer_epoch,
    }
}

fn role_children(family: CellFamilyV1, role: CellRoleV1) -> Vec<RoleChild> {
    children()
        .into_iter()
        .map(|child| RoleChild {
            partition: bind(child.partition, family, role),
            indices: child.indices,
        })
        .collect()
}

fn step_input(spec: &RoleSpec, operation: &str, time: u64, drive: &[i8]) -> CellStepInputV1 {
    let mut input = request(operation, time, /*observation*/ 0);
    input.scope = spec.scope.clone();
    input.observation = drive.iter().map(|&value| value as u8).collect();
    input
}

fn durable_image(fixture: &Fixture, journal: &str) -> (Vec<u8>, Vec<u8>) {
    (
        checked(fs::read(fixture.0.join(journal))),
        checked(fs::read(fixture.0.join("witness"))),
    )
}

struct RoleSource {
    fixture: Fixture,
    spec: RoleSpec,
    run: RoleRun,
    last: CellStepInputV1,
    encoder: RawEncoder,
    model: Echo,
}

impl RoleSource {
    fn new(family: CellFamilyV1, role: CellRoleV1) -> Self {
        let fixture = Fixture::new();
        let spec = bind(spec("parent", /*width*/ 4, /*generation*/ 1), family, role);
        let mut run = checked(RoleRun::open_with_kernel(
            fixture.file("source"),
            fixture.witness(),
            vec![spec.clone()],
            /*max_records*/ 64,
        ));
        let encoder = RawEncoder::default();
        let mut model = Echo::default();
        let mut last = step_input(&spec, "initial", /*time*/ 10, &[0; 4]);
        for (operation, time, drive) in [
            ("initial", 10, [0; 4]),
            ("low-one", 11, [1, -1, 3, -3]),
            ("low-two", 12, [1, -1, 3, -3]),
        ] {
            last = step_input(&spec, operation, time, &drive);
            checked(run.step(
                &CellRoleEncoderV1(&encoder),
                &mut model,
                last.clone(),
                || time,
            ));
        }
        Self {
            fixture,
            spec,
            run,
            last,
            encoder,
            model,
        }
    }

    fn prepare(
        &self,
        children: Vec<RoleChild>,
    ) -> Result<CellTemporalSplitGenesisV1<RoleKernel>, CellExecutionError> {
        self.run.prepare_split_genesis(
            &self.spec.scope,
            &self.last.operation_id,
            checked(canonical_cell_step_request_digest_v1(
                &self.spec.definition,
                &self.last,
            )),
            id("role-split"),
            children,
        )
    }

    fn fence_request(
        &self,
        children: Vec<RoleChild>,
        expected: Digest32,
    ) -> CellTemporalSplitFenceRequestV1<RoleKernel> {
        CellTemporalSplitFenceRequestV1 {
            scope: self.spec.scope.clone(),
            source_operation_id: self.last.operation_id.clone(),
            source_request_digest: checked(canonical_cell_step_request_digest_v1(
                &self.spec.definition,
                &self.last,
            )),
            migration_operation_id: id("role-split"),
            children,
            expected_genesis_digest: expected,
        }
    }
}

#[test]
fn seven_role_bound_splits_preserve_q61_fences_and_cold_successors() {
    for (family, role) in [
        (CellFamilyV1::Perception, CellRoleV1::Representation),
        (CellFamilyV1::Memory, CellRoleV1::MemoryRead),
        (CellFamilyV1::Prediction, CellRoleV1::Predictor),
        (CellFamilyV1::Control, CellRoleV1::Decision),
        (CellFamilyV1::Action, CellRoleV1::ActionProposal),
        (CellFamilyV1::Verification, CellRoleV1::Evaluator),
        (CellFamilyV1::Learning, CellRoleV1::Plasticity),
    ] {
        let mut source = RoleSource::new(family, role);
        let before = durable_image(&source.fixture, "source");
        let original = checked(source.run.snapshot(&source.spec.scope));
        let parent = checked(original.checkpoint.as_ref().ok_or("parent checkpoint"));
        assert_eq!(parent.trace_q61(), &[2, -2, 8, -8]);
        assert_eq!(parent.trace_q24().collect::<Vec<_>>(), vec![0; 4]);
        let children = role_children(family, role);
        let specs: Vec<_> = children
            .iter()
            .map(|child| child.partition.clone())
            .collect();
        let genesis = checked(source.prepare(children.clone()));
        assert_eq!(durable_image(&source.fixture, "source"), before);
        let freeze = source.fence_request(children, genesis.identity());
        let (frozen, fence) = checked(source.run.fence_split_genesis(freeze.clone()));
        assert_eq!(frozen, genesis);
        assert_eq!(fence.source_checkpoint_digest, parent.digest());
        let fenced_image = durable_image(&source.fixture, "source");
        drop(source.run);
        source.run = checked(RoleRun::open_with_kernel(
            source.fixture.file("source"),
            source.fixture.witness(),
            vec![source.spec.clone()],
            /*max_records*/ 64,
        ));
        assert_eq!(
            checked(source.run.parent_fence_receipt(&source.spec.scope)),
            Some(fence.clone())
        );
        assert_eq!(
            checked(source.run.fence_split_genesis(freeze)),
            (genesis.clone(), fence)
        );
        let next = step_input(&source.spec, "fenced-next", /*time*/ 13, &[1; 4]);
        assert_eq!(
            source.run.step(
                &CellRoleEncoderV1(&source.encoder),
                &mut source.model,
                next,
                || 13
            ),
            Err(CellExecutionError::PartitionFenced)
        );
        assert_eq!((source.encoder.0.borrow().len(), source.model.0), (3, 3));
        assert_eq!(durable_image(&source.fixture, "source"), fenced_image);

        let fixture = Fixture::new();
        let run = checked(RoleRun::open_with_split_genesis(
            fixture.file("children"),
            fixture.witness(),
            genesis.clone(),
            /*max_records*/ 64,
        ));
        let seeded: Vec<_> = specs
            .iter()
            .map(|spec| checked(run.snapshot(&spec.scope)))
            .collect();
        let migration = checked(run.split_genesis_receipt());
        for (snapshot, expected) in seeded.iter().zip([vec![8, 2], vec![-8, -2]]) {
            let state = checked(snapshot.checkpoint.as_ref().ok_or("child checkpoint"));
            assert_eq!(
                (
                    state.trace_q61(),
                    state.sequence(),
                    state.monotonic_micros(),
                    snapshot.revision
                ),
                (expected.as_slice(), 3, 12, 1)
            );
        }
        drop(run);
        let mut run = checked(RoleRun::reopen_with_split_genesis(
            fixture.file("children"),
            fixture.witness(),
            source.spec.clone(),
            specs.clone(),
            genesis.identity(),
            /*max_records*/ 64,
        ));
        assert_eq!(
            specs
                .iter()
                .map(|spec| checked(run.snapshot(&spec.scope)))
                .collect::<Vec<_>>(),
            seeded
        );
        assert_eq!(checked(run.split_genesis_receipt()), migration);
        let encoder = RawEncoder::default();
        let mut model = Echo::default();
        for (index, (spec, drive)) in specs.iter().zip([[3, 1], [-3, -1]]).enumerate() {
            assert_eq!(checked(run.role_for(&spec.scope)), Some((family, role)));
            let next = step_input(spec, "child-next", /*time*/ 13, &drive);
            assert!(
                run.current_role_evidence_digest(&next, d("measured"))
                    .is_err()
            );
            let receipt = checked(run.step(
                &CellRoleEncoderV1(&encoder),
                &mut model,
                next.clone(),
                || 13,
            ));
            assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
            assert_eq!(
                checked(run.step(
                    &CellRoleEncoderV1(&encoder),
                    &mut model,
                    next.clone(),
                    || 99
                )),
                receipt
            );
            checked(run.current_role_evidence_digest(&next, d("measured")));
            let state = checked(run.snapshot(&spec.scope))
                .checkpoint
                .expect("successor checkpoint");
            assert_eq!(state.trace_q61(), [vec![12, 3], vec![-12, -3]][index]);
        }
        assert_eq!(
            (encoder.0.borrow().clone(), model.0),
            (vec![Some(vec![8, 2]), Some(vec![-8, -2])], 2)
        );
    }
}

#[test]
fn changed_role_or_contract_is_rejected_before_any_fence_write() {
    let mut source = RoleSource::new(CellFamilyV1::Control, CellRoleV1::Planner);
    let correct = role_children(CellFamilyV1::Control, CellRoleV1::Planner);
    let expected = checked(source.prepare(correct.clone())).identity();
    let before = durable_image(&source.fixture, "source");
    for change in [
        "role",
        "objective",
        "capability",
        "evidence owner",
        "port ABI",
        "kernel",
        "scope",
        "definition",
    ] {
        let mut children = correct.clone();
        let mut base = spec("child-a", /*width*/ 2, /*generation*/ 2);
        let role = if change == "role" {
            CellRoleV1::Router
        } else {
            CellRoleV1::Planner
        };
        if change == "kernel" {
            base.definition.native.time_constant_micros -= 1;
            base.definition.runtime.native_config_digest = checked(base.definition.native.digest());
        }
        let (mut description, mut metrics) =
            super::super::super::super::roles::describe(&base.definition, role);
        description.scope_digest = base.scope.digest();
        match change {
            "objective" => {
                metrics.objective_digest = d("changed-objective");
                description.objective_digest = metrics.objective_digest;
                description.capability_profile.objective_digest = metrics.objective_digest;
                description.capability_profile.evaluation_profile_digest =
                    checked(metrics.content_digest());
            }
            "capability" => description.capability_profile.input_port_digest = d("changed-port"),
            "evidence owner" => description.evidence_owner = id("changed-observer"),
            "port ABI" => description.port_abi_digest = d("changed-abi"),
            "role" | "kernel" | "scope" | "definition" => {}
            _ => unreachable!(),
        }
        children[0].partition.definition = checked(base.definition.bind_role(
            CellFamilyV1::Control,
            &base.scope,
            description,
            metrics,
        ));
        if change == "scope" {
            children[0].partition.scope.run_id = id("different-run");
        }
        if change == "definition" {
            children[0].partition.definition.bundle_digest = d("unsealed-bundle");
        }
        assert!(source.prepare(children.clone()).is_err(), "{change}");
        let request = source.fence_request(children, expected);
        assert!(source.run.fence_split_genesis(request).is_err(), "{change}");
        assert_eq!(durable_image(&source.fixture, "source"), before);
        assert_eq!(
            checked(source.run.parent_fence_receipt(&source.spec.scope)),
            None
        );
    }
    assert_eq!((source.encoder.0.borrow().len(), source.model.0), (3, 3));
}

#[test]
fn communication_family_and_cold_definition_substitution_are_rejected() {
    let source = RoleSource::new(CellFamilyV1::Memory, CellRoleV1::Communication);
    let correct = role_children(CellFamilyV1::Memory, CellRoleV1::Communication);
    let wrong = role_children(CellFamilyV1::Prediction, CellRoleV1::Communication);
    let before = durable_image(&source.fixture, "source");
    assert!(source.prepare(wrong.clone()).is_err());
    assert_eq!(durable_image(&source.fixture, "source"), before);
    let genesis = checked(source.prepare(correct.clone()));
    let fixture = Fixture::new();
    drop(checked(RoleRun::open_with_split_genesis(
        fixture.file("children"),
        fixture.witness(),
        genesis.clone(),
        /*max_records*/ 64,
    )));
    let saved = durable_image(&fixture, "children");
    let original_targets: Vec<_> = correct.into_iter().map(|child| child.partition).collect();
    let wrong_targets: Vec<_> = wrong.into_iter().map(|child| child.partition).collect();
    assert!(
        RoleRun::reopen_with_split_genesis(
            fixture.file("children"),
            fixture.witness(),
            source.spec.clone(),
            wrong_targets,
            genesis.identity(),
            /*max_records*/ 64
        )
        .is_err()
    );
    assert_eq!(durable_image(&fixture, "children"), saved);
    let wrong_source = bind(
        spec("parent", /*width*/ 4, /*generation*/ 1),
        CellFamilyV1::Prediction,
        CellRoleV1::Communication,
    );
    assert!(
        RoleRun::reopen_with_split_genesis(
            fixture.file("children"),
            fixture.witness(),
            wrong_source,
            original_targets.clone(),
            genesis.identity(),
            /*max_records*/ 64
        )
        .is_err()
    );
    assert_eq!(durable_image(&fixture, "children"), saved);
    let reopened = checked(RoleRun::reopen_with_split_genesis(
        fixture.file("children"),
        fixture.witness(),
        source.spec,
        original_targets,
        genesis.identity(),
        /*max_records*/ 64,
    ));
    assert_eq!(
        checked(reopened.split_genesis_receipt()).genesis_digest,
        genesis.identity()
    );
}
