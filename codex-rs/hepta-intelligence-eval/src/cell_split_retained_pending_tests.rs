use super::*;
use pretty_assertions::assert_eq;

#[test]
fn missing_or_unknown_observations_leave_the_same_durable_predecessor() {
    struct Observer {
        id: StableId,
        state: CellSplitObservationStateV1,
        observations: usize,
    }

    impl CellSplitAutomationExecutorV1 for Observer {
        type Error = &'static str;

        fn observation_owner_id(&self) -> &StableId {
            &self.id
        }

        fn observe_evaluation(
            &mut self,
            _request: &CellSplitEffectRequestV1,
            _split: &CellSplitV1,
        ) -> Result<
            CellSplitEffectObservationV1<CellSplitLongHorizonEvaluationReceiptV1>,
            Self::Error,
        > {
            self.observations += 1;
            Ok(match self.state {
                CellSplitObservationStateV1::NotObserved => {
                    CellSplitEffectObservationV1::NotObserved
                }
                CellSplitObservationStateV1::Pending => CellSplitEffectObservationV1::Pending,
                CellSplitObservationStateV1::Indeterminate => {
                    CellSplitEffectObservationV1::Indeterminate
                }
            })
        }

        fn observe_canary(
            &mut self,
            _request: &CellSplitEffectRequestV1,
            _split: &CellSplitV1,
        ) -> Result<CellSplitEffectObservationV1<CellSplitCanaryReceiptV1>, Self::Error> {
            panic!("evaluation has no retained completion")
        }

        fn observe_retirement(
            &mut self,
            _request: &CellSplitEffectRequestV1,
            _split: &CellSplitV1,
        ) -> Result<CellSplitEffectObservationV1<CellSplitRetirementReceiptV1>, Self::Error>
        {
            panic!("no retained canary completion")
        }
    }

    let split = split();
    let proposal = proposal(&split);
    let mut owner = CellSplitInMemoryJournalOwnerV1::default();
    let mut expected = CellSplitLifecycleJournalV1::proposed(&split).expect("journal");
    expected
        .record_proposal(proposal.proposal_digest)
        .expect("proposal");
    let mut observer = Observer {
        id: id("fixture.pending-owner"),
        state: CellSplitObservationStateV1::NotObserved,
        observations: 0,
    };
    let mut requests = Vec::new();
    for state in [
        CellSplitObservationStateV1::NotObserved,
        CellSplitObservationStateV1::Pending,
        CellSplitObservationStateV1::Indeterminate,
    ] {
        observer.state = state;
        let result = run_cell_split_automation_v1(&split, &proposal, &mut owner, &mut observer)
            .expect("read-only owner observation");
        assert_eq!(result.state, CellSplitLifecycleStateV1::EvaluationPending);
        assert_eq!(result.retirement_completion_digest, None);
        let (request, observed_state) = result.awaiting_owner.expect("explicit pending owner");
        assert_eq!(observed_state, state);
        requests.push(request);
        assert_eq!(
            owner.load(&split.split_id).expect("unchanged journal"),
            Some(expected.clone())
        );
    }
    assert_eq!(observer.observations, 3);
    assert_eq!(requests, vec![requests[0].clone(); 3]);
}
