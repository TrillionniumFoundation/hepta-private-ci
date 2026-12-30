//! Generic Cell admission still reaches the original control binding hooks.

use super::*;
use crate::CellEncodingRequestV1;
use crate::CellExecutionError;
use crate::CellInputEncoderV1;
use crate::CellKernelV1;
use crate::CellMixedCheckpointV1;
use crate::CellMixedKernelV1;
use crate::CellPartitionOwnerV1;
use crate::CellStateOwnerV1;
use crate::cell_test_support::d;
use crate::cell_test_support::scope;
use pretty_assertions::assert_eq;

struct MixedEncoder;

impl CellInputEncoderV1<CellMixedKernelV1> for MixedEncoder {
    fn encode(
        &self,
        query: &CellEncodingRequestV1<'_, CellMixedKernelV1>,
    ) -> Result<crate::CellEncodedInputV1, CellExecutionError> {
        let checkpoint = match query.checkpoint {
            Some(CellMixedCheckpointV1::Sparse(checkpoint)) => Some(checkpoint.as_ref()),
            None => None,
            Some(_) => return Err(CellExecutionError::StateTransitionRejected),
        };
        Encoder.encode(&CellEncodingRequestV1 {
            scope: query.scope,
            source_frontier: query.source_frontier,
            encoder_digest: query.encoder_digest,
            observation: query.observation,
            checkpoint,
        })
    }
}

#[derive(Default)]
struct RefusingControl {
    admission_bindings: usize,
    readback_bindings: usize,
}

impl NeuronInferenceControlPort for RefusingControl {
    fn bind_cell_inference<K: CellKernelV1>(
        &mut self,
        _admission: &CellInferenceAdmissionV1<K>,
    ) -> Result<(), NeuronModelError> {
        self.admission_bindings += 1;
        Err(NeuronModelError::Rejected)
    }

    fn execute_feature(
        &mut self,
        _request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        panic!("a refused typed binding must not dispatch")
    }
}

impl CellInferenceReadbackPortV1 for RefusingControl {
    fn bind_cell_readback<K: CellKernelV1>(
        &mut self,
        _admission: &CellInferenceAdmissionV1<K>,
    ) -> Result<(), NeuronModelError> {
        self.readback_bindings += 1;
        Err(NeuronModelError::Rejected)
    }

    fn read_feature(
        &mut self,
        _request: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        panic!("a refused typed readback binding must not inspect a result")
    }
}

#[test]
fn typed_binding_refusal_preserves_the_pending_owner_and_readback_boundary() {
    for clocked in [false, true] {
        let definition = definition().into_mixed();
        let mut owner = checked(CellPartitionOwnerV1::new(
            /*max_partitions*/ 1, /*max_receipts_per_partition*/ 1,
        ));
        checked(owner.admit(
            scope("ordinary"),
            &definition,
            d("frontier"),
            /*writer_epoch*/ 1,
        ));
        let prepared = checked(crate::prepare_cell_step(
            &definition,
            &owner,
            &MixedEncoder,
            input("ordinary"),
            /*now_micros*/ 10,
        ));
        let expected_request = prepared.model_request.clone();
        let mut control = RefusingControl::default();
        let result = if clocked {
            crate::infer_cell_with_clock(prepared, &mut owner, &mut control, || 11)
        } else {
            crate::infer_cell(prepared, &mut owner, &mut control, /*now_micros*/ 11)
        };
        assert!(matches!(
            result,
            Err(CellExecutionError::Backend(NeuronModelError::Rejected))
        ));
        let pending = checked(owner.pending_inference(&scope("ordinary")));
        assert_eq!(
            pending.as_ref().map(|admission| &admission.model_request),
            Some(&expected_request)
        );
        assert_eq!(
            pending
                .as_ref()
                .map(|admission| admission.host_queue_age_micros),
            Some(if clocked { None } else { Some(0) })
        );
        let recovered = crate::recover_cell_inference(
            &definition,
            &owner,
            &MixedEncoder,
            input("ordinary"),
            &mut control,
            /*now_micros*/ 12,
        );
        if clocked {
            assert!(matches!(
                recovered,
                Err(CellExecutionError::UnmeasuredQueueCost)
            ));
        } else {
            assert!(matches!(
                recovered,
                Err(CellExecutionError::Backend(NeuronModelError::Rejected))
            ));
        }
        assert_eq!(
            (control.admission_bindings, control.readback_bindings),
            (1, usize::from(!clocked))
        );
        assert_eq!(
            checked(owner.pending_inference(&scope("ordinary"))),
            pending
        );
        assert_eq!(checked(owner.snapshot(&scope("ordinary"))).revision, 0);
    }
}
