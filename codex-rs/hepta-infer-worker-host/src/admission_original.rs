//! Exact original validator and execute body with the real public types and hashes.
use super::*;

include!("../../../hia/tests/fixtures/inference_admission/original_maximum_tokens.rs.txt");
include!("../../../hia/tests/fixtures/inference_admission/original_validator.rs.txt");
include!("../../../hia/tests/fixtures/inference_admission/original_execute.rs.txt");

pub(super) fn admission_result(
    now_ms: u64,
    request: &InferenceRequest,
    lease: &AuthorityLease,
    reservation: &Reservation,
) -> Result<(), Error> {
    validate(now_ms, request, lease, reservation)
}
