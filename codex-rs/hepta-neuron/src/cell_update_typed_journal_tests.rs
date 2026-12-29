use super::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::AuthorityPostureError;
use codex_hepta_types::CellUpdateModeV1;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

#[derive(Debug, Eq, PartialEq)]
struct DurableImage<K: CellKernelV1> {
    specs: Vec<CellJournalPartitionV1<K>>,
    snapshots: Vec<CellOwnerSnapshotV1<K>>,
    header: Vec<u8>,
    head: Option<JournalAnchor>,
    witness: Option<JournalAnchor>,
    length: u64,
    healthy: bool,
    journal_bytes: Vec<u8>,
    witness_bytes: Vec<u8>,
}

fn capture<K: CellKernelV1>(
    fixture: &Fixture,
    file_name: &str,
    owner: &mut CellOwnerJournalV1<FileAnchorWitnessStore, K>,
) -> DurableImage<K> {
    DurableImage {
        specs: owner.specs.clone(),
        snapshots: owner
            .specs
            .iter()
            .map(|spec| {
                assert!(checked(owner.pending_inference(&spec.scope)).is_none());
                checked(owner.snapshot(&spec.scope))
            })
            .collect(),
        header: owner.header.clone(),
        head: owner.head,
        witness: checked(owner.witness.current()),
        length: owner.length,
        healthy: owner.healthy,
        journal_bytes: if cfg!(windows) {
            checked(crate::journal_lock::snapshot_bytes(&mut owner.file))
        } else {
            checked(std::fs::read(fixture.0.join(file_name)))
        },
        witness_bytes: if cfg!(windows) {
            checked(owner.witness.snapshot_bytes())
        } else {
            checked(std::fs::read(fixture.0.join("witness")))
        },
    }
}

fn update_request<K: CellKernelV1>(spec: &CellJournalPartitionV1<K>) -> CellUpdateRequestV1 {
    let parameters = vec![id("head.weight"), id("head.bias")];
    let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
    for parameter in &parameters {
        mask.extend_from_slice(&(parameter.as_str().len() as u32).to_be_bytes());
        mask.extend_from_slice(parameter.as_str().as_bytes());
    }
    CellUpdateRequestV1 {
        proposal_id: id("typed-update"),
        scope: spec.scope.clone(),
        base_bundle_digest: spec.definition.bundle_digest,
        source_frontier: spec.source_frontier,
        dataset_digest: d("immutable-dataset"),
        dataset_bytes: 64,
        credit_profile_digest: d("credit-profile"),
        trainable_mask_digest: Digest32::of_bytes(&mask),
        trainable_parameters: parameters,
        from_generation: spec.definition.runtime.generation,
        candidate_generation: checked(Generation::new(
            spec.definition.runtime.generation.get() + 1,
        )),
        budget: CellUpdateBudgetV1 {
            maximum_dataset_bytes: 64,
            maximum_steps: 2,
            maximum_elapsed_micros: 100,
            maximum_working_bytes: 4096,
        },
    }
}

fn candidate(request: &CellUpdateRequestV1) -> CellUpdateCandidateV1 {
    CellUpdateCandidateV1 {
        proposal_id: request.proposal_id.clone(),
        base_bundle_digest: request.base_bundle_digest,
        dataset_digest: request.dataset_digest,
        credit_profile_digest: request.credit_profile_digest,
        trainable_mask_digest: request.trainable_mask_digest,
        candidate_generation: request.candidate_generation,
        candidate_artifact_digest: d("candidate-artifact"),
        changed_parameters: vec![request.trainable_parameters[0].clone()],
        executed_steps: request.budget.maximum_steps,
        elapsed_micros: request.budget.maximum_elapsed_micros,
        peak_working_bytes: request.budget.maximum_working_bytes,
        authority: AuthorityPosture::DENY_ALL,
    }
}

enum Reply {
    Outcome(CellUpdateOutcomeV1),
    AuthorityWire(u8),
}

struct RecordingLearner {
    requests: Vec<CellUpdateRequestV1>,
    reply: Reply,
}

impl CellUpdatePortV1 for RecordingLearner {
    fn propose(
        &mut self,
        request: &CellUpdateRequestV1,
    ) -> Result<CellUpdateOutcomeV1, CellExecutionError> {
        self.requests.push(request.clone());
        match &self.reply {
            Reply::Outcome(outcome) => Ok(outcome.clone()),
            Reply::AuthorityWire(grants) => {
                // A granting AuthorityPosture cannot be constructed in safe Rust.
                // Exercise its real ingress, then the update port's error path.
                let mut value = candidate(request);
                value.authority = AuthorityPosture::try_from_wire_bytes(&[*grants])
                    .map_err(|_| CellExecutionError::InvalidInput)?;
                Ok(CellUpdateOutcomeV1::Candidate(Box::new(value)))
            }
        }
    }
}

type RequestCase = (
    &'static str,
    CellExecutionError,
    fn(&mut CellUpdateRequestV1),
);
type CandidateCase = (&'static str, fn(&mut CellUpdateCandidateV1));

fn exercise_proposals<K: CellKernelV1>(
    fixture: &Fixture,
    file_name: &str,
    owner: &mut CellOwnerJournalV1<FileAnchorWitnessStore, K>,
    spec: &CellJournalPartitionV1<K>,
) {
    let before = capture(fixture, file_name, owner);
    let request = update_request(spec);
    let valid = candidate(&request);
    for outcome in [
        CellUpdateOutcomeV1::NoUpdate,
        CellUpdateOutcomeV1::Candidate(Box::new(valid.clone())),
    ] {
        let mut learner = RecordingLearner {
            requests: Vec::new(),
            reply: Reply::Outcome(outcome.clone()),
        };
        assert_eq!(
            propose_cell_update(&spec.definition, owner, &mut learner, &request),
            Ok(outcome)
        );
        assert_eq!(learner.requests, vec![request.clone()]);
        assert_eq!(capture(fixture, file_name, owner), before);
    }

    use CellExecutionError::IncompatibleBundle;
    use CellExecutionError::InvalidInput;
    use CellExecutionError::ScopeMismatch;
    use CellExecutionError::StaleSource;
    let request_cases: &[RequestCase] = &[
        ("run scope", ScopeMismatch, |r| {
            r.scope.run_id = id("other-run")
        }),
        ("principal scope", ScopeMismatch, |r| {
            r.scope.principal_digest = d("other-principal")
        }),
        ("base bundle", IncompatibleBundle, |r| {
            r.base_bundle_digest = d("other-bundle")
        }),
        ("from generation", IncompatibleBundle, |r| {
            r.from_generation = r.candidate_generation
        }),
        ("candidate generation", IncompatibleBundle, |r| {
            r.candidate_generation = r.from_generation;
        }),
        ("frontier", StaleSource, |r| {
            r.source_frontier = d("other-frontier")
        }),
        ("zero frontier", StaleSource, |r| {
            r.source_frontier = Digest32::ZERO
        }),
        ("dataset identity", InvalidInput, |r| {
            r.dataset_digest = Digest32::ZERO
        }),
        ("credit identity", InvalidInput, |r| {
            r.credit_profile_digest = Digest32::ZERO
        }),
        ("mask identity", InvalidInput, |r| {
            r.trainable_mask_digest = d("other-mask")
        }),
        ("mask order", InvalidInput, |r| {
            r.trainable_parameters.reverse()
        }),
        ("duplicate mask", InvalidInput, |r| {
            r.trainable_parameters[1] = r.trainable_parameters[0].clone();
        }),
        ("empty mask", InvalidInput, |r| {
            r.trainable_parameters.clear()
        }),
        ("empty dataset", InvalidInput, |r| r.dataset_bytes = 0),
        ("dataset budget", InvalidInput, |r| r.dataset_bytes += 1),
        ("steps budget", InvalidInput, |r| r.budget.maximum_steps = 0),
        ("elapsed budget", InvalidInput, |r| {
            r.budget.maximum_elapsed_micros = 0
        }),
        ("working budget", InvalidInput, |r| {
            r.budget.maximum_working_bytes = 0
        }),
    ];
    for (name, error, change) in request_cases {
        let mut rejected = request.clone();
        change(&mut rejected);
        let mut learner = RecordingLearner {
            requests: Vec::new(),
            reply: Reply::Outcome(CellUpdateOutcomeV1::NoUpdate),
        };
        assert_eq!(
            propose_cell_update(&spec.definition, owner, &mut learner, &rejected),
            Err(error.clone()),
            "{name}"
        );
        assert!(learner.requests.is_empty(), "{name}");
        assert_eq!(capture(fixture, file_name, owner), before, "{name}");
    }
    let mut changed_definition = spec.definition.clone();
    changed_definition.max_input_bytes -= 1;
    let mut learner = RecordingLearner {
        requests: Vec::new(),
        reply: Reply::Outcome(CellUpdateOutcomeV1::NoUpdate),
    };
    assert_eq!(
        propose_cell_update(&changed_definition, owner, &mut learner, &request),
        Err(IncompatibleBundle)
    );
    assert!(learner.requests.is_empty());
    assert_eq!(capture(fixture, file_name, owner), before);

    let candidate_cases: &[CandidateCase] = &[
        ("proposal identity", |c| {
            c.proposal_id = id("other-proposal")
        }),
        ("bundle identity", |c| {
            c.base_bundle_digest = d("other-bundle")
        }),
        ("dataset identity", |c| {
            c.dataset_digest = d("other-dataset")
        }),
        ("credit identity", |c| {
            c.credit_profile_digest = d("other-credit")
        }),
        ("mask identity", |c| {
            c.trainable_mask_digest = d("other-mask")
        }),
        ("generation", |c| {
            c.candidate_generation = checked(Generation::new(/*value*/ 3))
        }),
        ("artifact identity", |c| {
            c.candidate_artifact_digest = Digest32::ZERO
        }),
        ("empty changes", |c| c.changed_parameters.clear()),
        ("unlisted change", |c| {
            c.changed_parameters = vec![id("unlisted.weight")]
        }),
        ("duplicate change", |c| {
            c.changed_parameters.push(c.changed_parameters[0].clone())
        }),
        ("zero steps", |c| c.executed_steps = 0),
        ("steps budget", |c| c.executed_steps += 1),
        ("elapsed budget", |c| c.elapsed_micros += 1),
        ("working budget", |c| c.peak_working_bytes += 1),
    ];
    for (name, change) in candidate_cases {
        let mut rejected = valid.clone();
        change(&mut rejected);
        let mut learner = RecordingLearner {
            requests: Vec::new(),
            reply: Reply::Outcome(CellUpdateOutcomeV1::Candidate(Box::new(rejected))),
        };
        assert_eq!(
            propose_cell_update(&spec.definition, owner, &mut learner, &request),
            Err(InvalidInput),
            "{name}"
        );
        assert_eq!(learner.requests, vec![request.clone()], "{name}");
        assert_eq!(capture(fixture, file_name, owner), before, "{name}");
    }
    for bit in 0..8 {
        let grants = 1_u8 << bit;
        assert_eq!(
            AuthorityPosture::try_from_wire_bytes(&[grants]),
            Err(AuthorityPostureError::GrantRequested)
        );
        let mut learner = RecordingLearner {
            requests: Vec::new(),
            reply: Reply::AuthorityWire(grants),
        };
        assert_eq!(
            propose_cell_update(&spec.definition, owner, &mut learner, &request),
            Err(InvalidInput)
        );
        assert_eq!(learner.requests, vec![request.clone()]);
        assert_eq!(capture(fixture, file_name, owner), before);
    }
}

fn exercise_typed<K>(definition: CellDefinitionV1<K>, encoder: &impl CellInputEncoderV1<K>)
where
    K: CellKernelV1<Checkpoint = TemporalTraceCheckpointV2>,
{
    let fixture = Fixture::new();
    let mut model = RecordedModel::default();
    let mut owner = checked(open_typed(&fixture, definition.clone()));
    for (operation, time, observation) in [("initial", 10, 0), ("fractional", 20, 1)] {
        commit(
            &mut owner,
            &definition,
            encoder,
            &mut model,
            request(operation, time, observation),
        );
    }
    let before = capture(&fixture, JOURNAL_FILE, &mut owner);
    let state = checked(before.snapshots[0].checkpoint.as_ref().ok_or("state"));
    assert!(state.trace_q61()[0] > 0);
    assert_ne!(state.trace_q61()[0] % (1_i128 << 37), 0);
    assert_eq!(state.trace_q24().collect::<Vec<_>>(), vec![0, 0]);
    let spec = owner.specs[0].clone();
    exercise_proposals(&fixture, JOURNAL_FILE, &mut owner, &spec);
    drop(owner);
    let mut reopened = checked(open_typed(&fixture, definition));
    assert_eq!(capture(&fixture, JOURNAL_FILE, &mut reopened), before);
    assert_eq!((model.calls, model.reads), (2, 0));
}

#[test]
fn temporal_v2_update_proposals_preserve_fractional_durable_state() {
    let encoder = TraceEncoderV2(Cell::new(/*value*/ 0));
    exercise_typed(definition_v2(), &encoder);
    assert_eq!(encoder.0.get(), 2);
}

#[test]
fn role_bound_v2_update_proposals_preserve_seal_generation_and_durable_state() {
    for update_mode in [
        CellUpdateModeV1::OutcomeProposal,
        CellUpdateModeV1::OnlineConstrained,
        CellUpdateModeV1::BatchCandidate,
    ] {
        let base = definition_v2();
        let (mut description, metrics) = super::super::super::super::roles::describe(
            &base,
            codex_hepta_types::CellRoleV1::Predictor,
        );
        description.capability_profile.update_mode = update_mode;
        let definition = checked(base.bind_role(
            CellFamilyV1::Prediction,
            &scope("run1"),
            description,
            metrics,
        ));
        let encoder = TraceEncoderV2(Cell::new(/*value*/ 0));
        exercise_typed(definition, &CellRoleEncoderV1(&encoder));
        assert_eq!(encoder.0.get(), 2);
    }
}

fn exercise_inference_only<K: CellKernelV1>(
    base: CellDefinitionV1<K>,
    encoder: &impl CellInputEncoderV1<K>,
) {
    let (mut description, metrics) = super::super::super::super::roles::describe(
        &base,
        codex_hepta_types::CellRoleV1::Predictor,
    );
    description.capability_profile.update_mode = CellUpdateModeV1::InferenceOnly;
    let definition = checked(base.bind_role(
        CellFamilyV1::Prediction,
        &scope("run1"),
        description,
        metrics,
    ));
    let fixture = Fixture::new();
    let mut model = RecordedModel::default();
    let mut owner = checked(open_typed(&fixture, definition.clone()));
    for (operation, time, observation) in [("initial", 10, 0), ("fractional", 20, 1)] {
        commit(
            &mut owner,
            &definition,
            &CellRoleEncoderV1(encoder),
            &mut model,
            request(operation, time, observation),
        );
    }
    let before = capture(&fixture, JOURNAL_FILE, &mut owner);
    let request = update_request(&owner.specs[0]);
    // Reject before invoking any learner, including one that would answer NoUpdate.
    // Reopening the real journal must retain the same frozen update contract.
    for _ in 0..2 {
        for outcome in [
            CellUpdateOutcomeV1::NoUpdate,
            CellUpdateOutcomeV1::Candidate(Box::new(candidate(&request))),
        ] {
            let mut learner = RecordingLearner {
                requests: Vec::new(),
                reply: Reply::Outcome(outcome),
            };
            assert_eq!(
                propose_cell_update(&definition, &owner, &mut learner, &request),
                Err(CellExecutionError::InvalidInput)
            );
            assert!(learner.requests.is_empty());
            assert_eq!(capture(&fixture, JOURNAL_FILE, &mut owner), before);
        }
        drop(owner);
        owner = checked(open_typed(&fixture, definition.clone()));
        assert_eq!(capture(&fixture, JOURNAL_FILE, &mut owner), before);
    }
    assert_eq!((model.calls, model.reads), (2, 0));
}

#[test]
fn inference_only_v2_refuses_updates_before_dispatch_and_after_reopen() {
    let encoder = TraceEncoderV2(Cell::new(/*value*/ 0));
    exercise_inference_only(definition_v2(), &encoder);
    assert_eq!(encoder.0.get(), 2);
}

#[test]
fn inference_only_mixed_refuses_updates_before_dispatch_and_after_reopen() {
    let encoders = VersionEncoders {
        v1: TraceEncoder(Cell::new(/*value*/ 0)),
        v2: TraceEncoderV2(Cell::new(/*value*/ 0)),
    };
    exercise_inference_only(definition_v2().into_mixed(), &encoders);
    assert_eq!((encoders.v1.0.get(), encoders.v2.0.get()), (0, 2));
}

#[test]
fn mixed_update_proposals_preserve_every_partition_and_reopen_without_adoption() {
    let fixture = Fixture::new();
    let table = version_table();
    let encoders = VersionEncoders {
        v1: TraceEncoder(Cell::new(/*value*/ 0)),
        v2: TraceEncoderV2(Cell::new(/*value*/ 0)),
    };
    let mut model = VersionControl {
        trace: RecordedModel::default(),
        sparse: RecordedControl::new(),
    };
    let mut owner = open_versions(&fixture, table.clone());
    for (time, observation) in [(10, 0), (20, 1)] {
        for (index, spec) in table.iter().enumerate() {
            commit(
                &mut owner,
                &spec.definition,
                &encoders,
                &mut model,
                version_input(index, &spec.scope, time, observation),
            );
        }
    }
    let before = capture(&fixture, "mixed-versions", &mut owner);
    let Some(CellMixedCheckpointV1::TemporalV2(state)) = &before.snapshots[1].checkpoint else {
        panic!("missing V2 checkpoint");
    };
    assert_ne!(state.trace_q61()[0] % (1_i128 << 37), 0);
    assert_eq!(state.trace_q24().collect::<Vec<_>>(), vec![0, 0]);
    for spec in &table {
        exercise_proposals(&fixture, "mixed-versions", &mut owner, spec);
    }
    // A real sibling partition exists, but cannot be paired with this definition.
    let mut crossed = update_request(&table[0]);
    crossed.scope = table[1].scope.clone();
    let mut learner = RecordingLearner {
        requests: Vec::new(),
        reply: Reply::Outcome(CellUpdateOutcomeV1::NoUpdate),
    };
    assert_eq!(
        propose_cell_update(&table[0].definition, &owner, &mut learner, &crossed),
        Err(CellExecutionError::ScopeMismatch)
    );
    assert!(learner.requests.is_empty());
    assert_eq!(capture(&fixture, "mixed-versions", &mut owner), before);
    drop(owner);
    let mut reopened = open_versions(&fixture, table);
    assert_eq!(capture(&fixture, "mixed-versions", &mut reopened), before);
    assert_eq!(
        (
            model.trace.calls,
            model.trace.reads,
            model.sparse.executions,
            model.sparse.reads
        ),
        (4, 0, 2, 0)
    );
    assert_eq!((encoders.v1.0.get(), encoders.v2.0.get()), (2, 2));
}
