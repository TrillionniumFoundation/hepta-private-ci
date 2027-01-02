use crate::cell_test_support::definition;
use crate::cell_test_support::input;
use crate::*;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

struct NoContact;

impl CellStateOwnerV1 for NoContact {
    fn require_writable(&self, _: &CellScopeV1) -> Result<(), CellExecutionError> {
        panic!("oversized input must not consult writer state")
    }

    fn admit_inference(&mut self, _: CellInferenceAdmissionV1) -> Result<(), CellExecutionError> {
        panic!("oversized input must not admit inference")
    }

    fn pending_inference(
        &self,
        _: &CellScopeV1,
    ) -> Result<Option<CellInferenceAdmissionV1>, CellExecutionError> {
        panic!("oversized input must not read pending state")
    }

    fn record_host_queue_age(
        &mut self,
        _: &CellScopeV1,
        _: &StableId,
        _: Digest32,
        _: u64,
    ) -> Result<(), CellExecutionError> {
        panic!("oversized input must not record cost")
    }

    fn lookup(
        &self,
        _: &CellScopeV1,
        _: &StableId,
        _: Digest32,
    ) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        panic!("oversized input must not consult replay state")
    }

    fn snapshot(&self, _: &CellScopeV1) -> Result<CellOwnerSnapshotV1, CellExecutionError> {
        panic!("oversized input must not read a snapshot")
    }

    fn commit(
        &mut self,
        _: CellStateProposalV1,
        _: u64,
    ) -> Result<CellDecisionReceiptV1, CellExecutionError> {
        panic!("oversized input must not commit")
    }

    fn reconcile(
        &self,
        _: &CellScopeV1,
        _: &StableId,
        _: Digest32,
    ) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        panic!("oversized input must not reconcile state")
    }
}

impl CellInputEncoderV1 for NoContact {
    fn encode(
        &self,
        _: &CellEncodingRequestV1<'_>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        panic!("oversized input must not encode")
    }
}

impl CellInferenceReadbackPortV1 for NoContact {
    fn read_feature(
        &mut self,
        _: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        panic!("oversized input must not read a model receipt")
    }
}

#[test]
fn oversized_inputs_are_rejected_before_digest_lookup_encoding_or_readback() {
    for candidate_overflow in [false, true] {
        let mut definition = definition();
        let mut request = input("run1");
        definition.max_input_bytes = request.observation.len();
        let expected = if candidate_overflow {
            request.candidates.push(request.candidates[0].clone());
            CellExecutionError::IncompleteCandidates
        } else {
            request.observation.push(0);
            CellExecutionError::CapacityExceeded
        };
        assert_eq!(
            canonical_cell_step_request_digest_v1(&definition, &request),
            Err(expected.clone()),
        );
        assert_eq!(
            prepare_cell_step(
                &definition,
                &NoContact,
                &NoContact,
                request.clone(),
                /*now_micros*/ 10,
            )
            .map(|_| ()),
            Err(expected.clone()),
        );
        assert_eq!(
            enter_cell_step(
                &definition,
                &NoContact,
                &NoContact,
                request.clone(),
                /*now_micros*/ 10,
            )
            .map(|_| ()),
            Err(expected.clone()),
        );
        assert_eq!(
            recover_cell_inference(
                &definition,
                &NoContact,
                &NoContact,
                request,
                &mut NoContact,
                /*now_micros*/ 10,
            )
            .map(|_| ()),
            Err(expected),
        );
    }
}
