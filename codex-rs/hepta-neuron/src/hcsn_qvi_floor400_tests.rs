//! New owner/transport tests with explicit untrained fixtures, not an ELF replay.
use super::*;
use crate::HcsnQviBoundaryOutputModelV2;
use crate::HcsnQviBoundaryOutputParametersV2;
use pretty_assertions::assert_eq;

fn fixture() -> HcsnQviFloor400ModelV1 {
    let mut p = HcsnQviBoundaryOutputParametersV2 {
        checkpoint_digest: Digest32::of_bytes(b"floor unit checkpoint"),
        source_checkpoint_digest: Digest32::of_bytes(b"floor unit source"),
        observed_fit_mean: [0.0; 64],
        encoder_weights: [[0.0; 5]; 64],
        encoder_bias: [0.0; 5],
        body: [0.0; 76],
        initial_boundary: [[0.0; 6]; 8],
        head_weights: [[0.0; 42]; 8],
        head_bias: [0.0; 42],
    };
    p.encoder_weights[0][0] = 0.3;
    p.body[0] = 0.8;
    p.body[28] = 0.5;
    p.body[44] = 0.2;
    p.initial_boundary[0][0] = 0.2;
    p.head_weights[0][0] = 0.1;
    let observed = std::array::from_fn(|row| {
        std::array::from_fn(|i| {
            if (i / 8 + i % 8).is_multiple_of(/*rhs*/ 2) {
                0.25 + 0.25 * row as f64
            } else {
                0.0
            }
        })
    });
    // This private test fixture cannot bypass the public pinned decode method.
    HcsnQviFloor400ModelV1 {
        output: HcsnQviBoundaryOutputModelV2::from_parameters(p).unwrap(),
        digest: Digest32::of_bytes(b"floor unit configuration"),
        native: HCSN_QVI_FLOOR400_NATIVE_SHA256_V1.parse().unwrap(),
        driver: [[0.1; 5], [-0.1; 5]],
        signal_weight: [[0.03; 2]; 15],
        signal_bias: [0.1, -0.1],
        observed,
    }
}

fn request_bytes(model: &HcsnQviFloor400ModelV1, buckets: [u8; 2]) -> Vec<u8> {
    let mut b = b"HCSNFQ01".to_vec();
    b.extend_from_slice(&1_u32.to_be_bytes());
    b.extend_from_slice(&40_u32.to_be_bytes());
    b.extend_from_slice(Digest32::of_bytes(b"floor unit observed source").as_array());
    b.extend_from_slice(model.output_digest().as_array());
    b.extend_from_slice(model.digest().as_array());
    for x in model.observed[0] {
        b.extend_from_slice(&x.to_le_bytes());
    }
    b.extend_from_slice(&buckets);
    b.extend_from_slice(&[0; 6]);
    for u in [0.0_f64, 0.999, 0.375] {
        b.extend_from_slice(&u.to_le_bytes());
    }
    b
}

fn reply(pending: &HcsnQviFloor400PendingV1<'_>) -> HcsnQviFloor400ReplyV1 {
    let c = pending.challenge();
    HcsnQviFloor400ReplyV1 {
        challenge: c.digest,
        code: c.input_code,
        word: quoted_word(c.input_code).unwrap(),
        artifact: pending.session.owner.native,
    }
}

fn complete(model: &HcsnQviFloor400ModelV1, buckets: [u8; 2]) -> HcsnQviFloor400ExecutionV1 {
    let request = HcsnQviFloor400RequestV1::decode(&request_bytes(model, buckets)).unwrap();
    let mut ready = model.start(request).unwrap();
    loop {
        let pending = ready.issue().unwrap();
        let response = reply(&pending);
        match pending.accept(response).unwrap() {
            HcsnQviFloor400TransitionV1::Continue(next) => ready = *next,
            HcsnQviFloor400TransitionV1::Complete(result) => return *result,
        }
    }
}

#[test]
fn floor400_emit_uses_one_real_initialization_and_head() {
    let model = fixture();
    crate::hcsn_qvi_execution_spy::take();
    let result = complete(&model, [0, 15]);
    assert_eq!(crate::hcsn_qvi_execution_spy::take(), [1, 0, 1, 0]);
    assert_eq!(
        (
            result.charged_units,
            result.remaining_units,
            result.visits.len()
        ),
        (4, 36, 1)
    );
    assert_eq!(
        result.calls.attempted_units(),
        result.calls.completed_units()
    );
    assert!(
        result
            .visits
            .iter()
            .all(|v| v.reply_accepted && v.quote_reconciled)
    );
}

#[test]
fn floor400_two_refinements_keep_one_carry_and_force_paid_terminal() {
    let model = fixture();
    crate::hcsn_qvi_execution_spy::take();
    let result = complete(&model, [14, 15]);
    assert_eq!(crate::hcsn_qvi_execution_spy::take(), [1, 32, 1, 0]);
    assert_eq!((result.charged_units, result.remaining_units), (40, 0));
    assert_eq!(
        result
            .visits
            .iter()
            .map(|v| (v.action, v.sign))
            .collect::<Vec<_>>(),
        vec![(1, Some(-1)), (2, Some(1)), (0, None)]
    );
    assert_eq!(
        result
            .visits
            .iter()
            .map(|v| v.challenge.pre_controller_remaining)
            .collect::<Vec<_>>(),
        vec![39, 21, 3]
    );
    assert_eq!(
        result.calls.innovation(),
        crate::HcsnQviTree400CallCountV1 {
            attempted: 2,
            completed: 2
        }
    );
}

#[test]
fn floor400_unknown_observation_is_paid_before_native_issue() {
    let model = fixture();
    let mut bytes = request_bytes(&model, [0, 0]);
    bytes[112..120].copy_from_slice(&0.3_f64.to_le_bytes());
    crate::hcsn_qvi_execution_spy::take();
    let started = model
        .start(HcsnQviFloor400RequestV1::decode(&bytes).unwrap())
        .unwrap();
    let error = match started.issue() {
        Err(error) => error,
        Ok(_) => panic!("unknown observation accepted"),
    };
    assert_eq!(error.reason, HcsnQviFloor400ErrorV1::UnknownContext);
    assert_eq!(crate::hcsn_qvi_execution_spy::take(), [1, 0, 0, 0]);
    assert_eq!(
        (
            error.calls.attempted_units(),
            error.calls.controller().completed,
            error.visits.len()
        ),
        (2, 0, 0)
    );
    assert!(error.last_committed_state.is_some());
}

#[test]
fn floor400_cross_owner_and_bad_variates_reject_before_physics() {
    let model = fixture();
    let mut bytes = request_bytes(&model, [0, 0]);
    bytes[80] ^= 1;
    crate::hcsn_qvi_execution_spy::take();
    let error = match model.start(HcsnQviFloor400RequestV1::decode(&bytes).unwrap()) {
        Err(error) => error,
        Ok(_) => panic!("cross-owner request accepted"),
    };
    assert_eq!(
        (error.reason, error.calls.attempted_units()),
        (HcsnQviFloor400ErrorV1::Binding, 0)
    );
    bytes = request_bytes(&model, [16, 0]);
    assert!(matches!(
        HcsnQviFloor400RequestV1::decode(&bytes),
        Err(HcsnQviFloor400ErrorV1::RandomVariate)
    ));
    bytes = request_bytes(&model, [0, 0]);
    bytes[632..640].copy_from_slice(&f64::NAN.to_le_bytes());
    assert!(matches!(
        HcsnQviFloor400RequestV1::decode(&bytes),
        Err(HcsnQviFloor400ErrorV1::RandomVariate)
    ));
    assert_eq!(crate::hcsn_qvi_execution_spy::take(), [0; 4]);
}

#[test]
fn floor400_bad_quote_retains_current_return_without_refinement() {
    let model = fixture();
    let pending = model
        .start(HcsnQviFloor400RequestV1::decode(&request_bytes(&model, [14, 0])).unwrap())
        .unwrap()
        .issue()
        .unwrap();
    let mut response = reply(&pending);
    response.word = u32::MAX;
    let error = match pending.accept(response) {
        Err(error) => error,
        Ok(_) => panic!("sentinel accepted"),
    };
    assert_eq!(
        (
            error.reason,
            error.calls.attempted_units(),
            error.committed_ticks
        ),
        (HcsnQviFloor400ErrorV1::Reply, 2, 0)
    );
    assert_eq!(
        (
            error.visits[0].returned_word,
            error.visits[0].reply_accepted
        ),
        (u32::MAX, false)
    );
}

#[test]
fn floor400_prior_reply_cannot_advance_a_later_generation() {
    let model = fixture();
    let pending = model
        .start(HcsnQviFloor400RequestV1::decode(&request_bytes(&model, [14, 14])).unwrap())
        .unwrap()
        .issue()
        .unwrap();
    let old = reply(&pending);
    let next = match pending.accept(old).unwrap() {
        HcsnQviFloor400TransitionV1::Continue(next) => next,
        HcsnQviFloor400TransitionV1::Complete(_) => panic!("premature Emit"),
    };
    let error = match (*next).issue().unwrap().accept(old) {
        Err(error) => error,
        Ok(_) => panic!("replay accepted"),
    };
    assert_eq!(
        (
            error.reason,
            error.committed_ticks,
            error.calls.attempted_units()
        ),
        (HcsnQviFloor400ErrorV1::Reply, 16, 20)
    );
    assert_eq!(error.calls.innovation().attempted, 1);
}

#[test]
fn floor400_same_bytes_different_owners_reject_reply_reuse() {
    let model = fixture();
    let request = HcsnQviFloor400RequestV1::decode(&request_bytes(&model, [14, 0])).unwrap();
    crate::hcsn_qvi_execution_spy::take();
    let first = model.start(request.clone()).unwrap().issue().unwrap();
    let second = model.start(request).unwrap().issue().unwrap();
    assert_ne!(
        first.challenge().session_identity,
        second.challenge().session_identity
    );
    assert_ne!(first.challenge().digest, second.challenge().digest);
    let response = reply(&first);
    let failure = match second.accept(response) {
        Err(error) => error,
        Ok(_) => panic!("same-content cross-session reply accepted"),
    };
    assert_eq!(
        (failure.reason, failure.calls.attempted_units()),
        (HcsnQviFloor400ErrorV1::Reply, 2)
    );
    assert_eq!(first.reject_transport().calls.attempted_units(), 2);
    assert_eq!(crate::hcsn_qvi_execution_spy::take(), [2, 0, 0, 0]);
}

#[test]
fn floor400_transport_failure_consumes_pending_budget_without_work_replay() {
    let model = fixture();
    let pending = model
        .start(HcsnQviFloor400RequestV1::decode(&request_bytes(&model, [14, 0])).unwrap())
        .unwrap()
        .issue()
        .unwrap();
    let error = pending.reject_transport();
    assert_eq!(
        (
            error.reason,
            error.calls.attempted_units(),
            error.calls.controller().completed
        ),
        (HcsnQviFloor400ErrorV1::Transport, 2, 0)
    );
    assert_eq!(error.calls.ticks().attempted, 0);
}

#[test]
fn floor400_rollback_keeps_entered_tick_cost_and_last_committed_state() {
    let model = fixture();
    let mut pending = model
        .start(HcsnQviFloor400RequestV1::decode(&request_bytes(&model, [14, 0])).unwrap())
        .unwrap()
        .issue()
        .unwrap();
    let initial = state_bytes(&pending.challenge.state);
    pending.session.calls.physical.injected_error_after_ticks = Some(3);
    let response = reply(&pending);
    let error = match pending.accept(response) {
        Err(error) => error,
        Ok(_) => panic!("injected error ignored"),
    };
    assert_eq!(
        (
            error.committed_ticks,
            error.calls.ticks().attempted,
            error.calls.ticks().completed,
            error.calls.attempted_units()
        ),
        (0, 3, 3, 6)
    );
    assert_eq!(
        state_bytes(error.last_committed_state.as_ref().unwrap()),
        initial
    );
    assert_eq!(error.calls.paired_head().attempted, 0);
}
