use super::*;
use crate::cell_test_support::*;
use crate::*;
use pretty_assertions::assert_eq;
use std::cell::RefCell;
use std::rc::Rc;

fn request<K: CellKernelV1>(
    definition: &CellDefinitionV1<K>,
    owner: &impl CellStateOwnerV1<K>,
) -> CellConstructionRequestV1 {
    let snapshot = checked(owner.snapshot(&scope("run1")));
    let parameters = vec![id("head.weight"), id("head.bias")];
    CellConstructionRequestV1 {
        proposal_id: id("construct"),
        scope: snapshot.scope,
        definition_digest: snapshot.definition_digest,
        base_bundle_digest: definition.bundle_digest,
        source_frontier: snapshot.source_frontier,
        source_writer_epoch: snapshot.writer_epoch,
        source_revision: snapshot.revision,
        source_checkpoint_digest: snapshot.checkpoint.as_ref().map(CellCheckpointV1::digest),
        from_generation: definition.runtime.generation,
        candidate_generation: checked(Generation::new(definition.runtime.generation.get() + 1)),
        method: CellConstructionMethodV1::ProgramCompilation,
        specification_digest: d("explicit-program-and-domains"),
        specification_bytes: 64,
        constructor_digest: d("compiler"),
        target_schema_digest: d("parameter-schema"),
        qualification_profile_digest: d("qualification-profile"),
        editable_mask_digest: checked(canonical_cell_construction_mask_digest_v1(&parameters)),
        editable_parameters: parameters,
        budget: CellConstructionBudgetV1 {
            maximum_specification_bytes: 64,
            maximum_materialized_bytes: 128,
            maximum_elapsed_micros: 100,
            maximum_working_bytes: 4096,
        },
    }
}

fn candidate(request: &CellConstructionRequestV1) -> CellConstructionCandidateV1 {
    CellConstructionCandidateV1 {
        request_digest: checked(canonical_cell_construction_request_digest_v1(request)),
        candidate_generation: request.candidate_generation,
        candidate_artifact_digest: d("actual-candidate-payload"),
        construction_record_digest: d("retained-construction-record"),
        qualification_receipt_digest: d("retained-qualification-record"),
        changed_parameters: vec![request.editable_parameters[0].clone()],
        materialized_bytes: 128,
        elapsed_micros: 100,
        peak_working_bytes: 4096,
        optimizer_steps: 0,
        backward_calls: 0,
        authority: AuthorityPosture::DENY_ALL,
    }
}

struct Constructor {
    calls: usize,
    response: Result<CellConstructionOutcomeV1, CellExecutionError>,
}

impl CellConstructionPortV1 for Constructor {
    fn propose(
        &mut self,
        _request: &CellConstructionRequestV1,
    ) -> Result<CellConstructionOutcomeV1, CellExecutionError> {
        self.calls += 1;
        self.response.clone()
    }
}

#[test]
fn zero_training_candidate_and_no_candidate_preserve_the_complete_owner() {
    let mut owner = owner(&["run1"]);
    let transition = proposal(&mut owner, input("run1"));
    checked(owner.commit(transition, /*now_micros*/ 20));
    let request = request(&definition(), &owner);
    assert!(request.source_checkpoint_digest.is_some());
    let before = checked(owner.snapshot(&request.scope));
    for outcome in [
        CellConstructionOutcomeV1::Candidate(Box::new(candidate(&request))),
        CellConstructionOutcomeV1::NoCandidate,
    ] {
        let mut constructor = Constructor {
            calls: 0,
            response: Ok(outcome.clone()),
        };
        assert_eq!(
            propose_cell_construction(&definition(), &owner, &mut constructor, &request),
            Ok(outcome)
        );
        assert_eq!(constructor.calls, 1);
        assert_eq!(checked(owner.snapshot(&request.scope)), before);
        assert_eq!(checked(owner.pending_inference(&request.scope)), None);
    }
}

type RequestCase = (CellExecutionError, fn(&mut CellConstructionRequestV1));

#[test]
fn stale_identity_and_invalid_specifications_never_invoke_the_constructor() {
    let owner = owner(&["run1"]);
    let original = request(&definition(), &owner);
    let cases: &[RequestCase] = &[
        (CellExecutionError::ScopeMismatch, |r| {
            r.scope.run_id = id("other-run")
        }),
        (CellExecutionError::IncompatibleBundle, |r| {
            r.definition_digest = d("other-definition")
        }),
        (CellExecutionError::IncompatibleBundle, |r| {
            r.base_bundle_digest = d("other-bundle")
        }),
        (CellExecutionError::StaleSource, |r| {
            r.source_frontier = d("new-frontier")
        }),
        (CellExecutionError::StaleSource, |r| {
            r.source_writer_epoch += 1
        }),
        (CellExecutionError::StaleSource, |r| r.source_revision += 1),
        (CellExecutionError::StaleSource, |r| {
            r.source_checkpoint_digest = Some(d("checkpoint"))
        }),
        (CellExecutionError::InvalidInput, |r| {
            r.specification_digest = Digest32::ZERO
        }),
        (CellExecutionError::InvalidInput, |r| {
            r.constructor_digest = Digest32::ZERO
        }),
        (CellExecutionError::InvalidInput, |r| {
            r.target_schema_digest = Digest32::ZERO
        }),
        (CellExecutionError::InvalidInput, |r| {
            r.qualification_profile_digest = Digest32::ZERO
        }),
        (CellExecutionError::InvalidInput, |r| {
            r.specification_bytes = 0
        }),
        (CellExecutionError::InvalidInput, |r| {
            r.specification_bytes += 1
        }),
        (CellExecutionError::InvalidInput, |r| {
            r.candidate_generation = r.from_generation
        }),
        (CellExecutionError::InvalidInput, |r| {
            r.editable_parameters.reverse()
        }),
        (CellExecutionError::InvalidInput, |r| {
            r.editable_parameters.push(r.editable_parameters[0].clone())
        }),
        (CellExecutionError::InvalidInput, |r| {
            r.budget.maximum_working_bytes = 0
        }),
    ];
    let before = checked(owner.snapshot(&original.scope));
    for (error, mutate) in cases {
        let mut changed = original.clone();
        mutate(&mut changed);
        let mut constructor = Constructor {
            calls: 0,
            response: Ok(CellConstructionOutcomeV1::NoCandidate),
        };
        assert_eq!(
            propose_cell_construction(&definition(), &owner, &mut constructor, &changed),
            Err(error.clone())
        );
        assert_eq!(constructor.calls, 0);
        assert_eq!(checked(owner.snapshot(&original.scope)), before);
    }
    let mut overflow = original;
    overflow.from_generation = checked(Generation::new(u64::MAX));
    assert_eq!(
        canonical_cell_construction_request_digest_v1(&overflow),
        Err(CellExecutionError::InvalidInput)
    );
}

#[test]
fn candidate_must_bind_the_request_stay_in_mask_and_report_zero_training() {
    let owner = owner(&["run1"]);
    let request = request(&definition(), &owner);
    let original = candidate(&request);
    let cases: &[fn(&mut CellConstructionCandidateV1)] = &[
        |c| c.request_digest = d("different-program-or-owner"),
        |c| c.candidate_generation = checked(Generation::new(/*value*/ 3)),
        |c| c.candidate_artifact_digest = Digest32::ZERO,
        |c| c.construction_record_digest = Digest32::ZERO,
        |c| c.qualification_receipt_digest = Digest32::ZERO,
        |c| c.changed_parameters.clear(),
        |c| c.changed_parameters.push(id("other.parameter")),
        |c| c.changed_parameters.push(c.changed_parameters[0].clone()),
        |c| c.materialized_bytes = 0,
        |c| c.materialized_bytes += 1,
        |c| c.elapsed_micros += 1,
        |c| c.peak_working_bytes += 1,
        |c| c.optimizer_steps = 1,
        |c| c.backward_calls = 1,
    ];
    let before = checked(owner.snapshot(&request.scope));
    for mutate in cases {
        let mut changed = original.clone();
        mutate(&mut changed);
        let mut constructor = Constructor {
            calls: 0,
            response: Ok(CellConstructionOutcomeV1::Candidate(Box::new(changed))),
        };
        assert_eq!(
            propose_cell_construction(&definition(), &owner, &mut constructor, &request),
            Err(CellExecutionError::InvalidInput)
        );
        assert_eq!(constructor.calls, 1);
        assert_eq!(checked(owner.snapshot(&request.scope)), before);
    }
    assert!(AuthorityPosture::try_from_wire_bytes(&[1]).is_err());
}

#[test]
fn request_binding_changes_with_program_schema_budget_and_order() {
    let owner = owner(&["run1"]);
    let original = request(&definition(), &owner);
    let original_digest = checked(canonical_cell_construction_request_digest_v1(&original));
    let mutations: &[fn(&mut CellConstructionRequestV1)] = &[
        |r| r.proposal_id = id("other-proposal"),
        |r| r.method = CellConstructionMethodV1::EqualityConstrainedSolve,
        |r| r.specification_digest = d("other-program"),
        |r| r.constructor_digest = d("other-compiler"),
        |r| r.target_schema_digest = d("other-schema"),
        |r| r.qualification_profile_digest = d("other-qualification"),
        |r| r.budget.maximum_elapsed_micros += 1,
        |r| {
            r.editable_parameters.reverse();
            r.editable_mask_digest = checked(canonical_cell_construction_mask_digest_v1(
                &r.editable_parameters,
            ));
        },
    ];
    for mutate in mutations {
        let mut changed = original.clone();
        mutate(&mut changed);
        assert_ne!(
            checked(canonical_cell_construction_request_digest_v1(&changed)),
            original_digest
        );
    }
}

#[derive(Clone)]
struct SharedOwner(Rc<RefCell<CellPartitionOwnerV1>>);

impl CellStateOwnerV1 for SharedOwner {
    fn admit_inference(
        &mut self,
        value: CellInferenceAdmissionV1,
    ) -> Result<(), CellExecutionError> {
        self.0.borrow_mut().admit_inference(value)
    }
    fn pending_inference(
        &self,
        scope: &CellScopeV1,
    ) -> Result<Option<CellInferenceAdmissionV1>, CellExecutionError> {
        self.0.borrow().pending_inference(scope)
    }
    fn record_host_queue_age(
        &mut self,
        scope: &CellScopeV1,
        operation: &StableId,
        request: Digest32,
        age: u64,
    ) -> Result<(), CellExecutionError> {
        self.0
            .borrow_mut()
            .record_host_queue_age(scope, operation, request, age)
    }
    fn lookup(
        &self,
        scope: &CellScopeV1,
        operation: &StableId,
        digest: Digest32,
    ) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        self.0.borrow().lookup(scope, operation, digest)
    }
    fn snapshot(&self, scope: &CellScopeV1) -> Result<CellOwnerSnapshotV1, CellExecutionError> {
        self.0.borrow().snapshot(scope)
    }
    fn commit(
        &mut self,
        proposal: CellStateProposalV1,
        now: u64,
    ) -> Result<CellDecisionReceiptV1, CellExecutionError> {
        self.0.borrow_mut().commit(proposal, now)
    }
    fn reconcile(
        &self,
        scope: &CellScopeV1,
        operation: &StableId,
        digest: Digest32,
    ) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        self.0.borrow().reconcile(scope, operation, digest)
    }
}

struct ConcurrentConstructor {
    owner: SharedOwner,
    report_error: bool,
    commit_change: bool,
}

impl CellConstructionPortV1 for ConcurrentConstructor {
    fn propose(
        &mut self,
        _request: &CellConstructionRequestV1,
    ) -> Result<CellConstructionOutcomeV1, CellExecutionError> {
        let proposal = proposal(&mut self.owner, input("run1"));
        if self.commit_change {
            self.owner.commit(proposal, /*now_micros*/ 20)?;
        }
        if self.report_error {
            Err(CellExecutionError::InvalidInput)
        } else {
            Ok(CellConstructionOutcomeV1::NoCandidate)
        }
    }
}

#[test]
fn concurrent_commit_or_new_pending_inference_conflicts_even_on_constructor_error() {
    for report_error in [false, true] {
        for commit_change in [false, true] {
            let owner = SharedOwner(Rc::new(RefCell::new(owner(&["run1"]))));
            let request = request(&definition(), &owner);
            let mut constructor = ConcurrentConstructor {
                owner: owner.clone(),
                report_error,
                commit_change,
            };
            assert_eq!(
                propose_cell_construction(&definition(), &owner, &mut constructor, &request),
                Err(CellExecutionError::CommitConflict)
            );
        }
    }
}

#[test]
fn existing_pending_inference_blocks_construction_without_dispatch() {
    let mut owner = owner(&["run1"]);
    let _transition = proposal(&mut owner, input("run1"));
    let request = request(&definition(), &owner);
    let before = checked(owner.pending_inference(&request.scope));
    assert!(before.is_some());
    let mut constructor = Constructor {
        calls: 0,
        response: Ok(CellConstructionOutcomeV1::NoCandidate),
    };
    assert_eq!(
        propose_cell_construction(&definition(), &owner, &mut constructor, &request),
        Err(CellExecutionError::InferencePending)
    );
    assert_eq!(constructor.calls, 0);
    assert_eq!(checked(owner.pending_inference(&request.scope)), before);
}

#[test]
fn inference_only_role_rejects_even_no_candidate_before_constructor_dispatch() {
    use codex_hepta_types::CellCapabilityProfileV1;
    use codex_hepta_types::CellDefinitionV2;
    use codex_hepta_types::CellPersistenceClassV1;
    use codex_hepta_types::CellRoleMetricProfileV1;
    use codex_hepta_types::CellRoleV1;

    let base = definition();
    let role = CellRoleV1::Decision;
    let profile = CellRoleMetricProfileV1::standard_for_role(
        role,
        d("objective"),
        d("no-change"),
        d("comparison"),
        d("future-window"),
    );
    let capability_profile = CellCapabilityProfileV1 {
        role,
        observation_schema_digest: d("observation-schema"),
        output_schema_digest: d("output-schema"),
        state_schema_digest: base.state_schema_digest,
        input_port_digest: d("input-port"),
        output_port_digest: d("output-port"),
        termination_port_digest: d("termination-port"),
        owner_module: id("proposer"),
        persistence_class: CellPersistenceClassV1::Checkpointed,
        update_mode: CellUpdateModeV1::InferenceOnly,
        fallback_role: None,
        objective_digest: profile.objective_digest,
        resource_budget_digest: d("resource-budget"),
        evaluation_profile_digest: checked(profile.content_digest()),
        authority: AuthorityPosture::DENY_ALL,
    };
    let description = CellDefinitionV2 {
        cell_id: base.cell_id.clone(),
        generation: base.runtime.generation,
        scope_digest: scope("run1").digest(),
        lineage_digest: d("lineage"),
        role,
        owner_module: capability_profile.owner_module.clone(),
        capability_profile,
        parameter_bundle_digest: base.bundle_digest,
        state_schema_digest: base.state_schema_digest,
        port_abi_digest: d("ports"),
        objective_digest: profile.objective_digest,
        fallback_role: None,
        evidence_owner: id("evaluator"),
        authority: AuthorityPosture::DENY_ALL,
    };
    let definition =
        checked(base.bind_role(CellFamilyV1::Control, &scope("run1"), description, profile));
    let mut owner = checked(CellPartitionOwnerV1::new(
        /*max_partitions*/ 1, /*max_receipts_per_partition*/ 4,
    ));
    checked(owner.admit(
        scope("run1"),
        &definition,
        d("frontier"),
        /*writer_epoch*/ 1,
    ));
    let request = request(&definition, &owner);
    let before = checked(owner.snapshot(&request.scope));
    let mut constructor = Constructor {
        calls: 0,
        response: Ok(CellConstructionOutcomeV1::NoCandidate),
    };
    assert_eq!(
        propose_cell_construction(&definition, &owner, &mut constructor, &request),
        Err(CellExecutionError::InvalidInput)
    );
    assert_eq!(constructor.calls, 0);
    assert_eq!(checked(owner.snapshot(&request.scope)), before);
}
