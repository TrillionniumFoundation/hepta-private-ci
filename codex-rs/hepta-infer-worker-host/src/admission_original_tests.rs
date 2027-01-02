use super::*;
use pretty_assertions::assert_eq;

fn id(value: &str) -> StableId {
    match StableId::new(value) {
        Ok(value) => value,
        Err(error) => panic!("test identifier must be valid: {error}"),
    }
}

fn fixture() -> (InferenceRequest, AuthorityLease, Reservation) {
    let request = InferenceRequest {
        request_id: id("request:admission"),
        reservation_id: id("reservation:admission"),
        model_digest: Digest32::of_bytes(b"admission model"),
        prompt_digest: Digest32::of_bytes(b"admission prompt"),
        maximum_tokens: 128,
        deadline_ms: 2_000,
    };
    let lease = AuthorityLease {
        lease_id: id("lease:admission"),
        request_id: request.request_id.clone(),
        model_digest: request.model_digest,
        payload_digest: request_digest(&request),
        expires_at_ms: 1_500,
        revoked: false,
    };
    let reservation = Reservation {
        reservation_id: request.reservation_id.clone(),
        request_id: request.request_id.clone(),
        model_digest: request.model_digest,
        maximum_tokens: request.maximum_tokens,
        valid_until_ms: 1_500,
        cancelled: false,
    };
    (request, lease, reservation)
}

fn errors() -> [Error; 15] {
    [
        Error::EmptyDigest("model"),
        Error::EmptyDigest("prompt"),
        Error::InvalidMaximumTokens,
        Error::RequestExpired,
        Error::LeaseRevoked,
        Error::LeaseExpired,
        Error::ReservationCancelled,
        Error::ReservationExpired,
        Error::IdentityMismatch("lease request"),
        Error::IdentityMismatch("reservation request"),
        Error::IdentityMismatch("reservation"),
        Error::ModelMismatch("lease"),
        Error::ModelMismatch("reservation"),
        Error::ReservationTooSmall,
        Error::EmptyDigest("lease payload"),
    ]
}

fn invalidate(
    check: usize,
    request: &mut InferenceRequest,
    lease: &mut AuthorityLease,
    reservation: &mut Reservation,
) {
    match check {
        0 => request.model_digest = Digest32::ZERO,
        1 => request.prompt_digest = Digest32::ZERO,
        2 => request.maximum_tokens = 1_000_001,
        3 => request.deadline_ms = 1_000,
        4 => lease.revoked = true,
        5 => lease.expires_at_ms = 1_000,
        6 => reservation.cancelled = true,
        7 => reservation.valid_until_ms = 1_000,
        8 => lease.request_id = id("request:other"),
        9 => reservation.request_id = id("request:other"),
        10 => reservation.reservation_id = id("reservation:other"),
        11 => lease.model_digest = Digest32::of_bytes(b"other model"),
        12 => reservation.model_digest = Digest32::of_bytes(b"other model"),
        13 => reservation.maximum_tokens = 127,
        14 => lease.payload_digest = Digest32::ZERO,
        _ => panic!("unknown original check {check}"),
    }
}

fn compare_original(
    now_ms: u64,
    values: &(InferenceRequest, AuthorityLease, Reservation),
) -> Result<(), Error> {
    let before = (*values).clone();
    let actual = validate(now_ms, &values.0, &values.1, &values.2);
    assert_eq!(
        actual,
        admission_original::admission_result(now_ms, &values.0, &values.1, &values.2)
    );
    assert_eq!(values, &before);
    actual
}

#[test]
fn every_original_error_and_pair_keeps_the_first_error() {
    assert_eq!(compare_original(/*now_ms*/ 1_000, &fixture()), Ok(()));
    for (first, expected) in errors().into_iter().enumerate() {
        for second in first..15 {
            let (mut request, mut lease, mut reservation) = fixture();
            invalidate(first, &mut request, &mut lease, &mut reservation);
            invalidate(second, &mut request, &mut lease, &mut reservation);
            assert_eq!(
                compare_original(/*now_ms*/ 1_000, &(request, lease, reservation)),
                Err(expected.clone()),
                "first={first}, second={second}"
            );
        }
        let (mut request, mut lease, mut reservation) = fixture();
        for check in first..15 {
            invalidate(check, &mut request, &mut lease, &mut reservation);
        }
        assert_eq!(
            compare_original(/*now_ms*/ 1_000, &(request, lease, reservation)),
            Err(expected)
        );
    }
}

#[test]
fn clocks_keep_full_unsigned_range_and_expiry_equality() {
    let clocks = [0, 1, u64::from(u32::MAX), 1 << 63, u64::MAX - 1, u64::MAX];
    for now_ms in clocks {
        for until in clocks {
            for field in 0..3 {
                let (mut request, mut lease, mut reservation) = fixture();
                request.deadline_ms = u64::MAX;
                lease.expires_at_ms = u64::MAX;
                reservation.valid_until_ms = u64::MAX;
                match field {
                    0 => request.deadline_ms = until,
                    1 => lease.expires_at_ms = until,
                    2 => reservation.valid_until_ms = until,
                    _ => unreachable!(),
                }
                let values = (request, lease, reservation);
                let actual = compare_original(now_ms, &values);
                if now_ms == u64::MAX {
                    assert_eq!(actual, Err(Error::RequestExpired));
                } else if now_ms < until {
                    assert_eq!(actual, Ok(()));
                } else {
                    let expected = [
                        Error::RequestExpired,
                        Error::LeaseExpired,
                        Error::ReservationExpired,
                    ];
                    assert_eq!(actual, Err(expected[field].clone()));
                }
            }
        }
    }
}

#[test]
fn token_boundaries_preserve_original_request_and_reservation_domains() {
    let tokens = [0, 1, 127, 128, 999_999, 1_000_000, 1_000_001, u32::MAX];
    for maximum_tokens in tokens {
        for reserved in tokens {
            let (mut request, lease, mut reservation) = fixture();
            request.maximum_tokens = maximum_tokens;
            reservation.maximum_tokens = reserved;
            let actual = compare_original(/*now_ms*/ 1_000, &(request, lease, reservation));
            let expected = if maximum_tokens == 0 || maximum_tokens > 1_000_000 {
                Err(Error::InvalidMaximumTokens)
            } else if reserved < maximum_tokens {
                Err(Error::ReservationTooSmall)
            } else {
                Ok(())
            };
            assert_eq!(actual, expected);
        }
    }
}

#[test]
fn admission_errors_precede_payload_hash_and_terminal_observation() {
    for (check, expected) in errors().into_iter().enumerate() {
        let (mut request, mut lease, mut reservation) = fixture();
        lease.payload_digest = Digest32::of_bytes(b"wrong payload binding");
        invalidate(check, &mut request, &mut lease, &mut reservation);
        let observation = Some(ExecutionObservation {
            output_digest: Digest32::ZERO,
            consumed_tokens: u32::MAX,
            terminal_observed: true,
        });
        let original = admission_original::execute(
            /*now_ms*/ 1_000,
            request.clone(),
            lease.clone(),
            reservation.clone(),
            observation.clone(),
        );
        let actual = execute(
            /*now_ms*/ 1_000,
            request,
            lease,
            reservation,
            observation,
        );
        assert_eq!(actual, original);
        assert_eq!(actual, Err(expected));
    }
}

#[test]
fn original_execute_receipts_and_post_admission_failures_remain_exact() {
    let output = Digest32::of_bytes(b"observed terminal output");
    let observations = [
        None,
        Some(ExecutionObservation {
            output_digest: output,
            consumed_tokens: 0,
            terminal_observed: false,
        }),
        Some(ExecutionObservation {
            output_digest: Digest32::ZERO,
            consumed_tokens: 32,
            terminal_observed: false,
        }),
        Some(ExecutionObservation {
            output_digest: output,
            consumed_tokens: 128,
            terminal_observed: true,
        }),
        Some(ExecutionObservation {
            output_digest: Digest32::ZERO,
            consumed_tokens: 128,
            terminal_observed: true,
        }),
        Some(ExecutionObservation {
            output_digest: Digest32::ZERO,
            consumed_tokens: 129,
            terminal_observed: true,
        }),
        Some(ExecutionObservation {
            output_digest: output,
            consumed_tokens: u32::MAX,
            terminal_observed: false,
        }),
    ];
    for drift_payload in [false, true] {
        for observation in &observations {
            let (request, mut lease, reservation) = fixture();
            if drift_payload {
                lease.payload_digest = Digest32::of_bytes(b"wrong nonzero payload");
            }
            let original = admission_original::execute(
                /*now_ms*/ 1_000,
                request.clone(),
                lease.clone(),
                reservation.clone(),
                observation.clone(),
            );
            let actual = execute(
                /*now_ms*/ 1_000,
                request,
                lease,
                reservation,
                observation.clone(),
            );
            assert_eq!(actual, original);
            if drift_payload {
                assert_eq!(actual, Err(Error::PayloadMismatch));
            } else if let Ok(receipt) = actual {
                assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
                assert!(!receipt.receipt_digest.is_zero());
            }
        }
    }
}
