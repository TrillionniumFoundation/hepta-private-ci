//! Exercise the real journal, witness, original feature adapter and a labelled
//! control fixture. No deployed model, external issuer or product use is implied.
use super::*;
use pretty_assertions::assert_eq;
use std::time::Duration;
use std::time::Instant;

#[derive(Default)]
struct Readback {
    observed: Option<(NeuronFeatureRequestV1, NeuronFeatureReceiptV1)>,
    reads: usize,
}
impl crate::CellInferenceReadbackPortV1 for Readback {
    fn read_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        self.reads += 1;
        Ok(self
            .observed
            .as_ref()
            .filter(|(original, _)| original == request)
            .map(|(_, receipt)| receipt.clone()))
    }
}

#[test]
fn one_live_dispatch_reads_the_original_and_commits_once() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut runtime = start(&fixture, witness.clone());
    let tick = input(/*sequence*/ 1, Digest32::ZERO);
    let deadline = Instant::now() + Duration::from_secs(10);
    let p = checked(runtime.begin_inference(tick.clone(), deadline));
    assert!(matches!(
        runtime.begin_inference(tick.clone(), deadline),
        Err(NeuronRuntimeError::InferenceInFlight)
    ));
    let dispatched = checked(runtime.mark_inference_dispatched(&p));
    assert_eq!(
        runtime.cancel_before_dispatch(&p),
        Err(NeuronRuntimeError::InferenceInFlight)
    );
    assert!(matches!(
        runtime.mark_inference_dispatched(&p),
        Err(NeuronRuntimeError::InferenceInFlight)
    ));
    let mut reader = Readback::default();
    assert!(matches!(
        runtime.finish_inference(&dispatched, &mut reader),
        Err(NeuronRuntimeError::InferenceReadbackPending)
    ));
    let request = dispatched.feature_request();
    let mut model = FeatureControl::default();
    let receipt = checked(model.execute_feature(&request));
    reader.observed = Some((request, receipt));
    let prepared = checked(runtime.finish_inference(&dispatched, &mut reader));
    assert!(matches!(
        runtime.finish_inference(&dispatched, &mut reader),
        Err(NeuronRuntimeError::InferenceAttemptMismatch)
    ));
    assert!(matches!(
        runtime
            .prepare_with_inference_control(&mut InferenceControlModelPort::new(&mut model), tick),
        Err(NeuronRuntimeError::InferenceInFlight)
    ));
    assert_eq!(checked(runtime.current_anchor()), None);
    let checkpoint = prepared.checkpoint().digest();
    let result = checked(runtime.commit_prepared(prepared));
    assert_eq!(result.tick.checkpoint_after, checkpoint);
    assert_eq!(
        checked(runtime.current_anchor()),
        checked(witness.current())
    );
    assert_eq!((model.calls, reader.reads), (1, 2));
    let next = checked(runtime.begin_inference(input(/*sequence*/ 2, checkpoint), deadline));
    checked(runtime.cancel_before_dispatch(&next));
}

#[test]
fn cancellation_foreign_owner_and_drop_cannot_reissue_a_dispatch() {
    let a = Fixture::new();
    let b = Fixture::new();
    let mut one = start(&a, MemoryWitness::default());
    let mut two = start(&b, MemoryWitness::default());
    let tick = input(/*sequence*/ 1, Digest32::ZERO);
    let deadline = Instant::now() + Duration::from_secs(10);
    let old = checked(one.begin_inference(tick.clone(), deadline));
    assert_eq!(
        two.cancel_before_dispatch(&old),
        Err(NeuronRuntimeError::InferenceAttemptMismatch)
    );
    checked(one.cancel_before_dispatch(&old));
    let new = checked(one.begin_inference(tick.clone(), deadline));
    assert!(matches!(
        one.mark_inference_dispatched(&old),
        Err(NeuronRuntimeError::InferenceAttemptMismatch)
    ));
    drop(checked(one.mark_inference_dispatched(&new)));
    drop(new);
    assert!(matches!(
        one.begin_inference(tick.clone(), deadline),
        Err(NeuronRuntimeError::InferenceInFlight)
    ));
    assert!(matches!(
        two.begin_inference(tick, Instant::now()),
        Err(NeuronRuntimeError::InferenceDeadlineExpired)
    ));
    assert_eq!(checked(one.current_anchor()), None);
}

#[test]
fn witness_drift_or_invalid_original_receipt_never_redispatch() {
    let fixture = Fixture::new();
    let witness = MemoryWitness::default();
    let mut runtime = start(&fixture, witness.clone());
    let tick = input(/*sequence*/ 1, Digest32::ZERO);
    let deadline = Instant::now() + Duration::from_secs(10);
    let p = checked(runtime.begin_inference(tick, deadline));
    let dispatched = checked(runtime.mark_inference_dispatched(&p));
    let request = dispatched.feature_request();
    let mut model = FeatureControl {
        calls: 0,
        corrupt: true,
    };
    let receipt = checked(model.execute_feature(&request));
    let mut reader = Readback {
        observed: Some((request, receipt)),
        reads: 0,
    };
    *checked(witness.current.lock()) = Some(JournalAnchor {
        sequence: 1,
        checkpoint_digest: Digest32::of_bytes(b"changed witness"),
    });
    assert!(matches!(
        runtime.finish_inference(&dispatched, &mut reader),
        Err(NeuronRuntimeError::Witness(WitnessStoreError::Conflict))
    ));
    assert_eq!(reader.reads, 0);
    *checked(witness.current.lock()) = None;
    assert!(matches!(
        runtime.finish_inference(&dispatched, &mut reader),
        Err(NeuronRuntimeError::Model(NeuronModelError::Rejected))
    ));
    assert_eq!((model.calls, reader.reads), (1, 1));
    assert_eq!(
        runtime.cancel_before_dispatch(&p),
        Err(NeuronRuntimeError::InferenceInFlight)
    );
    assert_eq!(checked(runtime.current_anchor()), None);
}
