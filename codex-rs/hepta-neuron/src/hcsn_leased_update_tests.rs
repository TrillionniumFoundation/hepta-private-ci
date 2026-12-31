use super::*;
use pretty_assertions::assert_eq;

/// Test adapter for a materialized immutable readout candidate. It exercises
/// owner proposal validation, not a trained optimizer or live adoption path.
struct ReadoutCandidate {
    model: HcsnLeasedModelV1,
    calls: usize,
}

impl CellUpdatePortV1 for ReadoutCandidate {
    fn propose(
        &mut self,
        request: &CellUpdateRequestV1,
    ) -> Result<CellUpdateOutcomeV1, CellExecutionError> {
        self.calls += 1;
        Ok(CellUpdateOutcomeV1::Candidate(Box::new(
            CellUpdateCandidateV1 {
                proposal_id: request.proposal_id.clone(),
                base_bundle_digest: request.base_bundle_digest,
                dataset_digest: request.dataset_digest,
                credit_profile_digest: request.credit_profile_digest,
                trainable_mask_digest: request.trainable_mask_digest,
                candidate_generation: request.candidate_generation,
                candidate_artifact_digest: self.model.digest(),
                changed_parameters: request.trainable_parameters.clone(),
                executed_steps: 1,
                elapsed_micros: 0,
                peak_working_bytes: 28 * 11 * 4,
                authority: AuthorityPosture::DENY_ALL,
            },
        )))
    }
}

#[test]
fn hcsn_leased_readout_proposal_uses_existing_owner_without_mutating_live_state() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture.0);
    let mut control = NumericControl::default();
    commit(
        &mut journal,
        &mut control,
        request(/*event*/ 1, /*monotonic_micros*/ 1000),
    );
    let definition = leased_definition();
    let before = checked(journal.snapshot(&scope("run1")));
    let durable_before = (
        checked(fs::read(fixture.0.join("journal"))),
        checked(fs::read(fixture.0.join("witness"))),
    );
    let mut weights = readout();
    weights[0] += 0.125;
    let candidate = checked(definition.native.model().with_readout(weights));
    assert_eq!(
        candidate.core_digest(),
        definition.native.model().core_digest()
    );
    let mut port = ReadoutCandidate {
        model: candidate.clone(),
        calls: 0,
    };
    let parameter = id("leased.readout");
    let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
    mask.extend_from_slice(&(parameter.as_str().len() as u32).to_be_bytes());
    mask.extend_from_slice(parameter.as_str().as_bytes());
    let request = CellUpdateRequestV1 {
        proposal_id: id("leased-readout-candidate"),
        scope: scope("run1"),
        base_bundle_digest: definition.bundle_digest,
        source_frontier: before.source_frontier,
        dataset_digest: d("fixed-fixture-dataset"),
        dataset_bytes: 256,
        credit_profile_digest: d("test-fixture-credit"),
        trainable_mask_digest: Digest32::of_bytes(&mask),
        trainable_parameters: vec![parameter],
        from_generation: definition.native.generation(),
        candidate_generation: checked(Generation::new(/*value*/ 2)),
        budget: CellUpdateBudgetV1 {
            maximum_dataset_bytes: 256,
            maximum_steps: 1,
            maximum_elapsed_micros: 1,
            maximum_working_bytes: 4096,
        },
    };
    let outcome = checked(propose_cell_update(
        &definition,
        &journal,
        &mut port,
        &request,
    ));
    let CellUpdateOutcomeV1::Candidate(proposal) = outcome else {
        panic!("candidate missing")
    };
    assert_eq!(proposal.candidate_artifact_digest, candidate.digest());
    assert_eq!(proposal.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(checked(journal.snapshot(&scope("run1"))), before);
    assert_eq!(
        (
            checked(fs::read(fixture.0.join("journal"))),
            checked(fs::read(fixture.0.join("witness")))
        ),
        durable_before
    );
    let mut stale = request;
    stale.from_generation = checked(Generation::new(/*value*/ 2));
    assert!(propose_cell_update(&definition, &journal, &mut port, &stale).is_err());
    assert_eq!(port.calls, 1);
    drop(journal);
    assert_eq!(checked(open(&fixture.0).snapshot(&scope("run1"))), before);
}
