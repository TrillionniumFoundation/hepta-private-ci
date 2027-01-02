use super::*;

fn id(value: &str) -> StableId {
    let Ok(value) = StableId::new(value) else {
        panic!("test identifier must be valid");
    };
    value
}

fn digest(value: &[u8]) -> Digest32 {
    Digest32::of_bytes(value)
}

fn fixture() -> (InferenceRequest, AuthorityLease, Reservation) {
    let request = InferenceRequest {
        request_id: id("request:1"),
        reservation_id: id("reservation:1"),
        model_digest: digest(b"model"),
        prompt_digest: digest(b"prompt"),
        maximum_tokens: 128,
        deadline_ms: 2_000,
    };
    let lease = AuthorityLease {
        lease_id: id("lease:1"),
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

#[test]
fn terminal_success_requires_exact_authority_binding() {
    let (request, lease, reservation) = fixture();
    let observation = ExecutionObservation {
        output_digest: digest(b"output"),
        consumed_tokens: 64,
        terminal_observed: true,
    };
    let Ok(receipt) = execute(
        /*now_ms*/ 1_000,
        request,
        lease,
        reservation,
        Some(observation),
    ) else {
        panic!("exact binding must succeed");
    };
    assert_eq!(receipt.status, TerminalStatus::Succeeded);
    assert_eq!(receipt.output_digest, Some(digest(b"output")));
    assert!(!receipt.authority.grants_any());
}

#[test]
fn revoked_lease_is_rejected() {
    let (request, mut lease, reservation) = fixture();
    lease.revoked = true;
    assert_eq!(
        execute(
            /*now_ms*/ 1_000,
            request,
            lease,
            reservation,
            /*observation*/ None
        ),
        Err(Error::LeaseRevoked)
    );
}

#[test]
fn payload_drift_is_rejected() {
    let (mut request, lease, reservation) = fixture();
    request.prompt_digest = digest(b"drifted-prompt");
    assert_eq!(
        execute(
            /*now_ms*/ 1_000,
            request,
            lease,
            reservation,
            /*observation*/ None
        ),
        Err(Error::PayloadMismatch)
    );
}

#[test]
fn unobserved_terminal_state_is_indeterminate() {
    let (request, lease, reservation) = fixture();
    let observation = ExecutionObservation {
        output_digest: digest(b"provisional-output"),
        consumed_tokens: 32,
        terminal_observed: false,
    };
    let Ok(receipt) = execute(
        /*now_ms*/ 1_000,
        request,
        lease,
        reservation,
        Some(observation),
    ) else {
        panic!("unobserved state must map to an indeterminate receipt");
    };
    assert_eq!(receipt.status, TerminalStatus::Indeterminate);
    assert_eq!(receipt.output_digest, None);
}

#[test]
fn timeout_never_becomes_success() {
    let (request, lease, reservation) = fixture();
    assert_eq!(
        execute(
            /*now_ms*/ 2_000,
            request,
            lease,
            reservation,
            /*observation*/ None
        ),
        Err(Error::RequestExpired)
    );
}

#[test]
fn token_limit_is_enforced() {
    let (request, lease, reservation) = fixture();
    let observation = ExecutionObservation {
        output_digest: digest(b"output"),
        consumed_tokens: 129,
        terminal_observed: true,
    };
    assert_eq!(
        execute(
            /*now_ms*/ 1_000,
            request,
            lease,
            reservation,
            Some(observation)
        ),
        Err(Error::TokenLimitExceeded)
    );
}

/// Extracts successful fixture values with the original label at the call site.
/// Implementations stop the test on a missing value or error, without a fallback.
pub(crate) trait FixtureValue<T> {
    #[track_caller]
    fn fixture_value(self, label: &str) -> T;

    /// Retain the standard failure diagnostic for an originally unlabelled fixture.
    #[track_caller]
    fn required_value(self) -> T;
}

impl<T, E: std::fmt::Debug> FixtureValue<T> for Result<T, E> {
    #[track_caller]
    fn fixture_value(self, label: &str) -> T {
        match self {
            Ok(value) => value,
            Err(error) => panic!("{label}: {error:?}"),
        }
    }

    #[track_caller]
    fn required_value(self) -> T {
        self.fixture_value("called `Result::unwrap()` on an `Err` value")
    }
}

impl<T> FixtureValue<T> for Option<T> {
    #[track_caller]
    fn fixture_value(self, label: &str) -> T {
        match self {
            Some(value) => value,
            None => panic!("{label}"),
        }
    }

    #[track_caller]
    fn required_value(self) -> T {
        match self {
            Some(value) => value,
            None => panic!("called `Option::unwrap()` on a `None` value"),
        }
    }
}

/// Extracts a fixture's expected error or reports the unexpected value at the call site.
pub(crate) trait FixtureError<E> {
    #[track_caller]
    fn fixture_error(self, label: &str) -> E;
}

impl<T: std::fmt::Debug, E> FixtureError<E> for Result<T, E> {
    #[track_caller]
    fn fixture_error(self, label: &str) -> E {
        match self {
            Err(error) => error,
            Ok(value) => panic!("{label}: {value:?}"),
        }
    }
}
